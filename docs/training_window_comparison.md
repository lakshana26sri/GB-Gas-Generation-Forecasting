# Training window comparison — 1 December 2026

## Design

Compare 7, 14 and 28 calendar days of training with the same ridge model, features, 18:00 UK forecast cutoff and conservative next-day gas snapshots as the year audit. Training ends two days before the forecast date. To prevent coverage differences from masquerading as model improvements, all models and both persistence baselines are evaluated only on dates with a complete consecutive 28-day training window and matching half-hour baseline periods. Missing forecasts, incomplete inputs and daylight-saving mismatches are excluded. Errors are weighted equally per half-hour.

Test period 1 February–15 November 2026, split chronologically into 1 February–31 August (earlier; 138 evaluable days) and 1 September–15 November (later; 26 evaluable days). Of 288 requested calendar dates, 164 were eligible and 124 were excluded under the common coverage rule. Only nine September, sixteen October and one November dates are represented in the later split. These dates and prior results were previously inspected; the later split is a time-ordered comparison, **not a clean blind holdout**. Query archives were retrieved retrospectively and do not guarantee all historical revisions survive.

| Method | Earlier MAE (MW) | Later MAE (MW) | Later RMSE (MW) | Later bias (MW) |
|---|---:|---:|---:|---:|
| 7-day ridge | 2,185 | 2,505 | 3,039 | +140 |
| 14-day ridge | 2,134 | 2,419 | 2,961 | +250 |
| 28-day ridge | 2,157 | 2,502 | 3,025 | −187 |
| Two-day persistence | 3,766 | 4,337 | 5,377 | +261 |
| Seven-day persistence | 3,617 | 4,713 | 5,768 | +424 |

The 14-day model improves later-period MAE by approximately 86 MW (3.4%) versus seven days, on these same 1,248 periods. It was also best in the earlier split. The small and highly selected later sample, repeated examination of these dates and large number of exclusions prevent concluding that 14 days will generalise better. A 56-day window was explored but has zero eligible dates in the later period under the complete-consecutive-data rule, so it cannot be fairly compared there. The live app retains seven days pending a fresh, more representative test; no production forecast has been silently changed.

Artifacts: `data/year_audit/training_windows_daily.csv`, `training_windows_summary.csv`, `training_windows_monthly.csv`, and `training_windows_skips.json`. Run `python scripts/compare_windows.py` from the project root after generating the original year audit. For a stronger evaluation, handle missing training-day forecasts explicitly with an ex-ante policy, evaluate new uninspected months, use interval coverage and compare performance across weather/market regimes. Never fill gaps with future data.
