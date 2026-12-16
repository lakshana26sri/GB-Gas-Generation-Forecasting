"""Capture timestamped Elexon publications; never overwrites earlier snapshots.

Run daily just after 18:00 Europe/London. A snapshot is evidence of a query,
not a model forecast: missing upstream records and query errors are recorded.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import gzip
import json
import os
import sys
import uuid

import pandas as pd
import requests
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grid_insight.forecast import cutoff_for_day, forecast_inputs
from scripts.year_backtest import fetch, ArchiveClient, fuel_snapshot

OUTPUT = Path('data/prospective_snapshots')
LONDON = ZoneInfo('Europe/London')


def plan(now):
    if now.tzinfo is None:
        raise ValueError('Time must have a timezone')
    now_utc = pd.Timestamp(now).tz_convert('UTC')
    local = now_utc.tz_convert(LONDON)
    target = local.date() + timedelta(days=1)
    cutoff = cutoff_for_day(target)
    end = min(now_utc, cutoff)
    # A capture is timely only after the cutoff, within a 30-minute grace period.
    timely = cutoff <= now_utc <= cutoff + pd.Timedelta(minutes=30)
    return target, cutoff, end, bool(timely)


def capture(now=None, session=None, output=OUTPUT):
    started = now or datetime.now(timezone.utc)
    target, cutoff, end, timely = plan(started)
    session = session or requests.Session()
    result = {'started_utc':pd.Timestamp(started).tz_convert('UTC').isoformat(),
              'target_date':str(target), 'target_cutoff_utc':cutoff.isoformat(),
              'query_end_utc':end.isoformat(), 'timely_cutoff_capture':timely,
              'description':'Raw query snapshots; no forecasts are trained or issued.',
              'queries':{}}
    for dataset in ('NDF','DGWS'):
        begin = cutoff - pd.Timedelta(hours=24)
        try:
            records = fetch(session,dataset,begin,end)
            result['queries'][dataset]={'from':begin.isoformat(),'to':end.isoformat(),
                                         'records':records,'error':None}
        except Exception as exc:
            result['queries'][dataset]={'from':begin.isoformat(),'to':end.isoformat(),
                                         'records':[],'error':str(exc)}
    # Capture the previous day as of 18:00 on the day following delivery.
    day = target - timedelta(days=2)
    gas_end = cutoff_for_day(day + timedelta(days=2))
    if pd.Timestamp(started).tz_convert('UTC') >= gas_end:
        gas_begin=pd.Timestamp(str(day),tz='Europe/London').tz_convert('UTC')
        try:
            records=fetch(session,'FUELHH',gas_begin,gas_end)
            result['queries']['FUELHH']={'date':str(day),'from':gas_begin.isoformat(),
                                         'to':gas_end.isoformat(),'records':records,'error':None}
        except Exception as exc:
            result['queries']['FUELHH']={'date':str(day),'from':gas_begin.isoformat(),
                                         'to':gas_end.isoformat(),'records':[],'error':str(exc)}
    result['completed_utc']=datetime.now(timezone.utc).isoformat()
    if timely and not any(v['error'] for v in result['queries'].values()):
        try:
            forecast_inputs(target, ArchiveClient({name:result['queries'][name]['records'] for name in ('NDF','DGWS')}))
        except Exception as exc:
            result['forecast_validation_error']=str(exc)
        if 'FUELHH' in result['queries']:
            try:
                gas=fuel_snapshot(day, {'records':{'FUELHH':result['queries']['FUELHH']['records']}, 'fuel_cutoff':gas_end.isoformat()})
                start=pd.Timestamp(str(day),tz='Europe/London').tz_convert('UTC')
                stop=pd.Timestamp(str(day+timedelta(days=1)),tz='Europe/London').tz_convert('UTC')
                expected=int((stop-start).total_seconds()/1800)
                if set(gas.settlement_period) != set(range(1,expected+1)):
                    raise ValueError(f'Incomplete gas snapshot: {len(gas)} of {expected} periods')
            except Exception as exc:
                result['gas_validation_error']=str(exc)
    output.mkdir(parents=True,exist_ok=True)
    path=output/f'{target}_{pd.Timestamp(started).strftime("%Y%m%dT%H%M%SZ")}_{uuid.uuid4().hex[:8]}.json.gz'
    with gzip.open(path,'xt',encoding='utf-8') as f:
        json.dump(result,f,separators=(',',':'))
    errors=[f'{name}: {entry["error"]}' for name,entry in result['queries'].items() if entry['error']]
    errors.extend(result[k] for k in ('forecast_validation_error','gas_validation_error') if k in result)
    print(json.dumps({'path':str(path),'target':str(target),'timely_cutoff_capture':timely,
                      'counts':{name:len(entry['records']) for name,entry in result['queries'].items()},
                      'errors':errors},indent=2))
    if errors: raise RuntimeError('; '.join(errors))
    return path


if __name__ == '__main__': capture()
