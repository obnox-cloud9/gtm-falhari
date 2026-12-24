"""KPI, funnel, campaign and significance calculations."""
import numpy as np
import pandas as pd
from scipy import stats

from .economics import order_cost

FUNNEL = ["session", "engaged", "menu", "cart", "checkout", "order"]
DIRECT = ["web_app", "chatbot"]


def add_contribution(orders: pd.DataFrame, econ: dict) -> pd.DataFrame:
    direct = orders.channel.isin(DIRECT)
    cost = np.where(direct, order_cost("direct", orders.menu_value, econ),
                    order_cost("aggregator", orders.menu_value, econ))
    return orders.assign(is_direct=direct, contribution=orders.menu_value - cost)


def baseline_orders(orders: pd.DataFrame) -> dict:
    return orders[orders.period == "baseline"].channel.value_counts().to_dict()


def funnel(sessions: pd.DataFrame) -> pd.DataFrame:
    """Sessions reaching each stage, with step and overall conversion, by period."""
    rows = []
    for period, df in sessions.groupby("period", sort=False):
        counts = [len(df)] + [int(df[s].sum()) for s in FUNNEL[1:]]
        for i, (stage, n) in enumerate(zip(FUNNEL, counts)):
            rows.append({"period": period, "stage": stage, "count": n,
                         "step_rate": n / counts[i - 1] if i else 1.0,
                         "overall_rate": n / counts[0]})
    return pd.DataFrame(rows)


def kpi_table(data: dict, cfg: dict) -> pd.DataFrame:
    """Fifteen KPIs, baseline against campaign."""
    posts, sessions = data["posts"], data["sessions"]
    orders = add_contribution(data["orders"], cfg["economics"])
    first_order = orders[orders.is_direct].groupby("customer_id").period.agg(
        lambda s: "baseline" if (s == "baseline").any() else "campaign")
    out = {}
    for period in ("baseline", "campaign"):
        p, s, o = (d[d.period == period] for d in (posts, sessions, orders))
        direct = o[o.is_direct]
        per_customer = direct.groupby("customer_id").size()
        spend, new = p.cost.sum(), int((first_order == period).sum())
        out[period] = {
            ("Awareness", "Impressions", "count"): p.impressions.sum(),
            ("Awareness", "Median impressions per post", "count"): p.impressions.median(),
            ("Awareness", "Post interaction rate", "pct"): p.interactions.sum() / p.impressions.sum(),
            ("Awareness", "Link click-through rate", "pct"): p.link_clicks.sum() / p.impressions.sum(),
            ("Chatbot", "Sessions", "count"): len(s),
            ("Chatbot", "Engagement rate", "pct"): s.engaged.mean(),
            ("Chatbot", "Menu to cart", "pct"): s.cart.sum() / s.menu.sum(),
            ("Chatbot", "Cart to order", "pct"): s.order.sum() / s.cart.sum(),
            ("Chatbot", "Session to order", "pct"): s.order.mean(),
            ("Revenue", "Direct orders", "count"): len(direct),
            ("Revenue", "Direct order share", "pct"): o.is_direct.mean(),
            ("Revenue", "Average order value", "inr"): o.menu_value.mean(),
            ("Revenue", "Contribution margin", "pct"): o.contribution.sum() / o.menu_value.sum(),
            ("Customers", "Repeat buyer share", "pct"): (per_customer >= 2).mean(),
            # No spend in the baseline, and every baseline customer looks "new".
            ("Customers", "Spend per new direct customer", "inr"): spend / new if spend else np.nan,
        }
    df = pd.DataFrame(out)
    df.index.names = ["group", "kpi", "unit"]
    df = df.reset_index()
    df["change"] = np.where(df.unit == "pct", df.campaign - df.baseline, df.campaign / df.baseline - 1)
    return df


def visibility_lift(posts: pd.DataFrame, n_boot: int = 5000, seed: int = 0) -> dict:
    """Median creator post against median own post in the baseline, bootstrap 95% CI."""
    creator = posts.loc[posts.creator_id != "own", "impressions"].to_numpy()
    own = posts.loc[(posts.creator_id == "own") & (posts.period == "baseline"), "impressions"].to_numpy()
    rng = np.random.default_rng(seed)
    boot = (np.median(rng.choice(creator, (n_boot, len(creator))), axis=1)
            / np.median(rng.choice(own, (n_boot, len(own))), axis=1))
    low, high = np.percentile(boot, [2.5, 97.5])
    return {"multiple": float(np.median(creator) / np.median(own)),
            "ci_low": float(low), "ci_high": float(high)}


def engagement_lift(sessions: pd.DataFrame) -> dict:
    """Relative lift with a two-proportion z-test and a traffic-mix-adjusted version."""
    g = sessions.groupby("period").engaged.agg(["sum", "count"])
    (x0, n0), (x1, n1) = g.loc["baseline"], g.loc["campaign"]
    p0, p1 = x0 / n0, x1 / n1
    pooled = (x0 + x1) / (n0 + n1)
    z = (p1 - p0) / np.sqrt(pooled * (1 - pooled) * (1 / n0 + 1 / n1))
    # Delta-method interval on the log of the rate ratio.
    se = np.sqrt((1 - p0) / x0 + (1 - p1) / x1)
    low, high = np.exp(np.log(p1 / p0) + np.array([-1.96, 1.96]) * se) - 1
    # Same sources, held at the baseline mix, so new traffic cannot drive the result.
    rates = sessions.pivot_table(index="source", columns="period", values="engaged", aggfunc="mean").dropna()
    mix = sessions[sessions.period == "baseline"].source.value_counts(normalize=True)
    adjusted = (rates.campaign * mix).sum() / (rates.baseline * mix).sum() - 1
    return {"baseline_rate": float(p0), "campaign_rate": float(p1), "lift": float(p1 / p0 - 1),
            "ci_low": float(low), "ci_high": float(high), "p_value": float(2 * stats.norm.sf(abs(z))),
            "mix_adjusted_lift": float(adjusted)}


def sessions_needed(base_rate: float, lift: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Sessions per arm an A/B test needs to detect a relative lift."""
    p1, p2 = base_rate, base_rate * (1 + lift)
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return int(np.ceil(z**2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p1 - p2) ** 2))


def creator_scorecard(data: dict) -> pd.DataFrame:
    """Rank creators by what an order cost, not by how many people saw the post."""
    posts, s = data["posts"], data["sessions"]
    card = posts[posts.creator_id != "own"].groupby("creator_id").agg(
        followers=("followers", "first"), impressions=("impressions", "sum"),
        clicks=("link_clicks", "sum"), cost=("cost", "sum"))
    got = s[s.creator_id != ""].groupby("creator_id").agg(sessions=("order", "size"), orders=("order", "sum"))
    card = card.join(got).fillna(0)
    card["ctr"] = card.clicks / card.impressions
    card["cost_per_session"] = card.cost / card.sessions
    card["cost_per_order"] = card.cost / card.orders.replace(0, np.nan)
    return card.sort_values("cost_per_order").reset_index()
