"""Play the SPOT field demo in sync with a separate video player."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
CAMERA = ROOT / "camera"
SITE = "https://wander-to-wonder-seoul.gladswift1024.chatgpt.site"


def main():
    parser = argparse.ArgumentParser(description="SPOT 14초 현장 영상 동기화 시연")
    parser.add_argument("--video", type=Path, default=ROOT / "videos" / "porcupine_field_demo.mp4")
    parser.add_argument("--weights", type=Path, help="로컬 MegaDetector V6 가중치")
    parser.add_argument("--connection-file", type=Path, default=ROOT / "spot-device.json",
                        help="기존 SPOT 장치 연결 파일의 경로")
    parser.add_argument("--upload", action="store_true", help="현재 운영 SPOT 사이트에 전송")
    parser.add_argument("--live-inference", action="store_true", help="재생용 저장 결과 대신 지금 MegaDetector를 직접 실행")
    parser.add_argument("--show", action="store_true", help="직접 분석 모드에서만 영상 창 표시")
    parser.add_argument("--no-show", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    video = args.video.resolve()
    if not video.is_file():
        parser.error(f"영상을 찾을 수 없어요. 파일 위치: {video}")
    if args.weights and not args.weights.is_file():
        parser.error(f"가중치를 찾을 수 없어요. 파일 위치: {args.weights.resolve()}")
    if (args.weights or args.show) and not args.live_inference:
        parser.error("--weights와 --show는 --live-inference에서 사용하세요.")
    env = dict(os.environ)
    if args.upload and not env.get("PORCUPINE_API_TOKEN"):
        credential = args.connection_file.resolve()
        if not credential.is_file():
            parser.error(f"기존 장치 연결 파일을 찾을 수 없어요: {credential}")
        env["PORCUPINE_API_TOKEN"] = credential.read_text(encoding="utf-8").strip()
        if not env["PORCUPINE_API_TOKEN"]:
            parser.error("spot-device.json 연결 파일이 비어 있어요.")

    logs = CAMERA / "run_field_demo"
    logs.mkdir(exist_ok=True)
    logs = Path(tempfile.mkdtemp(prefix="session-", dir=logs))
    if not args.live_inference:
        sys.path.insert(0, str(CAMERA))
        from field_replay import run_replay
        try:
            return run_replay(ROOT, video, logs, SITE if args.upload else None, env)
        except (OSError, ValueError) as error:
            parser.exit(1, f"{error}\n")

    common = ["--camera", str(video), "--zones", str(CAMERA / "zones_field_1128.json"),
              "--out-dir", str(logs), "--pace", "sample"]
    camera_options = [
        "--sample-period", "3", "--lost-grace", "4", "--hold-and-replay", "--cuts", "none",
        "--status-log", "--max-errors", "1",
    ]
    if args.weights:
        camera_options += ["--weights", str(args.weights.resolve())]
    if args.show and not args.no_show:
        camera_options += ["--show"]
    print(f"현장 녹화 영상: {video.name} · 영상 끝나면 유지 · Enter로 다시 시작 · Ctrl+C로 종료", flush=True)
    print(f"기록 폴더: {logs}", flush=True)
    if args.upload:
        command = [str(CAMERA / "run_pipeline.py"), *common, "--site", SITE, "--heartbeat", "2",
                   "--frame-log", str(logs / "frames.jsonl"), "--max-restarts", "1",
                   "--log-file", str(logs / "pipeline.log"), "--extra", *camera_options]
    else:
        command = [str(CAMERA / "live_camera.py"), *common, "--frame-log", str(logs / "frames.jsonl"), *camera_options]
    return subprocess.call([sys.executable, *command], cwd=ROOT, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
