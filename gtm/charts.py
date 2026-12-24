"""Plotly charts shared by the report and the dashboard."""
import numpy as np
import plotly.graph_objects as go

BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUES = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
LABELS = {"session": "Session", "engaged": "Engaged", "menu": "Viewed menu",
          "cart": "Added to cart", "checkout": "Checkout", "order": "Ordered"}


def _style(fig, title, height=380):
    fig.update_layout(
        title=dict(text=f"{title}<br><sup style='color:{MUTED}'>Synthetic data</sup>", font=dict(size=17, color=INK), x=0, xref="paper"),
        font=dict(family="Inter, Arial, sans-serif", size=13, color=MUTED),
        plot_bgcolor="white", paper_bgcolor="white", height=height, bargap=0.45,
        margin=dict(l=10, r=30, t=95, b=10), barcornerradius=4,
        legend=dict(orientation="h", y=1.1, x=0, title=None))
    fig.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True, title_standoff=12)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True, title_standoff=12)
    return fig


def funnel_chart(f):
    fig = go.Figure()
    for period, color in (("baseline", BLUE), ("campaign", ORANGE)):
        d = f[f.period == period]
        fig.add_bar(y=[LABELS[s] for s in d.stage], x=d.overall_rate, name=period.title(),
                    orientation="h", marker_color=color, text=[f"{v:.0%}" for v in d.overall_rate],
                    textposition="outside", cliponaxis=False,
                    customdata=np.stack([d["count"], d.step_rate], axis=1),
                    hovertemplate="%{y}<br>%{x:.1%} of sessions<br>%{customdata[0]:,} sessions"
                                  "<br>%{customdata[1]:.1%} of previous stage")
    fig = _style(fig, "Share of chatbot sessions reaching each stage", 440)
    fig.update_layout(bargap=0.3, bargroupgap=0.08)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(tickformat=".0%", range=[0, 1.08], showticklabels=False, showgrid=False)
    return fig


def bridge_chart(steps, target):
    """Waterfall in percentage points from baseline margin to plan margin."""
    names = ([steps[0]["step"]] + [f"{s['step']}<br><b>{s['change'] * 100:+.1f} pp</b>" for s in steps[1:]]
             + ["Plan"])
    values = [steps[0]["margin"]] + [s["change"] for s in steps[1:]] + [steps[-1]["margin"]]
    kinds = ["absolute"] + ["relative"] * (len(steps) - 1) + ["total"]
    text = [f"{values[0]:.1%}"] + [""] * (len(steps) - 1) + [f"{values[-1]:.1%}"]
    fig = go.Figure(go.Waterfall(
        x=names, y=values, measure=kinds, text=text, textposition="outside", width=0.4,
        cliponaxis=False, connector=dict(line=dict(color=GRID, width=1)),
        increasing=dict(marker_color=ORANGE), decreasing=dict(marker_color="#dc3c3d"),
        totals=dict(marker_color=BLUE), hovertemplate="%{x}<br>Margin after step: %{final:.1%}<extra></extra>"))
    goal = steps[0]["margin"] + target
    fig.add_hline(y=goal, line=dict(color=MUTED, width=1.5, dash="6px,4px"),
                  annotation_text=f"Target {goal:.1%}", annotation_position="top left")
    fig = _style(fig, "Contribution margin: baseline to plan", 420)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(tickformat=".0%", rangemode="tozero", range=[0, max(goal, steps[-1]["margin"]) * 1.2])
    return fig


def sensitivity_chart(growths, shifts, grid):
    """Margin expansion (pp) from channel shift alone."""
    fig = go.Figure(go.Heatmap(
        x=[f"{g:.0%}" for g in growths], y=[f"{s:.0%}" for s in shifts], z=grid,
        colorscale=[[i / 4, c] for i, c in enumerate(BLUES)], xgap=2, ygap=2, showscale=False,
        texttemplate="%{z:.1f}", hovertemplate="Growth %{x}, shifted %{y}<br>%{z:.2f} pp<extra></extra>"))
    fig = _style(fig, "Margin gain in pp from channel shift alone", 400)
    fig.update_xaxes(title="Direct order growth", type="category", showgrid=False)
    fig.update_yaxes(title="Share of growth moved from aggregators", type="category", showgrid=False)
    return fig


def creator_chart(card):
    d = card.sort_values("cost_per_order", ascending=False)
    fig = go.Figure(go.Bar(
        y=d.creator_id.str.replace("creator_", "Creator "), x=d.cost_per_order, orientation="h",
        marker_color=BLUE, text=[f"₹{v:,.0f}" for v in d.cost_per_order], textposition="outside",
        cliponaxis=False, customdata=np.stack([d.impressions, d.orders], axis=1),
        hovertemplate="%{y}<br>₹%{x:,.0f} per order<br>%{customdata[0]:,} impressions"
                      "<br>%{customdata[1]:.0f} orders<extra></extra>"))
    fig = _style(fig, "Creator cost per chatbot order")
    fig.update_xaxes(showticklabels=False, showgrid=False, range=[0, d.cost_per_order.max() * 1.15])
    fig.update_yaxes(showgrid=False)
    return fig
