"""
CityOpt — Flask edition.

Run with:
    python app.py
Then open http://localhost:5000
"""
from flask import Flask, render_template, request, jsonify

from smartcity.engine import generate_city
from smartcity.pareto import run_multi_objective_search
from smartcity.heatmaps import build_heatmaps
from smartcity.serialize import serialize_city, serialize_heatmaps, serialize_pareto
from smartcity.constants import BUILDING_TYPES, ZONE_NAMES, ZONE_COLORS, CATEGORY_ORDER

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/meta")
def meta():
    """Static reference data the frontend needs: zone colors/names, building categories."""
    return jsonify(dict(
        zone_names=ZONE_NAMES,
        zone_colors=ZONE_COLORS,
        category_order=CATEGORY_ORDER,
        building_categories={k: v["category"] for k, v in BUILDING_TYPES.items()},
    ))


def _parse_inputs(payload: dict) -> dict:
    sustainability = payload.get("sustainability", {})
    existing_features = payload.get("existing_features", {})
    population = int(payload.get("population", 500000))
    growth_pct = float(payload.get("growth_pct", 30))
    return dict(
        city_name=payload.get("city_name", "Nova Meridia"),
        resolution=int(payload.get("resolution", 60)),
        land_area_km2=float(payload.get("land_area_km2", 45.0)),
        population=population,
        future_population=int(population * (1 + growth_pct / 100)),
        budget=float(payload.get("budget", 8_000_000_000)),
        rainfall=float(payload.get("rainfall", 1100)),
        avg_temp=float(payload.get("avg_temp", 27)),
        water_availability=float(payload.get("water_availability", 65)),
        wind_availability=float(payload.get("wind_availability", 45)),
        solar_potential=float(payload.get("solar_potential", 72)),
        sustainability=dict(
            green_energy=float(sustainability.get("green_energy", 70)),
            low_pollution=float(sustainability.get("low_pollution", 60)),
            water_conservation=float(sustainability.get("water_conservation", 55)),
            public_health=float(sustainability.get("public_health", 75)),
            economic_development=float(sustainability.get("economic_development", 50)),
        ),
        existing_features=dict(
            river=bool(existing_features.get("river", True)),
            lake=bool(existing_features.get("lake", True)),
            forest=bool(existing_features.get("forest", True)),
            mountain=bool(existing_features.get("mountain", False)),
            highway=bool(existing_features.get("highway", True)),
            railway=bool(existing_features.get("railway", True)),
        ),
    )


@app.route("/api/generate", methods=["POST"])
def api_generate():
    payload = request.get_json(force=True)
    inputs = _parse_inputs(payload)

    result = generate_city(inputs)
    city_json = serialize_city(result)
    heatmaps_json = serialize_heatmaps(build_heatmaps(result))

    response = dict(city=city_json, heatmaps=heatmaps_json, city_name=inputs["city_name"])

    if payload.get("run_pareto"):
        samples, econ, eco, bal = run_multi_objective_search(inputs, n_samples=14, low_res=40)
        response["pareto"] = serialize_pareto(samples, econ, eco, bal)
    else:
        response["pareto"] = None

    return jsonify(response)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
