import unittest
import gzip
import json
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch
from scripts.record_snapshots import plan, capture


class SnapshotPlanTests(unittest.TestCase):
    def test_winter_early_and_after_cutoff(self):
        target, cutoff, end, timely=plan(datetime(2026,12,16,17,55,tzinfo=timezone.utc))
        self.assertEqual(str(target),'2026-12-17')
        self.assertFalse(timely)
        self.assertLess(end,cutoff)
        _,cutoff,end,timely=plan(datetime(2026,12,16,18,5,tzinfo=timezone.utc))
        self.assertTrue(timely)
        self.assertEqual(end,cutoff)

    def test_summer_cutoff_tracks_london_time(self):
        _,cutoff,end,timely=plan(datetime(2026,6,1,17,5,tzinfo=timezone.utc))
        self.assertEqual(cutoff.hour,17)
        self.assertTrue(timely)
        self.assertEqual(end,cutoff)

    @patch('scripts.record_snapshots.fetch', return_value=[])
    def test_early_snapshots_are_immutable_and_marked(self, mocked_fetch):
        with tempfile.TemporaryDirectory() as directory:
            now=datetime(2026,12,16,12,0,tzinfo=timezone.utc)
            first=capture(now=now, output=Path(directory))
            second=capture(now=now, output=Path(directory))
            self.assertNotEqual(first,second)
            with gzip.open(first,'rt') as stream: saved=json.load(stream)
            self.assertFalse(saved['timely_cutoff_capture'])
            self.assertEqual(saved['target_date'],'2026-12-17')
            self.assertEqual(set(saved['queries']),{'NDF','DGWS'})


if __name__ == '__main__': unittest.main()
