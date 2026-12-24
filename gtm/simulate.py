"""Generate the synthetic dataset. Nothing here is real Falhari data.

Posts and sessions are calibrated so their *expected* visibility multiple and
engagement lift equal the figures reported in the original project. The analysis
therefore demonstrates the method; it is not independent proof of those figures.
"""
import numpy as np
import pandas as pd

from . import ROOT, load_config

STEPS = ["menu", "cart", "checkout", "order"]


def _dates(rng, period, n):
    days = pd.date_range(*period)
    return pd.Series(rng.choice(days, n)).dt.strftime("%Y-%m-%d").to_numpy()


def make_posts(cfg, rng):
    inf, rows = cfg["influencer"], []
    own_median = inf["own_median_impressions"]
    for period, n in inf["own_posts"].items():
        rows.append(pd.DataFrame({
            "period": period, "creator_id": "own", "followers": 6000, "cost": 0.0,
            "date": _dates(rng, cfg["periods"][period], n),
            "impressions": rng.lognormal(np.log(own_median), 0.35, n)}))
    creator_median = own_median * cfg["project"]["reported_visibility_multiple"]
    for i in range(1, inf["creators"] + 1):
        n = inf["posts_per_creator"]
        rows.append(pd.DataFrame({
            "period": "campaign", "creator_id": f"creator_{i:02d}",
            "followers": int(rng.integers(12, 60)) * 1000,
            "cost": rng.uniform(*inf["cost_per_post"], n).round(-1),
            "date": _dates(rng, cfg["periods"]["campaign"], n),
            "impressions": rng.lognormal(np.log(creator_median), 0.45, n)}))
    posts = pd.concat(rows, ignore_index=True)
    posts["impressions"] = posts["impressions"].round().astype(int)
    posts["interactions"] = rng.binomial(posts["impressions"], rng.beta(20, 480, len(posts)))
    posts["link_clicks"] = rng.binomial(posts["impressions"], rng.beta(9, 991, len(posts)))
    posts.insert(0, "post_id", [f"P{i:03d}" for i in range(1, len(posts) + 1)])
    return posts


def make_sessions(cfg, rng, posts):
    bot, frames = cfg["chatbot"], []
    rate = bot["engaged_rate"]
    expected = {p: sum(share * rate[s] for s, share in mix.items())
                for p, mix in bot["mix"].items()}
    lift = (1 + cfg["project"]["reported_engagement_lift"]) * expected["baseline"] / expected["campaign"]
    clicks = posts[posts.creator_id != "own"].groupby("creator_id").link_clicks.sum()
    for period, n in bot["sessions"].items():
        mix = bot["mix"][period]
        source = rng.choice(list(mix), n, p=list(mix.values()))
        p = np.array([rate[s] for s in source]) * (lift if period == "campaign" else 1)
        df = pd.DataFrame({"period": period, "date": _dates(rng, cfg["periods"][period], n),
                           "source": source, "engaged": rng.random(n) < p})
        creators = rng.choice(clicks.index, n, p=clicks / clicks.sum())
        df["creator_id"] = np.where(source == "influencer", creators, "")
        reached = df["engaged"]
        for step in STEPS:
            reached = reached & (rng.random(n) < bot["step_rates"][step])
            df[step] = reached
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out.insert(0, "session_id", [f"S{i:05d}" for i in range(1, len(out) + 1)])
    return out


def make_orders(cfg, rng, sessions):
    frames = []
    for period, channels in cfg["orders"].items():
        for channel, n in channels.items():
            frames.append(pd.DataFrame({
                "period": period, "date": _dates(rng, cfg["periods"][period], n),
                "channel": channel, "session_id": "", "source": ""}))
    bot = sessions.loc[sessions.order, ["period", "date", "session_id", "source"]]
    frames.append(bot.assign(channel="chatbot"))
    orders = pd.concat(frames, ignore_index=True)
    sigma = 0.25
    aov = cfg["economics"]["aov"]
    orders["menu_value"] = rng.lognormal(np.log(aov) - sigma**2 / 2, sigma, len(orders)).round(0)
    # A few customers order often, most order once or twice.
    weights = rng.pareto(2.0, 900) + 0.3
    orders["customer_id"] = [f"C{i:04d}" for i in rng.choice(900, len(orders), p=weights / weights.sum())]
    new = orders.source == "influencer"
    orders.loc[new, "customer_id"] = [f"N{i:04d}" for i in rng.integers(0, 260, new.sum())]
    # Aggregators do not share customer identity with the restaurant.
    orders.loc[orders.channel.isin(["swiggy", "zomato"]), "customer_id"] = ""
    orders.insert(0, "order_id", [f"O{i:05d}" for i in range(1, len(orders) + 1)])
    return orders


def generate(cfg=None, out_dir=ROOT / "data"):
    cfg = cfg or load_config()
    rng = np.random.default_rng(cfg["seed"])
    posts = make_posts(cfg, rng)
    sessions = make_sessions(cfg, rng, posts)
    orders = make_orders(cfg, rng, sessions)
    data = {"posts": posts, "sessions": sessions, "orders": orders}
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, df in data.items():
            df.to_csv(out_dir / f"{name}.csv", index=False)
    return data


def load_data(data_dir=ROOT / "data"):
    return {n: pd.read_csv(data_dir / f"{n}.csv", keep_default_na=False)
            for n in ("posts", "sessions", "orders")}
