"""Reproduce the fixed 26–29 November 2026 newer holdout check."""
from datetime import date
import json
from pathlib import Path
import sys
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.year_backtest import acquire, process, run_model, metrics, ROOT

frames=[]
failures=[]
for timestamp in pd.date_range('2026-11-18','2026-11-29'):
    day=timestamp.date()
    try:
        _,archive=acquire(day)
        frames.append(process(day,archive))
    except Exception as exc:
        failures.append({'day':str(day),'reason':str(exc)})
if not frames:
    raise RuntimeError('No available records for recent holdout')
result,skips=run_model(pd.concat(frames,ignore_index=True),'2026-11-26','2026-11-29')
result.to_csv(ROOT/'untouched_recent_predictions.csv.gz',index=False,compression='gzip')
summary={'start':'2026-11-26','end':'2026-11-29','days':int(result.settlement_date.nunique()),
         'metrics':metrics(result),'skips':skips,'failures':failures}
(ROOT/'untouched_recent_summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
