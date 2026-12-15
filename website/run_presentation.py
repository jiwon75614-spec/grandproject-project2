"""Replay recorded MegaDetector analysis using the corrected tracker. HGB runs on the site."""
import argparse,datetime as dt,json,os,signal,subprocess,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'camera'))
from replay_analysis import load_recording

def main():
 p=argparse.ArgumentParser();p.add_argument('--start',type=float,default=90);p.add_argument('--end',type=float,default=120)
 p.add_argument('--loop',action='store_true');p.add_argument('--dry-run',action='store_true');p.add_argument('--serial')
 a=p.parse_args()
 if not (0<=a.start<a.end<=293.7):raise SystemExit('시작·종료 구간을 확인하세요 (0~293.7초).')
 rows=[r for r in load_recording(ROOT,reset_cuts=False) if a.start<=r['t']<=a.end]
 # Replay the tracker decision history, including its original missed-detection grace.
 # Camera analysis itself still resets at cuts. This is a labelled recorded-results replay.
 if not rows:raise SystemExit('재생할 구간이 없습니다.')
 if a.dry_run:
  print(json.dumps({'frames':len(rows),'start':rows[0]['t'],'end':rows[-1]['t'],'visible_frames':sum(r['visible'] for r in rows),'transitions':[{'video_sec':r['t'],'visible':r['visible']} for i,r in enumerate(rows) if i==0 or r['visible']!=rows[i-1]['visible']],'network_requests':0},ensure_ascii=False));return
 video=ROOT/'videos/porcupine.mp4';credential=ROOT/'spot-device.json'
 if not video.exists() or video.stat().st_size!=316949565:raise SystemExit('이 분석 자료는 기존 원본 porcupine.mp4용입니다. 다른 영상에는 실제 영상 분석 프로그램을 사용하세요.')
 if not credential.exists():raise SystemExit('기존 spot-device.json을 SPOT 폴더에 그대로 두세요.')
 config=json.loads(credential.read_text());site='https://wander-to-wonder-seoul.gladswift1024.chatgpt.site'
 if config.get('site_url')!=site:raise SystemExit('개인 연결 파일의 사이트 주소를 확인하세요.')
 out=ROOT/'camera/run';out.mkdir(parents=True,exist_ok=True);file=out/'presentation_state.json'
 seq=0;stop=False;session='replay-'+uuid.uuid4().hex[:16];last_observed=None;serial_port=None
 if a.serial:
  import serial
  serial_port=serial.Serial(a.serial,9600,timeout=1);time.sleep(2)
 def stop_now(*_):
  nonlocal stop
  stop=True
 for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,stop_now)
 def emit(r,status):
  nonlocal seq,last_observed
  seq+=1;now=dt.datetime.now(dt.timezone.utc).isoformat()
  observed=r['tracking'].get('visibility_basis')=='DETECTED'
  if observed:last_observed=now
  animals=json.loads(json.dumps(r['animals']))
  for animal in animals:
   # Historical analysis wall-clock timestamps must not masquerade as fresh observations.
   age=animal.get('last_seen_sec_ago')
   animal['last_seen_at']=None if age is None else (dt.datetime.now(dt.timezone.utc)-dt.timedelta(seconds=age)).isoformat()
  doc={'updated':now,'visible':r['visible'],'animals':animals,'state':r['state'],'schema':'spot-live-state/2','session_id':session,'seq':seq,
   'source':{'type':'RECORDED_VIDEO','label':'포큐파인 녹화 분석 결과','pace':'recorded-results-replay','replay_policy':'TRACKER_REPLAY','video_time_sec':r['t'],'video_duration_sec':293.7,'segment_index':r['segment_index'],'segment_count':20},
   'analysis':{'status':status,'detector':'MegaDetector V6','detector_mode':'CACHED_INFERENCE','last_frame_at':now,'frames_processed':seq,'frame_interval_sec':1,'animal_boxes':len(r['used_boxes']),'conf_threshold':.1},
   'tracking':r['tracking'],'last_observed_at':last_observed}
  temp=file.with_suffix('.tmp');temp.write_text(json.dumps(doc,ensure_ascii=False));os.replace(temp,file)
  if serial_port:serial_port.write(b'1' if status=='OK' and r['visible'] else b'0')
 last=rows[0];emit(last,'OK')
 proc=subprocess.Popen([sys.executable,str(ROOT/'backend/spot_porcupine/camera_upload.py'),'--file',str(file),'--site',site,'--interval','0.5','--heartbeat','2'],env={**os.environ,'PORCUPINE_API_TOKEN':json.dumps(config),'PYTHONUNBUFFERED':'1'})
 print('저장된 MegaDetector 결과에 ZIP의 수정된 추적 기준을 적용해 재생합니다. HGB 예측은 사이트 서버에서 계산합니다.',flush=True)
 print('원본 영상을 %.0f초부터 재생하세요. 종료: Control+C'%a.start,flush=True)
 print('이 재생은 탐지 누락 유예를 포함한 추적기 판단입니다. 영상에서 실제로 숨는 시점과 일치한다고 보장하지 않습니다.',flush=True)
 try:
  while not stop:
   start=time.monotonic()
   for r in rows:
    target=start+r['t']-rows[0]['t']
    while not stop and time.monotonic()<target:time.sleep(min(.1,max(0,target-time.monotonic())))
    if stop:break
    if proc.poll() is not None:raise RuntimeError('전송 프로그램이 종료됐습니다. 연결 로그를 확인하세요.')
    emit(r,'OK');last=r
    print('영상 %.0f초 · %s'%(r['t'],'보임' if r['visible'] else '확인되지 않음'),flush=True)
   if not a.loop:break
 finally:
  emit(last,'STOPPED' if stop else 'ENDED');time.sleep(3)
  proc.terminate()
  try:proc.wait(timeout=5)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
  if serial_port:serial_port.close()
  print('재생 종료',flush=True)

if __name__=='__main__':main()
