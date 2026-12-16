"""Compare fixed training windows on exactly the same dated observations.

The date split is chronological, but neither partition should be called blind:
parts of these data have already been inspected in prior work.
"""
from pathlib import Path
from datetime import date,timedelta
import json,sys
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from grid_insight.forecast import cutoff_for_day,fit_model,predict

WINDOWS=(7,14,28)

def compare(frame,start='2026-02-01',end='2026-11-15',split='2026-09-01'):
    by_day={d:g.copy() for d,g in frame.groupby('settlement_date')}
    records=[]; skipped=[]
    for ts in pd.date_range(start,end):
        d=ts.date(); key=str(d); required=[str(d-timedelta(days=k)) for k in range(max(WINDOWS)+1,1,-1)]
        if key not in by_day or not all(k in by_day for k in required):
            skipped.append({'date':key,'reason':'missing data in common 28-day training window'});continue
        test=by_day[key].copy(); cutoff=cutoff_for_day(d)
        targets={}
        for lag,name in [(2,'two_day'),(7,'one_week')]:
            past=by_day[str(d-timedelta(days=lag))]
            if len(past)!=len(test) or set(past.settlement_period)!=set(test.settlement_period):break
            if (pd.to_datetime(past.gas_latest_publish,utc=True)>cutoff).any():raise ValueError('Baseline publication after cutoff')
            targets[name]=past.set_index('settlement_period').loc[test.settlement_period,'observed_gas_mw'].to_numpy()
        if len(targets)!=2:
            skipped.append({'date':key,'reason':'daylight-saving baseline mismatch'});continue
        predictions={**targets}
        for n in WINDOWS:
            train=pd.concat([by_day[str(d-timedelta(days=k))] for k in range(n+1,1,-1)],ignore_index=True)
            if (pd.to_datetime(train.gas_latest_publish,utc=True)>cutoff).any():raise ValueError('Training publication after cutoff')
            if (pd.to_datetime(train.cutoff_utc,utc=True)>cutoff).any():raise ValueError('Forecast publication cutoff after target cutoff')
            predictions[str(n)+'_day']=predict(fit_model(train),test)
        for name,pred in predictions.items():
            err=np.asarray(pred)-test.observed_gas_mw.to_numpy()
            records.append({'date':key,'split':'earlier' if key<split else 'later', 'month':key[:7], 'method':name,'absolute_error_sum':float(np.abs(err).sum()),'square_error_sum':float((err**2).sum()),'error_sum':float(err.sum()),'periods':len(err)})
    if not records:raise ValueError('No common evaluable periods for requested windows')
    return pd.DataFrame(records),skipped

def summarise(df,by):
    out=df.groupby(by,as_index=False)[['absolute_error_sum','square_error_sum','error_sum','periods']].sum()
    out['mae_mw']=out.absolute_error_sum/out.periods
    out['rmse_mw']=np.sqrt(out.square_error_sum/out.periods)
    out['bias_mw']=out.error_sum/out.periods
    return out.drop(columns=['absolute_error_sum','square_error_sum','error_sum'])

if __name__=='__main__':
    root=Path('data/year_audit');frame=pd.read_csv(root/'daily_inputs.csv.gz');daily,skips=compare(frame)
    daily.to_csv(root/'training_windows_daily.csv',index=False)
    summary=summarise(daily,['split','method']);summary.to_csv(root/'training_windows_summary.csv',index=False)
    monthly=summarise(daily,['month','method']);monthly.to_csv(root/'training_windows_monthly.csv',index=False)
    (root/'training_windows_skips.json').write_text(json.dumps(skips,indent=2))
    print(summary.round(1).to_string(index=False));print('evaluable dates',daily.date.nunique(),'skipped',len(skips))
