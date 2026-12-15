import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location('prediction_pipeline',Path(__file__).parents[1]/'backend/prediction_pipeline.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class PredictionPipelineTests(unittest.TestCase):
 def setUp(self):self.model=p.build_model(p.DEFAULT_RULES,'2026-11-20T13:00:00+00:00')
 def test_real_python_outputs_have_no_empirical_claims(self):
  self.assertEqual(len(self.model['table']),486)
  rows,summary=p.analyse(self.model)
  self.assertEqual(len(rows),2187)
  self.assertEqual(summary['rows_per_variant'],729)
  self.assertTrue(all(r['data_kind']=='HYPOTHETICAL_SCENARIO' for r in rows))
  self.assertIsNone(summary['empirical_accuracy'])
  self.assertGreater(summary['threshold_variants'][1]['changed_rows'],0)
 def test_threshold_change_changes_computed_result(self):
  rules=json.loads(json.dumps(p.DEFAULT_RULES));rules['persistence']={'high_until_minutes':5,'medium_until_minutes':20}
  changed=p.build_model(rules)
  self.assertEqual(p.lookup(self.model,'japanese_macaque','VISIBLE',8,15)[0],'HIGH')
  self.assertEqual(p.lookup(changed,'japanese_macaque','VISIBLE',8,15)[0],'MEDIUM')
 def test_humidity_has_no_invented_effect_and_indoor_not_penalised(self):
  for h in [0,60,100]:self.assertEqual(p.lookup(self.model,'rock_hyrax','VISIBLE',5,-10,h)[0],'HIGH')
  self.assertEqual(p.lookup(self.model,'african_porcupine','VISIBLE',5,-1)[0],'LOW')
  self.assertEqual(p.lookup(self.model,'african_porcupine','VISIBLE',5,0)[0],'HIGH')
 def test_csv_and_model_and_summary_are_linked(self):
  with tempfile.TemporaryDirectory() as d:
   summary=p.write_outputs(self.model,d)
   saved=json.loads((Path(d)/'prediction_model.json').read_text())
   self.assertEqual(saved['model_id'],summary['model_id'])
   self.assertEqual(saved['model_id'],p.digest({k:v for k,v in saved.items() if k!='model_id'}))
   self.assertTrue((Path(d)/'scenario_analysis.csv').read_bytes().startswith(b'\xef\xbb\xbf'))
 def test_bad_hypothesis_boundaries_rejected(self):
  for short,medium in [(0,30),(10,10),(40,30),(10,121),(float('nan'),30)]:
   rules=json.loads(json.dumps(p.DEFAULT_RULES));rules['persistence']={'high_until_minutes':short,'medium_until_minutes':medium}
   with self.assertRaises(ValueError):p.build_model(rules)
 def test_secret_is_not_sent_to_different_site(self):
  token=json.dumps({'token':'not-a-real-secret','site_url':'https://a.example.test'})
  with self.assertRaisesRegex(ValueError,'주소가 다릅니다'):p.publish(self.model,'https://b.example.test',token)

if __name__=='__main__':unittest.main()
