# Forecast model evaluation: 26 November 2026

## Objective and design

Predict half-hourly Elexon FUELHH gas output using Elexon NDF demand and DGWS wind/solar forecast values available by 18:00 UK time on the previous day. Training uses the previous seven complete days, ending two days before target. This is a statistical research model; these datasets have different coverage and are not an energy balance. Historical outturn values can be revised; training data and benchmarks are not point-in-time vintage snapshots.

Downloaded 30 consecutive days of inputs (27 October–25 November 2026). Evaluated the final ten days (16–25 November), with the first five days used for exploratory comparison and the latter five treated as an untouched comparison period before inspecting its results. One-week and two-day baselines use the same settlement period on those previous days. All MAEs are half-hourly MW, rounded.

| Model | 16–20 Nov exploration MAE | 21–25 Nov comparison MAE |
|---|---:|---:|
| Original ridge, 7-day window | 2,957 | 3,162 |
| Original + half latest in-sample daily residual | 2,709 | 3,278 |
| Original + full latest in-sample daily residual | 2,813 | 3,575 |
| Ridge, 14-day window | 3,191 | 5,005 |
| 7-day model + two-day gas lag feature | 2,694 | 3,477 |
| 14-day model + two-day gas lag feature | 2,515 | 5,315 |
| Two-day persistence baseline | 3,776 | 5,362 |
| One-week persistence baseline | 8,934 | 5,050 |

The model with the lowest exploration error (14-day model with a two-day lag) deteriorated sharply on the next five days. The original 7-day model is retained: no candidate improvement was demonstrated out of sample. Across all ten days its MAE is 3,060 MW; two-day persistence 4,569 MW; one-week persistence 6,992 MW. Ten days, one season and one market regime are insufficient to establish reliable performance. The exploration/holdout separation applies to this small experiment only; future model choices should be assessed on new untouched dates.

Tests use data retrieved after the event, including potentially revised gas outturns. A true operational audit must archive records available at each cutoff, support daylight-saving shifts in lag mapping, evaluate across seasons and market conditions, test stronger baselines and uncertainty calibration, and measure stability and input data coverage. Do not use for trading or operational decisions.
