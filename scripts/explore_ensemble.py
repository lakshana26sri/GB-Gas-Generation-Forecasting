"""Post-hoc 50/50 blend: previously inspected data, not model selection proof."""
from pathlib import Path
import pandas as pd

ROOT=Path('data')
METHODS=['residual_demand_baseline','gradient_boosting','two_day_persistence']


def main():
    archived=pd.read_csv(ROOT/'year_audit/coverage_flexible_predictions.csv.gz')
    recent=pd.read_csv(ROOT/'new_holdout/exploratory_7of14_predictions.csv.gz')
    groups=[('Earlier: 266 days',archived[archived.split=='earlier']),
            ('Later: 42 days',archived[archived.split=='later_comparison']),
            ('December: 10 days',recent)]
    rows=[]
    for label,frame in groups:
        outputs={m:frame[m] for m in METHODS}
        outputs['equal_weight_blend']=(frame.residual_demand_baseline+frame.gradient_boosting)/2
        for method,pred in outputs.items():
            err=pred-frame.observed_gas_mw
            rows.append({'sample':label,'method':method,'days':frame.settlement_date.nunique(),
                         'periods':len(frame),'mae_mw':err.abs().mean(),'bias_mw':err.mean()})
    out=pd.DataFrame(rows)
    out.to_csv(ROOT/'new_holdout/exploratory_ensemble.csv',index=False)
    print(out.round(2).to_string(index=False))


if __name__=='__main__':main()
