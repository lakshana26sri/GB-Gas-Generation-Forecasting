import unittest
import numpy as np
import pandas as pd
from grid_insight.forecast import cutoff_for_day, fit_model, predict, evaluate, score

class ForecastTests(unittest.TestCase):
    def data(self):
        rows=[]
        for day in pd.date_range('2026-01-01',periods=11):
            for sp in range(1,49):
                x=sp*100 + day.day*11
                rows.append({'settlement_date':day.strftime('%Y-%m-%d'),'settlement_period':sp,'demand':20000+x,'wind':5000+sp*12,'solar':sp*7,'sin_time':np.sin(sp/48*2*np.pi),'cos_time':np.cos(sp/48*2*np.pi),'observed_gas_mw':10000+x*.2})
        return pd.DataFrame(rows)
    def test_uk_cutoff_across_dst(self):
        self.assertEqual(str(cutoff_for_day('2026-07-02')), '2026-07-01 17:00:00+00:00')
        self.assertEqual(str(cutoff_for_day('2026-01-02')), '2026-01-01 18:00:00+00:00')
    def test_walk_forward_and_baseline(self):
        result=evaluate(self.data(),7,3)
        self.assertEqual(len(result),144)
        self.assertFalse(result.baseline_mw.isna().any())
        self.assertTrue(np.isfinite(result.predicted_mw).all())
        self.assertGreaterEqual(score(result)['mae_mw'],0)
    def test_training_rejects_missing(self):
        d=self.data().iloc[:48]
        with self.assertRaises(ValueError):fit_model(d)
    def test_predictions_nonnegative(self):
        d=self.data()
        self.assertTrue((predict(fit_model(d),d)>=0).all())
