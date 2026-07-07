"""
Builds spatial fields used by the facility-location suitability scoring:
  - elevation (smooth random surface, used by reservoirs/water tanks)
  - solar_potential (favors open, non-shaded, non-mountain areas)
  - wind_potential (favors edges/high elevation, away from dense buildings)
  - highway / railway linear features (if the user enabled them)

All fields are normalized to [0, 1] and returned as an "EnvironmentFields" dict
of same-shape numpy arrays as the city grid.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from .constants import ZONE_MOUNTAIN, ZONE_WATER


def _smooth_random_field(n, rng, smoothness=8.0):
    raw = rng.normal(size=(n, n))
    field = gaussian_filter(raw, sigma=smoothness)
    field -= field.min()
    if field.max() > 0:
        field /= field.max()
    return field


def build_environment_fields(grid: np.ndarray, existing_features: dict,
                              env_inputs: dict, seed: int = 11) -> dict:
    rng = np.random.default_rng(seed)
    n = grid.shape[0]

    elevation = _smooth_random_field(n, rng, smoothness=n / 8)
    # mountains are, by definition, the highest points
    elevation[grid == ZONE_MOUNTAIN] = np.maximum(elevation[grid == ZONE_MOUNTAIN], 0.9)

    solar_base = env_inputs.get("solar_potential", 60) / 100.0
    wind_base = env_inputs.get("wind_availability", 50) / 100.0

    solar_noise = _smooth_random_field(n, rng, smoothness=n / 6)
    solar_potential = np.clip(0.5 * solar_base + 0.5 * solar_noise, 0, 1)
    solar_potential[grid == ZONE_MOUNTAIN] *= 0.5  # shading
    solar_potential[grid == ZONE_WATER] = 0.0

    wind_noise = _smooth_random_field(n, rng, smoothness=n / 5)
    wind_potential = np.clip(0.5 * wind_base + 0.3 * wind_noise + 0.2 * elevation, 0, 1)

    highway_mask = np.zeros((n, n), dtype=bool)
    if existing_features.get("highway"):
        row = int(n * rng.uniform(0.35, 0.65))
        highway_mask[max(0, row - 1):row + 2, :] = True

    railway_mask = np.zeros((n, n), dtype=bool)
    if existing_features.get("railway"):
        col = int(n * rng.uniform(0.3, 0.7))
        railway_mask[:, max(0, col - 1):col + 2] = True

    def dist_to(mask):
        if not mask.any():
            return np.full((n, n), n * 1.5)  # effectively "infinitely far" if feature absent
        return distance_transform_edt(~mask)

    return dict(
        elevation=elevation,
        solar_potential=solar_potential,
        wind_potential=wind_potential,
        highway_mask=highway_mask,
        railway_mask=railway_mask,
        dist_highway=dist_to(highway_mask),
        dist_railway=dist_to(railway_mask),
    )
