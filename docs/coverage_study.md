# Missing-data investigation and training coverage experiment

## Investigation

The prior comparison scored 179 of 319 requested days (56.1%, 1 Jan–15 Nov 2026). It required all 14 training days and created lagged gas only from days that also had complete renewable forecasts. This coupled the availability of a historical gas lag to an unrelated historical forecast.

The five incomplete source days in the original year audit were 9 January, 5 March, 5 May, 23 August and 16 October 2026. The saved Elexon FUELHH archive contained gas records across all 48 periods on each; the 24-hour pre-cutoff DGWS responses contained zero target forecast periods for January and March, and only two periods for May, August and October. For a sample of January, May and October, queries of the preceding 72 hours did not recover complete day-ahead forecasts; publications for the target day did appear after the cutoff. We do not infer Elexon's reason for the missing data and do not use those later forecasts.

## Changes and experiment

Gas lag series are now independently reconstructed from archived FUELHH publications, with their publication times checked against each day-ahead cutoff. A gas lag can be used if its forecast was missing, as long as its own gas snapshot is complete and available in time. By default the existing strict model remains unchanged unless an independent gas archive is explicitly supplied.

Two fixed training policies were tested on the same period and using the same features, hyperparameters, cutoff and 14-calendar-day window ending two days before target:

- **Strict:** require 14 of 14 complete training days.
- **Flexible:** require at least 10 of 14 complete days; use every available complete day in that window. No lag imputation or fallback; target inputs, targets and both gas lags remain required.

Both policies use the independent gas archive for this experiment, so their comparison isolates the training rule. Forecasts whose target day is incomplete are excluded. Daylight-saving target or lag mismatches remain excluded, not filled. Strict and flexible predictions match on all 207 days when 14 days are available; on those days the policies fit identical data.

## Results: 1 January–15 November 2026

| Comparison | Forecast days / 319 | Coverage | Ridge MAE (MW) | Gradient-boosting MAE (MW) |
|---|---:|---:|---:|---:|
| Original strict pipeline with coupled gas lags | 179 | 56.1% | 2,511* | 2,360* |
| Strict training with independent gas history | 207 | 64.9% | 2,469 | 2,336 |
| Flexible training with independent gas history | 308 | 96.6% | 2,566 | 2,385 |

*Original values are the period-weighted overall MAEs recomputed from saved original predictions, not the unweighted mean of split results. Different rows cover different dates, so their MAEs must not be compared as if they were the same sample. On the 101 additional flexible-only days, gradient boosting MAE was 2,483 MW compared with 3,742 MW for two-day persistence; ridge MAE was 2,763 MW. Both models used the same dates. On the 207 common days, the strict and flexible outputs are identical.

The flexible policy scored 42 days in the previously inspected later comparison (Oct–15 Nov), with gradient boosting MAE 3,061 MW, versus 2,672 MW across the 16 strict eligible days. These are different dates, not evidence that relaxing the rule caused worse predictions. Eleven requested target days still could not be scored: five incomplete source days and six clock-change target/lag mismatches. The same records were inspected in earlier experiments: this is retrospective, not an untouched holdout. Raw API vintages were retrieved after the fact and may omit superseded publications.

The result supports improving **coverage**, not a validated gain in MAE. The dashboard's live prototype still uses its original seven-day model; no deployment or live promotion has occurred. Before adopting the flexible policy, evaluate on future untouched dates, log each forecast at cutoff, validate DST mapping, investigate additional data sources and compare errors by forecast availability, season and hour.

## Reproduce

Run `uv run python scripts/coverage_study.py` from the project root after extracting the raw `data/year_audit/raw/` archive. `coverage_study.json` lists omissions, `coverage_study_metrics.csv` contains matched and full-period metrics, and both policies' period predictions are saved as compressed CSV. `min_train_days=14` and independent gas input is opt-in; changing production behaviour requires a separate evidence-based decision.
