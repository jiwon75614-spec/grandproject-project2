"""
실시간 웹캠 → 포큐파인 검출 → 위치 추정 → 피지컬 맵 LED + 웹용 상태 파일

흐름
  웹캠 프레임 (1초에 1번) 또는 녹화 영상 프레임
   → MegaDetector: 동물 박스 찾기
   → PorcupineTracker: 보임/안 보임, 구역, 숨은 곳 추정
   → TrackingMonitor: 관측/추정 구분, 구역별 체류시간, 추적 불확실성
   → 아두이노로 LED 신호 ('1' 보임 / '0' 안 보임)
   → live_state.json: 웹 예측 API가 읽어 갈 현재 상태 (predict_for_web의 state + 확장 필드)
   → real_porcupine_log.csv: 1분마다 기록 → 쌓이면 진짜 학습 데이터 (실시간 카메라일 때만)
     녹화 영상은 recorded_test_log.csv에 따로 기록 (실측 로그와 섞지 않음)

설치
  pip install -r requirements.txt
  MegaDetector V6 가중치(MDV6-yolov10-e-1280.pt)가 torch hub checkpoints 폴더에 있거나
  --weights로 경로를 주면 인터넷 없이 실행됨

실행
  python live_camera.py --camera 0 --serial COM3                      (실시간 웹캠, 윈도우)
  python live_camera.py --camera 0                                    (실시간 웹캠, 아두이노 없이)
  python live_camera.py --camera 영상.mp4 --zones zones_video18_proposed.json   (녹화 영상 테스트)
"""
import argparse
import csv
import datetime as dt
import json
import os
import signal
import sys
import threading
import time
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import cv2
import numpy as np
from recorded_video import detect_cuts, segment_index
from tracker import LOST_GRACE_SEC, PorcupineTracker
from tracking_monitor import TrackingMonitor

CONF_THRESHOLD = 0.1     # 이 확신도 이상인 박스만 동물로 인정 (0.3→0.1: 임시 기준 59장에서 틀린 탐지 없이 놓침이 줄어듦, evaluation/results/pr_sweep.csv)
DETECT_EVERY_SEC = 1.0
RAW_KEEP_CONF = 0.05
PERSON_BLUR_CONF = 0.2
SCHEMA = "spot-live-state/2"
KST = ZoneInfo("Asia/Seoul")
DETECTOR_NAME = "MegaDetector V6 (MDV6-yolov10-e)"
STOP = {"flag": False}
DEMO_HOLD_HEARTBEAT_SEC = 8.0


def listen_for_replay(event):
    """Read terminal Enter without blocking the analysis or GUI thread."""
    try:
        while True:
            chunk = os.read(sys.stdin.fileno(), 4096)
            if not chunk:
                return
            if b"\n" in chunk or b"\r" in chunk:
                event.set()
    except (OSError, ValueError):
        return


def recording_session():
    return dt.datetime.now(KST).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]


def now_kst():
    return dt.datetime.now(KST).replace(tzinfo=None).isoformat(timespec="milliseconds")


def load_detector(device="cpu", weights=None):
    """MegaDetector v6 (동물/사람/차량 검출). 원본과 같은 모델 버전."""
    from PytorchWildlife.models import detection as pw_detection
    model = pw_detection.MegaDetectorV6(weights=weights, device=device, pretrained=True, version="MDV6-yolov10-e")

    def detect(frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        res = model.single_image_detection(rgb, det_conf_thres=RAW_KEEP_CONF)
        det = res["detections"]
        return [{"cls": int(c), "conf": round(float(s), 4), "xyxy": [round(float(v), 1) for v in b]}
                for b, c, s in zip(det.xyxy, det.class_id, det.confidence)]
    return detect


def load_cache(path):
    cache = {}
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    cache[int(r["frame_index"])] = r["detections"]
                except (ValueError, KeyError, TypeError):
                    continue
    return cache


class FrameSource:
    def __init__(self, spec, pace, every, start, end, speed, sample_period=0.0):
        self.spec = str(spec)
        self.is_live = self.spec.isdigit() or self.spec.lower().startswith(("rtsp://", "http://", "https://"))
        self.pace, self.every, self.start, self.end, self.speed = pace, every, start, end, speed
        self.cap = None
        self.ended = False
        self.last_t = None
        self.sample_period = sample_period
        self.next_sample_at = None
        self.wall0 = None
        self.pos = -1
        self.fps = 0.0
        self.n = 0

    def open(self):
        if self.cap is not None:
            self.cap.release()
        self.cap = cv2.VideoCapture(int(self.spec) if self.spec.isdigit() else self.spec)
        if not self.cap.isOpened():
            return False
        if self.is_live:
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if self.wall0 is None:
                self.wall0 = time.monotonic()
        else:
            self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
            self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self.pos = -1
        return True

    def rewind(self):
        self.ended = False
        self.last_t = self.wall0 = self.next_sample_at = None
        return self.open()

    @property
    def duration(self):
        return self.n / self.fps if self.fps else None

    def read(self):
        if self.is_live:
            if self.cap is None:
                return False, None, None, None
            ok, frame = self.cap.read()
            if not ok:
                return False, None, None, None
            if self.wall0 is None:
                self.wall0 = time.monotonic()
            return True, frame, time.monotonic() - self.wall0, None
        if self.ended:
            return False, None, None, None
        target = self.start if self.last_t is None else self.last_t + self.every
        if self.pace == "realtime":
            if self.wall0 is None:
                self.wall0 = time.monotonic()
            now_video = self.start + (time.monotonic() - self.wall0) * self.speed
            if now_video < target:
                time.sleep((target - now_video) / self.speed)
            else:
                target = now_video
        idx = int(round(target * self.fps))
        if idx >= self.n or (self.end is not None and target > self.end):
            self.ended = True
            return False, None, None, None
        if self.pace == "sample" and self.sample_period:
            if self.next_sample_at is not None:
                time.sleep(max(0.0, self.next_sample_at - time.monotonic()))
            self.next_sample_at = time.monotonic() + self.sample_period
        while self.pos < idx:
            if not self.cap.grab():
                self.ended = True
                return False, None, None, None
            self.pos += 1
        ok, frame = self.cap.retrieve()
        if not ok:
            self.ended = True
            return False, None, None, None
        self.last_t = idx / self.fps
        return True, frame, self.last_t, idx


def atomic_write_json(path, doc):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05)
    os.replace(tmp, path)


def to_zone_coords(box, frame_w, frame_h, image_size):
    if not image_size:
        return tuple(box)
    sx, sy = image_size[0] / frame_w, image_size[1] / frame_h
    return (box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy)


def blur_people(frame, dets):
    for d in dets:
        if d["cls"] == 1 and d["conf"] >= PERSON_BLUR_CONF:
            x1, y1, x2, y2 = [int(v) for v in d["xyxy"]]
            roi = frame[max(0, y1):max(0, y2), max(0, x1):max(0, x2)]
            if roi.size:
                frame[max(0, y1):max(0, y2), max(0, x1):max(0, x2)] = cv2.GaussianBlur(roi, (51, 51), 30)
    return frame


def draw_overlay(frame, tracker, used, image_size):
    h, w = frame.shape[:2]
    sx, sy = (w / image_size[0], h / image_size[1]) if image_size else (1, 1)
    for name, poly in tracker.zones.items():
        pts = [(int(x * sx), int(y * sy)) for x, y in poly]
        cv2.polylines(frame, [np.array(pts)], True, (255, 200, 0), 2)
    for name, (x, y) in tracker.entrances.items():
        cv2.circle(frame, (int(x * sx), int(y * sy)), 10, (0, 0, 255), 2)
    for b in used:
        cv2.rectangle(frame, (int(b[0] * sx), int(b[1] * sy)), (int(b[2] * sx), int(b[3] * sy)), (0, 255, 0), 3)
    for tr in tracker.tracks:
        if tr.visible and tr.point is not None:
            cv2.putText(frame, tr.name, (int(tr.point[0] * sx), int(tr.point[1] * sy) + 30), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
    return frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", default=0, help="웹캠 번호, 스트림 주소 또는 녹화 영상 파일 경로")
    ap.add_argument("--serial", default=None, help="아두이노 포트 (없으면 LED 생략)")
    ap.add_argument("--zones", default="zones.json")
    ap.add_argument("--show", action="store_true", help="화면에 박스·구역 표시")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--state-file", default="live_state.json")
    ap.add_argument("--every", type=float, default=DETECT_EVERY_SEC)
    ap.add_argument("--conf", type=float, default=CONF_THRESHOLD)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--weights", default=None)
    ap.add_argument("--pace", choices=["realtime", "sample"], default="realtime")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--sample-period", type=float, default=0.0, help="순차 샘플 분석 사이 최소 실제 시간(초)")
    ap.add_argument("--lost-grace", type=float, default=LOST_GRACE_SEC)
    ap.add_argument("--end-hold", type=float, default=0.0, help="녹화 종료 상태를 보내기 전 마지막 관찰을 유지할 실제 초")
    ap.add_argument("--hold-and-replay", action="store_true", help="녹화 분석 후 유지, Enter로 처음부터 다시 분석")
    ap.add_argument("--status-log", action="store_true", help="터미널에 실제 분석한 프레임의 가시성 출력")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--cuts", default="auto", help="auto | none | 컷 시각 JSON 파일")
    ap.add_argument("--det-cache", default=None)
    ap.add_argument("--frame-log", default=None)
    ap.add_argument("--debug-dir", default=None)
    ap.add_argument("--debug-every", type=int, default=10)
    ap.add_argument("--max-errors", type=int, default=0)
    args = ap.parse_args()
    if not (0 < args.speed <= 10 and 0 < args.lost_grace <= 120 and 0 <= args.end_hold <= 60
            and 0 <= args.sample_period <= 30):
        ap.error("재생 속도, 미탐 유예 또는 종료 대기 시간이 범위를 벗어났어요.")

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / args.state_file
    zones_cfg = json.load(open(args.zones, encoding="utf-8"))
    image_size = zones_cfg.get("image_size")
    tracker = PorcupineTracker(args.zones, lost_grace_sec=args.lost_grace)
    monitor = TrackingMonitor(tracker)
    src = FrameSource(args.camera, args.pace, args.every, args.start, args.end, args.speed, args.sample_period)
    if args.hold_and_replay and (src.is_live or args.det_cache):
        ap.error("시연 유지·반복은 녹화 영상의 실행 중 추론에만 사용할 수 있어요.")
    if not src.open() and not src.is_live:
        print("영상 파일을 열 수 없습니다:", args.camera, flush=True)
        raise SystemExit(2)
    kind = "LIVE_CAMERA" if src.is_live else "RECORDED_VIDEO"
    label = "카메라 입력" if src.is_live else Path(src.spec).name
    cuts = []
    if not src.is_live and args.cuts != "none":
        if args.cuts == "auto":
            cuts = detect_cuts(src.spec, cache_path=str(out / (Path(src.spec).stem + ".cuts.json")))
        else:
            cuts = json.load(open(args.cuts, encoding="utf-8"))["cuts"]
        print("녹화 영상 편집 경계(컷) %d개 감지" % len(cuts), flush=True)
    cache = load_cache(args.det_cache)
    detect = None
    # Load weights before starting the playback clock; model downloads must not skip the video.
    if not cache:
        print("검출 모델 준비 중 (최초 실행 시 내려받을 수 있어요)", flush=True)
        detect = load_detector(args.device, args.weights)
    session = recording_session()
    replay_requested = threading.Event()
    if args.hold_and_replay:
        threading.Thread(target=listen_for_replay, args=(replay_requested,), daemon=True).start()
    frame_log = open(args.frame_log, "a", encoding="utf-8") if args.frame_log else None
    if args.debug_dir:
        Path(args.debug_dir).mkdir(parents=True, exist_ok=True)

    ser = None
    if args.serial:
        try:
            import serial
            ser = serial.Serial(args.serial, 9600, timeout=1)
            time.sleep(2)   # 아두이노 재시작 대기
        except Exception as e:
            print("아두이노 연결 실패, LED 없이 계속:", type(e).__name__, flush=True)
            ser = None

    log_name = "real_porcupine_log.csv" if src.is_live else "recorded_test_log.csv"
    log_path = out / log_name
    new_log = not log_path.exists()
    log_f = open(log_path, "a", newline="", encoding="utf-8-sig")
    log = csv.writer(log_f)
    if new_log:
        log.writerow(["date", "time", "zone_A", "zone_B", "visible_any"] if src.is_live
                     else ["date", "time", "zone_A", "zone_B", "visible_any", "source", "video_time_sec", "session_id"])

    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: STOP.update(flag=True))

    seq = 0
    frames_done = 0
    errors = 0
    last_led, last_log_key = None, None
    last_led_at = 0.0
    input_interrupted = False
    last_seg = None
    last_frame_at = None
    infer_sec = None
    detector_mode = "LIVE_INFERENCE"
    backoff = 1.0
    used = []
    animals = monitor.animals_detail()

    def emit(status, t=None, frame_index=None, note=None, demo_holding=False):
        nonlocal seq
        seq += 1
        st = tracker.model_state()
        src_info = {"type": kind, "label": label, "pace": args.pace if not src.is_live else "live"}
        if not src.is_live:
            src_info.update({"video_time_sec": None if t is None else round(t, 3),
                             "video_duration_sec": round(src.duration, 3) if src.duration else None,
                             "frame_index": frame_index,
                             "segment_index": last_seg, "segment_count": len(cuts) + 1})
        doc = {
            "updated": now_kst(),
            "visible": any(a["visible"] for a in animals),
            "animals": animals,
            "state": st,
            "schema": SCHEMA,
            "seq": seq,
            "session_id": session,
            "source": src_info,
            "analysis": {
                "status": status,
                "note": note,
                "detector": DETECTOR_NAME,
                "detector_mode": detector_mode,
                "conf_threshold": args.conf,
                "frame_interval_sec": args.every,
                "frames_processed": frames_done,
                "last_frame_at": last_frame_at,
                "infer_sec": infer_sec,
                "animal_boxes": len(used),
            },
            "tracking": monitor.summary(animals),
            "visibility": {
                "recent_ratio_30min": st["recent_visible_ratio"],
                "recent_ratio_5min": monitor.recent_ratio(300),
                "basis": "tracker.history, 분석한 프레임 단위",
            },
            "last_observed_at": monitor.last_observed_at,
        }
        if demo_holding:
            doc["analysis"]["demo_holding"] = True
        atomic_write_json(state_path, doc)
        return doc

    print("분석 시작: %s (%s) · 세션 %s" % (label, kind, session), flush=True)
    while not STOP["flag"]:
        ok, frame, t, idx = src.read()
        if not ok:
            if not src.is_live and src.ended:
                if args.hold_and_replay and frames_done:
                    replay_requested.clear()
                    print("영상 종료 · 마지막 관찰 상태와 확률 유지 중 · Enter 또는 R로 다시 시작 · Ctrl+C로 종료", flush=True)
                    heartbeat_at = 0.0
                    while not STOP["flag"] and not replay_requested.is_set():
                        if time.monotonic() >= heartbeat_at:
                            emit("OK", t=src.last_t, frame_index=src.pos, demo_holding=True)
                            heartbeat_at = time.monotonic() + DEMO_HOLD_HEARTBEAT_SEC
                        if args.show:
                            key = cv2.waitKey(100)
                            if key in (10, 13, ord("r"), ord("R")):
                                replay_requested.set()
                            elif key == 27:
                                STOP["flag"] = True
                        else:
                            replay_requested.wait(0.1)
                    if STOP["flag"]:
                        break
                    if not src.rewind():
                        emit("CAMERA_LOST", note="녹화 영상을 다시 열지 못했어요")
                        break
                    session = recording_session()
                    tracker.reset(args.start)
                    monitor = TrackingMonitor(tracker)
                    animals = monitor.animals_detail()
                    seq = frames_done = errors = 0
                    last_log_key = last_seg = None
                    print("영상 처음부터 다시 분석 · 세션 " + session, flush=True)
                    continue
                if args.end_hold and frames_done:
                    print("마지막 분석 표시를 확인할 수 있도록 %.0f초 기다립니다." % args.end_hold, flush=True)
                    deadline = time.monotonic() + args.end_hold
                    while not STOP["flag"] and time.monotonic() < deadline:
                        if args.show:
                            if cv2.waitKey(100) == 27:
                                break
                        else:
                            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
                emit("ENDED", t=src.last_t, note="녹화 영상 재생이 끝났습니다")
                print("녹화 영상 분석 종료 · 처리 프레임 %d" % frames_done, flush=True)
                break
            input_interrupted = True
            if ser:
                try:
                    ser.write(b"0")
                except Exception:
                    pass
            emit("CAMERA_LOST", note="카메라 프레임을 받지 못했습니다")
            print("카메라 입력 끊김 · %.0f초 뒤 다시 연결" % backoff, flush=True)
            time.sleep(backoff)
            backoff = min(backoff * 2, 30.0)
            src.open()
            continue
        backoff = 1.0
        loop_started = time.time()
        last_frame_at = now_kst()
        try:
            if idx is not None and idx in cache:
                dets = cache[idx]
                detector_mode = "CACHED_INFERENCE"
                infer_sec = None
            else:
                if detect is None:
                    detect = load_detector(args.device, args.weights)
                t0 = time.time()
                dets = detect(frame)
                infer_sec = round(time.time() - t0, 3)
                detector_mode = "LIVE_INFERENCE"
        except Exception as e:
            errors += 1
            emit("DETECTOR_ERROR", t=t, frame_index=idx, note=type(e).__name__)
            print("검출 오류:", type(e).__name__, flush=True)
            if args.max_errors and errors >= args.max_errors:
                raise SystemExit(1)
            time.sleep(1.0)
            continue
        h, w = frame.shape[:2]
        used = [to_zone_coords(d["xyxy"], w, h, image_size) for d in dets if d["cls"] == 0 and d["conf"] >= args.conf]
        if cuts and not src.is_live:
            seg = segment_index(cuts, t)
            if last_seg is not None and seg != last_seg:
                monitor.segment_boundary(t)
            last_seg = seg
        if input_interrupted:
            monitor.segment_boundary(t)
            input_interrupted = False
        led = monitor.update(t, used, last_frame_at)["visible"]
        animals = monitor.animals_detail()
        frames_done += 1

        led = bool(monitor.matched)  # UNKNOWN is fail-safe OFF, never a claimed fresh sighting.
        if ser and (led != last_led or time.monotonic() - last_led_at >= 10):
            try:
                ser.write(b"1" if led else b"0")
                last_led_at = time.monotonic()
            except Exception as e:
                print("LED 신호 전송 실패, LED 없이 계속:", type(e).__name__, flush=True)
                ser = None
        last_led = led

        doc = emit("OK", t=t, frame_index=idx)
        st = doc["state"]
        if args.status_log:
            status = doc["tracking"]["observation_status"]
            status_label = {"VISIBLE": "보임", "HIDDEN": "안 보임", "UNKNOWN": "확인되지 않음"}[status]
            print("영상 %.2f초 · %s · 동물 탐지 %d개" % (t, status_label, len(used)), flush=True)
        if src.is_live:
            stamp = dt.datetime.now(KST)
            key = stamp.strftime("%H:%M")
            if key != last_log_key:
                last_log_key = key
                log.writerow([stamp.date().isoformat(), key, st["zone_A"], st["zone_B"], int(led)])
                log_f.flush()
        else:
            key = int(t // 60)
            if key != last_log_key:
                last_log_key = key
                stamp = dt.datetime.now(KST)
                log.writerow([stamp.date().isoformat(), stamp.strftime("%H:%M"), st["zone_A"], st["zone_B"], int(led), kind, round(t, 1), session])
                log_f.flush()

        if frame_log:
            frame_log.write(json.dumps({
                "seq": doc["seq"], "session_id": session, "frame_index": idx, "t": round(t, 3),
                "wall": last_frame_at, "segment_index": last_seg, "detector_mode": detector_mode,
                "infer_sec": infer_sec, "frame_size": [w, h], "image_size": image_size,
                "detections": dets, "used_boxes": [[round(v, 1) for v in b] for b in used],
                "matched": sorted(monitor.matched), "visible": doc["visible"], "animals": animals,
                "state": st, "tracking": doc["tracking"],
            }, ensure_ascii=False) + "\n")
            frame_log.flush()

        if args.debug_dir and frames_done % max(1, args.debug_every) == 0:
            img = blur_people(frame.copy(), dets)
            draw_overlay(img, tracker, used, image_size)
            cv2.imwrite(str(Path(args.debug_dir) / ("frame_%06d.jpg" % (idx if idx is not None else frames_done))),
                        cv2.resize(img, (1280, int(1280 * h / w))), [cv2.IMWRITE_JPEG_QUALITY, 85])

        if args.show:
            img = draw_overlay(blur_people(frame.copy(), dets), tracker, used, image_size)
            cv2.imshow("SPOT porcupine", img)
            if cv2.waitKey(1) == 27:   # ESC
                break

        if src.is_live:
            time.sleep(max(0, args.every - (time.time() - loop_started)))

    if ser:
        try:
            ser.write(b"0")
            ser.close()
        except Exception:
            pass
    if STOP["flag"]:
        emit("STOPPED", t=src.last_t if not src.is_live else None, note="분석 프로그램이 종료됐습니다")
        print("분석 중단 요청으로 종료", flush=True)
    log_f.close()
    if frame_log:
        frame_log.close()
    if src.cap is not None:
        src.cap.release()


if __name__ == "__main__":
    main()
