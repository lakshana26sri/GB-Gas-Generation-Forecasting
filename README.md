# GB gas-fired electricity generation forecasting

**Can we predict how much electricity GB gas-fired stations will generate a day ahead?** This Python project uses Elexon data to compare forecasting methods and investigate missing data and errors. Its target is **gas-fired electricity generation**, not total natural gas consumption.

The study is a research prototype. It is not a validated forecasting service or a trading tool.

## What I found

On **308 retrospective days**, gradient boosting had a mean absolute error (MAE) of **2,385 MW**, compared with **3,933 MW** for two-day persistence—a 39% reduction on the same periods. This was an inspected historical sample, not an untouched future test. A more flexible training policy increased the proportion of requested days with forecasts from 56.1% to 96.6%; because the evaluated dates differ, that coverage gain is not an accuracy improvement.

On a newer check of 1–14 December 2026, missing inputs left only two days for the original seven-day model and none for the earlier 14-day policies. A **post-hoc** seven-of-fourteen training rule recovered 10 days; on those same days, the residual-demand and persistence baselines both outperformed ridge and gradient boosting. More future evidence is needed before choosing a model.

![Retrospective forecasting errors and model comparison](figures/forecast_evaluation.png)

The left chart shows monthly errors under the flexible coverage experiment; months contain different numbers of days. The right chart compares models on the same periods within each split under the strict policy. Neither chart is an untouched holdout.

## How it works

- Predict half-hourly generation using demand, wind and solar forecasts, calendar features and lagged generation where available.
- Select historical forecast publications by **18:00 UK time on the preceding day**, with checks on gas-input publication times.
- Compare residual-demand, ridge, gradient-boosting and persistence methods using rolling training windows and the same eligible periods.
- Report MAE, RMSE, WAPE, bias and the fraction of requested days that can be scored; missing inputs and daylight-saving mismatches are excluded rather than fabricated.

Historical API queries might not contain every superseded publication. Coverage is the fraction of target days scored, not the accuracy or coverage of a prediction interval. The results are retrospective and do not prove operational reliability.

## Where to look

| I want to… | Start here |
|---|---|
| Understand models and the original comparison | [Model comparison](docs/model_architecture_comparison.md) |
| Understand the missing-data experiment | [Coverage study](docs/coverage_study.md) |
| See the newer December check | [December evaluation](docs/december_2026_check.md) |
| Understand prospective data collection | [Snapshot recorder guide](docs/prospective_recording.md) |
| Inspect the code | `grid_insight/model_comparison.py`, then `scripts/` |

An [exploratory ensemble](docs/ensemble_experiment.md) performed differently across previously inspected periods. Its weights were chosen after seeing results; it needs a future test and has not been promoted.

## Run the project

From this folder, with Python installed:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/compare_models.py
python scripts/error_diagnostics.py
python scripts/plot_results.py
```

On Windows, use `.venv\Scripts\activate` instead. The included derived data can reproduce the model comparison and charts offline. Rebuilding the full historical audit or coverage study requires the omitted raw Elexon archives or a new API retrieval; results can change with revisions. This extraction does not include the earlier combined Streamlit dashboard.

The snapshot recorder collects timestamped input and outcome queries; it does **not** issue or log model predictions. A dependable schedule, sufficient future observations and cutoff-time prediction logging are needed for a genuinely prospective evaluation.

## Data and attribution

Contains BMRS data © Elexon Limited copyright and database right 2025–2026, subject to the [BMRS data licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/) and [API terms](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-use-bmrs-api/). The software licence does not override data terms. This independent project is not endorsed by Elexon.
