"""
City grid creation and reservation of natural features (river, lake, forest, mountain).
"""
import numpy as np
from .constants import (ZONE_EMPTY, ZONE_WATER, ZONE_GREEN, ZONE_MOUNTAIN)


def make_empty_grid(resolution: int) -> np.ndarray:
    """Return an (resolution x resolution) int grid, all cells ZONE_EMPTY."""
    return np.full((resolution, resolution), ZONE_EMPTY, dtype=np.int16)


def _stamp_blob(grid, rng, center, radius, zone_code):
    n = grid.shape[0]
    yy, xx = np.ogrid[:n, :n]
    # organic blob: base circle perturbed by a few random radius wobbles
    angle_noise = rng.uniform(0.7, 1.3, size=8)
    dist = np.sqrt((yy - center[0]) ** 2 + (xx - center[1]) ** 2)
    theta = np.arctan2(yy - center[0], xx - center[1])
    bucket = ((theta + np.pi) / (2 * np.pi) * 8).astype(int) % 8
    local_radius = radius * angle_noise[bucket]
    mask = dist <= local_radius
    grid[mask] = zone_code
    return mask


def reserve_natural_features(grid: np.ndarray, features: dict, seed: int = 42):
    """
    features: dict with boolean flags: river, lake, forest, mountain
    Returns a dict of boolean masks for each reserved feature (for suitability maps later).
    """
    rng = np.random.default_rng(seed)
    n = grid.shape[0]
    masks = {}

    if features.get("river"):
        # a wandering river from one edge to the opposite edge
        river_mask = np.zeros_like(grid, dtype=bool)
        start_row = rng.integers(int(n * 0.2), int(n * 0.4))
        row = start_row
        width = max(1, n // 60)
        cols = np.arange(n)
        row_path = []
        for c in cols:
            row += rng.integers(-1, 2)
            row = int(np.clip(row, 2, n - 3))
            row_path.append(row)
        for c, r in zip(cols, row_path):
            r0, r1 = max(0, r - width), min(n, r + width + 1)
            river_mask[r0:r1, c] = True
        grid[river_mask] = ZONE_WATER
        masks["river"] = river_mask

    if features.get("lake"):
        cy, cx = rng.integers(int(n * 0.55), int(n * 0.85)), rng.integers(int(n * 0.1), int(n * 0.4))
        lake_mask = _stamp_blob(grid, rng, (cy, cx), max(3, n * 0.06), ZONE_WATER)
        masks["lake"] = lake_mask

    if features.get("forest"):
        cy, cx = rng.integers(int(n * 0.1), int(n * 0.3)), rng.integers(int(n * 0.65), int(n * 0.9))
        forest_mask = _stamp_blob(grid, rng, (cy, cx), max(4, n * 0.09), ZONE_GREEN)
        masks["forest"] = forest_mask

    if features.get("mountain"):
        cy, cx = rng.integers(int(n * 0.75), int(n * 0.95)), rng.integers(int(n * 0.75), int(n * 0.95))
        mountain_mask = _stamp_blob(grid, rng, (cy, cx), max(3, n * 0.07), ZONE_MOUNTAIN)
        masks["mountain"] = mountain_mask

    return masks
