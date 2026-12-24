"""Build everything: synthetic data, results and figures.  Usage: python run.py"""
import json

from gtm import ROOT, charts, load_config
from gtm.economics import margin_bridge, project_orders, blended_margin, required_delivery_subsidy, unit_margin
from gtm.metrics import (baseline_orders, creator_scorecard, engagement_lift, funnel, kpi_table,
                         sessions_needed, visibility_lift)
from gtm.simulate import generate, load_data

GROWTHS = [0.3, 0.5, 0.7, 0.9, 1.1]
SHIFTS = [0.2, 0.4, 0.6, 0.8, 1.0]


def sensitivity(base, cfg):
    econ = cfg["economics"]
    start = blended_margin(project_orders(base, 0, 0), econ)
    return [[100 * (blended_margin(project_orders(base, g, s), econ) - start) for g in GROWTHS] for s in SHIFTS]


def analyse(data, cfg):
    base = baseline_orders(data["orders"])
    steps = margin_bridge(base, cfg)
    eng = engagement_lift(data["sessions"])
    direct = data["orders"][data["orders"].channel.isin(["web_app", "chatbot"])].period.value_counts()
    return {
        "note": "Synthetic data calibrated to the reported project figures. Not Falhari data.",
        "unit_margin": {c: unit_margin(c, cfg["economics"]) for c in ("aggregator", "direct")},
        "bridge": steps,
        "margin_expansion_pp": 100 * (steps[-1]["margin"] - steps[0]["margin"]),
        "required_delivery_subsidy": required_delivery_subsidy(base, cfg),
        "direct_order_growth_in_campaign": float(direct["campaign"] / direct["baseline"] - 1),
        "visibility": visibility_lift(data["posts"]),
        "engagement": eng,
        "ab_test_sessions_per_arm": sessions_needed(eng["baseline_rate"], cfg["project"]["reported_engagement_lift"]),
    }


def main():
    cfg = load_config()
    generate(cfg)
    data = load_data()
    results = analyse(data, cfg)
    reports = ROOT / "reports"
    (reports / "figures").mkdir(parents=True, exist_ok=True)
    (reports / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    kpi_table(data, cfg).to_csv(reports / "kpis.csv", index=False)
    figs = {
        "funnel": charts.funnel_chart(funnel(data["sessions"])),
        "margin_bridge": charts.bridge_chart(results["bridge"], cfg["project"]["target_margin_expansion"]),
        "sensitivity": charts.sensitivity_chart(GROWTHS, SHIFTS, sensitivity(baseline_orders(data["orders"]), cfg)),
        "creators": charts.creator_chart(creator_scorecard(data)),
    }
    try:
        for name, fig in figs.items():
            fig.write_image(reports / "figures" / f"{name}.png", width=900, scale=2)
    except Exception as err:  # PNG export needs kaleido and Chrome; results do not
        print(f"Skipped PNG export: {err}")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
