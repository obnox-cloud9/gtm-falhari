import copy

import pandas as pd
import pytest

from gtm import load_config
from gtm.economics import margin_bridge, project_orders, required_delivery_subsidy, unit_margin
from gtm.metrics import (FUNNEL, add_contribution, creator_scorecard, engagement_lift, funnel, kpi_table,
                         sessions_needed, visibility_lift)
from gtm.simulate import generate

CFG = load_config()
BASE = {"swiggy": 1200, "zomato": 900, "web_app": 360, "chatbot": 540}


@pytest.fixture(scope="module")
def data():
    return generate(CFG, out_dir=None)


def test_unit_margin_by_hand():
    # 280 - 106.4 food - 12 packaging - 72.688 commission+GST - 8.4 ads - 22.4 discount
    assert unit_margin("aggregator", CFG["economics"]) == pytest.approx(58.112 / 280)
    # 280 - 106.4 food - 12 packaging - 5.6 gateway - 22.4 discount - 30 delivery - 4 bot
    assert unit_margin("direct", CFG["economics"]) == pytest.approx(99.6 / 280)


def test_growth_splits_into_shifted_and_new_orders():
    assert project_orders(BASE, 0.9, 0.6) == pytest.approx({"direct": 1710, "aggregator": 1614})


def test_bridge_changes_add_up():
    steps = margin_bridge(BASE, CFG)
    assert steps[0]["margin"] + sum(s["change"] for s in steps) == pytest.approx(steps[-1]["margin"])


def test_required_subsidy_hits_target_exactly():
    s = required_delivery_subsidy(BASE, CFG)
    steps = margin_bridge(BASE, CFG, levers={**CFG["plan"]["levers"], "delivery_subsidy": s})
    assert steps[-1]["margin"] - steps[0]["margin"] == pytest.approx(0.066, abs=1e-6)


def test_unreachable_target_returns_none():
    cfg = copy.deepcopy(CFG)
    cfg["project"]["target_margin_expansion"] = 0.5
    assert required_delivery_subsidy(BASE, cfg) is None


def test_funnel_never_widens(data):
    for _, d in funnel(data["sessions"]).groupby("period"):
        assert list(d.stage) == FUNNEL and d["count"].is_monotonic_decreasing


def test_chatbot_orders_match_sessions(data):
    assert (data["orders"].channel == "chatbot").sum() == data["sessions"].order.sum()


def test_order_level_margin_matches_unit_model():
    order = pd.DataFrame({"channel": ["swiggy", "chatbot"], "menu_value": [280.0, 280.0]})
    assert add_contribution(order, CFG["economics"]).contribution.tolist() == pytest.approx([58.112, 99.6])


def test_kpi_table_tracks_more_than_ten(data):
    assert len(kpi_table(data, CFG)) == 15


def test_mix_shift_alone_is_not_counted_as_lift():
    # Rates per source never change; only the mix moves toward the better source.
    def block(period, source, n, k):
        return pd.DataFrame({"period": period, "source": source, "engaged": [True] * k + [False] * (n - k)})
    s = pd.concat([block("baseline", "a", 100, 20), block("baseline", "b", 100, 60),
                   block("campaign", "a", 50, 10), block("campaign", "b", 150, 90)])
    r = engagement_lift(s)
    assert r["lift"] == pytest.approx(0.25)
    assert r["mix_adjusted_lift"] == pytest.approx(0, abs=1e-9)


def test_calibration_lies_inside_intervals(data):
    v, e = visibility_lift(data["posts"]), engagement_lift(data["sessions"])
    assert v["ci_low"] < 12 < v["ci_high"]
    assert e["ci_low"] < 0.14 < e["ci_high"]


def test_smaller_lift_needs_more_sessions():
    assert sessions_needed(0.42, 0.05) > sessions_needed(0.42, 0.14)


def test_scorecard_covers_every_influencer_session(data):
    card = creator_scorecard(data)
    assert card.sessions.sum() == (data["sessions"].source == "influencer").sum()
