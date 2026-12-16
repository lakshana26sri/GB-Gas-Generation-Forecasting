"""Post-hoc sparse-training experiment; this is not an untouched evaluation."""
from pathlib import Path
import json
import sys
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from grid_insight.model_comparison import prepare_features, evaluate_walkforward, metrics

root=Path('data/new_holdout')
features,omissions=prepare_features(pd.read_csv(root/'input_snapshots.csv.gz'),
                                    gas_history=pd.read_csv(root/'gas_snapshots.csv.gz'))
result,skips=evaluate_walkforward(features,'2026-12-01','2026-12-14',train_days=14,min_train_days=7)
result.to_csv(root/'exploratory_7of14_predictions.csv.gz',index=False,compression='gzip')
methods=['residual_demand_baseline','ridge','gradient_boosting','two_day_persistence']
summary={'note':'Exploratory policy selected after inspecting this test window; not a fresh holdout.',
         'days':int(result.settlement_date.nunique()),'dates':sorted(result.settlement_date.unique().tolist()),
         'metrics':{m:metrics(result,m) for m in methods},'skips':skips,'feature_omissions':omissions}
(root/'exploratory_7of14_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
