"""Compare strict 14/14 vs minimum 10/14 complete day training policies.

Gas lag availability is evaluated independently of whether that lag date had a
complete renewable forecast, using the archived FUELHH data. Both policies use
the same features, model settings and cutoff; missing lags still exclude a day.
"""
import gzip,json,sys
from datetime import date
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.year_backtest import fuel_snapshot,ROOT
from grid_insight.model_comparison import prepare_features,evaluate_walkforward,metrics

START='2026-01-01';END='2026-11-15'
rows=[];gas_failures=[]
for path in sorted((ROOT/'raw').glob('*.json.gz')):
    try:
        with gzip.open(path,'rt') as f:a=json.load(f)
        d=date.fromisoformat(a['date']);v=fuel_snapshot(d,a);v['settlement_date']=str(d)
        rows.append(v)
    except Exception as e:gas_failures.append({'file':path.name,'error':str(e)})
gas=pd.concat(rows,ignore_index=True)
frame=pd.read_csv(ROOT/'daily_inputs.csv.gz')
features,omissions=prepare_features(frame,gas_history=gas)
strict,strict_skips=evaluate_walkforward(features,START,END,train_days=14,min_train_days=14)
flex,flex_skips=evaluate_walkforward(features,START,END,train_days=14,min_train_days=10)
key=['settlement_date','settlement_period']; matched=flex.merge(strict[key],on=key,how='inner',validate='one_to_one')
methods=['residual_demand_baseline','ridge','gradient_boosting','two_day_persistence']
results=[]
for period in ['all','earlier','later_comparison']:
    for policy,df in [('strict',strict),('flex',flex),('strict_matched',strict.merge(matched[key],on=key,validate='one_to_one')),('flex_matched',matched)]:
        sub=df if period=='all' else df[df['split']==period]
        if sub.empty:continue
        for method in methods:results.append({'period':period,'policy':policy,'method':method,**metrics(sub,method),'days':sub.settlement_date.nunique()})
summary=pd.DataFrame(results);summary.to_csv(ROOT/'coverage_study_metrics.csv',index=False)
strict.to_csv(ROOT/'coverage_strict_predictions.csv.gz',index=False,compression='gzip')
flex.to_csv(ROOT/'coverage_flexible_predictions.csv.gz',index=False,compression='gzip')
total=len(pd.date_range(START,END)); report={'start':START,'end':END,'requested_days':total,'gas_source_days':gas.settlement_date.nunique(),
 'feature_eligible_days':features.settlement_date.nunique(),'feature_omissions':omissions,
 'strict_scored_days':strict.settlement_date.nunique(),'flex_scored_days':flex.settlement_date.nunique(),
 'strict_coverage_pct':100*strict.settlement_date.nunique()/total,'flex_coverage_pct':100*flex.settlement_date.nunique()/total,
 'strict_skips':strict_skips,'flex_skips':flex_skips,'gas_failures':gas_failures,
 'policy':'No lag fallback or imputation; only complete days, min 10 of previous 14 from target-15 to target-2. Same clock-change exclusion and published-by-cutoff guard.',
 'warning':'Retrospective previously inspected data, not an untouched holdout. API may not preserve every historical revision.'}
(ROOT/'coverage_study.json').write_text(json.dumps(report,indent=2))
print('gas days',gas.settlement_date.nunique(),'feature days',features.settlement_date.nunique())
print('coverage strict/flexible',round(report['strict_coverage_pct'],1),round(report['flex_coverage_pct'],1))
print(summary[(summary.period=='all') & (summary.method.isin(['ridge','gradient_boosting']))].round(2).to_string(index=False))
