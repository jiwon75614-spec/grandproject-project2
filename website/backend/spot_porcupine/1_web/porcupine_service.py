"""
웹사이트에서 부를 연결 파일 (프레임워크 상관없이 함수 하나만 부르면 됨)

    from porcupine_service import get_porcupine_status
    result = get_porcupine_status(walk_min=12, now_weather={...}, forecast={...},
                                  sunset="17:20", crowd=0.4)

하는 일
  1) live_state.json(카메라가 갱신)에서 지금 보이는지 + 포큐파인 위치를 읽음
     - 파일이 없거나 2분 넘게 안 바뀌었으면 demo_live_state.json으로 대체 (camera_connected=False)
  2) 저장된 모델(porcupine_model.joblib)로 '도착했을 때 보일 확률' 계산
  3) 웹 팝업에 바로 쓸 JSON을 돌려줌

모델은 처음 부를 때 한 번만 불러옴 (요청마다 학습하지 않음)
"""
import datetime as dt
import json
import os

import joblib
import predict as P

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(HERE, "porcupine_model.joblib")
LIVE_STATE_PATH = os.environ.get("PORCUPINE_LIVE_STATE", os.path.join(HERE, "live_state.json"))
DEMO_STATE_PATH = os.path.join(HERE, "demo_live_state.json")
STALE_SEC = 120
OPEN, CLOSE = 10 * 60, 17 * 60          # 모델 학습 범위 (관람 시간)

_model = None


def _load_model():
    global _model
    if _model is None:
        _model = joblib.load(MODEL_PATH)["model"]
    return _model


def _read_live_state(now):
    try:
        with open(LIVE_STATE_PATH, encoding="utf-8") as f:
            live = json.load(f)
        age = (now - dt.datetime.fromisoformat(live["updated"])).total_seconds()
        if age <= STALE_SEC:
            return live, True
    except (FileNotFoundError, KeyError, ValueError):
        pass
    with open(DEMO_STATE_PATH, encoding="utf-8") as f:
        return json.load(f), False


def get_porcupine_status(walk_min, now_weather, forecast, sunset, crowd=0.3, now=None):
    """
    walk_min    : 사용자 위치 → 포큐파인 우리까지 도보 시간(분)
    now_weather : {"weather": "맑음|흐림|비", "temp": °C, "humidity": %, "light": lux}
    forecast    : {"weather": "맑음|흐림|비", "temp": °C}   ← 도착 시점 예보
    sunset      : 오늘 일몰 "HH:MM"
    crowd       : 관람객 혼잡도 0~1 (아직 실시간 값 없음 → 데모값)
    """
    now = now or dt.datetime.now()
    live, camera_ok = _read_live_state(now)
    minute = now.hour * 60 + now.minute
    to_feed = P.FEED_TIME - minute

    result = {
        "animal": "아프리카 포큐파인",
        "visible_now": bool(live["visible"]),
        "camera_connected": camera_ok,
        "feeding_soon": 0 <= to_feed <= 30,
        "pilot": True,                         # 가짜 데이터로 학습한 시범 예측
        "arrive_in_min": walk_min,
        "forecast_weather": forecast["weather"],
        "visible_prob": None,
        "message": None,
    }
    if not (OPEN <= minute < CLOSE):
        result["message"] = "관람 시간이 아니에요"
        return result

    state = dict(live["state"])
    state.update({"time": now.strftime("%H:%M"), "sunset": sunset,
                  "weekend": now.weekday() >= 5, "crowd": crowd})
    pred = P.predict_for_web(_load_model(), state, now_weather, forecast, walk_min)
    result["visible_prob"] = pred["visible_prob"]
    return result


if __name__ == "__main__":
    # 동작 확인용
    demo_now = dt.datetime(2026, 11, 20, 13, 45)
    print(json.dumps(get_porcupine_status(
        walk_min=12,
        now_weather={"weather": "흐림", "temp": 9, "humidity": 60, "light": 15000},
        forecast={"weather": "흐림", "temp": 9},
        sunset="17:17", crowd=0.3, now=demo_now), ensure_ascii=False, indent=2))
