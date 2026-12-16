import unittest
from datetime import date
import pandas as pd
from scripts.year_backtest import fuel_snapshot, run_model

class YearAuditTests(unittest.TestCase):
    def test_gas_vintage_excludes_later_revision(self):
        a={'fuel_cutoff':'2026-01-02T18:00:00Z','records':{'FUELHH':[
            {'settlementDate':'2026-01-01','settlementPeriod':1,'fuelType':'CCGT','generation':100,'publishTime':'2026-01-01T01:00:00Z'},
            {'settlementDate':'2026-01-01','settlementPeriod':1,'fuelType':'CCGT','generation':110,'publishTime':'2026-01-02T12:00:00Z'},
            {'settlementDate':'2026-01-01','settlementPeriod':1,'fuelType':'CCGT','generation':999,'publishTime':'2026-01-03T12:00:00Z'},
            {'settlementDate':'2026-01-01','settlementPeriod':1,'fuelType':'OCGT','generation':10,'publishTime':'2026-01-01T01:00:00Z'}]}}
        self.assertEqual(fuel_snapshot(date(2026,1,1),a).observed_gas_mw.iloc[0],120)

    def test_gap_skips_rather_than_using_nonconsecutive_days(self):
        rows=[]
        for d in pd.date_range('2026-01-01','2026-01-12'):
            if d.day==5:continue
            for p in range(1,49):
                rows.append(dict(settlement_date=d.strftime('%Y-%m-%d'), settlement_period=p,
                    demand=20000+p,wind=4000+p,solar=p,nuclear=1000,
                    sin_time=0,cos_time=1,observed_gas_mw=9000+p,
                    gas_latest_publish=(d+pd.Timedelta(days=1,hours=18)).tz_localize('UTC').isoformat()))
        frame=pd.DataFrame(rows)
        with self.assertRaisesRegex(ValueError,'No evaluable periods'):
            run_model(frame,'2026-01-09','2026-01-12')
