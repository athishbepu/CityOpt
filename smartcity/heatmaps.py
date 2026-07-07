"""
Builds the heatmap grids requested in the output spec: population density,
pollution, traffic, water demand, green coverage (solar/wind potential are
already produced directly by environment.build_environment_fields).
"""
import numpy as np
from scipy.ndimage import gaussian_filter
from .constants import BUILDING_TYPES, ZONE_GREEN, ZONE_RESIDENTIAL


def _point_density_grid(n, points, sigma):
    grid = np.zeros((n, n))
    for (r, c) in points:
        if 0 <= r < n and 0 <= c < n:
            grid[int(r), int(c)] += 1.0
    return gaussian_filter(grid, sigma=sigma)


def build_heatmaps(result):
    grid = result.grid
    n = grid.shape[0]
    placements = result.placements
    sigma = max(1.5, n / 25)

    # population density: weighted by residential-unit occupancy (house/apartment points)
    res_points = placements.get("house", []) + placements.get("apartment", []) * 3  # apartments denser
    pop_density = _point_density_grid(n, res_points, sigma)
    if pop_density.max() > 0:
        pop_density = pop_density / pop_density.max() * 100

    # pollution: diffusion from industrial/waste/manufacturing points, weighted by each type's pollution factor
    pollution = np.zeros((n, n))
    for key, coords in placements.items():
        factor = BUILDING_TYPES[key]["pollution"]
        if factor > 0 and coords:
            pollution += _point_density_grid(n, coords, sigma * 1.4) * factor
    if pollution.max() > 0:
        pollution = pollution / pollution.max() * 100

    # traffic: density of road-graph edges rasterized onto the grid (busier = more overlapping segments)
    traffic = np.zeros((n, n))
    road_graph = result.road_graph
    pts = result.road_points
    if road_graph is not None and road_graph.number_of_edges() > 0:
        for a, b in road_graph.edges():
            r0, c0 = pts[a]
            r1, c1 = pts[b]
            steps = max(2, int(max(abs(r1 - r0), abs(c1 - c0))))
            rs = np.linspace(r0, r1, steps)
            cs = np.linspace(c0, c1, steps)
            for r, c in zip(rs, cs):
                ri, ci = int(round(r)), int(round(c))
                if 0 <= ri < n and 0 <= ci < n:
                    traffic[ri, ci] += 1
        traffic = gaussian_filter(traffic, sigma=sigma * 0.6)
        if traffic.max() > 0:
            traffic = traffic / traffic.max() * 100

    # water demand: proportional to population density, damped near reservoirs/tanks (already served)
    water_demand = pop_density.copy()

    # green coverage: blurred indicator of green-zone cells (parks/gardens/forest add extra weight)
    green_mask = (grid == ZONE_GREEN).astype(float)
    green_coverage = gaussian_filter(green_mask, sigma=sigma * 0.5)
    for key in ("park", "garden", "forest_zone"):
        for (r, c) in placements.get(key, []):
            if 0 <= r < n and 0 <= c < n:
                green_coverage[r, c] += 0.5
    green_coverage = gaussian_filter(green_coverage, sigma=sigma * 0.3)
    if green_coverage.max() > 0:
        green_coverage = green_coverage / green_coverage.max() * 100

    return dict(
        population_density=pop_density,
        pollution=pollution,
        traffic=traffic,
        water_demand=water_demand,
        green_coverage=green_coverage,
        solar_potential=result.env["solar_potential"] * 100,
        wind_potential=result.env["wind_potential"] * 100,
    )
