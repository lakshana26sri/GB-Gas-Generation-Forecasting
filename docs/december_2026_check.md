# December 2026: a newer evaluation and sparse-training experiment

## Pre-specified check

The earlier analysis ended with the 26–29 November check. Before downloading and examining the new outcomes, I fixed 1–14 December 2026 as a newer evaluation window and compared the unchanged original seven-day model and the existing strict 14-of-14 and flexible 10-of-14 research policies. This is a retrospective reconstruction from Elexon vintages, not an operational forecast logged at the time. Elexon may not retain all superseded publications.

Outcomes use the fixed 18:00 UK following-day gas snapshot. Forecasts must have been published by 18:00 UK on the preceding day. Zero of 14 target days were eligible for the strict and 10-of-14 models. The seven-day model scored only 13 and 14 December, because earlier dates lacked target inputs or consecutive training days. On these two days its MAE was 2,884 MW, versus 4,986 MW for two-day persistence and 12,307 MW for seven-day persistence. This is too few days to establish reliable generalisation or a statistically stable improvement.

The archived query returned no pre-cutoff DGWS records for several days from 28 November to 4 December; the two original target-day gaps in late November have already been documented. A follow-up 72-hour pre-cutoff search in daily API windows found no target-day DGWS records for those seven dates. Absence from a later API response does not establish why the records are missing, nor prove they were never published.

## Exploratory change after viewing the check

After observing the gaps and two-day results, I tried a 14-calendar-day window allowing at least 7 complete training days. This is **post-hoc exploration**, not an untouched comparison or an established improvement. It scored 10 December days (5–14 December; 480 half-hours). On exactly those days:

| Method | MAE (MW) | Bias (MW) |
|---|---:|---:|
| Residual-demand baseline | 4,537 | +226 |
| Two-day persistence | 4,829 | +2,469 |
| Gradient boosting | 5,031 | −352 |
| Ridge | 5,781 | −165 |

The same-day baseline comparisons show that broader coverage did not make the machine-learning models best on this sample. The 10-day sample differs from the original seven-day model's two days, so their MAEs should not be compared as though they covered the same periods. No changes have been promoted to an operational model. Better next steps are to record cutoff-time forecast snapshots prospectively, investigate missing Elexon renewable vintages and independently evaluate any sparse-training policy on a future holdout.

## Reproduction

`data/new_holdout/input_snapshots.csv.gz` and `gas_snapshots.csv.gz` contain derived inputs; `summary.json` and `seven_day_predictions.csv.gz` document the pre-specified check. `python scripts/explore_sparse_training.py` reproduces the post-hoc experiment from these snapshots. The full raw API archives are omitted from Git. `python scripts/new_holdout.py` can retrieve them again, but results may differ if Elexon revises data or no longer exposes historical publications. The script does not overwrite earlier year-audit outputs.
