"""
Land allocation percentages solved as a Linear Program.

Decision variables: percentage share of *developable* land given to each
land-use category (Residential, Commercial, Industrial, Roads, Green Belt,
Public Utility, Public Buildings).

Objective: maximize a weighted "utility" of the allocation, where weights are
derived from the population, budget, and the user's sustainability sliders.
This is solved as a minimization of the negative utility (linprog minimizes).

Constraints:
  - shares sum to 100
  - each category has a realistic [min%, max%] band (urban-planning norms)
  - Roads share is nudged upward with population density (more people -> more
    circulation space needed)
"""
import numpy as np
from scipy.optimize import linprog
from .constants import LAND_USE_CATEGORIES

# Realistic min/max bounds (%) per category, loosely based on urban planning norms
BOUNDS = {
    "Residential": (25, 45),
    "Commercial": (5, 15),
    "Industrial": (5, 20),
    "Roads": (10, 25),
    "Green Belt": (5, 25),
    "Public Utility": (3, 12),
    "Public Buildings": (3, 10),
}


def solve_land_allocation(population: int, density_per_km2: float, sustainability: dict,
                           economic_priority: float) -> dict:
    """
    sustainability: dict with keys green_energy, low_pollution, water_conservation,
                     public_health (values 0-100)
    economic_priority: 0-100

    Returns dict {category: percent} summing to 100.
    """
    cats = LAND_USE_CATEGORIES
    n = len(cats)

    # Build per-category utility coefficients (higher = LP wants to allocate more land here)
    util = {}
    util["Residential"] = 1.0 + density_per_km2 / 20000.0
    util["Commercial"] = 0.6 + economic_priority / 150.0
    util["Industrial"] = 0.5 + economic_priority / 120.0 - sustainability.get("low_pollution", 50) / 200.0
    util["Roads"] = 0.6 + density_per_km2 / 30000.0
    util["Green Belt"] = 0.5 + sustainability.get("low_pollution", 50) / 100.0 \
        + sustainability.get("public_health", 50) / 150.0
    util["Public Utility"] = 0.5 + sustainability.get("green_energy", 50) / 120.0 \
        + sustainability.get("water_conservation", 50) / 150.0
    util["Public Buildings"] = 0.5 + sustainability.get("public_health", 50) / 150.0

    c = -np.array([util[k] for k in cats])  # linprog minimizes, so negate to maximize utility

    # Equality: sum of shares == 100
    A_eq = [np.ones(n)]
    b_eq = [100.0]

    bounds = [BOUNDS[k] for k in cats]

    res = linprog(c, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res.success:
        # Fallback: even split within bounds midpoints normalized to 100
        mids = np.array([(lo + hi) / 2 for lo, hi in bounds])
        shares = mids / mids.sum() * 100
    else:
        shares = res.x

    return {k: float(v) for k, v in zip(cats, shares)}
