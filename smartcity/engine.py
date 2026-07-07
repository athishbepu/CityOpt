"""
Top-level orchestrator: wires together every processing step from the
project outline (Steps 1-11) into a single `generate_city(...)` call that
returns a CityResult bundle used by the Streamlit app.
"""
from dataclasses import dataclass, field
import numpy as np

from .grid import make_empty_grid, reserve_natural_features
from .allocation import solve_land_allocation
from .zoning import assign_zones
from .environment import build_environment_fields
from .demand import compute_building_counts, compute_residential_units
from .placement import place_all_buildings
from .networks import build_road_network, build_utility_network, network_metrics, _all_building_points
from .scoring import compute_dashboard
from .constants import ZONE_RESIDENTIAL

WATER_SUPPLY_KEYS = {"reservoir", "water_tank", "water_treatment_plant"}
ENERGY_SUPPLY_KEYS = {"solar_farm", "wind_farm", "battery_storage"}


@dataclass
class CityResult:
    grid: np.ndarray
    seed_points: np.ndarray
    seed_zones: np.ndarray
    land_allocation: dict
    building_counts: dict
    placements: dict
    env: dict
    road_graph: object
    road_points: np.ndarray
    road_labels: list
    water_graph: object
    water_length: float
    electric_graph: object
    electric_length: float
    dashboard: dict
    inputs: dict = field(default_factory=dict)


def generate_city(inputs: dict, seed: int = 0) -> CityResult:
    """
    inputs: a dict gathering every user input from the Streamlit sidebar.
    Required keys: resolution, land_area_km2, population, future_population,
      budget, rainfall, avg_temp, water_availability, wind_availability,
      solar_potential, sustainability (dict), existing_features (dict)
    """
    n = int(inputs["resolution"])
    grid = make_empty_grid(n)

    reserve_natural_features(grid, inputs["existing_features"], seed=seed + 1)

    density = inputs["population"] / max(inputs["land_area_km2"], 0.01)
    land_allocation = solve_land_allocation(
        inputs["population"], density, inputs["sustainability"],
        inputs["sustainability"].get("economic_development", 50),
    )

    seed_points, seed_zones = assign_zones(grid, land_allocation, seed=seed + 2)

    env = build_environment_fields(
        grid, inputs["existing_features"],
        dict(solar_potential=inputs["solar_potential"], wind_availability=inputs["wind_availability"]),
        seed=seed + 3,
    )

    counts = compute_building_counts(
        inputs["population"], inputs["future_population"], inputs["land_area_km2"],
        inputs["sustainability"],
    )
    residential_cells = int((grid == ZONE_RESIDENTIAL).sum())
    counts = compute_residential_units(counts, residential_cells, inputs["population"])

    placements, score_maps = place_all_buildings(grid, env, counts, rng_seed=seed + 4)

    road_graph, road_points, road_labels = build_road_network(placements)
    road_metrics = network_metrics(road_graph)

    water_graph, water_length = build_utility_network(
        placements, WATER_SUPPLY_KEYS, road_points, road_labels)
    electric_graph, electric_length = build_utility_network(
        placements, ENERGY_SUPPLY_KEYS, road_points, road_labels)

    cell_km = inputs["land_area_km2"] ** 0.5 / n if n else 0.0
    dashboard = compute_dashboard(
        grid, placements, road_metrics, water_length, electric_length,
        inputs["population"], inputs["budget"], cell_km,
    )

    return CityResult(
        grid=grid, seed_points=seed_points, seed_zones=seed_zones,
        land_allocation=land_allocation, building_counts=counts,
        placements=placements, env=env,
        road_graph=road_graph, road_points=road_points, road_labels=road_labels,
        water_graph=water_graph, water_length=water_length,
        electric_graph=electric_graph, electric_length=electric_length,
        dashboard=dashboard, inputs=inputs,
    )
