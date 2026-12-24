# Direct Ordering GTM Analytics

Go-to-market model, campaign analysis and KPI dashboard for a healthy-food brand that wants more orders through its own chatbot and fewer through delivery apps.

> **About the data.** This repository rebuilds the analysis from a June to July 2024 team project on digital marketing and go-to-market strategy for Falhari. The company's data is not included. All data here is synthetic, and it was calibrated to the results reported in that project. It shows how the analysis works and is not evidence of the original results. This is not an official Falhari repository.

![Dashboard](reports/figures/dashboard.png)

## The question

Delivery apps charge restaurants roughly 18% to 30% of each order ([YourStory](https://yourstory.com/2025/07/zomato-swiggy-vs-restaurants-online-food-delivery-ondc-rapido), [Business Insider India](https://businessinsider.in/business/news/zomato-and-swiggy-increase-platform-fee-by-20-food-deliveries-to-get-costlier/articleshow/111758782.cms)). The plan was to grow direct orders by 90% and expand contribution margin by 6.6 percentage points.

**What has to be true for that to work, and how would we know?**

## What the model shows

**1. Moving orders is only half the answer.** With 90% growth in direct orders, the channel shift adds 3.2 points of margin. Cheaper delivery, smarter discounts and bundles take the total to 7.4 points, against a target of 6.6.

![Margin bridge](reports/figures/margin_bridge.png)

**2. Delivery cost decides the plan.** With the other levers in place, the target holds only while the brand pays ₹24 or less per direct order for delivery.

**3. The biggest funnel loss is the first message.** In the baseline, 58% of chatbot sessions never engage. That is why the content work focused on the opening flow.

**4. Reach is a poor way to pick creators.** Cost per order ranges from ₹146 to ₹458 across creators with similar budgets.

## Project figures and this repository

| Figure | Original project | Synthetic data here | Role |
|---|---|---|---|
| Direct order growth | 90% target | 35% after four weeks | Target, not a result |
| Margin expansion | 6.6 pp target | 7.4 pp in the full plan | Target, not a result |
| Post visibility | 12x | 13.8x (95% CI 11.1x to 17.2x) | Calibrated to the project |
| Chatbot engagement | +14% | +15.1% (95% CI 10.9% to 19.5%) | Calibrated to the project |

The last two rows match because the generator was set up that way. They differ slightly because of random sampling.

## Run it

```bash
pip install -r requirements.txt
python run.py                    # data, results and figures
streamlit run dashboard.py       # dashboard
pytest                           # tests
```

The dashboard has four tabs: 15 KPIs, the funnel by traffic source, the campaign results, and a margin planner with sliders. Exporting figures as PNG needs Chrome installed. Everything else runs without it.

## Structure

```
config/assumptions.yaml   every input, tagged as project, public or assumed
gtm/economics.py          channel P&L, margin bridge, back-solve
gtm/metrics.py            KPIs, funnel, significance tests, creator scorecard
gtm/simulate.py           synthetic data generator
gtm/charts.py             charts for the report and dashboard
dashboard.py              Streamlit dashboard
docs/                     strategy and KPI definitions
tests/                    hand-checked economics and metric tests
```

## Method

- **Unit economics.** Contribution per order after food, packaging, commission with GST, ads, discounts, delivery and payment fees. At ₹280, an order earns ₹58 through an aggregator and ₹100 direct.
- **Back-solve.** The model starts from the margin target and finds the highest delivery subsidy that still meets it.
- **Visibility.** Ratio of median impressions with a bootstrap interval. The median stops one viral post from setting the result.
- **Engagement.** Two-proportion z-test, repeated at a constant traffic mix so that new influencer traffic cannot create the lift.

## Limits

- Costs, order volumes and conversion rates are planning assumptions. Replace them in `config/assumptions.yaml` before using the model for a real decision.
- The campaign is a before and after comparison, so season or other promotions could explain part of a lift. An A/B test of the opening flow would need about 1,100 sessions per version to detect a 14% lift.
- Contribution margin excludes creator spend, which is reported separately.

Read the [strategy](docs/gtm_strategy.md) and the [KPI dictionary](docs/kpi_dictionary.md).
