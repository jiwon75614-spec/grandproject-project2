"""
실시간 웹캠 → 포큐파인 검출 → 위치 추정 → 피지컬 맵 LED + 웹용 상태 파일

흐름
  웹캠 프레임 (1초에 1번)
   → MegaDetector: 동물 박스 찾기
   → PorcupineTracker: 보임/안 보임, 구역, 숨은 곳 추정
   → 아두이노로 LED 신호 ('1' 보임 / '0' 안 보임)
   → live_state.json: 웹 예측 API가 읽어 갈 현재 상태 (predict_for_web의 state)
   → real_porcupine_log.csv: 1분마다 기록 → 쌓이면 진짜 학습 데이터

설치 (인터넷 되는 컴퓨터에서)
  pip install opencv-python pyserial PytorchWildlife
  ※ MegaDetector 불러오는 부분(load_detector)은 PytorchWildlife 버전에 따라
    함수 이름이 다를 수 있음. 설치한 버전의 공식 예제와 맞춰서 확인할 것.

실행
  python live_camera.py --camera 0 --serial COM3      (윈도우)
  python live_camera.py --camera 0 --serial /dev/ttyUSB0   (맥/리눅스)
  python live_camera.py --camera 0                     (아두이노 없이 테스트)
"""
import argparse
import csv
import datetime as dt
import json
import os
import time

import cv2
from tracker import PorcupineTracker

CONF_THRESHOLD = 0.3     # 이 확신도 이상인 박스만 동물로 인정
DETECT_EVERY_SEC = 1.0


def load_detector():
    """MegaDetector v6 (동물/사람/차량 검출). 동물(class 0) 박스만 돌려줌."""
    from PytorchWildlife.models import detection as pw_detection
    model = pw_detection.MegaDetectorV6(device="cpu", pretrained=True, version="MDV6-yolov10-e")

    def detect(frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        res = model.single_image_detection(rgb)
        det = res["detections"]
        boxes = []
        for box, cls, conf in zip(det.xyxy, det.class_id, det.confidence):
            if int(cls) == 0 and conf >= CONF_THRESHOLD:
                boxes.append(tuple(float(v) for v in box))
        return boxes
    return detect


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", default=0, help="웹캠 번호 또는 영상 파일 경로")
    ap.add_argument("--serial", default=None, help="아두이노 포트 (없으면 LED 생략)")
    ap.add_argument("--zones", default="zones.json")
    ap.add_argument("--show", action="store_true", help="화면에 박스·구역 표시")
    args = ap.parse_args()

    cam = cv2.VideoCapture(int(args.camera) if str(args.camera).isdigit() else args.camera)
    detect = load_detector()
    tracker = PorcupineTracker(args.zones)

    ser = None
    if args.serial:
        import serial
        ser = serial.Serial(args.serial, 9600, timeout=1)
        time.sleep(2)   # 아두이노 재시작 대기

    new_log = not os.path.exists("real_porcupine_log.csv")
    log_f = open("real_porcupine_log.csv", "a", newline="", encoding="utf-8-sig")
    log = csv.writer(log_f)
    if new_log:
        log.writerow(["date", "time", "zone_A", "zone_B", "visible_any"])

    t0 = time.time()
    last_led, last_log_min = None, None
    while True:
        ok, frame = cam.read()
        if not ok:
            break
        now = time.time()
        boxes = detect(frame)
        led = tracker.update(now - t0, boxes)["visible"]

        if ser and led != last_led:
            ser.write(b"1" if led else b"0")
        last_led = led

        state = tracker.model_state()
        with open("live_state.json", "w", encoding="utf-8") as f:
            json.dump({"updated": dt.datetime.now().isoformat(timespec="seconds"),
                       "visible": led, "animals": tracker.animals(), "state": state},
                      f, ensure_ascii=False, indent=2)

        stamp = dt.datetime.now()
        if stamp.strftime("%H:%M") != last_log_min:
            last_log_min = stamp.strftime("%H:%M")
            log.writerow([stamp.date().isoformat(), last_log_min, state["zone_A"], state["zone_B"], int(led)])
            log_f.flush()

        if args.show:
            for b in boxes:
                cv2.rectangle(frame, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), (0, 255, 0), 2)
            for name, poly in tracker.zones.items():
                pts = [(int(x), int(y)) for x, y in poly]
                cv2.polylines(frame, [__import__("numpy").array(pts)], True, (255, 200, 0), 1)
                cv2.putText(frame, name.encode("ascii", "ignore").decode() or "zone", pts[0],
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 200, 0), 1)
            cv2.imshow("SPOT porcupine", frame)
            if cv2.waitKey(1) == 27:   # ESC
                break

        time.sleep(max(0, DETECT_EVERY_SEC - (time.time() - now)))

    log_f.close()
    cam.release()


if __name__ == "__main__":
    main()
