# Day-ahead gas model comparison

## Question and model design

Predict half-hourly FUELHH gas generation using forecasts published by 18:00 UK time on the preceding day. Daily inputs are NDF national-demand and DGWS onshore/offshore wind and solar forecasts, aligned to settlement date and period. Gas lags are Elexon FUELHH CCGT+OCGT snapshots selected no later than 18:00 UK time the day after their settlement date; each lag publication is checked against that training or test day's forecast cutoff. Training targets are also checked against the target-day forecast cutoff. Evaluation targets are the same fixed next-day gas snapshot. API data were retrieved retrospectively; completeness of historical revisions is not guaranteed.

Features shared by both statistical models: forecast demand, wind, solar, demand-minus-wind-minus-solar, gas outturn from two and seven days earlier, time-of-day sine/cosine and day-of-week sine/cosine. NDF and DGWS have different coverage, and their arithmetic difference is a **residual-demand indicator**, not a complete national electricity balance. Daylight-saving days and lag mismatches are excluded, not silently aligned by position. Missing days are excluded; no interpolation or fabricated observations. Plant availability is **not included**: no suitable publication-time-aware series was verified. Add it only after checking coverage and vintage.

Four models, fixed before this run, are compared on identical periods: (1) a residual-demand baseline with the median historical residual-minus-gas offset fitted only to the training window, clipped at zero; (2) standardized ridge regression; (3) histogram-based gradient boosting with fixed conservative settings; and (4) two-day persistence. The baseline is a physically motivated approximation, not a physical dispatch solution. Every forecast uses a rolling fourteen-calendar-day training window, ending two days before the target. No hyperparameter tuning was performed in this comparison.

## Coverage and results

Requested target dates: 1 January–15 November 2026. Only 179 of 319 requested days (56.1%) were eligible because the procedure requires complete forecast, gas-lag and consecutive training days, plus non-DST matching. All four methods use the **same 8,592 half-hour periods**. These omissions can bias results and reduce applicability. The later comparison dates have been inspected in earlier analyses and are **not an untouched holdout**. This is an exploratory comparison, not confirmation of deployment readiness.

| Period | Method | MAE (MW) | RMSE (MW) | WAPE | Bias (MW) | Days |
|---|---|---:|---:|---:|---:|---:|
| Earlier through Sep 2026 | Residual-demand baseline | 3,404 | 4,230 | 42.0% | +474 | 163 |
| Earlier | Ridge | 2,485 | 3,158 | 30.6% | −80 | 163 |
| Earlier | Gradient boosting | 2,329 | 3,061 | 28.7% | −41 | 163 |
| Earlier | Two-day persistence | 3,954 | 5,220 | 48.7% | −108 | 163 |
| Oct–Nov comparison | Residual-demand baseline | 3,900 | 4,948 | 56.5% | +1,286 | 16 |
| Oct–Nov comparison | Ridge | 2,777 | 3,406 | 40.2% | +901 | 16 |
| Oct–Nov comparison | Gradient boosting | 2,672 | 3,417 | 38.7% | +957 | 16 |
| Oct–Nov comparison | Two-day persistence | 4,492 | 5,627 | 65.0% | +313 | 16 |

WAPE = sum of absolute errors divided by sum of absolute actual gas, not an average of percentage errors. Positive bias means overprediction. Gradient boosting has lower MAE than ridge here, but its RMSE is slightly worse on the later sample and both show bias; 16 days and 56% coverage are far too limited to establish generalisation. No predictive intervals are produced; **forecast coverage here means fraction of requested days with valid predictions**, not prediction-interval coverage. A fresh multi-month holdout and documented as-of availability data are needed before choosing or promoting a model. The existing seven-day live prototype is unchanged.

## Reproduce

From the project root after installing locked dependencies, run `uv run python scripts/compare_models.py`. It consumes `data/year_audit/daily_inputs.csv.gz` from the year audit, writes period predictions, coverage/omissions and summary CSVs under `data/year_audit/`, and never substitutes synthetic data. For detailed source/cutoff information see `year_audit.md`.
