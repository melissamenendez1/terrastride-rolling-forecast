# TerraStride Co.: 13-Week Rolling Revenue Forecast

A 13-week rolling revenue forecast built in Python for a fictional direct-to-consumer sneaker brand. It builds on an existing 5-year exponential smoothing baseline. Every week, the forecast adds the newest closed week, refits the model on the latest five years of history, and re-forecasts the next 13 weeks.

> **Note:** TerraStride Co. and all data are fictional. Actuals are simulated, and all assumptions are illustrative.

**Portfolio write-up:** [Notion page](https://app.notion.com/p/melissamenendez/TerraStride-Co-13-Week-Rolling-Revenue-Forecast-3e6f1fbe1c7f80068743f3547447bf5c?source=copy_link)

---

## Project Structure

| Part | What it is | Folder |
|---|---|---|
| **1. 13-week rolling forecast** | Five years of weekly sales history, the 5-year baseline model, and a forecast that rolls forward one week at a time | [`1_rolling_forecast/`](1_rolling_forecast) |
| **2. Bad Harvest scenario** | The current forecast stress-tested against a crop failure that limits supply | [`2_bad_harvest_scenario/`](2_bad_harvest_scenario) |
| **3. Cash flow forecast** | Weekly cash in and cash out under both scenarios, and the emergency funding the shock would need | [`3_cash_flow/`](3_cash_flow) |

Each folder has a copy of the Power BI dashboard (`terrastride_forecast_dashboard.pbix`). All copies hold the same five pages, but each opens on the page for its part.

## Part 1: The 13-Week Rolling Forecast

### The 5-year baseline

TerraStride's weekly history covers Aug 2021–Oct 2026. The baseline is an exponential smoothing model fit on the latest five years (260 weeks, Nov 2021–Oct 2026). Its fitted revenue tracks actual revenue within **4.1%** on average.

**Driver chain:** Website Sessions → Conversion Rate → Orders → Average Order Value → Revenue

Each driver has its own smoothing model, so the forecast can show *why* revenue moves:

| Driver | Smoothing model | What it captures |
|---|---|---|
| Website sessions | Holt-Winters: multiplicative trend and 52-week seasonality | Compounding growth and holiday traffic spikes |
| Conversion rate | Holt-Winters: multiplicative 52-week seasonality, no trend | The holiday conversion dip |
| Average order value | Simple exponential smoothing | A stable level with week-to-week noise |

### The rolling forecast

- **Rolling cadence:** each Monday, the newest closed week is added, the models are refit on the latest 260 weeks, and the next 13 weeks are re-forecast.
- **Versions:** 13 weekly versions are kept. Versions 1–12 are past weekly runs (actuals through Aug 3–Oct 19, 2026), kept to measure accuracy against what actually happened. Version 13 is the **current forecast**, built on actuals through the week of Oct 26, 2026.
- **Accuracy tracking:** every forecast week that has since closed carries its actual revenue and variance.

## Part 2: Bad Harvest Scenario

TerraStride's plant-based leather depends on an agricultural harvest. This scenario applies a crop failure to the current 13-week forecast (Nov 2, 2026–Jan 31, 2027):

| Shock | Setting |
|---|---|
| Ananatex fiber cost | +25% ($14 → $17.50 per pair) |
| Production cap | 600 pairs per week |

Demand comes from the forecast and is unchanged; the shock only limits how much of it can be filled and what each pair costs. The shock is defined in a settings dictionary (`CROP_SHOCK_SETTINGS`), so other scenarios can be tested without changing the calculation code.

| Cost assumption | Value |
|---|---|
| Unit cost | $52 per pair (Cactex leather $28, Ananatex fiber $14, packaging $10) |
| Paid traffic | 60% of sessions at $0.45 per click |
| Repeat orders | 30% of orders, excluded from customer acquisition cost |

## Part 3: Cash Flow Forecast

A business can be profitable and still run short of cash, because suppliers are paid before customers' money comes in. This forecast tracks TerraStride's weekly bank balance for 17 weeks (Oct 5, 2026–Jan 31, 2027): four weeks of October actuals, then the 13-week forecast.

| Assumption | Value |
|---|---|
| Starting cash / minimum buffer | $150,000 / $50,000 |
| Card payments | 2.9% + $0.30 per order; arrive 2 days after the sale |
| Suppliers | Materials bought 4 weeks before the pairs sell and paid net 30, so normally paid in the week they sell |
| Bad Harvest supplier terms | Ananatex demands upfront payment for the full shortage allocation (600 pairs × 13 weeks × $17.50 = $136,500), due when the first shortage order is placed (week of Oct 5) |
| Shipping and fulfillment | $10 per order |
| Overhead | $5,000 per week |
| Line of credit | $50,000 limit, arranged in advance; drawn only to keep cash at the $50,000 minimum and repaid as soon as cash recovers; 10% annual interest on the amount drawn and a 0.5% annual fee on the unused part |

The weekly results are also summarized as a **statement of cash flows** by month, using both the **direct method** (cash received and paid) and the **indirect method** (net income adjusted for changes in card payouts receivable and prepaid inventory). Both methods reconcile to the same operating cash flow.

## Key Results

- **Current forecast (Nov 2, 2026–Jan 31, 2027):** $1.06M revenue, 380K sessions and 8.9K orders over the next 13 weeks. November sessions run about 1.7× October's, a holiday lift the model learned from history.
- **Forecast accuracy:** past versions missed actual revenue by 6.6% on average across 78 closed forecast weeks. All of those weeks fall between August and October, so accuracy over the holiday peak is not yet tested.
- **Bad Harvest impact:** $138,154 in lost revenue and 1,154 lost orders; 99% of the loss falls in the eight holiday weeks. Gross margin falls from 56.56% to 53.64%, and customer acquisition cost rises 15% ($16.54 → $19.02) because ad spend keeps buying traffic that can't be served.
- **Cash flow:** under normal operations cash never falls below $168,690. In the Bad Harvest, the $136,500 fiber prepayment lands a month before the shortage weeks, dropping cash to $32,190 in the week of Oct 5, $17,810 below the $50,000 minimum, if nothing is done.
- **Line of credit:** with a $50,000 line arranged in advance, TerraStride draws $17,815 in the week of Oct 5 and repays it in full the following week. Cash never falls below the minimum, and the line costs $114 over the 17 weeks in interest and fees. Cash ends January at $440,462, versus $530,877 normally.

---

## Repository Contents

| File | Description |
|---|---|
| `smoothing_model.py` | Part 1: model settings, exponential smoothing models and revenue driver chain |
| `1_rolling_forecast/build_baseline.py` | Part 1: produces the weekly sales history and fits the 5-year baseline |
| `1_rolling_forecast/rolling_forecast.py` | Part 1: produces the 13-week rolling forecast |
| `1_rolling_forecast/terrastride_weekly_actuals.csv` | Weekly actuals: sessions, conversion rate, orders, order value and revenue (Aug 2021–Oct 2026) |
| `1_rolling_forecast/terrastride_5yr_baseline.csv` | The latest 5 years of actuals with the baseline model's fitted revenue |
| `1_rolling_forecast/terrastride_13_week_forecast.csv` | 13 rolling versions × 13 weeks, with actuals and variance for closed weeks |
| `2_bad_harvest_scenario/bad_harvest_scenario.py` | Part 2: applies the crop-failure shock to the current forecast |
| `2_bad_harvest_scenario/terrastride_bad_harvest_scenario.csv` | Normal and Bad Harvest results for each forecast week: fulfilment, lost revenue, costs, margin and customer acquisition cost |
| `3_cash_flow/cash_flow_forecast.py` | Part 3: builds the weekly cash flow for both scenarios |
| `3_cash_flow/terrastride_cash_flow.csv` | Weekly cash receipts, payments, ending cash and funding needed, Oct 2026–Jan 2027, for both scenarios |
| `3_cash_flow/terrastride_cash_flow_statement.csv` | Statement of cash flows (direct method) by month, Oct 2026–Jan 2027, for both scenarios |
| `3_cash_flow/terrastride_cash_flow_statement_indirect.csv` | The same statement using the indirect method: net income reconciled to operating cash flow |
| `*/terrastride_forecast_dashboard.pbix` | Power BI dashboard (one copy per part folder, each opening on that part's page): 5-Year Baseline, 13-Week Forecast, Forecast Accuracy, Bad Harvest and Cash Flow pages |
| `pyproject.toml` | Project metadata and Python dependencies |

## Dashboard

The dashboard presents the baseline, the current forecast, its accuracy, the Bad Harvest scenario and the cash flow forecast across five pages. The copy in each part folder opens on that part's page: **13-Week Forecast** in `1_rolling_forecast/`, **Bad Harvest** in `2_bad_harvest_scenario/` and **Cash Flow** in `3_cash_flow/`.

| Page | What it shows |
|---|---|
| **5-Year Baseline** | Weekly actual revenue against the baseline's fitted revenue, with the average fit error |
| **13-Week Forecast** | The current version's revenue, orders and sessions, with weekly revenue and drivers |
| **Forecast Accuracy** | Each past version's forecast against actual revenue, and how the average miss changes with weeks ahead |
| **Bad Harvest** | Lost revenue and orders, gross margin and customer acquisition cost by scenario, and weekly revenue for the normal forecast against the Bad Harvest scenario |
| **Cash Flow** | Funding needed, credit line drawn and its cost, the weekly cash balance for each scenario against the $50,000 minimum, and the statement of cash flows (indirect method) by month |

## Dependencies

| Library | Used for |
|---|---|
| `pandas` | Building the weekly tables and exporting CSVs |
| `numpy` | Generating the seeded random variation in the simulated actuals |
| `statsmodels` | Exponential smoothing (Holt-Winters) |

## How to Run

1. Install Python 3.13 and the dependencies listed in `pyproject.toml` (or run `pip install pandas numpy statsmodels`).
2. Build the history and baseline, the rolling forecast, the scenario, then the cash flow:
   ```
   python 1_rolling_forecast/build_baseline.py
   python 1_rolling_forecast/rolling_forecast.py
   python 2_bad_harvest_scenario/bad_harvest_scenario.py
   python 3_cash_flow/cash_flow_forecast.py
   ```
   Run them from the project folder. Each script saves its files in its part's folder. All runs are reproducible.
3. Open `terrastride_forecast_dashboard.pbix` from any part folder in Power BI Desktop. It includes the data, so no refresh is needed to view it.

## About the Data

The weekly actuals are simulated with a fixed random seed:
- **Traffic:** 50,000 sessions/month in Jan 2025, growing 3% monthly, with holiday lifts of +60% in November and +40% in December.
- **Sales:** 2.5% conversion, 10% lower during the holidays, and a $120 average order value.
- **Variation:** random swings in traffic (−8% to +4%), conversion (±5%) and order value (±3%).

The forecast never sees these assumptions. It learns growth and seasonality from the history alone.

**Tools:** Python (pandas, NumPy, statsmodels) · Power BI · Positron · Git/GitHub
