# CityOpt — AI & Mathematical Smart City Planning and Optimization System

A Flask web app that automatically designs a complete smart city from your
inputs (population, budget, environment, sustainability priorities, existing
natural features) using real mathematical optimization at every stage. The
frontend is plain HTML/CSS/JS with Plotly.js (loaded from a CDN, no build
step); the backend is a small Flask API wrapping the optimization engine.

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Then open **http://localhost:5000** in your browser. Set your parameters in
the left sidebar and click **Generate City**.

## Project structure

```
app.py                      Flask app: routes + /api/generate, /api/meta
templates/
  index.html                 Page shell: sidebar form, dashboard, tabs
static/
  css/style.css               Styling
  js/main.js                  Fetches the API and renders every Plotly chart
smartcity/                   The math/optimization engine (pure Python, no
                              web-framework dependency — reusable from any UI)
  constants.py                Zone codes, colors, and the full building-type registry
  grid.py                     Empty grid + natural feature reservation (river/lake/forest/mountain)
  allocation.py                Land allocation via Linear Programming (scipy.optimize.linprog)
  zoning.py                    Voronoi zoning (scipy.spatial.cKDTree)
  environment.py                Solar/wind/elevation fields + highway/railway lines
  demand.py                     Building-count calculation from population
  placement.py                   Facility-location placement (suitability scoring + greedy spacing)
  networks.py                     Road / water / electric networks (Delaunay + MST + Dijkstra)
  scoring.py                      Dashboard metric calculation
  pareto.py                       Multi-objective search across sampled layouts (Pareto front)
  heatmaps.py                     Heatmap grid generation
  engine.py                       Orchestrates the full pipeline into one generate_city() call
  serialize.py                    Converts engine output (numpy/networkx) into JSON for the API
requirements.txt
```

## How a request flows

1. Browser loads `/` → `templates/index.html` + `static/js/main.js`.
2. `main.js` calls `GET /api/meta` once, for zone colors/names and the
   building→category map used to keep chart colors consistent.
3. Clicking **Generate City** posts your form values as JSON to
   `POST /api/generate`.
4. Flask calls `smartcity.engine.generate_city(...)` (and, if enabled,
   `smartcity.pareto.run_multi_objective_search(...)`), serializes the result
   with `smartcity/serialize.py`, and returns one JSON payload.
5. `main.js` renders the dashboard metrics and every tab (map, land/budget,
   buildings, heatmaps, networks, Pareto optimization, trends/radar) from
   that payload using Plotly.js.

## What's actually happening under the hood

| Pipeline stage | Method |
|---|---|
| Land allocation | Linear Programming (`scipy.optimize.linprog`) |
| Zoning | Voronoi partitioning (`scipy.spatial.cKDTree`) |
| Facility placement | Suitability scoring (attract/repel distance transforms) + greedy facility-location selection with minimum spacing |
| Road network | Delaunay triangulation → Minimum Spanning Tree (+ loop edges) |
| Water / electric networks | MST over Delaunay graph, rooted at supply nodes |
| Multi-objective optimization | Samples ~15 sustainability/economic weight vectors, regenerates a *full* city for each, keeps the Pareto-efficient set on (cost, sustainability, pollution) |
| Heatmaps | Gaussian-blurred point-density / zone-indicator grids |

Every "layout" shown in the Optimization tab (Economic / Eco / Balanced) is a
genuinely separate, fully regenerated city — not a cosmetic recoloring of one
layout.

## Notes on scope

Costs/pollution/response-time formulas are simplified physical models
(documented in `scoring.py` and `constants.py`) rather than region-calibrated
real-world data, and the Pareto search samples about a dozen candidate
layouts rather than literally "thousands" — each candidate is a full city
regeneration (~0.1–0.3s at the default grid resolution), so the whole search
still completes in a couple of seconds while staying a real, non-faked
trade-off surface. Grid resolution is capped at 100×100 in the UI to keep
generation interactive; increase the `<select id="resolution">` options in
`templates/index.html` if you want to push it further.
