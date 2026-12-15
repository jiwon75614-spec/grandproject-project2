import importlib.util
import inspect
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

root=Path(__file__).parents[1]/'backend/porcupine'
spec=importlib.util.spec_from_file_location('history_predict',root/'predict.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class HistoryForecastTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.df=p.prepare(pd.read_csv(root/'fake_porcupine_log.csv'))
 def test_behaviour_logs_supply_actual_future_training_labels(self):
  day=self.df[self.df.day==0].reset_index(drop=True);pairs=p.make_pairs(day)
  for horizon in p.HORIZONS:np.testing.assert_array_equal(pairs.loc[pairs.n==horizon,'target'].values,day.visible.values[horizon:])
 def test_current_location_and_dwell_cannot_change_feature_matrix(self):
  pairs=p.make_pairs(self.df[self.df.day==0]);a=p.features(pairs);b=p.features(pairs.assign(zone_id=4,dwell=999,visible_now=1))
  pd.testing.assert_frame_equal(a,b);self.assertEqual(len(a.columns),12)
  self.assertFalse(any('zone' in c or 'dwell' in c or c.startswith('z_') for c in a.columns))
  self.assertNotIn('zone',inspect.signature(p.predict_for_web).parameters);self.assertNotIn('dwell',inspect.signature(p.predict_for_web).parameters)
 def test_future_pairs_never_cross_days_and_respect_timestamp_gaps(self):
  a=self.df[self.df.day==0].copy();b=a.copy();a['visible']=0;b['day']=1;b['visible']=1
  pairs=p.make_pairs(pd.concat([a,b]));self.assertEqual(len(pairs),2*sum(420-h for h in p.HORIZONS));counts=pairs.groupby('target').size();self.assertEqual(counts[0],counts[1])
  gaps=a[a.minute_of_day!=605];expected=sum(sum(gaps.minute_of_day.isin(gaps.minute_of_day+h)) for h in p.HORIZONS)
  self.assertEqual(len(p.make_pairs(gaps)),expected)

if __name__=='__main__':unittest.main()
