"""Plot archived retrospective comparisons without fitting models."""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd

root = Path(__file__).resolve().parents[1]
monthly = pd.read_csv(root/'data/year_audit/error_by_month.csv')
comparison = pd.read_csv(root/'data/year_audit/model_comparison_summary.csv')
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False,
                     'axes.spines.right': False, 'axes.titleweight': 'bold'})
fig, axes = plt.subplots(1, 2, figsize=(12, 5.3), layout='constrained')
fig.suptitle('Where the gas-generation forecast struggles', fontsize=16, fontweight='bold', x=.02, ha='left')
gb = monthly[monthly.method == 'gradient_boosting']
axes[0].plot(gb.month, gb.mae_mw, color='#268981', linewidth=2.5, marker='o', markersize=4)
axes[0].set_title('Gradient boosting: MAE by month', loc='left')
axes[0].set_ylabel('MAE (MW)')
axes[0].tick_params(axis='x', labelrotation=55)
axes[0].grid(axis='y', alpha=.16)
methods = ['ridge','gradient_boosting','two_day_persistence']
labels = ['Ridge', 'Gradient\nboosting', '2-day\npersistence']
for i, split in enumerate(['earlier','later_comparison']):
    rows = comparison[comparison.split == split].set_index('method').loc[methods]
    x = [n + (i-.5)*.35 for n in range(3)]
    bars = axes[1].bar(x, rows.mae_mw, width=.35, color=['#203c55','#e7a84b'][i], label=['Earlier: 163 days','Later: 16 days'][i])
    axes[1].bar_label(bars, labels=[f'{v:,.0f}' for v in rows.mae_mw], padding=3, fontsize=8)
axes[1].set_xticks(range(3), labels)
axes[1].set_ylabel('MAE (MW)')
axes[1].set_title('Same-period model comparison', loc='left')
axes[1].set_ylim(0, 5400)
axes[1].legend(frameon=False, fontsize=9)
axes[1].grid(axis='y', alpha=.16)
axes[1].set_axisbelow(True)
fig.text(.02, -.06, 'Both charts are retrospective, previously inspected research. Left: flexible-coverage sample (different days per month).\nRight: strict-policy sample on identical periods within each split. The later 16 days are not an untouched holdout.', fontsize=9, color='#52616c')
(root/'figures').mkdir(exist_ok=True)
fig.savefig(root/'figures/forecast_evaluation.png', dpi=180, bbox_inches='tight', facecolor='white')
