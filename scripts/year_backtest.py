"""Download timestamped Elexon inputs and audit a year-long ex-ante backtest.

Each daily archive contains raw responses (gzip JSON), query bounds and retrieval time.
Resumable; HTTP retries/backoff; maximum three concurrent days.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta, datetime, timezone
import gzip, json, os, sys, tempfile, time
from pathlib import Path
import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from grid_insight.forecast import forecast_inputs, cutoff_for_day, fit_model, predict

API='https://data.elexon.co.uk/bmrs/api/v1/datasets/'
ROOT=Path('data/year_audit')

def fetch(session, dataset, begin, end):
    p={'publishDateTimeFrom':begin.isoformat(),'publishDateTimeTo':end.isoformat(),'format':'json'}
    r=session.get(API+dataset,params=p,timeout=70);r.raise_for_status()
    payload=r.json()
    if not isinstance(payload,dict) or not isinstance(payload.get('data'),list):raise ValueError(f'{dataset}: unexpected response')
    return payload['data']

class ArchiveClient:
    def __init__(self, archives):self.archives=archives
    def _get(self,path,params):return pd.DataFrame(self.archives[path.rsplit('/',1)[-1]])

def acquire(day):
    path=ROOT/'raw'/f'{day}.json.gz'
    if path.exists():
        with gzip.open(path,'rt',encoding='utf-8') as f: archive=json.load(f)
        return day,archive
    session=requests.Session(); retries=Retry(total=5,backoff_factor=1,status_forcelist=[429,500,502,503,504],respect_retry_after_header=True)
    session.mount('https://',HTTPAdapter(max_retries=retries))
    cutoff=cutoff_for_day(day)
    # Capture all releases from the start of the local target day to 18:00 on
    # the following local day. The resulting snapshot is known by every model
    # training cutoff for targets at least two calendar days later.
    fuel_begin=pd.Timestamp(str(day),tz='Europe/London').tz_convert('UTC')
    fuel_end=cutoff_for_day(day+timedelta(days=2))
    archive={'date':str(day),'retrieved_utc':datetime.now(timezone.utc).isoformat(),
       'forecast_from':(cutoff-pd.Timedelta(hours=24)).isoformat(),'forecast_cutoff':cutoff.isoformat(),
       'fuel_from':fuel_begin.isoformat(),'fuel_cutoff':fuel_end.isoformat(),'records':{}}
    for ds in ['NDF','DGWS']:
        archive['records'][ds]=fetch(session,ds,cutoff-pd.Timedelta(hours=24),cutoff)
    archive['records']['FUELHH']=fetch(session,'FUELHH',fuel_begin,fuel_end)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp')
    with gzip.open(tmp,'wt',encoding='utf-8',compresslevel=6) as f:json.dump(archive,f,separators=(',',':'))
    os.replace(tmp,path)
    return day,archive

def fuel_snapshot(day,archive):
    raw=pd.DataFrame(archive['records']['FUELHH'])
    needed=['settlementDate','settlementPeriod','fuelType','generation','publishTime']
    if raw.empty or any(k not in raw for k in needed):raise ValueError('Missing FUELHH fields')
    raw['publishTime']=pd.to_datetime(raw.publishTime,utc=True,errors='coerce')
    raw=raw[(raw.settlementDate==str(day)) & raw.fuelType.isin(['CCGT','OCGT']) & (raw.publishTime<=pd.Timestamp(archive['fuel_cutoff']))].copy()
    raw['settlementPeriod']=pd.to_numeric(raw.settlementPeriod,errors='coerce')
    raw['generation']=pd.to_numeric(raw.generation,errors='coerce')
    if raw.empty or not np.isfinite(raw[['settlementPeriod','generation']].to_numpy()).all():raise ValueError('Invalid gas records')
    raw=raw.sort_values('publishTime').drop_duplicates(['settlementPeriod','fuelType'],keep='last')
    result=raw.groupby('settlementPeriod',as_index=False).agg(observed_gas_mw=('generation','sum'),gas_latest_publish=('publishTime','max'))
    return result.rename(columns={'settlementPeriod':'settlement_period'})

def process(day,archive):
    f=forecast_inputs(day,ArchiveClient(archive['records']))
    gas=fuel_snapshot(day,archive)
    joined=f.merge(gas,on='settlement_period',how='left',validate='one_to_one')
    if joined.observed_gas_mw.isna().any():raise ValueError(f'Gas snapshot incomplete: {joined.observed_gas_mw.isna().sum()} periods')
    joined['gas_snapshot_cutoff']=archive['fuel_cutoff']
    return joined

def run_model(frame, test_start, test_end):
    days=set(frame.settlement_date.unique());out=[];skips=[]
    for target in pd.date_range(test_start,test_end):
        d=target.date(); ds=str(d); train=[str(d-timedelta(days=k)) for k in range(8,1,-1)]
        if ds not in days or not set(train).issubset(days):
            skips.append({'date':ds,'reason':'missing target or required consecutive training day'});continue
        sample=frame[frame.settlement_date.isin(train)]
        test=frame[frame.settlement_date==ds].copy()
        # Strictly verify vintage timestamps before target's prediction cutoff.
        cutoff=cutoff_for_day(d)
        if (pd.to_datetime(sample.gas_latest_publish,utc=True)>cutoff).any():raise ValueError('Training outturn publication after cutoff')
        test['predicted_mw']=predict(fit_model(sample),test)
        failed=False
        for lag,name in [(2,'baseline_2d_mw'),(7,'baseline_7d_mw')]:
            prior=frame[frame.settlement_date==str(d-timedelta(days=lag))][['settlement_period','observed_gas_mw','gas_latest_publish']].copy()
            # Exclude DST mismatch rather than falsely match a different clock time.
            if len(prior)!=len(test) or set(prior.settlement_period)!=set(test.settlement_period):
                failed=True;break
            if (pd.to_datetime(prior.gas_latest_publish,utc=True)>cutoff).any():raise ValueError('Baseline outturn publication after cutoff')
            prior=prior.rename(columns={'observed_gas_mw':name}).drop(columns='gas_latest_publish')
            test=test.merge(prior,on='settlement_period',validate='one_to_one')
        if failed:skips.append({'date':ds,'reason':'daylight-saving baseline clock mismatch'});continue
        out.append(test)
    if not out:raise ValueError('No evaluable periods')
    return pd.concat(out,ignore_index=True),skips

def metrics(df):
    rows=[]
    for col in ['predicted_mw','baseline_2d_mw','baseline_7d_mw']:
        e=df[col]-df.observed_gas_mw
        rows.append({'model':col,'mae_mw':round(e.abs().mean(),2),'rmse_mw':round(np.sqrt((e**2).mean()),2),'bias_mw':round(e.mean(),2),'periods':len(e)})
    return rows

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--start',default='2025-11-23');parser.add_argument('--end',default='2026-11-22');parser.add_argument('--workers',type=int,default=3);args=parser.parse_args()
    start=date.fromisoformat(args.start);end=date.fromisoformat(args.end)
    if not 1<=args.workers<=3:raise ValueError('workers must be 1–3')
    all_days=[d.date() for d in pd.date_range(start,end)];frames=[];failures=[]
    ROOT.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending={pool.submit(acquire,d):d for d in all_days}
        for i,future in enumerate(as_completed(pending),1):
            day=pending[future]
            try:
                _,archive=future.result();frames.append(process(day,archive))
            except Exception as exc:failures.append({'date':str(day),'error':str(exc)[:400]})
            if i%20==0 or i==len(all_days):print(f'{i}/{len(all_days)} days checked; {len(failures)} unavailable',flush=True)
    if not frames:raise RuntimeError('No usable daily records')
    data=pd.concat(frames,ignore_index=True).sort_values(['settlement_date','settlement_period'])
    data.to_csv(ROOT/'daily_inputs.csv.gz',index=False,compression='gzip')
    holdout_start=end-timedelta(days=29)
    development,dev_skips=run_model(data,start+timedelta(days=8),holdout_start-timedelta(days=1))
    holdout,hold_skips=run_model(data,holdout_start,end)
    development.to_csv(ROOT/'development_predictions.csv.gz',index=False,compression='gzip')
    holdout.to_csv(ROOT/'holdout_predictions.csv.gz',index=False,compression='gzip')
    monthly=[]
    both=pd.concat([development.assign(split='development'),holdout.assign(split='holdout')],ignore_index=True)
    both['month']=both.settlement_date.str[:7]
    for (split,month),g in both.groupby(['split','month']):
        for item in metrics(g):monthly.append({'split':split,'month':month,**item})
    pd.DataFrame(monthly).to_csv(ROOT/'monthly_metrics.csv',index=False)
    summary={'start':str(start),'end':str(end),'holdout_start':str(holdout_start),'requested_days':len(all_days),'complete_days':len(frames),'failures':failures,'development_days':development.settlement_date.nunique(),'development':metrics(development),'development_skips':dev_skips,'holdout_days':holdout.settlement_date.nunique(),'holdout':metrics(holdout),'holdout_skips':hold_skips,'note':'Inputs selected as of preceding-day 18:00 UK; FUELHH outturn snapshot fixed at 18:00 UK on the day following settlement, available for training and scoring. No guarantee source exposes all prior revisions; inspect provenance.'}
    (ROOT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
