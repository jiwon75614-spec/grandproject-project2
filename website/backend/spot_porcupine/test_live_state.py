#!/usr/bin/env python3
"""Synthetic camera file writer, never called by the website or the prediction model."""
import argparse,datetime as dt,json,os,time
from pathlib import Path
from zoneinfo import ZoneInfo

def frame(visible):
 zone='관람창앞' if visible else '굴입구'
 return {'updated':dt.datetime.now(ZoneInfo('Asia/Seoul')).replace(tzinfo=None).isoformat(),'visible':visible,'animals':[{'id':x,'visible':visible,'zone':zone} for x in ['A','B']],'state':{'zone_A':zone,'zone_B':zone,'prev_zone_A':'벽쪽모래','dwell_A':1,'recent_visible_ratio':1.0 if visible else 0.0},'source':{'type':'SYNTHETIC_TEST','label':'test_live_state.py'},'analysis':{'status':'OK'}}
def main():
 p=argparse.ArgumentParser(description='웹캠 없이 보임/안 보임/연결 없음 시험')
 p.add_argument('--state',choices=['VISIBLE','HIDDEN','UNKNOWN'],required=True);p.add_argument('--file',default=str(Path(__file__).parent/'1_web'/'live_state.json'));p.add_argument('--keep-alive',action='store_true')
 a=p.parse_args();path=Path(a.file)
 while True:
  if a.state=='UNKNOWN':
   # The supplied function deliberately falls back to demo on camera loss.
   path.unlink(missing_ok=True);print('카메라 파일 제거 · 원본 함수의 데모 전환 사용',flush=True);return
  path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_name(path.name+'.tmp');temp.write_text(json.dumps(frame(a.state=='VISIBLE'),ensure_ascii=False),encoding='utf-8');os.replace(temp,path)
  if not a.keep_alive:print('시험 프레임 저장: '+a.state);return
  time.sleep(1)
if __name__=='__main__':
 try:main()
 except KeyboardInterrupt:pass
