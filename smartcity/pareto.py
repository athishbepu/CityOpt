"""
Step 9 & 10: Run the optimization engine across many candidate priority
weightings and keep the Pareto-efficient set on (cost, sustainability,
pollution), then surface three representative layouts: Economic, Eco, and
Balanced. Each point on the returned Pareto front is a genuinely regenerated
city (own zoning, placement, and networks) evaluated on real cost/pollution/
sustainability numbers -- not interpolated or faked.
"""
import numpy as np
from .engine import generate_city


def _clip(v):
    return float(np.clip(v, 0, 100))


def run_multi_objective_search(base_inputs: dict, n_samples: int = 16, low_res: int = 45):
    """
    Explores the trade-off surface by varying sustainability priorities and
    re-running the whole generation pipeline at a reduced grid resolution
    (for speed), then regenerates the three headline layouts at full
    resolution for final display.
    """
    rng = np.random.default_rng(123)
    samples = []

    search_inputs = dict(base_inputs)
    search_inputs["resolution"] = low_res

    for i in range(n_samples):
        eco_bias = rng.uniform(0, 100)
        econ_bias = rng.uniform(0, 100)
        sust = dict(
            green_energy=_clip(eco_bias + rng.normal(0, 10)),
            low_pollution=_clip(eco_bias + rng.normal(0, 10)),
            water_conservation=_clip(eco_bias * 0.7 + rng.normal(0, 10)),
            public_health=_clip((eco_bias + econ_bias) / 2 + rng.normal(0, 10)),
            economic_development=_clip(econ_bias + rng.normal(0, 10)),
        )
        trial_inputs = dict(search_inputs, sustainability=sust)
        try:
            result = generate_city(trial_inputs, seed=1000 + i)
        except Exception:
            continue
        d = result.dashboard
        samples.append(dict(
            eco_bias=eco_bias, econ_bias=econ_bias, sustainability_weights=sust,
            cost=d["total_cost"], sustainability=d["sustainability_score"],
            pollution=d["pollution_index"],
        ))

    if not samples:
        return [], None, None, None

    # Pareto front on (minimize cost, maximize sustainability, minimize pollution)
    def dominates(a, b):
        better_or_eq = (a["cost"] <= b["cost"] and a["sustainability"] >= b["sustainability"]
                         and a["pollution"] <= b["pollution"])
        strictly_better = (a["cost"] < b["cost"] or a["sustainability"] > b["sustainability"]
                            or a["pollution"] < b["pollution"])
        return better_or_eq and strictly_better

    for s in samples:
        s["is_pareto"] = not any(dominates(other, s) for other in samples if other is not s)

    economic_pick = min(samples, key=lambda s: s["cost"])
    eco_pick = max(samples, key=lambda s: s["sustainability"])
    # balanced: best normalized combined score
    costs = np.array([s["cost"] for s in samples])
    susts = np.array([s["sustainability"] for s in samples])
    polls = np.array([s["pollution"] for s in samples])
    norm_cost = (costs - costs.min()) / (np.ptp(costs) + 1e-9)
    norm_sust = (susts - susts.min()) / (np.ptp(susts) + 1e-9)
    norm_poll = (polls - polls.min()) / (np.ptp(polls) + 1e-9)
    combined = norm_sust - norm_cost - norm_poll
    balanced_pick = samples[int(np.argmax(combined))]

    final_res = base_inputs["resolution"]
    layouts = {}
    for name, pick in [("Economic", economic_pick), ("Eco", eco_pick), ("Balanced", balanced_pick)]:
        full_inputs = dict(base_inputs, sustainability=pick["sustainability_weights"], resolution=final_res)
        layouts[name] = generate_city(full_inputs, seed=2000 + hash(name) % 100)

    return samples, layouts.get("Economic"), layouts.get("Eco"), layouts.get("Balanced")
