"""
Zoning via Voronoi partitioning.

We scatter "seed" points across the developable (non-reserved) grid cells,
label each seed with a zone type according to the target land-allocation
percentages, then assign every developable cell to the zone of its nearest
seed (a Voronoi tessellation) using a KD-tree for nearest-neighbour lookup.

Seed placement is not uniform-random: residential/commercial seeds are
biased toward the grid center (denser core), industrial seeds are biased
toward the edges (near the assumed highway/periphery), green seeds are
spread evenly to satisfy the "evenly distributed parks" constraint.
"""
import numpy as np
from scipy.spatial import cKDTree
from .constants import (ZONE_EMPTY, ZONE_RESIDENTIAL, ZONE_COMMERCIAL, ZONE_INDUSTRIAL,
                         ZONE_GREEN, ZONE_PUBLIC_UTILITY, ZONE_MIXED_USE)

LAND_USE_TO_ZONE = {
    "Residential": ZONE_RESIDENTIAL,
    "Commercial": ZONE_COMMERCIAL,
    "Industrial": ZONE_INDUSTRIAL,
    "Green Belt": ZONE_GREEN,
    "Public Utility": ZONE_PUBLIC_UTILITY,
    "Public Buildings": ZONE_MIXED_USE,
    # "Roads" is handled separately by the road-network module, not zoned as area
}

BIAS = {
    ZONE_RESIDENTIAL: "center",
    ZONE_COMMERCIAL: "center",
    ZONE_MIXED_USE: "center",
    ZONE_INDUSTRIAL: "edge",
    ZONE_PUBLIC_UTILITY: "edge",
    ZONE_GREEN: "even",
}


def _seed_position(n, rng, bias):
    if bias == "center":
        pos = rng.normal(loc=n / 2, scale=n / 4.5, size=2)
    elif bias == "edge":
        # push toward whichever edge is nearer
        pos = rng.uniform(0, n, size=2)
        pos = np.where(rng.random(2) < 0.5, pos * 0.25, n - pos * 0.25)
    else:  # even
        pos = rng.uniform(0, n, size=2)
    return np.clip(pos, 0, n - 1)


def assign_zones(grid: np.ndarray, land_allocation: dict, seed: int = 7, n_seeds_total: int = 140):
    """
    Mutates `grid` in place, converting ZONE_EMPTY cells into zoned cells
    (residential/commercial/industrial/green/public utility/mixed-use)
    via Voronoi partitioning. Reserved cells (water/mountain) are untouched.

    Returns: (seed_points (Kx2 array), seed_zone_labels (K array))
    """
    rng = np.random.default_rng(seed)
    n = grid.shape[0]

    # Normalize land-use percentages to just the zonable categories
    zonable = {k: v for k, v in land_allocation.items() if k in LAND_USE_TO_ZONE}
    total = sum(zonable.values()) or 1.0
    shares = {k: v / total for k, v in zonable.items()}

    seed_points = []
    seed_zones = []
    for land_use, share in shares.items():
        zone_code = LAND_USE_TO_ZONE[land_use]
        k = max(1, int(round(share * n_seeds_total)))
        bias = BIAS.get(zone_code, "even")
        for _ in range(k):
            seed_points.append(_seed_position(n, rng, bias))
            seed_zones.append(zone_code)

    seed_points = np.array(seed_points)
    seed_zones = np.array(seed_zones)

    tree = cKDTree(seed_points)
    empty_mask = grid == ZONE_EMPTY
    ys, xs = np.nonzero(empty_mask)
    if len(ys) > 0:
        coords = np.column_stack([ys, xs])
        _, idx = tree.query(coords)
        grid[ys, xs] = seed_zones[idx]

    return seed_points, seed_zones
