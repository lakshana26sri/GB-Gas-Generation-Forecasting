import unittest
from datetime import timedelta
import numpy as np
import pandas as pd
from scripts.compare_windows import compare

class WindowComparisonTests(unittest.TestCase):
    def test_same_periods_and_cutoff(self):
        records=[]
        for day in pd.date_range('2026-01-01',periods=65):
            for sp in range(1,49):
                records.append({'settlement_date':str(day.date()),'settlement_period':sp,
                    'demand':20000+sp,'wind':3000+sp,'solar':sp,'sin_time':np.sin(sp),'cos_time':np.cos(sp),
                    'observed_gas_mw':9000+sp,'gas_latest_publish':(day+pd.Timedelta(days=1,hours=18)).tz_localize('UTC').isoformat(),
                    'cutoff_utc':(day-pd.Timedelta(hours=6)).tz_localize('UTC').isoformat()})
        frame=pd.DataFrame(records)
        result,_=compare(frame,'2026-03-01','2026-03-06','2026-03-04')
        self.assertTrue((result.groupby(['date']).method.nunique()==5).all())
        self.assertTrue((result.groupby(['date']).periods.nunique()==1).all())
        frame['gas_latest_publish']='2099-01-01T00:00:00Z'
        with self.assertRaisesRegex(ValueError,'publication after cutoff'):
            compare(frame,'2026-03-01','2026-03-06','2026-03-04')
