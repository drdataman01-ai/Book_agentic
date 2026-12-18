# Lab 12: Beat the Baseline

This repository is the lab for Chapter 12 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It backtests a time-series foundation model against two statistical baselines on two years of synthetic daily sales for Greenleaf Markets, applies the decision rule written before the backtest, and serves the winner's forecasts through an MCP server.

The lab follows Section 12.6 of the book. Orders for fresh products are set by the newsvendor rule at each product's critical ratio, so the forecasters are compared on the pinball loss of exactly that quantile and, most directly, on the profit that ordering it would have earned. The forecast server has two tools: `get_forecast` reads stored results and never runs a model, and `what_if` reruns the foundation model for one series with a promotion's discount and display, under a nightly budget.

Everything runs on your own computer without a GPU, an API key or a cloud account. The backtest takes about 25 seconds.

## The foundation model, and its offline stand-in

The pinned foundation model is **Chronos-2** (`amazon/chronos-2`, 120M parameters) run through `chronos-forecasting` 3.0.0. It forecasts zero-shot and takes promotions and holidays as known-future covariates. Its weights come from the Hugging Face Hub, and `pin_model.py` records the exact revision you download, so that the backtest, the nightly batch and `what_if` all use the same validated weights.

So that the lab also runs offline and in CI, the default is a **stand-in**: nine quantile models (LightGBM) pretrained by `pretrain_standin.py` on another retailer's synthetic series, never on Greenleaf's, and applied to Greenleaf zero-shot. Like Chronos-2, it sees each series' scaled history and the known-future covariates. It is not Chronos-2, and its results say nothing about any real model. Every result carries the model's version, so a stand-in result can never be mistaken for the real one. For the deliverable, run the backtest with `--tsfm chronos`.

## What is in this repository

- `make_sales.py` generates the data with `greenleaf/simulate.py`: 40 stores × 50 fresh products in five categories (produce, bakery, meat, deli, prepared foods), daily from 2 December 2024 to 29 November 2026. Demand has weekly and yearly patterns, holidays with effects that differ by category, about six promotions a year per product, and negative binomial noise. Each product has a price, cost and salvage value, and so its own critical ratio (from 0.39 to 0.71). The promotions file also holds the next two weeks' scheduled promotions and ten *proposed* ones that are not in any forecast.
- `greenleaf/forecasters.py` holds the moving average (today's method: the mean of the last 28 days) and the seasonal exponential-smoothing model (ETS(A,N,A) on log sales, with parameters chosen per series). Both turn their point forecasts into quantiles with a negative binomial fitted to their own errors.
- `greenleaf/standin.py` and `greenleaf/tsfm_chronos.py` are the foundation model's two backends; `greenleaf/tsfm.py` chooses between them.
- `greenleaf/metrics.py` (pinball loss, simulated profit), `greenleaf/decision.py` (the decision rule) and `greenleaf/service.py` (the server's tools) hold the three pieces you write. Their completed versions are in `solution/`.
- `backtest.py`, `decide.py`, `publish_forecasts.py`, `forecast_server.py` and `measure_throughput.py` are the lab's five steps. `replenish.py` is the chapter's code, unchanged until step 5.
- `tests/` holds 17 tests, none of which needs the real model.

## Setup

You need Python 3.12 or later. From the repository's folder:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # 10 tests fail until you write the three skeletons
```

For the pinned Chronos-2, add `pip install -r requirements-tsfm.txt` (it brings PyTorch) and run `python pin_model.py` once with network access. Chronos-2 runs on a laptop CPU; a GPU makes step 5 more interesting.

The data in `data/` is already generated; `python make_sales.py` regenerates exactly the same files. The stand-in's models are in `models/standin/`; `python pretrain_standin.py` rebuilds them in about twenty seconds.

## Lab steps

The goal of the lab is to backtest a time-series foundation model against statistical baselines on synthetic grocery data, and to serve the winner through an MCP server.

### Step 1: load two years of sales

```bash
python make_sales.py
```

Load `data/sales.npz` in a notebook and plot a few series: a high-volume produce item in a large store, a slow prepared-food item in a small one, and any product across Thanksgiving. Find a promotion in `data/promotions.json` and look at its weeks. Then compute a few critical ratios from `data/products.json` with `greenleaf.data.critical_ratio`: products whose leftovers can be marked down have higher ratios than those that must be thrown away.

### Step 2: run the rolling-origin backtest

Write `pinball` and `simulated_profit` in `greenleaf/metrics.py` (`python -m pytest -q tests/test_metrics.py` checks them). Then run:

```bash
python backtest.py
```

Each of the last 26 Mondays is an origin. Each forecaster sees only the sales before it (the tests check this) and forecasts the next seven days. Each product is ordered at its critical ratio and scored against what actually sold. With the stand-in you should see:

| Metric | Moving average | Seasonal ETS | Foundation model (stand-in) |
|---|---:|---:|---:|
| Pinball loss at critical ratio | 4.480 | 4.365 | 3.767 |
| MASE (median) | 0.761 | 0.748 | 0.655 |
| Simulated profit, 26 weeks | $10,633,136 | $10,760,041 | $11,657,170 |
| Waste, % of sales value | 24.1% | 24.4% | 19.2% |
| Days without a stockout | 56.4% | 56.1% | 54.7% |

Read the second table in `runs/backtest.md` before celebrating. On ordinary days the stand-in earns 3.1% more than ETS. On promotion days it earns 50% more, because it is told about the promotion in advance and the statistical models are not. Notice also that the best forecaster has the fewest days without a stockout: with critical ratios near one half, the newsvendor rule accepts stockouts to cut waste, and a sharper forecast lets it cut closer.

With the pinned model, `python backtest.py --tsfm chronos` takes longer on a CPU; run it once and keep `runs/backtest.md`.

### Step 3: apply the decision rule

The rule was written before the backtest: adopt the foundation model if it improves simulated profit by at least 2% over the statistical design's model, with no category worse by more than 1%. Write `decide` in `greenleaf/decision.py`, then:

```bash
python decide.py
```

With the stand-in the gain is +8.3% and every category improves, from +4.1% for prepared foods to +10.0% for deli, so the rule adopts it. Your run with Chronos-2 may decide otherwise; the rule, not the table's most impressive number, makes the decision.

### Step 4: publish the forecasts and serve them

```bash
python publish_forecasts.py
python forecast_server.py               # port 8093
```

The nightly batch forecasts the next 14 days for all 2,000 series with the winner and writes them to `runs/forecasts.db`. It publishes two nights, 28 and 29 November, and before the second it compares the new forecasts with the previous night's. Then run `python publish_forecasts.py --feed-drop 1`, in which the second night's feed has lost one store's sales for the past week: 2.5% of series move by more than 30%, the batch refuses to publish, and `get_forecast` keeps serving the previous night.

Write `what_if` in `greenleaf/service.py`. Then open the server in the MCP Inspector (`npx @modelcontextprotocol/inspector`, then connect to `http://localhost:8093/mcp`). Call `get_forecast` for `S05` and `P037`, `list_promotions` for `P037`, and `what_if` for proposed promotion `PROP-001`. Expected sales over the next two weeks rise from about 91 units to about 128, all of it during the promotion week. Call `what_if` until the nightly budget (`WHAT_IF_BUDGET`, 25 calls) runs out. With `TSFM_BACKEND=chronos`, `what_if` runs Chronos-2.

### Step 5: measure throughput and correct the compute budget

```bash
python measure_throughput.py --tsfm chronos --price-per-hour 0.35 --update
python replenish.py
```

`replenish.py` assumes 250 series per accelerator-second at $2.50 an hour. The script times the nightly batch three times on your hardware, prints the budget for 480,000 series with your measurement, and with `--update` writes the measured values into `replenish.py`. Use your hardware's real hourly price. The stand-in on a two-core CPU does about 3,700 series a second, which only shows how the script works; measure the model you would run. `git checkout replenish.py` restores the book's version.

### Deliverable

The backtest table, the decision, and the corrected compute budget.

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `NotImplementedError: Lab step N` | A skeleton is not written yet. | Write it, or run `python use_solution.py`. |
| Every forecaster has the same simulated profit | `simulated_profit` ignores the salvage value or the order. | Run `python -m pytest -q tests/test_metrics.py`. |
| `model_pin.json is missing` | `--tsfm chronos` before pinning the model. | Run `python pin_model.py` with network access. |
| `publish_forecasts.py` refuses to publish on a normal night | The previous night's forecasts came from another model. | Publish both nights with the same model. |
| `what_if` returns a budget error at once | The store already counted tonight's calls. | Delete `runs/forecasts.db` and publish again. |

## A note on the data

Greenleaf, its stores, products and sales are synthetic, and sales are treated as demand: the history has no stockouts. Real fresh-food data is censored by stockouts, and a backtest on it must account for that. The stand-in's numbers show how the backtest and the decision rule work, not how well any real foundation model forecasts.
