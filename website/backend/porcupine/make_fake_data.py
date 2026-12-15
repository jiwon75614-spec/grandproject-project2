"""
아프리카 포큐파인 가짜 이동 데이터 만들기 (날씨 포함)
- 1분마다 포큐파인이 어느 구역에 있는지 기록
- 관람 시간 10:00~17:00, 60일치
- 날씨: 맑음 / 흐림 / 비 (하루 중에도 바뀜), 기온, 습도, 조도
- 가짜 규칙:
  · 야행성 → 한낮엔 숨고, 아침·늦은 오후에 더 나옴
  · 비 오면 굴/타이어로 숨음, 비 그치고 흐리면 오히려 잘 나옴
  · 덥거나(25°C↑) 너무 밝으면 숨음, 너무 추우면(3°C↓) 덜 움직임
결과: fake_porcupine_log.csv
"""
import numpy as np
import pandas as pd

ZONES = ["굴입구", "벽쪽모래", "덤불더미", "타이어은신처", "관람창앞"]
VISIBLE = {"굴입구": 0, "벽쪽모래": 1, "덤불더미": 1, "타이어은신처": 0, "관람창앞": 1}
WEATHERS = ["맑음", "흐림", "비"]

NEIGHBOR = np.array([
    # 굴  모래  덤불  타이어 관람창
    [0.0, 0.5, 0.2, 0.3, 0.0],
    [0.4, 0.0, 0.4, 0.1, 0.1],
    [0.2, 0.3, 0.0, 0.3, 0.2],
    [0.4, 0.1, 0.3, 0.0, 0.2],
    [0.0, 0.3, 0.4, 0.3, 0.0],
])
HIDE = np.array([1, 0, 0, 1, 0])


def day_weather(rng):
    """하루 날씨 흐름: 1시간마다 맑음/흐림/비가 바뀔 수 있음"""
    t_max = rng.uniform(0, 32)
    w = rng.choice(3, p=[0.5, 0.35, 0.15])
    hourly = []
    for _ in range(10, 18):
        hourly.append(w)
        # 날씨는 갑자기 안 바뀌고 이웃 상태로 조금씩 바뀜
        stay = 0.75
        if rng.random() > stay:
            w = int(np.clip(w + rng.choice([-1, 1]), 0, 2))
    return t_max, hourly


def env_at(m, t_max, hourly, rng):
    h = m / 60
    w = hourly[int(h) - 10]
    temp = t_max - 6 * np.cos((h - 14) / 24 * 2 * np.pi) - 6
    temp -= {0: 0, 1: 1.5, 2: 3.5}[w]                    # 흐리거나 비 오면 더 시원
    temp += rng.normal(0, 0.3)
    humid = {0: 45, 1: 65, 2: 92}[w] + rng.normal(0, 4)
    sun = max(0.0, np.sin((h - 7) / 11 * np.pi))
    light = 60000 * sun * {0: 1.0, 1: 0.4, 2: 0.15}[w] + rng.normal(0, 500)
    return w, round(temp, 1), int(np.clip(humid, 20, 100)), max(0, round(light))


def activity(hour, w, temp, light, rain_just_stopped):
    a = 0.12
    a *= 1.6 if (hour < 11 or hour >= 16) else 0.6
    a *= 0.6 if light > 40000 else 1.0
    a *= 0.7 if temp > 25 else 1.0
    a *= 0.5 if temp < 3 else 1.0
    if w == 2:
        a *= 2.5                      # 비 오기 시작하면 숨으러 움직임
    if rain_just_stopped:
        a *= 1.8                      # 비 그치면 나와서 돌아다님
    return min(a, 0.6)


def next_zone(cur, hour, w, temp, light, rain_just_stopped, rng):
    hide_pull = 1.0
    if 11 <= hour < 16:
        hide_pull *= 2.5
    if light > 40000:
        hide_pull *= 1.5
    if temp > 25:
        hide_pull *= 1.5
    if w == 2:
        hide_pull *= 20.0             # 비 → 강하게 숨음
    if rain_just_stopped:
        hide_pull *= 0.3              # 비 그친 직후 → 밖으로
    p = NEIGHBOR[cur] * np.where(HIDE == 1, hide_pull, 1.0)
    return rng.choice(len(ZONES), p=p / p.sum())


def simulate(days=60, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(days):
        t_max, hourly = day_weather(rng)
        cur = rng.choice([0, 3])
        last_rain_min = -999
        for m in range(10 * 60, 17 * 60):
            hour = m // 60
            w, temp, humid, light = env_at(m, t_max, hourly, rng)
            if w == 2:
                last_rain_min = m
            rain_just_stopped = (w != 2) and (m - last_rain_min <= 40)
            if rng.random() < activity(hour, w, temp, light, rain_just_stopped):
                cur = next_zone(cur, hour, w, temp, light, rain_just_stopped, rng)
            rows.append({
                "day": d, "time": f"{m // 60:02d}:{m % 60:02d}", "minute_of_day": m,
                "weather": WEATHERS[w], "temp": temp, "humidity": humid, "light": light,
                "zone": ZONES[cur], "visible": VISIBLE[ZONES[cur]],
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = simulate()
    df.to_csv("fake_porcupine_log.csv", index=False, encoding="utf-8-sig")
    print(f"{len(df)}줄 저장 (60일 × 420분)\n")
    print("날씨별로 포큐파인이 보인 비율:")
    print(df.groupby("weather")["visible"].mean().round(2).to_string())
