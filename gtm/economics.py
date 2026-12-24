"""Unit economics: channel P&L, target scenario, margin bridge and back-solve."""
import copy


def order_cost(channel: str, menu_value, econ: dict):
    """Variable cost of one order (works on numbers or pandas Series)."""
    cost = menu_value * econ["cogs_pct"] + econ["packaging"]
    if channel == "aggregator":
        a = econ["aggregator"]
        fees = a["commission_pct"] * (1 + a["gst_on_commission"])
        return cost + menu_value * (fees + a["ads_pct"] + a["discount_pct"])
    d = econ["direct"]
    return (cost + menu_value * (d["gateway_pct"] + d["discount_pct"])
            + d["delivery_subsidy"] + d["chatbot_cost"])


def unit_margin(channel: str, econ: dict, aov: float | None = None) -> float:
    """Contribution per order as a share of menu value."""
    aov = aov or econ["aov"]
    return 1 - order_cost(channel, aov, econ) / aov


def project_orders(baseline: dict, growth: float, shift_share: float) -> dict:
    """Grow direct orders; `shift_share` of the growth is taken from aggregators."""
    direct = baseline["web_app"] + baseline["chatbot"]
    aggregator = baseline["swiggy"] + baseline["zomato"]
    added = direct * growth
    return {"direct": direct + added, "aggregator": aggregator - added * shift_share}


def blended_margin(orders: dict, econ: dict, direct_aov: float | None = None) -> float:
    """Total contribution divided by total menu value across both channels."""
    aov = {"direct": direct_aov or econ["aov"], "aggregator": econ["aov"]}
    value = sum(orders[c] * aov[c] for c in orders)
    contribution = sum(orders[c] * aov[c] * unit_margin(c, econ, aov[c]) for c in orders)
    return contribution / value


def margin_bridge(baseline: dict, cfg: dict, growth: float | None = None,
                  shift_share: float | None = None, levers: dict | None = None) -> list[dict]:
    """Walk from today's margin to the plan, one change at a time."""
    econ = copy.deepcopy(cfg["economics"])
    levers = levers or cfg["plan"]["levers"]
    growth = cfg["project"]["target_direct_order_growth"] if growth is None else growth
    shift = cfg["plan"]["shift_share"] if shift_share is None else shift_share

    margins = [("Baseline", blended_margin(project_orders(baseline, 0, 0), econ))]
    orders = project_orders(baseline, growth, shift)
    margins.append(("Channel shift", blended_margin(orders, econ)))
    econ["direct"]["delivery_subsidy"] = levers["delivery_subsidy"]
    margins.append(("Delivery batching", blended_margin(orders, econ)))
    econ["direct"]["discount_pct"] = levers["discount_pct"]
    margins.append(("Smarter discounts", blended_margin(orders, econ)))
    margins.append(("Bundles (AOV)", blended_margin(orders, econ, levers["aov"])))

    return [{"step": name, "margin": m, "change": m - margins[i - 1][1] if i else 0.0}
            for i, (name, m) in enumerate(margins)]


def required_delivery_subsidy(baseline: dict, cfg: dict) -> float | None:
    """Highest delivery subsidy (Rs/order) that still hits the margin target.

    All other levers stay at plan. Bisection works because margin falls steadily
    as the subsidy rises. Returns None when even free delivery cost is not enough.
    """
    target = cfg["project"]["target_margin_expansion"]

    def expansion(subsidy):
        steps = margin_bridge(baseline, cfg, levers={**cfg["plan"]["levers"],
                                                     "delivery_subsidy": subsidy})
        return steps[-1]["margin"] - steps[0]["margin"]

    low, high = 0.0, 100.0
    if expansion(low) < target:
        return None
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if expansion(mid) >= target else (low, mid)
    return low
