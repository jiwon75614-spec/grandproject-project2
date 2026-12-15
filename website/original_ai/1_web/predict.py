"""
포큐파인 '도착했을 때 보일까?' 예측 (습성 반영 버전)

예측 대상: N분 뒤 포큐파인 2마리 중 '하나라도' 관람객에게 보일 확률

모델이 보는 정보
  [기본]  A의 구역, A가 그 구역에 머문 시간, 시각, 몇 분 뒤(N)
  [날씨]  지금 날씨·기온·습도·조도, 도착 시점 예보(날씨·기온)
  [습성]  일몰까지 남은 시간, 먹이 시간까지 남은 시간, B의 구역(짝),
          A의 직전 구역, 최근 30분 동안 보였던 비율(활동 중인지 쉬는 중인지),
          주말 여부, 관람객 혼잡도

비교: 이전 모델(기본+날씨) vs 새 모델(기본+날씨+습성)
모델: HistGradientBoosting (랜덤포레스트보다 빠르고 정보끼리의 조합을 잘 잡음)
"""
import json
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

ZONES = ["굴입구", "벽쪽모래", "덤불더미", "타이어은신처", "관람창앞"]
WEATHERS = ["맑음", "흐림", "비"]
VISIBLE = np.array([0, 1, 1, 0, 1])
HORIZONS = [5, 10, 15, 20, 30]
FEED_TIME = 14 * 60            # make_fake_data.py와 같은 값 (실제 일정으로 바꿀 것)
FORECAST_TEMP_ERR = 1.5
FORECAST_WEATHER_ERR = 0.15

BASE = ["zA", "dwell", "hour", "n", "w_now", "temp_now", "humid_now", "light_now", "w_arr", "temp_arr"]
HABIT = ["to_sunset", "to_feed", "zB", "prev_zA", "recent_vis", "weekend", "crowd"]
CATEGORICAL = {"zA", "zB", "prev_zA", "w_now", "w_arr"}


def prepare(df):
    zi = {z: i for i, z in enumerate(ZONES)}
    df = df.copy()
    df["zA"] = df["zone_A"].map(zi)
    df["zB"] = df["zone_B"].map(zi)
    df["w_id"] = df["weather"].map({w: i for i, w in enumerate(WEATHERS)})
    parts = []
    for _, g in df.groupby("day"):
        g = g.copy()
        z = g["zA"].values
        dwell = np.zeros(len(z), int)
        prev = np.full(len(z), -1)
        for i in range(1, len(z)):
            if z[i] == z[i - 1]:
                dwell[i], prev[i] = dwell[i - 1] + 1, prev[i - 1]
            else:
                dwell[i], prev[i] = 0, z[i - 1]
        g["dwell"], g["prev_zA"] = dwell, np.where(prev < 0, z, prev)
        g["recent_vis"] = g["visible_any"].rolling(30, min_periods=1).mean()
        parts.append(g)
    return pd.concat(parts)


def make_pairs(df, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for _, g in df.groupby("day"):
        g = g.reset_index(drop=True)
        for n in HORIZONS:
            now, later = g.iloc[:-n], g.iloc[n:]
            w_arr = later["w_id"].values.copy()
            wrong = rng.random(len(w_arr)) < FORECAST_WEATHER_ERR
            w_arr[wrong] = rng.integers(0, 3, wrong.sum())
            out.append(pd.DataFrame({
                "zA": now["zA"].values, "dwell": now["dwell"].values,
                "hour": now["minute_of_day"].values / 60, "n": n,
                "w_now": now["w_id"].values, "temp_now": now["temp"].values,
                "humid_now": now["humidity"].values, "light_now": now["light"].values,
                "w_arr": w_arr,
                "temp_arr": later["temp"].values + rng.normal(0, FORECAST_TEMP_ERR, len(later)),
                "to_sunset": (now["sunset_minute"] - now["minute_of_day"]).values,
                "to_feed": FEED_TIME - now["minute_of_day"].values,
                "zB": now["zB"].values, "prev_zA": now["prev_zA"].values,
                "recent_vis": now["recent_vis"].values, "weekend": now["weekend"].values,
                "crowd": now["crowd"].values,
                "target": later["visible_any"].values,
            }))
    return pd.concat(out, ignore_index=True)


def train(p, cols):
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                       min_samples_leaf=40, l2_regularization=1.0,
                                       categorical_features=[c in CATEGORICAL for c in cols],
                                       random_state=0)
    m.fit(p[cols], p["target"])
    return m


def accuracy(model, cols, p):
    return ((model.predict_proba(p[cols])[:, 1] > 0.5) == p["target"]).mean()


def predict_for_web(model, state, now, forecast, walk_min):
    """
    state    = {"zone_A": "굴입구", "zone_B": "굴입구", "prev_zone_A": "벽쪽모래", "dwell_A": 40,
                "recent_visible_ratio": 0.0, "time": "15:30", "sunset": "17:20",
                "weekend": True, "crowd": 0.8}
    now      = {"weather": "흐림", "temp": 12, "humidity": 60, "light": 20000}
    forecast = {"weather": "흐림", "temp": 11}    ← 도착 시점 예보
    """
    def mins(s):
        h, m = map(int, s.split(":"))
        return h * 60 + m
    t = mins(state["time"])
    n = min(HORIZONS, key=lambda x: abs(x - walk_min))
    row = pd.DataFrame([{
        "zA": ZONES.index(state["zone_A"]), "dwell": state["dwell_A"], "hour": t / 60, "n": n,
        "w_now": WEATHERS.index(now["weather"]), "temp_now": now["temp"],
        "humid_now": now["humidity"], "light_now": now["light"],
        "w_arr": WEATHERS.index(forecast["weather"]), "temp_arr": forecast["temp"],
        "to_sunset": mins(state["sunset"]) - t, "to_feed": FEED_TIME - t,
        "zB": ZONES.index(state["zone_B"]), "prev_zA": ZONES.index(state["prev_zone_A"]),
        "recent_vis": state["recent_visible_ratio"], "weekend": int(state["weekend"]),
        "crowd": state["crowd"],
    }])
    prob = float(model.predict_proba(row[BASE + HABIT])[0, 1])
    return {"animal": "아프리카 포큐파인", "arrive_in_min": walk_min, "time": state["time"],
            "now_weather": now["weather"], "forecast_weather": forecast["weather"],
            "visible_prob": round(prob, 2)}


if __name__ == "__main__":
    df = prepare(pd.read_csv("fake_porcupine_log.csv"))
    split = int(df["day"].max() * 0.8)
    train_p = make_pairs(df[df["day"] <= split], 0)
    test_p = make_pairs(df[df["day"] > split], 1)

    old = train(train_p, BASE)
    new = train(train_p, BASE + HABIT)

    rows = []
    for n in HORIZONS:
        t = test_p[test_p["n"] == n]
        rows.append({"N분 뒤": n, "이전모델": accuracy(old, BASE, t), "습성반영": accuracy(new, BASE + HABIT, t)})
    feed = test_p[(test_p["to_feed"] - test_p["n"]).between(-20, 10)]
    rows.append({"N분 뒤": "먹이시간 도착", "이전모델": accuracy(old, BASE, feed),
                 "습성반영": accuracy(new, BASE + HABIT, feed)})
    print(f"시험 데이터(학습에 안 쓴 {test_p['n'].size // len(HORIZONS) // 400}일 가량)에서 보일지/안 보일지 맞힌 비율:")
    print(pd.DataFrame(rows).round(3).to_string(index=False), "\n")

    now = {"weather": "흐림", "temp": 10, "humidity": 60, "light": 15000}
    fc = {"weather": "흐림", "temp": 10}
    base_state = {"zone_A": "굴입구", "zone_B": "굴입구", "prev_zone_A": "타이어은신처", "dwell_A": 30,
                  "recent_visible_ratio": 0.0, "sunset": "17:20", "weekend": False, "crowd": 0.3}
    cases = [
        ("평일 12:00, 둘 다 굴에서 쉬는 중", {"time": "12:00"}),
        ("평일 13:45, 먹이 시간 직전", {"time": "13:45"}),
        ("주말 14:40, 관람객 붐빔", {"time": "14:40", "weekend": True, "crowd": 0.95}),
        ("평일 16:30, 해 질 녘 + 굴에서 2시간 쉼", {"time": "16:30", "dwell_A": 120}),
    ]
    examples = []
    print("포큐파인 2마리가 굴에 있을 때, 걸어서 10분 거리에서 '도착하면 보일 확률':")
    for label, ch in cases:
        r = predict_for_web(new, {**base_state, **ch}, now, fc, 10)
        examples.append({"상황": label, **r})
        print(f"  {label}: {r['visible_prob']:.0%}")
    with open("example_web_output.json", "w", encoding="utf-8") as f:
        json.dump(examples, f, ensure_ascii=False, indent=2)
