"""Run: python -m unittest tests.test_python_api -v (no ML packages required)."""
import os,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from fastapi.testclient import TestClient
from backend import app as service
class PythonAPITests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();service.DB_PATH=str(Path(self.temp.name)/'test.sqlite');service.model=None;service.manifest={};os.environ['AI_WRITE_TOKEN']='test-only-token'
        self.context=TestClient(service.app);self.client=self.context.__enter__()
    def tearDown(self):self.context.__exit__(None,None,None);self.temp.cleanup()
    def test_no_model_never_invents_probability(self):
        r=self.client.get('/api/predict',params={'animal_id':'rock_hyrax','eta_minutes':8})
        self.assertEqual(r.status_code,200);self.assertIsNone(r.json()['probability']);self.assertEqual(r.json()['prediction_status'],'MODEL_NOT_CONNECTED')
    def test_ingestion_auth_and_freshness(self):
        body={'animal_id':'japanese_macaque','visibility':'VISIBLE','observed_at':(datetime.now(timezone.utc)-timedelta(seconds=100)).isoformat()}
        self.assertEqual(self.client.post('/api/visibility',json=body).status_code,401)
        self.assertEqual(self.client.post('/api/visibility',json=body,headers={'Authorization':'Bearer test-only-token'}).status_code,200)
        animal=next(a for a in self.client.get('/api/animals').json()['animals'] if a['animal_id']=='japanese_macaque')
        self.assertEqual(animal['visibility'],'UNKNOWN');self.assertTrue(animal['stale'])
    def test_demo_cannot_replace_live(self):
        body={'animal_id':'african_porcupine','visibility':'INVISIBLE'}
        self.assertEqual(self.client.post('/api/demo/visibility',json=body).status_code,200)
        body['visibility']='VISIBLE';self.assertEqual(self.client.post('/api/visibility',json=body,headers={'Authorization':'Bearer test-only-token'}).status_code,200)
        self.assertEqual(self.client.post('/api/demo/visibility',json=body).status_code,409)
    def test_bad_fields_and_missing_timestamps(self):
        self.assertEqual(self.client.post('/api/demo/visibility',json={'animal_id':'lion','visibility':'VISIBLE'}).status_code,400)
        self.assertEqual(self.client.get('/api/predict',params={'animal_id':'rock_hyrax','eta_minutes':-1}).status_code,422)
if __name__=='__main__':unittest.main()
