"""Build a secret-free laptop patch with backups; no production credentials are included."""
from pathlib import Path
import argparse,hashlib,json,shutil,zipfile
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=ROOT.parent/'deliverables/SPOT_Update_2026-11-23');args=parser.parse_args()
OUT=args.out.resolve()
OUT.mkdir(parents=True,exist_ok=True)
files=['camera/tracker.py','camera/tracking_monitor.py','camera/live_camera.py','camera/replay_analysis.py','camera/demo/porcupine_detections.jsonl','camera/demo/porcupine_demo.cuts.json','camera/zones_video18_proposed.json','run_presentation.py','video-docs/RELIABILITY_UPDATE.md','evaluation/check_improvements.py','evaluation/data/ground_truth_provisional.json','evaluation/results/improvement_audit.json']
for name in files:
 dst=OUT/'payload'/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,dst)
(OUT/'manifest.json').write_text(json.dumps({name:hashlib.sha256((OUT/'payload'/name).read_bytes()).hexdigest()for name in files},indent=2))
(OUT/'install_spot_update.py').write_text('''"""Apply reviewed camera fixes to an existing SPOT folder. Secrets/videos/model remain untouched."""
import argparse,datetime as dt,hashlib,json,shutil,sys
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--target',type=Path,default=Path.home()/'Downloads'/'SPOT 3');a=p.parse_args()
 target=a.target.expanduser().resolve();here=Path(__file__).resolve().parent
 if not all((target/f).exists()for f in ['camera/tracker.py','run_without_login.py','backend/spot_porcupine/camera_upload.py']):
  raise SystemExit('기존 SPOT 3 폴더를 찾지 못했어요. --target 뒤에 SPOT 폴더 경로를 지정해 주세요.')
 manifest=json.loads((here/'manifest.json').read_text())
 for name,sha in manifest.items():
  rel=Path(name)
  if rel.is_absolute()or '..'in rel.parts:raise SystemExit('잘못된 업데이트 경로')
  if not (target/rel).resolve().is_relative_to(target):raise SystemExit('폴더 밖을 가리키는 경로가 있어 중단했어요.')
  source=here/'payload'/rel
  if hashlib.sha256(source.read_bytes()).hexdigest()!=sha:raise SystemExit('업데이트 파일 확인 실패: '+name)
 backup=target/('spot_backup_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
 backup.mkdir()
 restored=[]
 try:
  for name in manifest:
   dst=target/name
   if dst.exists():
    old=backup/name;old.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dst,old)
   else:restored.append(name)
   dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(here/'payload'/name,dst)
 except Exception:
  for name in manifest:
   old=backup/name;dst=target/name
   if old.exists():shutil.copy2(old,dst)
   elif name in restored and dst.exists():dst.unlink()
  raise
 (backup/'new_files.json').write_text(json.dumps(restored))
 print('업데이트 완료. 기존 연결 파일·영상·학습 모델은 그대로예요.')
 print('교체 전 파일 백업: '+str(backup))
 print('이제 영상을 1분 30초부터 재생하고, 기존 SPOT 폴더에서 python run_presentation.py 를 실행하세요.')

if __name__=='__main__':main()
''')
(OUT/'먼저읽기.txt').write_text('''1. 이 폴더를 다운로드 폴더에 두세요. 기존 SPOT 3 폴더는 옮기지 마세요.\n2. 실행 중인 영상 프로그램이 있다면 해당 창에서 Control+C로 끝내세요.\n3. 터미널에 다음 명령을 한 줄씩 붙여 넣으세요.\n\ncd "$HOME/Downloads/SPOT 3"\n.venv-camera/bin/python "$HOME/Downloads/SPOT_Demo_30sec/install_spot_update.py"\n.venv-camera/bin/python run_presentation.py\n\n설치는 한 번만 하면 됩니다. 이후에는 마지막 실행 명령만 쓰면 됩니다.\n영상은 기존대로 1분 30초부터 2분까지 30초간 재생하세요. 저장된 탐지 결과를 ZIP의 보완된 기준으로 처리하며 약 20초 후 추적기 판정이 바뀝니다. 실제 숨는 순간과 일치하는 정확도 검증은 아닙니다.\n사이트에서 아프리카포큐파인 → 도착할 때 볼 수 있을까? → 출발지 선택.\n저장된 MegaDetector 탐지 결과를 수정된 추적 코드로 처리해 전송합니다. 새 영상 AI를 그 자리에서 돌리는 방식이 아니며, 서버의 HGB 예측 계산은 실제로 수행합니다.\n사이트 화면에는 녹화·시연·연결 상태 등의 기술 문구를 추가하지 않았습니다.\n모르는 위치는 범위로 비교합니다. 빠른 재생에서는 원래의 누락 유예를 포함한 추적기 판정을 전달하며 최근 보임과 화면 미확인으로 구분합니다. 실제 카메라의 UNKNOWN/컷 초기화 처리는 유지됩니다. 범위는 정확도 보증이나 통계적 신뢰구간이 아닙니다.\n자세한 변경·평가 한계는 payload/video-docs/RELIABILITY_UPDATE.md 참고.\n\n아두이노는 기존 USB 연결과 포트를 확인한 뒤 실행 명령 끝에 --serial /dev/cu.usbmodem실제번호 를 붙입니다. 실제 하드웨어 시험은 별도로 필요합니다.\n''')
zip_path=OUT.with_suffix('.zip')
with zipfile.ZipFile(zip_path,'w',zipfile.ZIP_DEFLATED)as z:
 for f in sorted(OUT.rglob('*')):
  if f.is_file():z.write(f,str(f.relative_to(OUT.parent)))
print(json.dumps({'archive':str(zip_path),'bytes':zip_path.stat().st_size,'payload_files':len(files)}))
