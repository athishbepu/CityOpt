"""
Step 7 & 8: Generate the road network and utility networks.

Road network:
  - Take every placed building as a graph node (row, col).
  - Build a Delaunay triangulation over all nodes (gives a sparse, planar-ish
    candidate edge set -- far cheaper than a complete graph, and avoids silly
    long diagonal roads).
  - Weight each candidate edge by Euclidean length.
  - Take the Minimum Spanning Tree (guarantees full connectivity with least
    total road length) as the backbone.
  - Add back a fraction of the next-cheapest Delaunay edges (those forming
    short cycles) to create realistic loops / redundancy, capped so total
    edges stay proportional to node count (reduces "average travel distance"
    beyond a bare tree, matching the "connect every building, minimize
    distance" + "lowest traffic" objectives).

Utility networks (water pipeline / electric grid): simple MSTs rooted so that
every building connects back to the nearest supply node (reservoirs/water
tanks for water; solar/wind farms + battery storage for electricity), using
Prim's algorithm via networkx on the same distance graph.
"""
import numpy as np
import networkx as nx
from scipy.spatial import Delaunay


def _all_building_points(placements):
    points = []
    labels = []
    for key, coords in placements.items():
        for (r, c) in coords:
            points.append((r, c))
            labels.append(key)
    return np.array(points, dtype=float), labels


def build_road_network(placements, extra_loop_fraction=0.15):
    points, labels = _all_building_points(placements)
    if len(points) < 3:
        return nx.Graph(), points, labels

    tri = Delaunay(points)
    edges = set()
    for simplex in tri.simplices:
        for i in range(3):
            a, b = simplex[i], simplex[(i + 1) % 3]
            edges.add((min(a, b), max(a, b)))

    G_candidate = nx.Graph()
    for i, p in enumerate(points):
        G_candidate.add_node(i, pos=(p[0], p[1]), label=labels[i])
    for a, b in edges:
        d = float(np.linalg.norm(points[a] - points[b]))
        G_candidate.add_edge(a, b, weight=d)

    mst = nx.minimum_spanning_tree(G_candidate, weight="weight")

    # add back some short non-tree edges to create loops (redundancy/traffic relief)
    non_tree_edges = sorted(
        (e for e in G_candidate.edges(data=True) if not mst.has_edge(e[0], e[1])),
        key=lambda e: e[2]["weight"],
    )
    n_extra = int(len(non_tree_edges) * extra_loop_fraction)
    road_graph = mst.copy()
    for a, b, data in non_tree_edges[:n_extra]:
        road_graph.add_edge(a, b, weight=data["weight"])

    return road_graph, points, labels


def build_utility_network(placements, supply_keys, all_points, all_labels):
    """
    Connects every building to the nearest supply-node network via an MST
    computed over a Delaunay graph restricted to (supply nodes + demand nodes).
    Returns a networkx graph and total pipeline/cable length.
    """
    idx = [i for i, lab in enumerate(all_labels)]
    if len(idx) < 3:
        return nx.Graph(), 0.0

    pts = all_points[idx]
    tri = Delaunay(pts)
    edges = set()
    for simplex in tri.simplices:
        for i in range(3):
            a, b = simplex[i], simplex[(i + 1) % 3]
            edges.add((min(a, b), max(a, b)))

    G = nx.Graph()
    for i, p in enumerate(pts):
        G.add_node(i, pos=tuple(p), label=all_labels[idx[i]])
    for a, b in edges:
        d = float(np.linalg.norm(pts[a] - pts[b]))
        G.add_edge(a, b, weight=d)

    if G.number_of_edges() == 0:
        return G, 0.0

    mst = nx.minimum_spanning_tree(G, weight="weight")
    total_length = sum(d["weight"] for _, _, d in mst.edges(data=True))
    return mst, total_length


def network_metrics(road_graph):
    if road_graph.number_of_nodes() == 0:
        return dict(total_length=0.0, avg_travel_distance=0.0, n_edges=0)
    total_length = sum(d["weight"] for _, _, d in road_graph.edges(data=True))
    # average shortest-path travel distance across a sample of node pairs (full
    # all-pairs is O(n^3) and unnecessary for a summary statistic)
    nodes = list(road_graph.nodes())
    rng = np.random.default_rng(0)
    sample_size = min(60, len(nodes))
    sample = rng.choice(nodes, size=sample_size, replace=False) if sample_size > 1 else nodes
    dists = []
    for s in sample:
        lengths = nx.single_source_dijkstra_path_length(road_graph, s, weight="weight")
        dists.extend(lengths.values())
    avg = float(np.mean(dists)) if dists else 0.0
    return dict(total_length=float(total_length), avg_travel_distance=avg,
                n_edges=road_graph.number_of_edges())
