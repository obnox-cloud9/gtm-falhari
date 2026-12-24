"""KPI dashboard.  Usage: streamlit run dashboard.py"""
import copy

import pandas as pd
import streamlit as st

from gtm import ROOT, charts, load_config
from gtm.economics import margin_bridge, project_orders
from gtm.metrics import (baseline_orders, creator_scorecard, engagement_lift, funnel, kpi_table,
                         visibility_lift)
from gtm.simulate import generate, load_data

st.set_page_config(page_title="Direct Ordering GTM Dashboard", layout="wide")
cfg = load_config()


@st.cache_data
def get_data():
    if not (ROOT / "data" / "orders.csv").exists():
        generate(cfg)
    return load_data()


def show(value, unit):
    if pd.isna(value):
        return "n/a"
    return {"pct": f"{value:.1%}", "inr": f"₹{value:,.0f}", "count": f"{value:,.0f}"}[unit]


def show_change(value, unit):
    if pd.isna(value):
        return None
    return f"{value * 100:+.1f} pp" if unit == "pct" else f"{value:+.0%}"


data = get_data()
st.title("Direct Ordering GTM Dashboard")
st.caption("Synthetic data calibrated to the project's reported figures. Not Falhari's real data. "
           "Baseline: 3 to 30 June 2024. Campaign: 1 to 28 July 2024.")

overview, funnel_tab, campaign, planner = st.tabs(["KPIs", "Funnel", "Campaign", "Margin planner"])

with overview:
    for group, rows in kpi_table(data, cfg).groupby("group", sort=False):
        st.subheader(group)
        for col, r in zip(st.columns(5), rows.itertuples()):
            delta = show_change(r.change, r.unit)
            # Neutral colour where up is neither good nor bad.
            neutral = r.kpi in ("Spend per new direct customer",)
            col.metric(r.kpi, show(r.campaign, r.unit), delta, delta_color="off" if neutral else "normal")

with funnel_tab:
    sources = ["All"] + sorted(data["sessions"].source.unique())
    source = st.selectbox("Traffic source", sources)
    sessions = data["sessions"]
    if source != "All":
        sessions = sessions[sessions.source == source]
    f = funnel(sessions)
    st.plotly_chart(charts.funnel_chart(f), width="stretch")
    if source == "influencer":
        st.info("Influencer traffic exists only in the campaign period.")
    st.dataframe(f.assign(step_rate=f.step_rate.map("{:.1%}".format),
                          overall_rate=f.overall_rate.map("{:.1%}".format)), hide_index=True)

with campaign:
    vis, eng = visibility_lift(data["posts"]), engagement_lift(data["sessions"])
    a, b, c = st.columns(3)
    a.metric("Visibility multiple", f"{vis['multiple']:.1f}x")
    a.caption(f"95% CI {vis['ci_low']:.1f}x to {vis['ci_high']:.1f}x")
    b.metric("Engagement lift", f"{eng['lift']:.1%}")
    b.caption(f"95% CI {eng['ci_low']:.1%} to {eng['ci_high']:.1%}")
    c.metric("Lift at constant traffic mix", f"{eng['mix_adjusted_lift']:.1%}")
    c.caption("Before and after comparison, not a controlled test")
    card = creator_scorecard(data)
    st.plotly_chart(charts.creator_chart(card), width="stretch")
    st.dataframe(card.round({"ctr": 4, "cost_per_session": 1, "cost_per_order": 1}), hide_index=True)

with planner:
    st.write("Change the plan and see whether it still reaches the margin target.")
    plan, target = cfg["plan"], cfg["project"]["target_margin_expansion"]
    left, right = st.columns([1, 2])
    growth = left.slider("Direct order growth (%)", 0, 150, 90, 5) / 100
    shift = left.slider("Share of growth moved from aggregators (%)", 0, 100, int(plan["shift_share"] * 100), 5) / 100
    commission = left.slider("Aggregator commission before GST (%)", 15, 30, 22) / 100
    levers = {
        "delivery_subsidy": left.slider("Delivery subsidy per direct order (₹)", 0, 60, plan["levers"]["delivery_subsidy"]),
        "discount_pct": left.slider("Direct channel discount (%)", 0, 20, round(plan["levers"]["discount_pct"] * 100)) / 100,
        "aov": left.slider("Direct order value (₹)", 240, 400, plan["levers"]["aov"], 5),
    }
    scenario = copy.deepcopy(cfg)
    scenario["economics"]["aggregator"]["commission_pct"] = commission
    base = baseline_orders(data["orders"])
    steps = margin_bridge(base, scenario, growth, shift, levers)
    gain = steps[-1]["margin"] - steps[0]["margin"]
    orders = project_orders(base, growth, shift)
    x, y, z = right.columns(3)
    x.metric("Margin expansion", f"{gain * 100:.1f} pp", f"{(gain - target) * 100:+.1f} pp vs target")
    y.metric("Direct orders per period", f"{orders['direct']:,.0f}")
    z.metric("Direct order share", f"{orders['direct'] / sum(orders.values()):.0%}")
    right.plotly_chart(charts.bridge_chart(steps, target), width="stretch")
