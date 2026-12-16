# GB Gas-Fired Electricity Generation Forecasting

Gas-fired power stations often help meet electricity demand when renewable generation is insufficient. Anticipating their output is useful for understanding the relationship between electricity demand, renewable availability and gas requirements.

I developed a day-ahead forecasting model in Python to investigate how accurately half-hourly gas-fired electricity generation in Great Britain could be estimated using Elexon data, and how missing data affects forecast reliability.

**14,784 half-hourly observations evaluated · 39.4% lower retrospective MAE than persistence · 96.6% of requested days scored**

The forecast target is gas-fired **electricity generation**, measured in MW, rather than natural gas consumption.

## Key findings

### Forecast accuracy

I compared two statistical learning methods with simpler benchmarks over 308 days between 1 January and 15 November 2026. All four methods were evaluated against the same 14,784 half-hourly observations under the flexible training policy.

| Forecasting method | Mean absolute error (MW) |
| :--- | ---: |
| Two-day persistence | 3,933 |
| Residual demand | 3,442 |
| Ridge regression | 2,566 |
| **Gradient boosting** | **2,385** |

Gradient boosting reduced mean absolute error by 39.4% relative to two-day persistence (using observed generation from two days earlier). This suggests that incorporating demand and renewable forecasts can add useful information beyond recent generation patterns on this historical sample.

### Data availability

The original model could score only 179 of 319 requested days because it required complete consecutive training data. I investigated these exclusions, separated historical gas inputs from unrelated missing renewable forecasts, and tested a more flexible training window.

| | Days scored | Coverage |
| :--- | ---: | ---: |
| Original model | 179/319 | 56.1% |
| Independent gas inputs and flexible training | 308/319 | 96.6% |

The change recovered 129 days without filling missing target inputs or using forecasts published after the cutoff. This is an improvement in coverage, not proof that relaxing the training rule improves accuracy, since the two policies score different dates.

![Forecast errors by month and comparison of model performance under the strict training policy](figures/forecast_evaluation.png)

*The left panel shows monthly errors for the flexible policy; the right panel compares models over matched periods within the original strict-policy splits. Neither is an untouched test set.*

### What the results mean

Forecast accuracy varied substantially over the year: gradient-boosting MAE ranged from around 1,680 MW in March to 3,380 MW in November in the flexible sample. The months have unequal coverage, so this comparison is descriptive rather than causal.

The historical improvement is encouraging, but generalisation remains unproven. In a newer November check of the earlier seven-day model, only two days could be evaluated, and persistence performed better. A forecasting method therefore needs to be assessed not only by its average error, but also by its ability to produce dependable forecasts when inputs are incomplete or conditions change.

## Approach

- Combined Elexon half-hourly generation data with demand and wind/solar forecasts, calendar variables and lagged gas generation.
- Applied an 18:00 UK-time cutoff on the preceding day to avoid using later forecast publications.
- Compared ridge regression, gradient boosting and baseline methods through rolling backtests.
- Analysed mean absolute error, bias, monthly and settlement-period errors, and forecast coverage.

Historical API records may omit superseded publications. Missing inputs and daylight-saving mismatches were excluded rather than fabricated. The main results use previously inspected dates, not a blind future test. Further prospective recording and evaluation are needed before using the model operationally.

## Further analysis and reproducibility

| Resource | Contents |
| :--- | :--- |
| [Model comparison](docs/model_architecture_comparison.md) | Forecast methods, metrics and comparison design |
| [Coverage study](docs/coverage_study.md) | Missing-data investigation and flexible training results |
| [Year-long audit](docs/year_audit.md) | Historical evaluation and newer November check |
| [Saved metrics](data/year_audit/coverage_study_metrics.csv) | Matched and full-period results |
| [Data sources](docs/data_sources.md) | Input definitions and availability |

To reproduce the model comparison and visualisations:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/compare_models.py
python scripts/error_diagnostics.py
python scripts/plot_results.py
```

On Windows, activate with `.venv\Scripts\activate`. Included derived inputs and saved results support offline reproduction of the comparison and charts. Rebuilding the historical audit or coverage experiment requires the omitted raw Elexon archives or fresh API retrieval; revisions may change results.

## Data and attribution

Contains BMRS data © Elexon Limited copyright and database right 2025–2026, subject to the [BMRS data licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/) and [API terms](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-use-bmrs-api/). The software licence does not override data terms. This independent research project is not endorsed by Elexon or validated for operational or trading use.
