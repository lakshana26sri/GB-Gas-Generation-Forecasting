"""Describe errors in the saved retrospective predictions; no model fitting."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
METHODS = ['ridge', 'gradient_boosting', 'two_day_persistence']


def summarise(frame, group_column):
    rows = []
    for label, group in frame.groupby(group_column, sort=True):
        for method in METHODS:
            error = group[method] - group.observed_gas_mw
            denominator = group.observed_gas_mw.abs().sum()
            rows.append({group_column: label, 'method': method, 'periods': len(group),
                         'days': group.settlement_date.nunique(),
                         'mae_mw': error.abs().mean(), 'bias_mw': error.mean(),
                         'wape_pct': 100 * error.abs().sum() / denominator if denominator else float('nan')})
    return pd.DataFrame(rows)


def main():
    folder = ROOT / 'data/year_audit'
    data = pd.read_csv(folder / 'coverage_flexible_predictions.csv.gz')
    data['month'] = pd.to_datetime(data.settlement_date).dt.strftime('%Y-%m')
    for column in ['month', 'settlement_period']:
        result = summarise(data, column)
        result.to_csv(folder / f'error_by_{column}.csv', index=False)
    print('Wrote retrospective error diagnostics for', data.settlement_date.nunique(), 'days')


if __name__ == '__main__':
    main()
