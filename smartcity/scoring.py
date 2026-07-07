"""
Step 11: Calculate scores (sustainability, carbon footprint, water score,
energy score, traffic score, accessibility, healthcare score) plus the
overall dashboard metrics.
"""
import numpy as np
from scipy.spatial import cKDTree
from .constants import BUILDING_TYPES, ZONE_RESIDENTIAL, ZONE_GREEN

RENEWABLE_KEYS = {"solar_farm", "wind_farm", "battery_storage"}
HEALTH_KEYS = {"hospital", "clinic"}
EMERGENCY_KEYS = {"fire_station", "police_station"}


def compute_dashboard(grid, placements, road_metrics, water_length, electric_length,
                       population, budget, cell_km):
    total_cost = 0.0
    pollution_score = 0.0
    n_buildings = 0
    for key, coords in placements.items():
        spec = BUILDING_TYPES[key]
        count = len(coords)
        n_buildings += count
        total_cost += spec["cost"] * count
        pollution_score += spec["pollution"] * count

    n = grid.shape[0]
    total_cells = n * n
    green_cells = int((grid == ZONE_GREEN).sum())
    green_pct = 100.0 * green_cells / total_cells

    renewable_count = sum(len(placements.get(k, [])) for k in RENEWABLE_KEYS)
    renewable_pct = min(100.0, 100.0 * renewable_count / max(1, n_buildings) * 8)

    # healthcare coverage: % of residential cells within a walkable radius (in cells)
    # of a hospital or clinic
    residential_cells = np.column_stack(np.nonzero(grid == ZONE_RESIDENTIAL))
    health_points = [c for k in HEALTH_KEYS for c in placements.get(k, [])]
    if len(residential_cells) and len(health_points):
        tree = cKDTree(np.array(health_points))
        d, _ = tree.query(residential_cells)
        walk_radius = n * 0.12
        healthcare_coverage = 100.0 * float((d <= walk_radius).mean())
    else:
        healthcare_coverage = 0.0

    # emergency response: convert avg distance (in cells) from residential to
    # nearest fire/police station into an estimated minutes figure
    emergency_points = [c for k in EMERGENCY_KEYS for c in placements.get(k, [])]
    if len(residential_cells) and len(emergency_points):
        tree = cKDTree(np.array(emergency_points))
        d, _ = tree.query(residential_cells)
        avg_cells = float(d.mean())
        cell_km_dist = avg_cells * cell_km
        response_minutes = (cell_km_dist / 40.0) * 60.0 + 1.5  # assume 40 km/h avg response speed
    else:
        response_minutes = float("nan")

    # water efficiency: proxy from (water infra count vs. population served) minus pipeline loss factor
    water_infra = sum(len(placements.get(k, [])) for k in
                       ["reservoir", "water_tank", "water_treatment_plant"])
    water_loss_pct = min(35.0, 5.0 + water_length / max(1, water_infra + 1) / 50.0)
    water_efficiency = max(0.0, 100.0 - water_loss_pct - max(0, 20 - water_infra))

    pollution_index = max(0.0, min(100.0, 50.0 + pollution_score / max(1, n_buildings) * 40))

    traffic_index = min(100.0, road_metrics["avg_travel_distance"] / max(1.0, n) * 60)

    accessibility = max(0.0, 100.0 - traffic_index * 0.6 - (100 - healthcare_coverage) * 0.2)

    carbon_footprint = pollution_score * 1000 + n_buildings * 25 - renewable_count * 400
    carbon_footprint = max(0.0, carbon_footprint)

    sustainability_score = np.clip(
        0.28 * green_pct + 0.25 * renewable_pct + 0.20 * (100 - pollution_index)
        + 0.15 * water_efficiency + 0.12 * healthcare_coverage, 0, 100)

    return dict(
        sustainability_score=round(float(sustainability_score), 1),
        total_cost=total_cost,
        total_roads_km=road_metrics["total_length"] * cell_km,
        total_buildings=n_buildings,
        renewable_pct=round(renewable_pct, 1),
        water_efficiency_pct=round(water_efficiency, 1),
        pollution_index=round(pollution_index, 1),
        green_area_pct=round(green_pct, 1),
        traffic_index=round(traffic_index, 1),
        healthcare_coverage_pct=round(healthcare_coverage, 1),
        emergency_response_min=round(response_minutes, 1) if response_minutes == response_minutes else None,
        carbon_footprint_tons=round(carbon_footprint, 1),
        budget_used_pct=round(min(999.0, 100 * total_cost / max(1, budget)), 1),
        water_pipeline_km=round(water_length * cell_km, 1),
        electric_grid_km=round(electric_length * cell_km, 1),
        accessibility_score=round(float(accessibility), 1),
    )
