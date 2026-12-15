"""Run the supplied video pipeline against the deployed site. No web server required."""
import argparse,getpass,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--camera',default='videos/porcupine.mp4')
p.add_argument('--serial')
p.add_argument('--zones',default='zones_video18_proposed.json')
p.add_argument('--extra',nargs=argparse.REMAINDER,default=[])
a=p.parse_args()
credential=ROOT/'spot-device.json'
secret=os.environ.get('PORCUPINE_API_TOKEN') or (credential.read_text(encoding='utf-8').strip() if credential.exists() else getpass.getpass('개인 연결 파일이 없어요. 전송 키 (숨김): ').strip())
if not secret:raise SystemExit('전송 키가 필요합니다.')
(ROOT/'camera/run').mkdir(parents=True,exist_ok=True)
cmd=[sys.executable,str(ROOT/'camera/run_pipeline.py'),'--camera',a.camera,'--site','https://wander-to-wonder-seoul.gladswift1024.chatgpt.site','--zones',a.zones,'--log-file',str(ROOT/'camera/run/pipeline.log')]
if a.serial:cmd+=['--serial',a.serial]
cmd+=['--extra',*a.extra] if a.extra else []
raise SystemExit(subprocess.call(cmd,cwd=ROOT,env={**os.environ,'PORCUPINE_API_TOKEN':secret}))
