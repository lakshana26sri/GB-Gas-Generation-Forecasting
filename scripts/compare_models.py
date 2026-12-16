"""Run fixed research models over same dates; no model tuning or blind claims."""
from pathlib import Path
import sys,json
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from grid_insight.model_comparison import prepare_features,evaluate_walkforward,metrics

root=Path('data/year_audit')
data=pd.read_csv(root/'daily_inputs.csv.gz')
features,omissions=prepare_features(data)
start,end='2026-01-01','2026-11-15'
result,skipped=evaluate_walkforward(features,start,end)
result.to_csv(root/'model_comparison_predictions.csv.gz',index=False,compression='gzip')
methods=['residual_demand_baseline','ridge','gradient_boosting','two_day_persistence']
summary=[]
for label,group in result.groupby('split'):
    for model in methods:summary.append({'split':label,'method':model,**metrics(group,model),'days':group.settlement_date.nunique()})
out=pd.DataFrame(summary);out.to_csv(root/'model_comparison_summary.csv',index=False)
coverage={'requested_start':start,'requested_end':end,'requested_days':len(pd.date_range(start,end)),
          'days_scored':int(result.settlement_date.nunique()),'days_skipped':len(skipped),
          'coverage_percent':100*result.settlement_date.nunique()/len(pd.date_range(start,end)),
          'feature_omissions':omissions,'skipped':skipped,
          'availability_features':'Not included: no point-in-time unit availability data verified.',
          'warning':'Previously inspected retrospective periods; not a fresh blind test. Fixed-vintage gas outcomes; source may omit revisions.'}
(root/'model_comparison_coverage.json').write_text(json.dumps(coverage,indent=2))
print(out.round(2).to_string(index=False));print('coverage',round(coverage['coverage_percent'],1),'percent',flush=True)
