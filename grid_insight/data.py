"""Elexon FUELHH ingestion, explicit provenance, offline deterministic demo.

Real mode never silently falls back to synthetic data.
"""
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = 'https://data.elexon.co.uk/bmrs/api/v1'

class ElexonError(RuntimeError):
    pass


def _records(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get('data'), list):
        return payload['data']
    raise ElexonError('Unexpected Elexon response shape; inspect the API documentation.')


def _col(frame, choices, description):
    lookup = {c.lower():c for c in frame.columns}
    for candidate in choices:
        if candidate.lower() in lookup:
            return lookup[candidate.lower()]
    raise ElexonError(f'Missing {description}. Available fields: {list(frame.columns)}')


def normalise_fuelhh(raw: pd.DataFrame) -> pd.DataFrame:
    """Normalise one row per fuel per settlement period, preserving signed flows."""
    if raw.empty:
        raise ElexonError('FUELHH returned no records for the selected dates.')
    fuel_col = _col(raw,['fuelType','fuel'], 'fuelType')
    gen_col = _col(raw,['generation','generationMW','quantity'], 'generation MW')
    date_col = next((c for c in raw if c.lower() == 'settlementdate'), None)
    period_col = next((c for c in raw if c.lower() == 'settlementperiod'), None)
    if date_col is not None and period_col is not None:
        settlement_date = pd.to_datetime(raw[date_col],errors='coerce').dt.strftime('%Y-%m-%d')
        settlement_period = pd.to_numeric(raw[period_col],errors='coerce')
    else:
        # Some generation/outturn responses provide UTC startTime rather than
        # explicit settlement keys. Derive GB settlement periods from the
        # ordered UTC half-hour starts, correctly spanning BST/GMT changes.
        start_col = _col(raw,['startTime'], 'startTime or settlement keys')
        times = pd.to_datetime(raw[start_col],utc=True,errors='coerce')
        local = times.dt.tz_convert('Europe/London')
        settlement_date = local.dt.strftime('%Y-%m-%d')
        lookup = pd.DataFrame({'day':settlement_date,'start':times}).dropna().drop_duplicates()
        lookup = lookup.sort_values(['day','start'])
        midnight = pd.to_datetime(lookup['day']).dt.tz_localize('Europe/London').dt.tz_convert('UTC')
        lookup['sp'] = ((lookup['start'] - midnight).dt.total_seconds() / 1800 + 1)
        key_to_sp = {(row.day,row.start):row.sp for row in lookup.itertuples()}
        settlement_period = pd.Series(
            [key_to_sp.get((d,t),np.nan) for d,t in zip(settlement_date,times)],
            index=raw.index,
        )
    out = pd.DataFrame({
        'settlement_date':settlement_date,
        'settlement_period':settlement_period,
        'fuel_type':raw[fuel_col].astype(str).str.upper().str.strip(),
        'generation_mw':pd.to_numeric(raw[gen_col],errors='coerce'),
    })
    if out.isna().any().any() or not np.isfinite(out['generation_mw']).all():
        raise ElexonError('Invalid or missing settlement keys or generation values.')
    if ((out['settlement_period'] < 1) | (out['settlement_period'] > 50) | (out['settlement_period'] % 1 != 0)).any():
        raise ElexonError('Invalid settlement period.')
    out['settlement_period']=out['settlement_period'].astype(int)
    if out.empty:
        raise ElexonError('All FUELHH rows were invalid after cleaning.')
    # Publication revisions can create duplicate records. Keep the latest if a
    # publication timestamp exists, otherwise require identical duplicates.
    key=['settlement_date','settlement_period','fuel_type']
    pub_col=next((c for c in ['publishTime','publishDateTime','publishedTime'] if c in raw),None)
    if pub_col is not None:
        out['publication_time']=pd.to_datetime(raw.loc[out.index,pub_col],utc=True,errors='coerce').to_numpy()
        out=out.sort_values('publication_time').drop_duplicates(key,keep='last')
        out=out.drop(columns='publication_time')
    elif out.duplicated(key).any():
        conflicting=(out.groupby(key)['generation_mw'].nunique()>1)
        if conflicting.any():
            raise ElexonError('Conflicting duplicate FUELHH records; cannot safely select a revision.')
        out=out.drop_duplicates(key)
    return out.sort_values(key).reset_index(drop=True)


def _fuel_group(fuel):
    ft=fuel.upper()
    if 'CCGT' in ft or 'OCGT' in ft: return 'gas'
    if 'WIND' in ft: return 'wind'
    if 'SOLAR' in ft: return 'solar'
    if 'NUCLEAR' in ft: return 'nuclear'
    if ft.startswith('INT') or 'INTERCONNECTOR' in ft: return 'imports'
    return 'other_non_gas'


def build_system_frame(normalised: pd.DataFrame) -> pd.DataFrame:
    """FUELHH-based supply proxy. Signed exports/flows remain signed.

    NOTE: baseline residual gas equals observed gas by accounting identity;
    this must NOT be advertised as independent forecast validation.
    """
    df=normalised.copy()
    df['group']=df['fuel_type'].map(_fuel_group)
    group=(df.pivot_table(index=['settlement_date','settlement_period'],columns='group',
                          values='generation_mw',aggfunc='sum',fill_value=0).reset_index())
    for c in ['gas','wind','solar','nuclear','imports','other_non_gas']:
        if c not in group: group[c]=0.
    group=group.rename(columns={k:f'{k}_mw' for k in ['wind','solar','nuclear','imports','other_non_gas']})
    group=group.rename(columns={'gas':'observed_gas_mw'})
    supply=['wind_mw','solar_mw','nuclear_mw','imports_mw','other_non_gas_mw','observed_gas_mw']
    group['demand_proxy_mw']=group[supply].sum(axis=1)
    group=group.sort_values(['settlement_date','settlement_period']).reset_index(drop=True)
    group['period_label']=group['settlement_date']+' SP'+group['settlement_period'].astype(str)
    group['source']='elexon_fuelhh'
    if (group['demand_proxy_mw']<0).any():
        raise ElexonError('Negative total operational supply proxy. Review signed fuel categories.')
    return group


def validate_coverage(raw, start, end):
    """Reject incomplete settlement days before calculating energy totals.

    This verifies time coverage, not completeness of every fuel category.
    """
    dates = pd.to_datetime(raw['settlement_date'], errors='coerce')
    if dates.isna().any():
        raise ElexonError('Invalid settlement date in data.')
    expected = set()
    for day in pd.date_range(start, end, freq='D'):
        midnight = day.tz_localize('Europe/London')
        next_midnight = (day + pd.Timedelta(days=1)).tz_localize('Europe/London')
        count = int((next_midnight.tz_convert('UTC') - midnight.tz_convert('UTC')).total_seconds() / 1800)
        expected.update((day.strftime('%Y-%m-%d'), p) for p in range(1, count + 1))
    actual = set(zip(dates.dt.strftime('%Y-%m-%d'), raw['settlement_period'].astype(int)))
    missing, extra = expected - actual, actual - expected
    if missing or extra:
        raise ElexonError(f'Incomplete or out-of-range settlement coverage: {len(missing)} missing, {len(extra)} unexpected periods. Refresh or choose another date range.')
    gas = raw[raw['fuel_type'].str.upper().isin(['CCGT', 'OCGT'])]
    gas_periods = set(zip(pd.to_datetime(gas['settlement_date']).dt.strftime('%Y-%m-%d'), gas['settlement_period'].astype(int)))
    if expected - gas_periods:
        raise ElexonError(f'Gas fuel records missing for {len(expected - gas_periods)} periods; refusing to treat missing records as zero.')


class ElexonClient:
    def __init__(self, session=None):
        if session is not None:
            self.session=session
        else:
            s=requests.Session()
            retry=Retry(total=3,backoff_factor=0.8,status_forcelist=[429,500,502,503,504])
            s.mount('https://',HTTPAdapter(max_retries=retry))
            self.session=s

    def _get(self,endpoint,params):
        try:
            response=self.session.get(BASE_URL+endpoint,params=params,timeout=45)
            response.raise_for_status()
            return pd.DataFrame(_records(response.json()))
        except (requests.RequestException,ValueError,ElexonError) as e:
            raise ElexonError(f'{endpoint}: {e}') from e

    def fuelhh(self,start_date:str,end_date:str) -> pd.DataFrame:
        """Retrieve the FUELHH dataset.

        API parameter contracts can change. If both fail, fail visibly.
        """
        failures=[]
        strategies=[('/datasets/FUELHH', {'settlementDateFrom':start_date,
                    'settlementDateTo':end_date, 'format':'json'})]
        for endpoint,params in strategies:
            try:
                raw=self._get(endpoint,params)
                return normalise_fuelhh(raw)
            except ElexonError as e:
                failures.append(str(e))
        raise ElexonError('Unable to retrieve FUELHH. '+' | '.join(failures))


def historical_data(start_date:str,end_date:str,cache_dir='data/cache',refresh=False,client=None):
    start=date.fromisoformat(start_date); end=date.fromisoformat(end_date)
    if end<start: raise ValueError('End date must be >= start date.')
    if (end-start).days>365: raise ValueError('Request at most 366 days; split longer windows.')
    cache=Path(cache_dir);cache.mkdir(parents=True,exist_ok=True)
    path=cache/f'fuelhh_{start}_{end}.csv'
    if path.exists() and not refresh:
        raw=pd.read_csv(path)
        validate_coverage(raw, start, end)
        result=build_system_frame(raw)
        result.attrs['retrieval']='cached Elexon FUELHH'
        return result
    client=client or ElexonClient()
    pieces=[]
    day=start
    # Chunk to reduce response size, avoid missing settlement dates.
    while day<=end:
        last=min(day+timedelta(days=6),end)
        pieces.append(client.fuelhh(day.isoformat(),last.isoformat()))
        day=last+timedelta(days=1)
    cleaned=pd.concat(pieces,ignore_index=True)
    cleaned=cleaned.drop_duplicates(['settlement_date','settlement_period','fuel_type'],keep='last')
    validate_coverage(cleaned, start, end)
    cleaned.to_csv(path,index=False)
    result=build_system_frame(cleaned)
    result.attrs['retrieval']='live Elexon FUELHH API'
    return result


def latest_data(days=2,client=None):
    """Fetch recent *completed* settlement dates; latest availability may lag."""
    if not 1<=days<=14: raise ValueError('days must be 1–14')
    end=date.today()-timedelta(days=1)
    start=end-timedelta(days=days-1)
    return historical_data(start.isoformat(),end.isoformat(),refresh=True,client=client)


def demo_data(days=14,seed=42):
    """Clearly synthetic half-hourly test data; no fabricated market observations."""
    if not 1<=days<=365: raise ValueError('days must be 1–365')
    rng=np.random.default_rng(seed)
    n=days*48
    i=np.arange(n)
    hour=(i%48)/2
    demand=28500+5000*np.sin((hour-7)*np.pi/12)**2 + 1700*np.sin(i*np.pi/(48*3)) + rng.normal(0,600,n)
    wind=np.clip(8000+5000*np.sin(i*np.pi/(48*2.7))+rng.normal(0,600,n),0,17000)
    solar=np.maximum(0,np.sin((hour-6)*np.pi/12))*2600
    nuclear=np.full(n,4600.)
    imports=1800+600*np.sin(i*np.pi/(48*1.3))
    other=2500+300*np.cos(i*np.pi/(48*2))
    gas=np.maximum(0,demand-wind-solar-nuclear-imports-other)
    demand=wind+solar+nuclear+imports+other+gas
    dates=pd.date_range('2026-09-01',periods=n,freq='30min')
    out=pd.DataFrame({
        'settlement_date':dates.strftime('%Y-%m-%d'),
        'settlement_period':(i%48)+1,
        'wind_mw':wind,'solar_mw':solar,'nuclear_mw':nuclear,
        'imports_mw':imports,'other_non_gas_mw':other,
        'observed_gas_mw':gas,'demand_proxy_mw':demand,
        'period_label':dates.strftime('%Y-%m-%d %H:%M'),
        'source':'synthetic_demo',
    })
    out.attrs['retrieval']='synthetic demonstration — not observed GB data'
    return out
