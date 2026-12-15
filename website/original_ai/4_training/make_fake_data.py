"""
아프리카 포큐파인 가짜 이동 데이터 만들기 (습성 반영 버전)

반영한 포큐파인 습성
  1. 야행성·박명활동: 낮엔 굴/은신처에서 쉬고, 해 질 녘이 가까울수록 활발해짐
     → '시각' 대신 '일몰까지 남은 시간'이 중요 (계절마다 일몰 시각이 바뀜)
  2. 먹이 시간: 동물원 동물은 사육사가 먹이 주는 시간 전후로 나와서 먹고 다시 숨음
  3. 짝/가족 단위 생활: 우리에 2마리(A, B)가 있고, B는 A를 따라다니는 경향
  4. 긴 휴식 → 활동 → 다시 휴식: 오래 숨어 있으면 나올 때가 되고, 오래 나와 있으면 들어감
  5. 사람·소음 회피: 주말 오후처럼 관람객이 많으면 숨음
  6. 날씨: 비 오면 숨고, 비 그치면 나옴 / 너무 덥거나 추우면 덜 움직임

※ 먹이 시간(FEED_TIME)과 먹이 주는 곳(FEED_ZONE)은 가정값.
  실제 어린이대공원 사육사 일정을 확인해서 바꿔야 함.
결과: fake_porcupine_log.csv
"""
import datetime as dt
import numpy as np
import pandas as pd

ZONES = ["굴입구", "벽쪽모래", "덤불더미", "타이어은신처", "관람창앞"]
VISIBLE = np.array([0, 1, 1, 0, 1])
HIDE = 1 - VISIBLE
WEATHERS = ["맑음", "흐림", "비"]

FEED_TIME = 14 * 60          # 가정: 14:00에 먹이
FEED_ZONE = 1                # 가정: 벽쪽모래에 먹이 그릇 (영상에서 포큐파인이 나온 곳)
START_DATE = dt.date(2026, 9, 1)
DAYS = 90                    # 9월~11월

NEIGHBOR = np.array([
    [0.0, 0.5, 0.2, 0.3, 0.0],
    [0.4, 0.0, 0.4, 0.1, 0.1],
    [0.2, 0.3, 0.0, 0.3, 0.2],
    [0.4, 0.1, 0.3, 0.0, 0.2],
    [0.0, 0.3, 0.4, 0.3, 0.0],
])


def sunset_minute(date):
    """서울 일몰 시각(대략, 분 단위). 6월 ~19:57, 12월 ~17:15"""
    doy = date.timetuple().tm_yday
    return int(18 * 60 + 36 + 81 * np.sin(2 * np.pi * (doy - 80) / 365))


def day_weather(rng, date):
    season_t = 27 - (date - START_DATE).days * 0.2          # 9월 27°C → 11월 말 9°C 정도
    t_max = season_t + rng.normal(0, 3)
    w = rng.choice(3, p=[0.5, 0.35, 0.15])
    hourly = []
    for _ in range(10, 18):
        hourly.append(w)
        if rng.random() > 0.75:
            w = int(np.clip(w + rng.choice([-1, 1]), 0, 2))
    return t_max, hourly


def env_at(m, t_max, hourly, rng):
    h = m / 60
    w = hourly[int(h) - 10]
    temp = t_max - 6 * np.cos((h - 14) / 24 * 2 * np.pi) - 6 - {0: 0, 1: 1.5, 2: 3.5}[w] + rng.normal(0, 0.3)
    humid = {0: 45, 1: 65, 2: 92}[w] + rng.normal(0, 4)
    sun = max(0.0, np.sin((h - 7) / 11 * np.pi))
    light = 60000 * sun * {0: 1.0, 1: 0.4, 2: 0.15}[w] + rng.normal(0, 500)
    return w, round(temp, 1), int(np.clip(humid, 20, 100)), max(0, round(light))


def crowd_level(m, weekend):
    """관람객 혼잡도 0~1 (주말 오후 최고)"""
    peak = np.exp(-((m - 14.5 * 60) / 90) ** 2)
    return round(float(peak * (1.0 if weekend else 0.45)), 2)


def leader_step(cur, dwell, m, ctx, rng):
    """A(앞장서는 개체)의 1분 행동"""
    w, temp, light, rain_stopped, to_sunset, crowd = ctx
    to_feed = FEED_TIME - m

    # --- 먹이 시간: 10분 전부터 먹이 장소로, 먹고 나서 20분쯤 머묾
    if -20 <= to_feed <= 10 and w != 2:
        if cur != FEED_ZONE and rng.random() < 0.25:
            return FEED_ZONE
        if cur == FEED_ZONE and to_feed > -20:
            return cur

    a = 0.10
    a *= 1 + 2.0 * np.exp(-max(to_sunset, 0) / 60)          # 해 질 녘 가까울수록 활발
    a *= 0.6 if light > 40000 else 1.0
    a *= 0.7 if temp > 25 else 1.0
    a *= 0.5 if temp < 3 else 1.0
    a *= 2.5 if w == 2 else 1.0
    a *= 1.8 if rain_stopped else 1.0
    a *= 1 + 1.5 * crowd                                      # 사람 많으면 피하려고 움직임
    if HIDE[cur] and dwell > 90:
        a *= 1.8                                              # 오래 쉬었으면 나올 때
    if VISIBLE[cur] and dwell > 40:
        a *= 1.8                                              # 오래 나와 있었으면 들어갈 때
    if rng.random() >= min(a, 0.7):
        return cur

    pull = 1.0
    pull *= 1 + 3.0 * (1 - np.exp(-max(to_sunset, 0) / 120)) # 일몰에서 멀수록(한낮) 숨음
    pull *= 1.5 if light > 40000 else 1.0
    pull *= 1.5 if temp > 25 else 1.0
    pull *= 20.0 if w == 2 else 1.0
    pull *= 0.3 if rain_stopped else 1.0
    pull *= 1 + 4.0 * crowd
    if VISIBLE[cur] and dwell > 40:
        pull *= 3.0
    if HIDE[cur] and dwell > 90:
        pull *= 0.3
    p = NEIGHBOR[cur] * np.where(HIDE == 1, pull, 1.0)
    return rng.choice(len(ZONES), p=p / p.sum())


def follower_step(cur_b, cur_a, rng):
    """B는 A를 따라다님 (가족 단위 생활)"""
    if cur_b != cur_a and rng.random() < 0.12:
        return cur_a
    if cur_b == cur_a and rng.random() < 0.01:               # 가끔 혼자 딴 데로
        p = NEIGHBOR[cur_b] / NEIGHBOR[cur_b].sum()
        return rng.choice(len(ZONES), p=p)
    return cur_b


def simulate(seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(DAYS):
        date = START_DATE + dt.timedelta(days=d)
        weekend = int(date.weekday() >= 5)
        sunset = sunset_minute(date)
        t_max, hourly = day_weather(rng, date)
        a = b = rng.choice([0, 3])
        dwell_a, last_rain = 0, -999
        for m in range(10 * 60, 17 * 60):
            w, temp, humid, light = env_at(m, t_max, hourly, rng)
            if w == 2:
                last_rain = m
            rain_stopped = (w != 2) and (m - last_rain <= 40)
            crowd = crowd_level(m, weekend)
            ctx = (w, temp, light, rain_stopped, sunset - m, crowd)
            new_a = leader_step(a, dwell_a, m, ctx, rng)
            dwell_a = dwell_a + 1 if new_a == a else 0
            a = new_a
            b = follower_step(b, a, rng)
            rows.append({
                "day": d, "date": date.isoformat(), "weekend": weekend,
                "time": f"{m // 60:02d}:{m % 60:02d}", "minute_of_day": m,
                "sunset_minute": sunset, "weather": WEATHERS[w], "temp": temp,
                "humidity": humid, "light": light, "crowd": crowd,
                "zone_A": ZONES[a], "zone_B": ZONES[b],
                "visible_any": int(VISIBLE[a] or VISIBLE[b]),
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = simulate()
    df.to_csv("fake_porcupine_log.csv", index=False, encoding="utf-8-sig")
    print(f"{len(df)}줄 저장 ({DAYS}일 × 420분)\n")
    df["시간대"] = pd.cut(df["minute_of_day"], [600, 780, 830, 870, 960, 1020],
                        labels=["10-13시", "13-13:50", "먹이시간 전후", "14:30-16시", "16-17시"], right=False)
    print("시간대별로 둘 중 하나라도 보인 비율:")
    print(df.groupby("시간대", observed=True)["visible_any"].mean().round(2).to_string())
    print("\n평일/주말 보인 비율:", df.groupby("weekend")["visible_any"].mean().round(2).to_dict())
    print("A와 B가 같은 구역에 있는 비율:", round((df.zone_A == df.zone_B).mean(), 2))
