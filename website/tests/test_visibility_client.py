import importlib.util
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
spec=importlib.util.spec_from_file_location('visibility_client',Path(__file__).parents[1]/'backend/visibility_test.py')
client=importlib.util.module_from_spec(spec);spec.loader.exec_module(client)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        self.server.site_header=self.headers.get('OAI-Sites-Authorization')
        self.server.received=(self.path,self.headers.get('Authorization'),json.loads(self.rfile.read(int(self.headers['Content-Length']))))
        d=self.server.received[2]
        self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps({'ok':True,'state':d['visibility']}).encode())
    def do_GET(self):
        self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"animals":[]}')

class ClientTest(unittest.TestCase):
    def setUp(self):
        self.server=HTTPServer(('127.0.0.1',0),Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.api=client.WanderVisibilityClient('unit-test-only','http://127.0.0.1:'+str(self.server.server_port))
    def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join()
    def test_hidden_uses_authenticated_json_and_fresh_time(self):
        result=self.api.send_visibility('african_porcupine','HIDDEN')
        path,auth,body=self.server.received
        self.assertEqual(path,'/api/visibility');self.assertEqual(auth,'Bearer unit-test-only');self.assertEqual(body['mode'],'test');self.assertEqual(body['visibility'],'HIDDEN');self.assertIn('observed_at',body);self.assertTrue(result['ok'])
    def test_live_mode_passes_model_confidence(self):
        self.api.send_visibility('japanese_macaque','VISIBLE',mode='live',confidence=.93)
        self.assertEqual(self.server.received[2]['confidence'],.93);self.assertEqual(self.server.received[2]['mode'],'live')
    def test_site_scoped_credentials_are_forwarded_only_to_matching_site(self):
        key=json.dumps({'token':'test-write','site_access_token':'test-site','site_url':self.api.base_url})
        combined=client.WanderVisibilityClient(key,self.api.base_url)
        combined.send_visibility('rock_hyrax','UNKNOWN')
        self.assertEqual(self.server.site_header,'Bearer test-site')
        with self.assertRaises(ValueError):client.WanderVisibilityClient(key,'https://other.test')
    def test_invalid_values_are_blocked_before_network(self):
        with self.assertRaises(ValueError):self.api.send_visibility('lion','VISIBLE')
        with self.assertRaises(ValueError):self.api.send_visibility('rock_hyrax','WRONG')
        with self.assertRaises(ValueError):client.WanderVisibilityClient('x','http://example.com')
        with self.assertRaises(client.VisibilityError):client.SameOriginRedirect().redirect_request(client.Request('https://site.test/api'),None,302,'',{},'https://other.test/steal')
if __name__=='__main__':unittest.main()
