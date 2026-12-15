#!/usr/bin/env python3
"""Run the original get_porcupine_status() through HTTP and/or the site's outbound bridge."""
import os
os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1');os.environ.setdefault('LOKY_MAX_CPU_COUNT','4')
import argparse
import getpass
import hashlib
import hmac
import json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import signal
import sys
import threading
import time
from urllib.parse import urlparse,parse_qs
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
import service_adapter as adapter

DEFAULT_SITE='https://wander-to-wonder-seoul.gladswift1024.chatgpt.site'
STOP=threading.Event()

class SameOrigin(HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  a,b=urlparse(req.full_url),urlparse(newurl)
  if (a.scheme,a.netloc)!=(b.scheme,b.netloc):raise ValueError('다른 사이트로 키를 보내지 않습니다.')
  return super().redirect_request(req,fp,code,msg,headers,newurl)

class SiteClient:
 def __init__(self,site,credential):
  self.site=site.rstrip('/');p=urlparse(self.site)
  if p.scheme!='https' or p.path or p.username or p.query or p.fragment:raise ValueError('HTTPS 사이트 origin을 확인하세요.')
  keys=json.loads(credential) if credential.startswith('{') else {'token':credential,'site_access_token':os.environ.get('WANDER_SITE_ACCESS_TOKEN')}
  if keys.get('site_url') and keys['site_url'].rstrip('/')!=self.site:raise ValueError('키의 사이트 주소가 다릅니다.')
  self.token=keys['token'];self.site_token=keys.get('site_access_token');self.http=build_opener(SameOrigin())
 def post(self,path,payload):
  headers={'Content-Type':'application/json','Authorization':'Bearer '+self.token,'Accept':'application/json'}
  if self.site_token:headers['OAI-Sites-Authorization']='Bearer '+self.site_token
  req=Request(self.site+path,headers=headers,data=json.dumps(payload,ensure_ascii=False).encode(),method='POST')
  with self.http.open(req,timeout=20) as response:return json.load(response)


def bridge_loop(client,interval=1.5,once=False):
 failures=0;count=0;announced=False
 while not STOP.is_set():
  try:
   leased=client.post('/api/porcupine/bridge/lease',{})
   heartbeat=adapter.status(leased['context'])
   results=[]
   for job in leased['jobs']:
    try:results.append({'id':job['id'],'lease_token':job['lease_token'],'result':adapter.status(job['payload'],job['mode']=='SCENARIO')})
    except Exception:results.append({'id':job['id'],'lease_token':job['lease_token'],'error':'PYTHON_SERVICE_ERROR'})
   client.post('/api/porcupine/bridge/complete',{'heartbeat':heartbeat,'results':results})
   count+=len(results)
   if failures or not announced:print('사이트 연결됨 · 원본 함수 결과 전송 중',flush=True)
   announced=True
   if results:print('계산 완료 %d건 · 누적 %d건' % (len(results),count),flush=True)
   failures=0
   if once:return
  except (OSError,ValueError,KeyError,URLError) as error:
   failures+=1
   # No credentials, raw response bodies or exception URLs in logs.
   print('사이트 연결 확인 필요 · '+('HTTP '+str(error.code) if isinstance(error,HTTPError) else type(error).__name__),flush=True)
   if once:raise RuntimeError('사이트 연결 시험에 실패했습니다.') from None
  STOP.wait(min(30,interval*(2**min(failures,4))))


def handler(token):
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def respond(self,status,body):
   data=json.dumps(body,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
  def authorised(self):return bool(token) and hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+token)
  def do_GET(self):
   url=urlparse(self.path)
   if url.path=='/health':return self.respond(200,{'ok':True,'implementation':'get_porcupine_status','sklearn_version':__import__('sklearn').__version__})
   if not self.authorised():return self.respond(401,{'error':'UNAUTHORIZED'})
   if url.path!='/api/porcupine':return self.respond(404,{'error':'NOT_FOUND'})
   try:
    q=parse_qs(url.query);context=json.loads(Path(__file__).with_name('demo_environment.json').read_text());context['walk_min']=float(q.get('walk_min',['12'])[0]);result=adapter.status(context);self.respond(200,result)
   except (ValueError,KeyError):self.respond(400,{'error':'INVALID_REQUEST'})
   except Exception:self.respond(503,{'error':'PYTHON_SERVICE_ERROR'})
  def do_POST(self):
   if not self.authorised():return self.respond(401,{'error':'UNAUTHORIZED'})
   try:
    size=int(self.headers.get('Content-Length','0'))
    if not 0<size<=16384:return self.respond(413,{'error':'BODY_TOO_LARGE'})
    body=json.loads(self.rfile.read(size));path=urlparse(self.path).path
    if path=='/api/porcupine':result=adapter.status(body)
    elif path=='/api/porcupine/scenario':result=adapter.status(body,scenario=True)
    elif path=='/api/live-state':result=adapter.save_live_state(body)
    else:return self.respond(404,{'error':'NOT_FOUND'})
    self.respond(200,result)
   except (ValueError,KeyError,TypeError):self.respond(400,{'error':'INVALID_REQUEST'})
   except Exception:self.respond(503,{'error':'PYTHON_SERVICE_ERROR'})
 return Handler


def main():
 p=argparse.ArgumentParser(description='SPOT 원본 Python 함수 API · 사이트 연결')
 p.add_argument('--bridge',action='store_true',help='사이트 계산 요청을 받아 원본 함수를 실행')
 p.add_argument('--once',action='store_true');p.add_argument('--serve',action='store_true');p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8000);p.add_argument('--site',default=DEFAULT_SITE)
 p.add_argument('--config-stdin',action='store_true',help=argparse.SUPPRESS)
 args=p.parse_args();secret=os.environ.get('WANDER_API_TOKEN') or os.environ.get('PORCUPINE_API_TOKEN')
 if args.config_stdin:
  import termios
  settings=termios.tcgetattr(sys.stdin);hidden=termios.tcgetattr(sys.stdin);hidden[3]&=~termios.ECHO;termios.tcsetattr(sys.stdin,termios.TCSANOW,hidden)
  print('Ready for runtime configuration on stdin (hidden)',flush=True)
  config=json.loads(sys.stdin.readline());termios.tcsetattr(sys.stdin,termios.TCSANOW,settings);secret=json.dumps(config)
 if not secret:
  print('사이트 /connect에서 소유자 계정으로 전송 키를 복사하세요.',flush=True);secret=getpass.getpass('전송 키 붙여넣기 (표시되지 않음): ').strip()
 raw_token=json.loads(secret)['token'] if secret.startswith('{') else secret
 if not raw_token or '\n' in raw_token or '\r' in raw_token:raise ValueError('올바른 전송 키를 입력하세요.')
 adapter.warm_up();print('모델 준비 완료 · 원본 get_porcupine_status 사용 · 요청 중 재학습 없음',flush=True)
 for name in ['SIGINT','SIGTERM']:
  if hasattr(signal,name):signal.signal(getattr(signal,name),lambda *_:STOP.set())
 server=None
 if args.serve or not args.bridge:
  server=ThreadingHTTPServer((args.host,args.port),handler(raw_token));threading.Thread(target=server.serve_forever,daemon=True).start();print('Python API 실행 중: http://%s:%s' % (args.host,args.port),flush=True)
 try:
  if args.bridge:bridge_loop(SiteClient(args.site,secret),once=args.once)
  else:STOP.wait()
 finally:
  if server:server.shutdown()

if __name__=='__main__':
 try:main()
 except (ValueError,RuntimeError,KeyboardInterrupt,EOFError) as error:
  print('실행을 마쳤습니다: '+type(error).__name__,file=sys.stderr);raise SystemExit(1)
