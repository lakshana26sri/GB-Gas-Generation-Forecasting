"""Experimental day-ahead gas generation forecast, with publication-time controls.

The regression learns a relationship, not a physical energy balance. Input datasets
have different boundaries. Target outturn can be revised after initial publication.
"""
from datetime import date, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from .data import ElexonClient, ElexonError, historical_data

FEATURES = ['demand', 'wind', 'solar', 'sin_time', 'cos_time']


def cutoff_for_day(day):
    """18:00 Europe/London on the preceding day, same rule in every backtest."""
    previous = date.fromisoformat(str(day)) - timedelta(days=1)
    return pd.Timestamp(previous.isoformat() + ' 18:00', tz='Europe/London').tz_convert('UTC')


def forecast_inputs(day, client=None):
    """Latest publication per input/period by the preceding day's 18:00 cutoff."""
    day = date.fromisoformat(str(day))
    cutoff = cutoff_for_day(day)
    start = cutoff - pd.Timedelta(hours=24)
    client = client or ElexonClient()
    params = {'publishDateTimeFrom':start.isoformat(), 'publishDateTimeTo':cutoff.isoformat(), 'format':'json'}
    ndf = client._get('/datasets/NDF', params)
    dgws = client._get('/datasets/DGWS', params)
    for frame, fields in [(ndf, ['settlementDate','settlementPeriod','publishTime','demand','boundary']),
                          (dgws, ['settlementDate','settlementPeriod','publishTime','quantity','psrType'])]:
        if frame.empty or any(c not in frame for c in fields):
            raise ElexonError(f'Missing forecast data/fields for {day}.')
        frame['publishTime'] = pd.to_datetime(frame['publishTime'], utc=True, errors='coerce')
    ndf = ndf[(ndf.settlementDate == day.isoformat()) & (ndf.boundary == 'N') & (ndf.publishTime <= cutoff)].copy()
    dgws = dgws[(dgws.settlementDate == day.isoformat()) & (dgws.publishTime <= cutoff)].copy()
    # Day-ahead DGWS contains a separate series for solar, onshore and offshore wind.
    dgws = dgws[dgws.psrType.isin(['Solar','Wind Onshore','Wind Offshore'])]
    ndf = ndf.sort_values('publishTime').drop_duplicates('settlementPeriod', keep='last')
    dgws = dgws.sort_values('publishTime').drop_duplicates(['settlementPeriod','psrType'], keep='last')
    if ndf.empty or dgws.empty:
        raise ElexonError(f'Forecasts not available by {cutoff.isoformat()} for {day}.')
    ndf['demand'] = pd.to_numeric(ndf['demand'], errors='coerce')
    dgws['quantity'] = pd.to_numeric(dgws['quantity'], errors='coerce')
    pivot = dgws.pivot(index='settlementPeriod', columns='psrType', values='quantity')
    required = ['Solar','Wind Onshore','Wind Offshore']
    if any(x not in pivot for x in required):
        raise ElexonError(f'Incomplete renewable forecast categories for {day}.')
    pivot['wind'] = pivot['Wind Onshore'] + pivot['Wind Offshore']
    pivot['solar'] = pivot['Solar']
    merged = ndf.set_index('settlementPeriod')[['demand']].join(pivot[['wind','solar']], how='inner').sort_index()
    midnight = pd.Timestamp(day.isoformat(), tz='Europe/London').tz_convert('UTC')
    next_midnight = pd.Timestamp((day+timedelta(days=1)).isoformat(), tz='Europe/London').tz_convert('UTC')
    count = int((next_midnight-midnight).total_seconds()/1800)
    if list(merged.index) != list(range(1,count+1)) or not np.isfinite(merged.to_numpy()).all():
        raise ElexonError(f'Incomplete half-hour forecast for {day}; expected {count} periods.')
    # Time of day accounts for daily demand/gas patterns; using settlement period
    # on clock-change days is an approximation, explicitly retained in the data.
    angle = 2*np.pi*(merged.index.to_numpy()-1)/count
    merged['sin_time'], merged['cos_time'] = np.sin(angle), np.cos(angle)
    merged['settlement_date'] = day.isoformat()
    merged['cutoff_utc'] = cutoff.isoformat()
    return merged.reset_index().rename(columns={'settlementPeriod':'settlement_period'})


def fit_model(train):
    """Ridge regression with standardized predictors and an unpenalized intercept."""
    X = train[FEATURES].to_numpy(dtype=float)
    y = train['observed_gas_mw'].to_numpy(dtype=float)
    if len(y) < 144 or not np.isfinite(X).all() or not np.isfinite(y).all():
        raise ValueError('At least three complete days of valid training data required.')
    mean, scale = X.mean(axis=0), X.std(axis=0)
    scale[scale < 1e-10] = 1
    Z = np.column_stack([np.ones(len(X)), (X-mean)/scale])
    penalty = np.diag([0]+[10]*len(FEATURES))
    coef = np.linalg.solve(Z.T@Z+penalty, Z.T@y)
    return mean, scale, coef


def predict(model, features):
    mean, scale, coef = model
    X = features[FEATURES].to_numpy(dtype=float)
    return np.maximum(0, np.column_stack([np.ones(len(X)), (X-mean)/scale])@coef)


def score(frame):
    diff = frame.predicted_mw-frame.observed_gas_mw
    return {'mae_mw':float(diff.abs().mean()), 'rmse_mw':float(np.sqrt((diff**2).mean())),
            'bias_mw':float(diff.mean()), 'periods':len(frame)}


def evaluate(frame, train_days=7, test_days=3):
    """Walk forward by day; each day trains only on earlier complete days.

    Forecast vintages are fixed at 18:00 previous day. Outturns are latest revisions,
    not archived as-published vintages, so operational real-time performance may differ.
    """
    days = sorted(frame.settlement_date.unique())
    if len(days) < train_days+test_days+1:
        raise ValueError('Not enough complete days for rolling evaluation.')
    output=[]
    for i in range(len(days)-test_days, len(days)):
        train = frame[frame.settlement_date.isin(days[i-train_days-1:i-1])]
        test = frame[frame.settlement_date == days[i]].copy()
        test['predicted_mw'] = predict(fit_model(train),test)
        # Same-period gas outturn from seven days earlier, available before cutoff.
        prior_day = (date.fromisoformat(days[i])-timedelta(days=7)).isoformat()
        prior = frame[frame.settlement_date == prior_day][['settlement_period','observed_gas_mw']].rename(columns={'observed_gas_mw':'baseline_mw'})
        test = test.merge(prior,on='settlement_period',how='left')
        recent_day = (date.fromisoformat(days[i])-timedelta(days=2)).isoformat()
        recent = frame[frame.settlement_date == recent_day][['settlement_period','observed_gas_mw']].rename(columns={'observed_gas_mw':'two_day_baseline_mw'})
        test = test.merge(recent,on='settlement_period',how='left')
        output.append(test)
    result=pd.concat(output,ignore_index=True)
    if result[['baseline_mw','two_day_baseline_mw']].isna().any().any():
        raise ValueError('Baseline not available for all periods; clock-change days need special handling.')
    return result


def load_training(start, end, client=None, cache_dir='/tmp/grid_insight_cache'):
    """Load actual gas and forecasts selected using an ex-ante cutoff."""
    client=client or ElexonClient()
    actual=historical_data(str(start),str(end),cache_dir=cache_dir,client=client)
    pieces=[]
    for day in pd.date_range(start,end):
        f=forecast_inputs(day.date(),client)
        actual_day=actual[actual.settlement_date == day.strftime('%Y-%m-%d')][['settlement_period','observed_gas_mw']]
        joined=f.merge(actual_day,on='settlement_period',validate='one_to_one')
        if len(joined)!=len(f): raise ElexonError(f'Missing outturn for {day.date()}.')
        pieces.append(joined)
    return pd.concat(pieces,ignore_index=True)
