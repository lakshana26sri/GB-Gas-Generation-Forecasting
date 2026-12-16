# Exploratory blend of two models

I combined the residual-demand baseline and gradient-boosting predictions with equal weights. The blend was proposed **after inspecting all three samples**, including December; the results therefore do not demonstrate performance on an untouched period and must not be used to claim a validated improvement.

| Same-period sample | Gradient boosting MAE (MW) | Residual baseline MAE (MW) | Equal blend MAE (MW) | Two-day persistence MAE (MW) |
|---|---:|---:|---:|---:|
| Earlier retrospective sample, 266 days | 2,278 | 3,434 | 2,306 | 3,864 |
| Later retrospective sample, 42 days | 3,061 | 3,496 | 2,571 | 4,365 |
| December post-hoc sparse training, 10 days | 5,031 | 4,537 | 4,020 | 4,829 |

All methods within a row use the same settlement periods. The blend is slightly worse than boosting on the larger earlier sample, and lower on the later and December samples. The December models use the post-hoc seven-of-fourteen policy; the other rows use the previously explored ten-of-fourteen policy. These samples have different dates, and the improvement on inspected dates may not carry forward. No model was promoted for operational use. The blend is a candidate for a future, pre-specified prospective evaluation with frozen weights and logged predictions. Run `python scripts/explore_ensemble.py` after the December snapshots are available to reproduce the table.
