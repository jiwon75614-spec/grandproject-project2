import argparse
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT
CAMERA = ROOT / "camera"


def token_from_dev_vars():
    path = WEB / ".dev.vars"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("AI_WRITE_TOKEN="):
                return line.split("=", 1)[1].strip()
    token = "local-" + secrets.token_hex(16)
    with open(path, "a", encoding="utf-8") as f:
        f.write("AI_WRITE_TOKEN=%s\nPORCUPINE_SERVICE_ENABLED=1\nPORCUPINE_NATIVE_ENABLED=1\n" % token)
    print(".dev.vars에 로컬 전용 전송 키를 만들었습니다 (외부에 공유하지 마세요).", flush=True)
    return token


def wait_http(url, seconds):
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(1)
    return False


def main():
    ap = argparse.ArgumentParser(description="로컬에서 웹사이트(Worker+화면)와 영상 분석·전송을 한 번에 실행")
    ap.add_argument("--camera", required=True, help="녹화 영상 파일 경로 또는 웹캠 번호(예: 0)")
    ap.add_argument("--zones", default="zones_video18_proposed.json", help="지금 폴더에 있으면 그 파일, 없으면 camera 폴더 기준 구역 파일")
    ap.add_argument("--cuts", default=None, help="녹화 영상 편집 경계 JSON (없으면 처음 실행 때 자동 계산)")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--skip-web", action="store_true", help="웹사이트가 이미 실행 중이면 사용")
    a = ap.parse_args()
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    procs = []
    token = token_from_dev_vars()
    try:
        if not a.skip_web:
            if not npm:
                print("Node.js(npm)를 찾지 못했습니다. https://nodejs.org 에서 22 이상을 설치하세요.", flush=True)
                raise SystemExit(2)
            if not (WEB / "node_modules").exists():
                subprocess.run([npm, "ci"], cwd=WEB, check=True)
            procs.append(subprocess.Popen([npm, "run", "dev"], cwd=WEB))
            if not wait_http("http://127.0.0.1:8787/api/health", 120):
                print("Worker(8787)가 120초 안에 준비되지 않았습니다. website 폴더의 npm run dev 출력을 확인하세요.", flush=True)
                raise SystemExit(3)
        print("웹사이트: http://localhost:3000  (지도에서 아프리카포큐파인을 선택하세요)", flush=True)
        camera = a.camera
        if not (camera.isdigit() or camera.lower().startswith(("rtsp://", "http://", "https://"))):
            camera = str(Path(camera).resolve())
        zones = str(Path(a.zones).resolve()) if Path(a.zones).exists() else a.zones
        cmd = [sys.executable, str(CAMERA / "run_pipeline.py"), "--camera", camera, "--site", "http://127.0.0.1:8787", "--zones", zones,
               "--out-dir", "run", "--log-file", str(CAMERA / "run" / "pipeline.log")]
        if a.serial:
            cmd += ["--serial", a.serial]
        if a.cuts:
            cmd += ["--extra", "--cuts", str(Path(a.cuts).resolve())]
        (CAMERA / "run").mkdir(exist_ok=True)
        procs.append(subprocess.Popen(cmd, cwd=CAMERA, env={**os.environ, "PORCUPINE_API_TOKEN": token}))
        procs[-1].wait()
        print("영상 분석이 끝났습니다. 웹사이트는 계속 실행 중입니다. 종료하려면 Ctrl+C를 누르세요.", flush=True)
        while not a.skip_web:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(procs):
            if p.poll() is None:
                try:
                    p.terminate()
                    p.wait(timeout=15)
                except Exception:
                    p.kill()


if __name__ == "__main__":
    main()
