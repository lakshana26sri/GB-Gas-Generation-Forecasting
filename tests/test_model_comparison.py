import unittest
from datetime import timedelta
import numpy as np
import pandas as pd
from grid_insight.model_comparison import prepare_features,evaluate_walkforward,metrics

class ModelComparisonTests(unittest.TestCase):
    def setUp(self):
        records=[]
        for d in pd.date_range('2026-01-01',periods=35):
            for sp in range(1,49):
                records.append({'settlement_date':str(d.date()),'settlement_period':sp,'demand':20000+sp*40+d.day,
                    'wind':5000+sp*20,'solar':sp*10,'sin_time':np.sin(sp/48*2*np.pi),'cos_time':np.cos(sp/48*2*np.pi),
                    'observed_gas_mw':10000+sp*10+d.day,'gas_latest_publish':(d+pd.Timedelta(days=1,hours=18)).tz_localize('UTC').isoformat(),
                    'cutoff_utc':(d-pd.Timedelta(hours=6)).tz_localize('UTC').isoformat()})
        self.frame=pd.DataFrame(records)
    def test_lag_publication_rejected(self):
        self.frame.loc[self.frame.settlement_date=='2026-01-01','gas_latest_publish']='2099-01-01T00:00:00Z'
        with self.assertRaisesRegex(ValueError,'publication after cutoff'):prepare_features(self.frame)
    def test_missing_availability_rejected(self):
        self.frame.loc[self.frame.settlement_date=='2026-01-01','gas_latest_publish']=None
        with self.assertRaisesRegex(ValueError,'missing or invalid'):prepare_features(self.frame)
    def test_missing_forecast_cutoff_rejected(self):
        self.frame.loc[self.frame.settlement_date=='2026-01-01','cutoff_utc']=None
        with self.assertRaisesRegex(ValueError,'missing or invalid'):prepare_features(self.frame)
    def test_models_share_periods_and_metrics(self):
        data,_=prepare_features(self.frame);result,skips=evaluate_walkforward(data,'2026-01-30','2026-01-30')
        self.assertEqual(len(result),48)
        for name in ['residual_demand_baseline','ridge','gradient_boosting','two_day_persistence']:
            self.assertTrue(np.isfinite(result[name]).all())
            self.assertEqual(metrics(result,name)['periods'],48)
        exact=pd.DataFrame({'observed_gas_mw':[10.,20.], 'p':[11.,18.]})
        self.assertAlmostEqual(metrics(exact,'p')['wape_pct'],10.)

    def test_flexible_training_handles_gaps_and_preserves_cutoff(self):
        data,_=prepare_features(self.frame)
        # Remove two historical feature days while keeping the target intact.
        data=data[~data.settlement_date.isin(['2026-01-20','2026-01-21'])]
        with self.assertRaisesRegex(ValueError,'No eligible'):
            evaluate_walkforward(data,'2026-01-30','2026-01-30',train_days=14)
        result,_=evaluate_walkforward(data,'2026-01-30','2026-01-30',train_days=14,min_train_days=10)
        self.assertEqual(result.training_days_available.iloc[0],12)
        self.assertEqual(len(result),48)
        data.loc[data.settlement_date=='2026-01-25','gas_latest_publish']='2099-01-01T00:00:00Z'
        with self.assertRaisesRegex(ValueError,'Training target published after'):
            evaluate_walkforward(data,'2026-01-30','2026-01-30',train_days=14,min_train_days=10)

    def test_gas_lag_does_not_depend_on_forecast_availability(self):
        gas=self.frame[['settlement_date','settlement_period','observed_gas_mw','gas_latest_publish']].copy()
        missing=self.frame[self.frame.settlement_date!='2026-01-05']
        default,_=prepare_features(missing)
        separate,_=prepare_features(missing,gas_history=gas)
        self.assertNotIn('2026-01-12',set(default.settlement_date))
        self.assertIn('2026-01-12',set(separate.settlement_date))
