"""
Converts a CityResult (numpy arrays, networkx graphs, dataclasses) into
plain JSON-safe Python structures for the Flask API / browser frontend.
"""
import numpy as np
from .constants import BUILDING_TYPES


def _graph_edges(G):
    if G is None or G.number_of_edges() == 0:
        return []
    edges = []
    for a, b in G.edges():
        pa = G.nodes[a]["pos"]
        pb = G.nodes[b]["pos"]
        edges.append([[float(pa[0]), float(pa[1])], [float(pb[0]), float(pb[1])]])
    return edges


def serialize_city(result) -> dict:
    grid = result.grid
    placements = {k: [[int(r), int(c)] for (r, c) in v] for k, v in result.placements.items() if v}

    cost_by_category = {}
    for key, coords in result.placements.items():
        cat = BUILDING_TYPES[key]["category"]
        cost_by_category[cat] = cost_by_category.get(cat, 0.0) + BUILDING_TYPES[key]["cost"] * len(coords)

    counts_by_building = [
        dict(building=k, category=BUILDING_TYPES[k]["category"], count=len(v))
        for k, v in result.placements.items() if len(v) > 0
    ]

    return dict(
        grid=grid.astype(int).tolist(),
        resolution=int(grid.shape[0]),
        placements=placements,
        land_allocation={k: float(v) for k, v in result.land_allocation.items()},
        cost_by_category={k: float(v) for k, v in cost_by_category.items()},
        counts_by_building=counts_by_building,
        dashboard={k: (None if v is None else float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v)
                   for k, v in result.dashboard.items()},
        road_edges=_graph_edges(result.road_graph),
        water_edges=_graph_edges(result.water_graph),
        electric_edges=_graph_edges(result.electric_graph),
    )


def serialize_heatmaps(heatmaps: dict) -> dict:
    return {name: np.round(arr, 2).tolist() for name, arr in heatmaps.items()}


def serialize_pareto(samples, economic, eco, balanced) -> dict:
    clean_samples = [
        dict(cost=float(s["cost"]), sustainability=float(s["sustainability"]),
             pollution=float(s["pollution"]), is_pareto=bool(s["is_pareto"]))
        for s in samples
    ]
    out = dict(samples=clean_samples)
    for name, layout in [("economic", economic), ("eco", eco), ("balanced", balanced)]:
        out[name] = serialize_city(layout)["dashboard"] if layout is not None else None
    return out


def radar_values(dash: dict):
    return [
        dash["sustainability_score"],
        100 - min(100, dash["budget_used_pct"]),
        dash["water_efficiency_pct"],
        dash["renewable_pct"],
        100 - dash["pollution_index"],
        dash["healthcare_coverage_pct"],
        dash["accessibility_score"],
    ]
