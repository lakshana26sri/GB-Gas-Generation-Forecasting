"""Point-in-time feature preparation and comparable day-ahead gas models.

The residual-demand baseline is calibrated from historical residual/gas differences;
it is not a complete physical balance because the source definitions differ.
"""
from datetime import date, timedelta
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from .forecast import cutoff_for_day

FEATURES = ['demand','wind','solar','residual_demand','gas_lag_2d','gas_lag_7d',
            'sin_time','cos_time','weekday_sin','weekday_cos']

def _checked_timestamps(values, cutoff, description):
    """Fail closed when availability cannot be established."""
    timestamps = pd.to_datetime(values, utc=True, errors='coerce')
    if timestamps.isna().any():
        raise ValueError(f'{description} missing or invalid')
    if (timestamps > cutoff).any():
        raise ValueError(f'{description} after cutoff')

def prepare_features(frame, gas_history=None):
    """Join only archived day-2/day-7 gas snapshots known by each row's cutoff.

    Clock-change days and mismatched lag periods are skipped, not position-shifted.
    No unavailable plant-availability data is fabricated.
    """
    frame=frame.copy().sort_values(['settlement_date','settlement_period'])
    groups={k:v.copy() for k,v in frame.groupby('settlement_date')}
    gas_groups = groups if gas_history is None else {k:v.copy() for k,v in gas_history.groupby('settlement_date')}
    output=[]; omissions=[]
    for day,current in groups.items():
        d=date.fromisoformat(day); cutoff=cutoff_for_day(d)
        _checked_timestamps(current.cutoff_utc, cutoff, 'Forecast publication')
        # Equal-length ordinary days only; same-number periods on a DST day do
        # not necessarily correspond to the same local clock time.
        if len(current)!=48:
            omissions.append({'date':day,'reason':'clock-change target day'});continue
        x=current.copy(); complete=True
        for lag in (2,7):
            lag_day=str(d-timedelta(days=lag)); past=gas_groups.get(lag_day)
            if past is None or len(past)!=48 or set(past.settlement_period)!=set(x.settlement_period):
                omissions.append({'date':day,'reason':f'lag {lag} unavailable or clock-change mismatch'});complete=False;break
            _checked_timestamps(past.gas_latest_publish, cutoff, 'Lagged gas publication')
            x=x.merge(past[['settlement_period','observed_gas_mw']].rename(columns={'observed_gas_mw':f'gas_lag_{lag}d'}),on='settlement_period',validate='one_to_one')
        if not complete:continue
        x['residual_demand']=x.demand-x.wind-x.solar
        x['weekday_sin']=np.sin(2*np.pi*d.weekday()/7)
        x['weekday_cos']=np.cos(2*np.pi*d.weekday()/7)
        if not np.isfinite(x[FEATURES+['observed_gas_mw']].to_numpy(dtype=float)).all():
            omissions.append({'date':day,'reason':'non-finite input'});continue
        output.append(x)
    if not output:raise ValueError('No complete feature days')
    return pd.concat(output,ignore_index=True), omissions

def evaluate_walkforward(frame,start,end,train_days=14,min_train_days=None):
    """Compare fixed models on exactly the same periods, with strict day gaps."""
    if min_train_days is None: min_train_days=train_days
    if not 3 <= min_train_days <= train_days: raise ValueError('min_train_days must be between 3 and train_days')
    days={k:v for k,v in frame.groupby('settlement_date')}; results=[]; skipped=[]
    for ts in pd.date_range(start,end):
        day=ts.date(); key=str(day)
        training_days=[str(day-timedelta(days=k)) for k in range(train_days+1,1,-1)]
        available=[k for k in training_days if k in days]
        if key not in days:
            skipped.append({'date':key,'reason':'target features or outturn unavailable'});continue
        if len(available)<min_train_days:
            skipped.append({'date':key,'reason':'insufficient complete training days'});continue
        test=days[key];train=pd.concat([days[k] for k in available],ignore_index=True)
        cutoff=cutoff_for_day(day)
        _checked_timestamps(train.gas_latest_publish, cutoff, 'Training target published')
        X=train[FEATURES]; y=train.observed_gas_mw; xt=test[FEATURES]
        # Median estimate for generation/flows not represented by wind or solar.
        # Fitted on training days only; negative gas requirement clipped to zero.
        offset=float(np.median(train.residual_demand-y))
        outputs={'residual_demand_baseline':np.maximum(0,test.residual_demand.to_numpy()-offset),
                 'ridge':np.maximum(0,make_pipeline(StandardScaler(),Ridge(alpha=10)).fit(X,y).predict(xt)),
                 'gradient_boosting':np.maximum(0,HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=7,learning_rate=.05,l2_regularization=10,min_samples_leaf=30,early_stopping=False,random_state=42).fit(X,y).predict(xt)),
                 'two_day_persistence':test.gas_lag_2d.to_numpy()}
        common=test[['settlement_date','settlement_period','observed_gas_mw']].copy()
        common['split']='earlier' if key<'2026-10-01' else 'later_comparison'
        common['training_days_available']=len(available)
        for method,pred in outputs.items():common[method]=pred
        results.append(common)
    if not results:raise ValueError('No eligible evaluation days')
    return pd.concat(results,ignore_index=True),skipped

def metrics(rows,prediction):
    error=rows[prediction]-rows.observed_gas_mw
    denom=rows.observed_gas_mw.abs().sum()
    return {'mae_mw':float(error.abs().mean()),'rmse_mw':float(np.sqrt((error**2).mean())),
            'wape_pct':float(100*error.abs().sum()/denom) if denom else float('nan'),
            'bias_mw':float(error.mean()),'periods':len(rows)}
