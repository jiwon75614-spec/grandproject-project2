import datetime as dt,hashlib,json,os,sys,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend/spot_porcupine'))
import service_adapter as a
import api_server as api
from http.server import ThreadingHTTPServer
class ProvidedServiceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=a.SERVICE.LIVE_STATE_PATH;a.SERVICE.LIVE_STATE_PATH=str(Path(self.tmp.name)/'live.json')
  self.body=json.loads((ROOT/'backend/spot_porcupine/demo_environment.json').read_text());self.now=dt.datetime(2026,11,20,13,45)
 def tearDown(self):a.SERVICE.LIVE_STATE_PATH=self.old;self.tmp.cleanup()
 def raw(self,now=None):return a.SERVICE.get_porcupine_status(**self.body,now=now or self.now)
 def frame(self,visible,age=0):return {'updated':(dt.datetime.now(a.KST).replace(tzinfo=None)-dt.timedelta(seconds=age)).isoformat(),'visible':visible,'animals':[{'id':'A','visible':visible},{'id':'B','visible':False}],'state':{'zone_A':'관람창앞' if visible else '굴입구','zone_B':'굴입구','prev_zone_A':'벽쪽모래','dwell_A':10,'recent_visible_ratio':.5 if visible else 0}}
 def test_originals_unchanged(self):
  hashes=json.loads((ROOT/'backend/spot_porcupine/original-sha256.json').read_text())
  for name,digest in hashes.items():self.assertEqual(hashlib.sha256((ROOT/'backend/spot_porcupine/1_web'/name).read_bytes()).hexdigest(),digest)
 def test_reference_probability_and_cached_model(self):
  r=self.raw();self.assertEqual(r['visible_prob'],.74);self.assertFalse(r['camera_connected']);self.assertTrue(r['feeding_soon']);model=a.SERVICE._model;self.raw();self.assertIs(a.SERVICE._model,model)
  self.assertIsNone(self.raw(self.now.replace(hour=18))['visible_prob'])
 def test_live_and_stale_and_scenario_isolation(self):
  a.save_live_state(self.frame(True));r=a.status(self.body);self.assertTrue(r['visible_now']);self.assertTrue(r['camera_connected'])
  r=a.status({**self.body,'scenario_now':'2026-11-20T13:45:00+09:00'},scenario=True);self.assertFalse(r['camera_connected']);self.assertEqual(r['visible_prob'],.74)
  a.save_live_state(self.frame(True,age=121));self.assertFalse(a.status(self.body)['camera_connected'])
  with self.assertRaises(ValueError):a.save_live_state({**self.frame(True),'visible':False})
 def test_http_auth_input_validation_and_camera_upload(self):
  server=ThreadingHTTPServer(('127.0.0.1',0),api.handler('unit-secret'));thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base='http://127.0.0.1:'+str(server.server_port)
  def post(path,body,token='unit-secret'):
   return urlopen(Request(base+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+token},method='POST'),timeout=5)
  try:
   with self.assertRaises(HTTPError) as e:post('/api/porcupine',self.body,token='wrong')
   self.assertEqual(e.exception.code,401)
   with self.assertRaises(HTTPError) as e:post('/api/porcupine',{**self.body,'walk_min':-1})
   self.assertEqual(e.exception.code,400)
   with post('/api/live-state',self.frame(True)) as r:self.assertTrue(json.load(r)['ok'])
   with post('/api/porcupine',self.body) as r:self.assertTrue(json.load(r)['camera_connected'])
   with post('/api/porcupine/scenario',{**self.body,'scenario_now':'2026-11-20T13:45:00+09:00'}) as r:self.assertEqual(json.load(r)['visible_prob'],.74)
  finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':unittest.main()
