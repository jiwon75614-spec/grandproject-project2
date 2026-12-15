"""Connection test only: sends synthetic state, not AI observations. Standard library only."""
import argparse,datetime as dt,getpass,json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--state',choices=['VISIBLE','HIDDEN','UNKNOWN'],required=True);a=p.parse_args()
secret=os.environ.get('PORCUPINE_API_TOKEN') or getpass.getpass('/connect 전송 키 전체 (숨김): ').strip()
v=a.state=='VISIBLE';stamp=dt.datetime.now(dt.timezone.utc).isoformat()
doc={'updated':stamp,'visible':v,'animals':[{'visible':v},{'visible':False}],'state':{'zone_A':'관람창앞' if v else '굴입구','zone_B':'굴입구','prev_zone_A':'벽쪽모래','dwell_A':5 if v else 40,'recent_visible_ratio':.8 if v else 0},'source':{'type':'SYNTHETIC_TEST','label':'노트북 연결 시험'},'analysis':{'status':'STOPPED' if a.state=='UNKNOWN' else 'OK','last_frame_at':stamp},'tracking':{'uncertain':False,'visibility_basis':'DETECTED' if v else 'NOT_DETECTED'}}
with tempfile.TemporaryDirectory() as d:
 f=Path(d)/'live_state.json';f.write_text(json.dumps(doc,ensure_ascii=False),encoding='utf-8')
 code=subprocess.call([sys.executable,str(ROOT/'backend/spot_porcupine/camera_upload.py'),'--file',str(f),'--site','https://wander-to-wonder-seoul.gladswift1024.chatgpt.site','--once'],env={**os.environ,'PORCUPINE_API_TOKEN':secret})
raise SystemExit(code)
