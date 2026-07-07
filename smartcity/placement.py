"""
Step 6: Find the optimal location for every building.

For each building type we build a per-cell "suitability score" grid combining:
  - a hard mask: only cells whose zone matches the building's target zone
    (or already-placed same-category cells for mixed-use overflow) are eligible
  - attraction terms: +weight * (1 - normalized_distance_to(feature))
  - repulsion terms:  -weight * (1 - normalized_distance_to(feature))
  - environment terms: solar_potential / wind_potential / elevation looked up directly

Then we greedily pick the highest-scoring eligible cell, place the building,
mask out a min-spacing disk around it so buildings of the same type don't
cluster, and repeat until the required count is placed (or no eligible cells
remain).

This implements the "Facility Location Optimization" + "Constraint
Satisfaction" pieces of the spec using real distance-transform math (each
placement is provably the best-scoring free location under the current
constraint set, i.e. a greedy approximation to the facility-location problem).
"""
import numpy as np
from scipy.ndimage import distance_transform_edt
from .constants import BUILDING_TYPES, ZONE_RESIDENTIAL, ZONE_INDUSTRIAL, ZONE_COMMERCIAL, BUILDABLE_ZONES


def _normalized_dist_to_mask(mask, n):
    if not mask.any():
        return np.full(mask.shape, 1.0)
    d = distance_transform_edt(~mask)
    m = d.max()
    return d / m if m > 0 else d


def place_all_buildings(grid: np.ndarray, env: dict, counts: dict, rng_seed: int = 3):
    """
    Returns:
      placements: {building_key: list of (row, col)}
      score_maps: {building_key: suitability grid used} (kept for a couple of
                  representative types, for heatmap visualization)
    """
    n = grid.shape[0]
    rng = np.random.default_rng(rng_seed)
    placements = {k: [] for k in BUILDING_TYPES}
    placed_mask_by_key = {k: np.zeros((n, n), dtype=bool) for k in BUILDING_TYPES}

    residential_mask = grid == ZONE_RESIDENTIAL
    industrial_mask = grid == ZONE_INDUSTRIAL
    commercial_or_mixed_mask = np.isin(grid, [ZONE_COMMERCIAL])

    dist_res = _normalized_dist_to_mask(residential_mask, n)
    dist_ind = _normalized_dist_to_mask(industrial_mask, n)
    dist_road_proxy = _normalized_dist_to_mask(commercial_or_mixed_mask, n)

    score_maps_kept = {}

    # process categories with schools/hospitals first (dependency ordering doesn't
    # strictly matter for this simplified model, but keep insertion order stable)
    for key, spec in BUILDING_TYPES.items():
        count = counts.get(key, 0)
        if count <= 0:
            continue

        zone_code = spec["zone"]
        eligible = (grid == zone_code)
        if not eligible.any():
            # fall back to any buildable zone if the target zone got squeezed to ~0 cells
            eligible = np.isin(grid, list(BUILDABLE_ZONES))
            if not eligible.any():
                continue

        score = np.zeros((n, n))
        for term, weight in spec.get("attract", []):
            score += weight * _attract_term(term, n, dist_res, dist_ind, dist_road_proxy, env)
        for term, weight in spec.get("repel", []):
            score -= weight * _attract_term(term, n, dist_res, dist_ind, dist_road_proxy, env)

        # small random tie-breaker so identical-looking cells don't all pick top-left
        score += rng.uniform(0, 1e-3, size=(n, n))
        score[~eligible] = -np.inf

        if key in ("solar_farm", "wind_farm", "reservoir"):
            score_maps_kept[key] = np.where(eligible, score, np.nan)

        min_spacing = spec.get("min_spacing", 3)
        placed = 0
        work_score = score.copy()
        attempts = 0
        max_attempts = count * 25 + 50
        while placed < count and attempts < max_attempts:
            attempts += 1
            idx = np.argmax(work_score)
            if not np.isfinite(work_score.flat[idx]):
                break
            r, c = np.unravel_index(idx, (n, n))
            placements[key].append((int(r), int(c)))
            placed_mask_by_key[key][r, c] = True
            placed += 1
            # blank out a disk of radius min_spacing so the next pick is elsewhere
            yy, xx = np.ogrid[:n, :n]
            disk = (yy - r) ** 2 + (xx - c) ** 2 <= min_spacing ** 2
            work_score[disk] = -np.inf

    return placements, score_maps_kept


def _attract_term(term, n, dist_res, dist_ind, dist_road_proxy, env):
    if term.startswith("zone:"):
        zone_code = int(term.split(":")[1])
        if zone_code == ZONE_RESIDENTIAL:
            return 1 - dist_res
        if zone_code == ZONE_INDUSTRIAL:
            return 1 - dist_ind
        return np.zeros((n, n))
    if term == "industry":
        return 1 - dist_ind
    if term == "road_access":
        return 1 - dist_road_proxy
    if term == "highway":
        d = env["dist_highway"]
        return 1 - np.clip(d / d.max(), 0, 1) if d.max() > 0 else np.zeros((n, n))
    if term == "railway":
        d = env["dist_railway"]
        return 1 - np.clip(d / d.max(), 0, 1) if d.max() > 0 else np.zeros((n, n))
    if term == "solar_potential":
        return env["solar_potential"]
    if term == "wind_potential":
        return env["wind_potential"]
    if term == "elevation":
        return env["elevation"]
    if term in ("school", "hospital"):
        # used only in repel lists (waste facilities away from school/hospital);
        # approximate using residential proximity as a stand-in since those
        # facility layers aren't placed yet at this stage
        return 1 - dist_res
    if term == "energy_source":
        return env["solar_potential"] * 0.5 + env["wind_potential"] * 0.5
    return np.zeros((n, n))
