"""
Step 5: Calculate required number of buildings from population (and, for a
few categories, from land area / sustainability priorities instead of a
strict per-capita ratio).
"""
import math
from .constants import BUILDING_TYPES


def compute_building_counts(population: int, future_population: int, land_area_km2: float,
                             sustainability: dict) -> dict:
    """
    Returns {building_key: integer_count}
    """
    counts = {}
    design_pop = max(population, future_population)  # design for the larger of current/future

    for key, spec in BUILDING_TYPES.items():
        per_capita = spec.get("per_capita")
        if per_capita is None:
            if spec.get("area_pct"):
                # forest_zone: one "zone anchor" per ~4 sq km, nudged by green priority
                green_priority = sustainability.get("low_pollution", 50)
                counts[key] = max(1, round(land_area_km2 / 4.0 * (0.5 + green_priority / 100)))
            else:
                # residential unit counts derived later from residential land area
                counts[key] = 0
            continue

        base = design_pop / per_capita

        # sustainability nudges: public-health priority boosts hospitals/clinics/parks,
        # green-energy priority boosts renewables, water-conservation boosts water infra
        if spec["category"] == "Healthcare":
            base *= 0.7 + sustainability.get("public_health", 50) / 100
        elif spec["category"] == "Green":
            base *= 0.7 + sustainability.get("low_pollution", 50) / 100
        elif spec["category"] == "Energy":
            base *= 0.5 + sustainability.get("green_energy", 50) / 70
        elif spec["category"] == "Water":
            base *= 0.6 + sustainability.get("water_conservation", 50) / 90
        elif spec["category"] == "Industry":
            base *= 0.6 + sustainability.get("economic_development", 50) / 90

        counts[key] = max(1, math.ceil(base))

    return counts


def compute_residential_units(counts: dict, residential_cells: int, population: int) -> dict:
    """
    Split residential-cell budget between houses and apartments.
    Apartments house more people per cell (higher density), houses fewer.
    Roughly targets total capacity ~= population, weighted toward apartments
    when density is high.
    """
    if residential_cells <= 0:
        counts["house"] = 0
        counts["apartment"] = 0
        return counts

    people_per_cell = population / max(residential_cells, 1)
    apartment_share = min(0.85, max(0.15, people_per_cell / 40))
    counts["apartment"] = max(1, int(residential_cells * apartment_share * 0.15))
    counts["house"] = max(1, int(residential_cells * (1 - apartment_share) * 0.4))
    return counts
