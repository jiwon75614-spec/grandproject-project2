"""Play saved detector boxes on their original video timeline."""

from datetime import datetime, timezone
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import uuid

from replay_analysis import replay_records


def run_replay(root, video, logs, site, env):
    camera = root / "camera"
    cache = json.loads((camera / "field_demo_detections.json").read_text(encoding="utf-8"))
    with video.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if digest != cache["video_sha256"]:
        raise ValueError("저장된 분석은 ZIP에 들어 있는 원본 영상과만 맞아요. 다른 영상은 --live-inference를 사용하세요.")
    duration, interval = cache["video_duration_sec"], cache["sample_interval_sec"]
    rows = list(replay_records(cache["records"], camera / "zones_field_1128.json",
                               lost_grace_sec=cache["lost_grace_sec"]))
    first_confirmation = next((index for index, row in enumerate(rows) if row["tracking"]["visibility_basis"] == "DETECTED"), None)
    if first_confirmation is None or not rows or rows[-1]["tracking"]["observation_status"] != "HIDDEN":
        raise ValueError("이 영상의 저장된 분석에서 보임 → 안 보임 전환을 확인할 수 없어요.")
    # Before the first actual detection, leave the site's existing state in place.
    rows = rows[first_confirmation:]
    state_file = logs / "live_state.json"
    process = None
    if site:
        subprocess_env = {**env, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        process = subprocess.Popen([
            sys.executable, str(root / "backend/spot_porcupine/camera_upload.py"),
            "--file", str(state_file), "--site", site, "--interval", "0.25", "--heartbeat", "2",
        ], env=subprocess_env, **group)
    else:
        print("로컬 연습입니다. 사이트 전송 없이 재생합니다.", flush=True)

    session, seq, last, last_frame_at, last_observed_at = None, 0, None, None, None

    def emit(row, status="OK", holding=False):
        nonlocal seq, last, last_frame_at, last_observed_at
        if process and process.poll() is not None:
            raise OSError("사이트 전송 프로그램이 종료됐어요. 터미널의 연결 오류를 확인하세요.")
        seq += 1
        now = datetime.now(timezone.utc).isoformat()
        if not holding and status == "OK":
            last_frame_at = now
            if row["tracking"]["visibility_basis"] == "DETECTED":
                last_observed_at = now
        doc = {
            "updated": now, "visible": row["visible"], "animals": row["animals"], "state": row["state"],
            "schema": "spot-live-state/2", "session_id": session, "seq": seq,
            "source": {
                "type": "RECORDED_VIDEO", "label": video.name, "pace": "recorded-results-replay",
                "replay_policy": "TRACKER_REPLAY", "video_time_sec": row["t"],
                "video_duration_sec": duration, "frame_index": row["frame_index"],
            },
            "analysis": {
                "status": status, "detector": "MegaDetector V6", "detector_mode": "CACHED_INFERENCE",
                "demo_holding": holding, "last_frame_at": last_frame_at,
                "frame_interval_sec": interval, "conf_threshold": row["conf_threshold"],
                "animal_boxes": len(row["used_boxes"]),
            },
            "tracking": row["tracking"], "last_observed_at": last_observed_at,
        }
        temporary = state_file.with_suffix(".tmp")
        temporary.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        temporary.replace(state_file)
        last = row

    def wait_for_next():
        stopped = threading.Event()
        errors = []

        def pulse():
            while not stopped.wait(8):
                try:
                    emit(rows[-1], holding=True)
                except OSError as error:
                    errors.append(error)
                    print(error, flush=True)
                    return

        emit(rows[-1], holding=True)
        thread = threading.Thread(target=pulse, daemon=True)
        thread.start()
        try:
            input("마지막 상태와 확률 유지 중 · 플레이어를 0초로 돌린 뒤 Enter로 다음 시연 · 종료 Control+C\n")
        finally:
            stopped.set()
            thread.join()
        if errors:
            raise errors[0]

    try:
        print("준비 완료 · 저장된 MegaDetector 분석 재생 · 도착 확률은 서버에서 계산", flush=True)
        input("별도 플레이어를 0초에 멈춰 두고, 영상 재생과 동시에 여기에 Enter를 누르세요.\n")
        while True:
            session = "field-" + uuid.uuid4().hex
            seq, last_frame_at, last_observed_at = 0, None, None
            previous = None
            start = time.monotonic()
            for row in rows:
                time.sleep(max(0, start + row["t"] - time.monotonic()))
                emit(row)
                if previous != row["visible"]:
                    print("영상 %.1f초 · %s" % (row["t"], "보임" if row["visible"] else "안 보임"), flush=True)
                    previous = row["visible"]
            time.sleep(max(0, start + duration - time.monotonic()))
            wait_for_next()
    except (KeyboardInterrupt, EOFError):
        print("\n시연 종료", flush=True)
    finally:
        if last is not None and (not process or process.poll() is None):
            emit(last, "STOPPED")
            if process:
                time.sleep(1.5)
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    return 0
