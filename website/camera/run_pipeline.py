import argparse
import datetime as dt
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
UPLOADER = HERE.parent / "backend" / "spot_porcupine" / "camera_upload.py"
STOP = threading.Event()
UP_STOP = threading.Event()


def log(name, line):
    print("%s [%s] %s" % (dt.datetime.now().strftime("%H:%M:%S"), name, line), flush=True)


def from_cwd(p, base):
    q = Path(p)
    if q.is_absolute():
        return str(q)
    r = Path(base) / q
    return str(r.resolve()) if r.exists() else str(p)


def build_commands(a, live, out, base):
    source = str(a.camera) if live else from_cwd(a.camera, base)
    cam = [sys.executable, str(HERE / "live_camera.py"), "--camera", source, "--zones", from_cwd(a.zones, base), "--out-dir", str(out), "--pace", a.pace]
    if a.serial:
        cam += ["--serial", a.serial]
    if a.det_cache:
        cam += ["--det-cache", from_cwd(a.det_cache, base)]
    if a.frame_log:
        cam += ["--frame-log", a.frame_log if Path(a.frame_log).is_absolute() else str((Path(base) / a.frame_log).resolve())]
    cam += [t if t.startswith("-") else from_cwd(t, base) for t in a.extra]
    up = [sys.executable, str(UPLOADER), "--file", str(out / "live_state.json"), "--site", a.site.rstrip("/"), "--heartbeat", str(a.heartbeat)]
    return cam, up


def pump(name, proc, sink):
    for line in proc.stdout:
        line = line.rstrip()
        log(name, line)
        if sink:
            sink.write("%s [%s] %s\n" % (dt.datetime.now().isoformat(timespec="seconds"), name, line))
            sink.flush()


def supervise(name, cmd, env, sink, restart, max_restarts, stop):
    delay, count, code = 2.0, 0, 0
    while not stop.is_set():
        log(name, "시작")
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env, cwd=str(HERE), creationflags=flags)
        t = threading.Thread(target=pump, args=(name, proc, sink), daemon=True)
        t.start()
        while proc.poll() is None and not stop.is_set():
            time.sleep(0.5)
        if proc.poll() is None:
            proc.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        t.join(timeout=2)
        code = proc.returncode
        if stop.is_set():
            break
        if not restart(code):
            log(name, "정상 종료 (코드 %s)" % code)
            break
        count += 1
        if max_restarts and count > max_restarts:
            log(name, "재시작 한도 초과 · 감시 종료")
            break
        log(name, "%s (코드 %s) · %.0f초 뒤 다시 시작" % ("종료됨" if code == 0 else "비정상 종료", code, delay))
        stop.wait(delay)
        delay = min(delay * 2, 60.0)
    return code


def main():
    ap = argparse.ArgumentParser(description="영상 분석(live_camera.py)과 서버 전송(camera_upload.py)을 함께 실행하고 감시")
    ap.add_argument("--camera", required=True, help="웹캠 번호, 스트림 주소 또는 녹화 영상 파일")
    ap.add_argument("--site", required=True, help="상태를 받을 사이트 origin (예: http://127.0.0.1:8787)")
    ap.add_argument("--zones", default="zones.json", help="지금 폴더에 있으면 그 파일, 없으면 camera 폴더 기준")
    ap.add_argument("--out-dir", default="run", help="상대 경로는 camera 폴더 기준")
    ap.add_argument("--serial", default=None)
    ap.add_argument("--pace", default="realtime", choices=["realtime", "sample"])
    ap.add_argument("--det-cache", default=None)
    ap.add_argument("--frame-log", default=None)
    ap.add_argument("--heartbeat", type=float, default=10.0)
    ap.add_argument("--max-restarts", type=int, default=20)
    ap.add_argument("--log-file", default=None)
    ap.add_argument("--extra", nargs=argparse.REMAINDER, default=[], help="live_camera.py에 그대로 넘길 추가 옵션")
    a = ap.parse_args()
    if not os.environ.get("PORCUPINE_API_TOKEN"):
        print("환경변수 PORCUPINE_API_TOKEN에 전송 키를 넣고 실행하세요.", flush=True)
        raise SystemExit(2)
    out = Path(a.out_dir)
    if not out.is_absolute():
        out = HERE / out
    out.mkdir(parents=True, exist_ok=True)
    live = str(a.camera).isdigit() or str(a.camera).lower().startswith(("rtsp://", "http://", "https://"))
    cam, up = build_commands(a, live, out, Path.cwd())
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    sink = open(a.log_file, "a", encoding="utf-8") if a.log_file else None
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: STOP.set())
    cam_restart = (lambda code: code != 0) if not live else (lambda code: True)
    camera_exit_code = 0

    def run_camera():
        nonlocal camera_exit_code
        camera_exit_code = supervise("영상분석", cam, env, sink, cam_restart, a.max_restarts, STOP)

    workers = [
        threading.Thread(target=run_camera, daemon=True),
        threading.Thread(target=supervise, args=("서버전송", up, env, sink, lambda code: True, a.max_restarts, UP_STOP), daemon=True),
    ]
    for w in workers:
        w.start()
    log("감시", "%s 입력 · 전송 대상 %s · 종료는 Ctrl+C" % ("실시간 카메라" if live else "녹화 영상 테스트", a.site))
    try:
        while workers[0].is_alive() and not STOP.is_set():
            time.sleep(0.5)
        if not live and not STOP.is_set():
            log("감시", "마지막 분석 상태를 전송할 수 있도록 5초 기다립니다.")
            time.sleep(5)
    except KeyboardInterrupt:
        pass
    STOP.set()
    workers[0].join(timeout=30)
    log("감시", "마지막 상태 전송을 위해 3초 뒤 서버 전송을 종료합니다")
    time.sleep(3)
    UP_STOP.set()
    workers[1].join(timeout=20)
    if sink:
        sink.close()
    return camera_exit_code


if __name__ == "__main__":
    raise SystemExit(main())
