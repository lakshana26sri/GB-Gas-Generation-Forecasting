# Year-long Elexon forecast audit — 30 November 2026

## Aim and source

Evaluate the existing seven-day ridge gas generation model with inputs published before 18:00 Europe/London on the day preceding each target day. Downloaded NDF and DGWS publications and FUELHH from Elexon's public dataset API for 16 November 2025–15 November 2026. Each daily gzip archive preserves the API response, request bounds and retrieval time under `data/year_audit/raw/`. Derived inputs, settlement-period predictions, daily failures and monthly metrics are saved under `data/year_audit/`.

For each training day, CCGT and OCGT records are selected at or before 18:00 UK time the day after that settlement date; hence they were available no later than the cutoff for a forecast two or more calendar days afterwards. The same fixed next-day snapshot is the evaluation target. Publication timestamps are verified against each forecast cutoff. This conservative snapshot need not be the latest revision available at a later cutoff. Records are reconstructed from an API query made after the fact: whether Elexon retained every version is not independently established, and individual missing gas categories cannot always be detected. Forecast, demand, solar and wind have different geographic and metering boundaries.

## Coverage and model

360 of 365 requested days passed completeness checks. Five days lacked complete forecast inputs under the fixed cutoff. The model trains on seven consecutive earlier complete days ending two days before the target; it does not fill missing dates. The output was evaluated for 311 days: 291 earlier development days and 20 of the final 30 calendar days. Four final-window clock-change days or missing-forecast conditions and other missing consecutive-training-day gaps are logged in `summary.json`. The actual final-window exclusions total 10 days. Daylight-saving baseline comparisons with unequal day lengths are excluded, rather than naively matching different clock times.

## Results

| Period | Evaluated periods | Model MAE | 2-day baseline MAE | 7-day baseline MAE |
|---|---:|---:|---:|---:|
| Earlier development window | 13,968 | 2,322 MW | 4,130 MW | 4,168 MW |
| 17 Oct–15 Nov 2026 final-window comparison | 960 | 3,725 MW | 4,379 MW | 7,744 MW |

The model underestimated by 1,213 MW on average in that final-window comparison. This 30-day window overlaps data in an aggregate inspected during the audit, so it is not a pristine blind holdout. Further, a prior short experiment inspected dates 16–25 November, so these dates cannot be treated as new test data.

To get a genuinely newer check, the unchanged model was then evaluated on 26–29 November. Only 26 and 27 November had complete forecast vintages at the 18:00 cutoff: 28 and 29 November were unavailable. Across those **two** days (96 periods), the model MAE was 2,182 MW versus 1,825 MW for the 2-day baseline and 2,101 MW for the 7-day baseline. Model bias was −1,593 MW. Two days are not enough to estimate stable generalisation. This recent check was not used to tune the model.

A lower mean error than baselines over the year is useful evidence, not proof of a reliable production forecast; excluded periods, overlapping aggregate inspection, limited recent holdout, revisions and input definitions limit that conclusion. Forecast intervals in the dashboard remain indicative and uncalibrated. For a stronger next step: record forecast/outturn snapshots continuously, reserve a future multi-month holdout, include clock-change mappings, evaluate season/hour-specific errors and actual prediction-interval coverage, and compare with stronger baselines. Do not use the model for trading or dispatch decisions.

## Reproducibility

With project dependencies installed and internet access:

```bash
python scripts/year_backtest.py --start 2025-11-16 --end 2026-11-15
python scripts/recent_holdout.py
python -m unittest discover -s tests -v
```

The script reads local archived responses when available, otherwise fetches them. It preserves source records and logs skipped days. A different API response, missing historical version, or newly retrieved revision can affect results when rebuilding the archive.
