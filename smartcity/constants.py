"""
Shared constants: zone codes, colors, and building-type definitions.
"""

# ---- Zone codes (stored in the city grid, a 2D numpy int array) ----
ZONE_EMPTY = 0
ZONE_RESIDENTIAL = 1
ZONE_COMMERCIAL = 2
ZONE_INDUSTRIAL = 3
ZONE_GREEN = 4
ZONE_WATER = 5
ZONE_PUBLIC_UTILITY = 6
ZONE_MIXED_USE = 7
ZONE_MOUNTAIN = 8
ZONE_ROAD = 9

ZONE_NAMES = {
    ZONE_EMPTY: "Unallocated",
    ZONE_RESIDENTIAL: "Residential",
    ZONE_COMMERCIAL: "Commercial",
    ZONE_INDUSTRIAL: "Industrial",
    ZONE_GREEN: "Green Belt",
    ZONE_WATER: "Water",
    ZONE_PUBLIC_UTILITY: "Public Utility",
    ZONE_MIXED_USE: "Mixed-Use",
    ZONE_MOUNTAIN: "Mountain (unbuildable)",
    ZONE_ROAD: "Road",
}

ZONE_COLORS = {
    ZONE_EMPTY: "#e8e8e8",
    ZONE_RESIDENTIAL: "#f4c542",
    ZONE_COMMERCIAL: "#4a90d9",
    ZONE_INDUSTRIAL: "#8d6e63",
    ZONE_GREEN: "#5cb85c",
    ZONE_WATER: "#2e86de",
    ZONE_PUBLIC_UTILITY: "#9b59b6",
    ZONE_MIXED_USE: "#e67e22",
    ZONE_MOUNTAIN: "#6b6b6b",
    ZONE_ROAD: "#333333",
}

# Zones considered "buildable" (i.e. not a permanent natural/road feature)
BUILDABLE_ZONES = {
    ZONE_RESIDENTIAL, ZONE_COMMERCIAL, ZONE_INDUSTRIAL,
    ZONE_PUBLIC_UTILITY, ZONE_MIXED_USE,
}

# ---- Building type registry ----
# per_capita: buildings needed per N people (None -> uses land/area based rule instead)
# zone: which zone this building should be placed in
# category: for grouping / dashboard
# attract / repel: list of (other_type_key or 'zone:<ZONE_X>', weight) used to build
#   the suitability score for facility-location placement. Positive weight = attract
#   (place close to), negative weight = repel (place far from).
# min_spacing: minimum grid-cell distance enforced between two buildings of same type
BUILDING_TYPES = {
    # ---------------- Healthcare ----------------
    "hospital": dict(category="Healthcare", zone=ZONE_PUBLIC_UTILITY, per_capita=25000,
                      attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.0), ("road_access", 1.2)],
                      repel=[("industry", 1.5)], min_spacing=6, cost=5_000_000, pollution=0.1),
    "clinic": dict(category="Healthcare", zone=ZONE_MIXED_USE, per_capita=8000,
                    attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.2)],
                    repel=[("industry", 0.8)], min_spacing=3, cost=600_000, pollution=0.02),
    "pharmacy": dict(category="Healthcare", zone=ZONE_COMMERCIAL, per_capita=5000,
                      attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.0)], repel=[], min_spacing=2,
                      cost=150_000, pollution=0.01),

    # ---------------- Education ----------------
    "school": dict(category="Education", zone=ZONE_RESIDENTIAL, per_capita=3000,
                    attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.4), ("zone:%d" % ZONE_GREEN, 0.6)],
                    repel=[("highway", 1.5), ("industry", 1.3)], min_spacing=4,
                    cost=2_000_000, pollution=0.01),
    "college": dict(category="Education", zone=ZONE_MIXED_USE, per_capita=15000,
                     attract=[("zone:%d" % ZONE_RESIDENTIAL, 0.8), ("road_access", 1.0)],
                     repel=[("industry", 0.8)], min_spacing=6, cost=8_000_000, pollution=0.02),
    "library": dict(category="Education", zone=ZONE_PUBLIC_UTILITY, per_capita=20000,
                     attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.0)], repel=[], min_spacing=5,
                     cost=1_200_000, pollution=0.0),

    # ---------------- Residential (area based, handled specially) ----------------
    "house": dict(category="Residential", zone=ZONE_RESIDENTIAL, per_capita=None,
                   attract=[], repel=[("zone:%d" % ZONE_INDUSTRIAL, 1.0)], min_spacing=1,
                   cost=80_000, pollution=0.01),
    "apartment": dict(category="Residential", zone=ZONE_RESIDENTIAL, per_capita=None,
                       attract=[("road_access", 0.6)], repel=[("zone:%d" % ZONE_INDUSTRIAL, 1.0)],
                       min_spacing=1, cost=500_000, pollution=0.02),

    # ---------------- Commercial ----------------
    "shopping_centre": dict(category="Commercial", zone=ZONE_COMMERCIAL, per_capita=40000,
                             attract=[("road_access", 1.4), ("zone:%d" % ZONE_RESIDENTIAL, 0.7)],
                             repel=[], min_spacing=6, cost=15_000_000, pollution=0.05),
    "market": dict(category="Commercial", zone=ZONE_COMMERCIAL, per_capita=10000,
                    attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.2)], repel=[], min_spacing=4,
                    cost=1_500_000, pollution=0.04),
    "office": dict(category="Commercial", zone=ZONE_MIXED_USE, per_capita=6000,
                    attract=[("road_access", 1.2)], repel=[], min_spacing=3,
                    cost=3_000_000, pollution=0.02),

    # ---------------- Industry ----------------
    "manufacturing": dict(category="Industry", zone=ZONE_INDUSTRIAL, per_capita=12000,
                           attract=[("highway", 1.5), ("railway", 1.0)],
                           repel=[("zone:%d" % ZONE_RESIDENTIAL, 1.6)], min_spacing=7,
                           cost=20_000_000, pollution=0.9),
    "it_park": dict(category="Industry", zone=ZONE_MIXED_USE, per_capita=20000,
                     attract=[("road_access", 1.2)], repel=[("zone:%d" % ZONE_INDUSTRIAL, 0.4)],
                     min_spacing=6, cost=25_000_000, pollution=0.15),
    "warehouse": dict(category="Industry", zone=ZONE_INDUSTRIAL, per_capita=18000,
                       attract=[("highway", 1.3), ("railway", 1.2)],
                       repel=[("zone:%d" % ZONE_RESIDENTIAL, 1.2)], min_spacing=5,
                       cost=4_000_000, pollution=0.3),

    # ---------------- Green Infrastructure ----------------
    "park": dict(category="Green", zone=ZONE_GREEN, per_capita=6000,
                  attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.3)], repel=[("industry", 1.0)],
                  min_spacing=4, cost=300_000, pollution=-0.2),
    "garden": dict(category="Green", zone=ZONE_GREEN, per_capita=10000,
                    attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.0)], repel=[], min_spacing=3,
                    cost=150_000, pollution=-0.1),
    "forest_zone": dict(category="Green", zone=ZONE_GREEN, per_capita=None, area_pct=True,
                         attract=[], repel=[], min_spacing=8, cost=50_000, pollution=-0.3),

    # ---------------- Renewable Energy ----------------
    "solar_farm": dict(category="Energy", zone=ZONE_PUBLIC_UTILITY, per_capita=30000,
                        attract=[("solar_potential", 2.0)], repel=[("zone:%d" % ZONE_RESIDENTIAL, 0.6)],
                        min_spacing=8, cost=6_000_000, pollution=-0.4),
    "wind_farm": dict(category="Energy", zone=ZONE_PUBLIC_UTILITY, per_capita=40000,
                       attract=[("wind_potential", 2.0)], repel=[("zone:%d" % ZONE_RESIDENTIAL, 1.0)],
                       min_spacing=9, cost=9_000_000, pollution=-0.4),
    "battery_storage": dict(category="Energy", zone=ZONE_PUBLIC_UTILITY, per_capita=50000,
                             attract=[("energy_source", 1.5)], repel=[], min_spacing=5,
                             cost=2_500_000, pollution=-0.05),

    # ---------------- Water ----------------
    "reservoir": dict(category="Water", zone=ZONE_WATER, per_capita=60000,
                       attract=[("elevation", 1.5), ("zone:%d" % ZONE_RESIDENTIAL, 0.5)],
                       repel=[], min_spacing=10, cost=10_000_000, pollution=-0.1),
    "water_tank": dict(category="Water", zone=ZONE_PUBLIC_UTILITY, per_capita=8000,
                        attract=[("elevation", 1.0), ("zone:%d" % ZONE_RESIDENTIAL, 1.0)],
                        repel=[], min_spacing=4, cost=400_000, pollution=0.0),
    "water_treatment_plant": dict(category="Water", zone=ZONE_PUBLIC_UTILITY, per_capita=35000,
                                   attract=[("zone:%d" % ZONE_WATER, 1.5)],
                                   repel=[("zone:%d" % ZONE_RESIDENTIAL, 0.5)], min_spacing=8,
                                   cost=7_000_000, pollution=0.1),

    # ---------------- Waste ----------------
    "recycling_plant": dict(category="Waste", zone=ZONE_INDUSTRIAL, per_capita=25000,
                             attract=[("industry", 1.0)], repel=[("school", 1.4), ("hospital", 1.4)],
                             min_spacing=7, cost=5_000_000, pollution=0.2),
    "waste_collection_center": dict(category="Waste", zone=ZONE_INDUSTRIAL, per_capita=15000,
                                     attract=[("zone:%d" % ZONE_RESIDENTIAL, 0.5)],
                                     repel=[("school", 1.2), ("hospital", 1.2)], min_spacing=5,
                                     cost=1_000_000, pollution=0.3),
    "landfill": dict(category="Waste", zone=ZONE_INDUSTRIAL, per_capita=80000,
                      attract=[], repel=[("zone:%d" % ZONE_RESIDENTIAL, 1.8), ("school", 1.8),
                                          ("hospital", 1.8)], min_spacing=12,
                      cost=3_000_000, pollution=0.8),

    # ---------------- Emergency ----------------
    "fire_station": dict(category="Emergency", zone=ZONE_PUBLIC_UTILITY, per_capita=15000,
                          attract=[("road_access", 1.5), ("zone:%d" % ZONE_RESIDENTIAL, 1.0)],
                          repel=[], min_spacing=6, cost=1_800_000, pollution=0.02),
    "police_station": dict(category="Emergency", zone=ZONE_PUBLIC_UTILITY, per_capita=18000,
                            attract=[("road_access", 1.4), ("zone:%d" % ZONE_RESIDENTIAL, 1.0)],
                            repel=[], min_spacing=6, cost=1_500_000, pollution=0.01),

    # ---------------- Public Buildings ----------------
    "government_office": dict(category="Public", zone=ZONE_MIXED_USE, per_capita=50000,
                               attract=[("road_access", 1.0)], repel=[], min_spacing=6,
                               cost=4_000_000, pollution=0.02),
    "sports_complex": dict(category="Public", zone=ZONE_GREEN, per_capita=60000,
                            attract=[("zone:%d" % ZONE_RESIDENTIAL, 0.8)], repel=[], min_spacing=8,
                            cost=6_000_000, pollution=0.02),
    "stadium": dict(category="Public", zone=ZONE_GREEN, per_capita=150000,
                     attract=[("road_access", 1.2)], repel=[], min_spacing=12,
                     cost=15_000_000, pollution=0.03),
    "community_center": dict(category="Public", zone=ZONE_MIXED_USE, per_capita=20000,
                              attract=[("zone:%d" % ZONE_RESIDENTIAL, 1.2)], repel=[], min_spacing=4,
                              cost=800_000, pollution=0.01),

    # ---------------- Transportation nodes ----------------
    "bus_stop": dict(category="Transport", zone=ZONE_MIXED_USE, per_capita=2000,
                      attract=[("road_access", 2.0)], repel=[], min_spacing=2,
                      cost=20_000, pollution=0.0),
    "metro_station": dict(category="Transport", zone=ZONE_MIXED_USE, per_capita=25000,
                           attract=[("road_access", 1.5), ("zone:%d" % ZONE_RESIDENTIAL, 0.8)],
                           repel=[], min_spacing=8, cost=30_000_000, pollution=0.0),
    "railway_station": dict(category="Transport", zone=ZONE_MIXED_USE, per_capita=100000,
                             attract=[("railway", 2.0)], repel=[], min_spacing=15,
                             cost=50_000_000, pollution=0.02),
}

CATEGORY_ORDER = [
    "Residential", "Commercial", "Healthcare", "Education", "Industry",
    "Green", "Energy", "Water", "Waste", "Emergency", "Public", "Transport",
]

CATEGORY_TO_LAND_USE = {
    "Residential": "Residential",
    "Commercial": "Commercial",
    "Healthcare": "Public Buildings",
    "Education": "Public Buildings",
    "Industry": "Industrial",
    "Green": "Green Belt",
    "Energy": "Public Utility",
    "Water": "Public Utility",
    "Waste": "Industrial",
    "Emergency": "Public Buildings",
    "Public": "Public Buildings",
    "Transport": "Roads",
}

LAND_USE_CATEGORIES = [
    "Residential", "Commercial", "Industrial", "Roads",
    "Green Belt", "Public Utility", "Public Buildings",
]
