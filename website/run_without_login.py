"""Use the privately delivered device file. No website sign-in or pasted keys."""
import json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
config=ROOT/'spot-device.json'
if not config.exists():raise SystemExit('spot-device.json을 이 실행 파일과 같은 폴더에 넣어 주세요.')
secret=config.read_text(encoding='utf-8').strip();data=json.loads(secret)
if data.get('site_url')!='https://wander-to-wonder-seoul.gladswift1024.chatgpt.site':raise SystemExit('사이트 주소를 확인하세요.')
if not (ROOT/'camera/run_pipeline.py').exists():raise SystemExit('camera, videos 폴더가 있는 SPOT 폴더로 이 파일을 옮겨 주세요.')
(ROOT/'camera/run').mkdir(parents=True,exist_ok=True)
cmd=[sys.executable,str(ROOT/'camera/run_pipeline.py'),'--camera',str(ROOT/'videos/porcupine.mp4'),'--site',data['site_url'],'--zones','zones_video18_proposed.json','--log-file',str(ROOT/'camera/run/pipeline.log'),*sys.argv[1:]]
raise SystemExit(subprocess.call(cmd,cwd=ROOT,env={**os.environ,'PORCUPINE_API_TOKEN':secret}))
