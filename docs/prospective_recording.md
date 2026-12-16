# Prospective snapshot collection

`scripts/record_snapshots.py` records timestamped raw Elexon NDF and DGWS query responses for tomorrow's target day up to the previous day's 18:00 London cutoff, plus the prior day's FUELHH query up to its next-day 18:00 snapshot cutoff. Files are immutable gzip JSONs in `data/prospective_snapshots/` and include query bounds, times, source records and errors. They are excluded from Git; preserve them separately when backing up.

Run from the repository root after 18:00 UK time, ideally 18:05:

```bash
python scripts/record_snapshots.py
```

A run within 30 minutes after cutoff is labelled timely. Earlier or later runs are labelled accordingly, not silently represented as timely captures. A timely run validates that the forecast categories and gas periods are complete; errors are saved and the script exits unsuccessfully. A successful query cannot prove that the API retained every earlier revision or that every fuel category is complete. Schedule timing, device availability and network access can all interrupt collection, and late re-queries do not replace a missed real-time snapshot. Raw observations are collected; this script does **not** issue or save model forecasts. A separate prediction-logging workflow is needed for a genuinely prospective model evaluation.

The first early capture on 16 December 2026 was a connectivity test, not a cutoff-time snapshot. Until enough future days are collected and predictions are logged before outcomes, no prospective performance claim is warranted.
