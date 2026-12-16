"""Pre-specified fresh comparison; writes separate outputs, never changes old audit."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import json
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import year_backtest as audit
from grid_insight.model_comparison import prepare_features, evaluate_walkforward, metrics

ROOT = Path('data/new_holdout')
audit.ROOT = ROOT
START, END = '2026-12-01', '2026-12-14'

def main():
    days = pd.date_range('2026-11-09', END)
    frames, gas_frames, failures = [], [], []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures={pool.submit(audit.acquire, timestamp.date()):timestamp.date() for timestamp in days}
        for i, future in enumerate(as_completed(futures), 1):
            day=futures[future]
            try:
                _, archive = future.result()
                try:
                    gas=audit.fuel_snapshot(day, archive)
                    gas['settlement_date']=str(day)
                    gas_frames.append(gas)
                except Exception as e:
                    failures.append({'date':str(day),'input':'gas','reason':str(e)})
                try:
                    frames.append(audit.process(day, archive))
                except Exception as e:
                    failures.append({'date':str(day),'input':'forecast','reason':str(e)})
            except Exception as e:
                failures.append({'date':str(day),'input':'acquisition','reason':str(e)})
            if i % 10 == 0 or i == len(days): print(f'Checked {i}/{len(days)} days',flush=True)
    data=pd.concat(frames,ignore_index=True)
    gas=pd.concat(gas_frames,ignore_index=True)
    data.to_csv(ROOT/'input_snapshots.csv.gz',index=False,compression='gzip')
    gas.to_csv(ROOT/'gas_snapshots.csv.gz',index=False,compression='gzip')
    features,omissions=prepare_features(data,gas_history=gas)
    results={}
    for label, minimum in [('strict_14',14),('flexible_10',10)]:
        try:
            pred, skips=evaluate_walkforward(features,START,END,train_days=14,min_train_days=minimum)
            pred.to_csv(ROOT/f'{label}_predictions.csv.gz',index=False,compression='gzip')
            methods=['residual_demand_baseline','ridge','gradient_boosting','two_day_persistence']
            results[label]={'days':int(pred.settlement_date.nunique()),'dates':sorted(pred.settlement_date.unique().tolist()),
                            'metrics':{m:metrics(pred,m) for m in methods},'skips':skips}
        except ValueError as e: results[label]={'days':0,'error':str(e)}
    try:
        pred, skips=audit.run_model(data,START,END)
        pred.to_csv(ROOT/'seven_day_predictions.csv.gz',index=False,compression='gzip')
        results['seven_day_original']={'days':int(pred.settlement_date.nunique()),
            'dates':sorted(pred.settlement_date.unique().tolist()),'metrics':audit.metrics(pred),'skips':skips}
    except ValueError as e: results['seven_day_original']={'days':0,'error':str(e)}
    payload={'start':START,'end':END,'requested_days':len(pd.date_range(START,END)),
             'results':results,'input_failures':failures,'feature_omissions':omissions,
             'note':'Recent data reconstructed retrospectively from available vintages, not a prospective logged forecast. Samples differ between policies. Forecast cutoff 18:00 UK previous day; outturn fixed to following-day 18:00 UK. No guarantee all historical revisions are retained.'}
    (ROOT/'summary.json').write_text(json.dumps(payload,indent=2)+'\n')
    print(json.dumps(payload,indent=2),flush=True)

if __name__=='__main__':main()
