"""
포큐파인 가짜 데이터 생성기 (make_fake_data.py와 같은 규칙) + 가정값을 바꿀 수 있는 버전

  - PARAMS 기본값 = 원래 가정 (기본 시뮬레이터)
  - 실제 자료 반영: 어린이대공원 공식 겨울철 관람 기준 "아프리카포큐파인 외부 기온 0℃ 이상"
    → 기온 0℃ 미만인 시간에는 방사하지 않음(관람 불가, visible_any=0, on_display=0)
    (판단 단위는 공식 안내에 없어 '그 시각 기온' 기준으로 가정)
  - 가정 변경 시험: simulate(params=...)에 다른 값을 넣어 '다른 가정의 세계'를 만듦
"""
import datetime as dt
import numpy as np
import pandas as pd

ZONES = ["굴입구", "벽쪽모래", "덤불더미", "타이어은신처", "관람창앞"]
VISIBLE = np.array([0, 1, 1, 0, 1])
HIDE = 1 - VISIBLE
WEATHERS = ["맑음", "흐림", "비"]
START_DATE = dt.date(2026, 9, 1)
DAYS = 90
FEED_ZONE = 1
NEIGHBOR = np.array([
    [0.0, 0.5, 0.2, 0.3, 0.0],
    [0.4, 0.0, 0.4, 0.1, 0.1],
    [0.2, 0.3, 0.0, 0.3, 0.2],
    [0.4, 0.1, 0.3, 0.0, 0.2],
    [0.0, 0.3, 0.4, 0.3, 0.0],
])

PARAMS = dict(
    feed_time=14 * 60,      # 먹이 시간
    feed_on=True,           # 먹이 시간에 나오는 습성
    sunset_gain=2.0,        # 해 질 녘 활동 증가 정도
    sunset_hide=3.0,        # 한낮 은신 경향
    rain_hide=20.0,         # 비 올 때 은신 배수
    rain_move=2.5,          # 비 올 때 이동 배수
    crowd_move=1.5,         # 혼잡 시 이동
    crowd_hide=4.0,         # 혼잡 시 은신
    follow=0.12,            # B가 A를 따라가는 확률
    cold_rule=True,         # 0℃ 미만 관람 불가 (공식 기준)
    real_temp=True,         # 서울 평년 기온 사용 (False = 예전 식, 약 10℃ 낮게 나오던 버전)
)

# 서울 일평균기온 평년값 (9/1 24.2, 10/1 18.4, 11/1 10.6, 12/1 3.4 ℃) — 사이 날짜는 직선 보간
NORMAL_DAYS = [0, 30, 61, 91]
NORMAL_MEAN = [24.2, 18.4, 10.6, 3.4]


def sunset_minute(date):
    doy = date.timetuple().tm_yday
    return int(18 * 60 + 36 + 81 * np.sin(2 * np.pi * (doy - 80) / 365))


def day_weather(rng, date, real_temp=True):
    d = (date - START_DATE).days
    if real_temp:
        t_max = float(np.interp(d, NORMAL_DAYS, NORMAL_MEAN)) + rng.normal(0, 3)   # 그날 일평균기온
    else:
        t_max = 27 - d * 0.2 + rng.normal(0, 3)
    w = rng.choice(3, p=[0.5, 0.35, 0.15])
    hourly = []
    for _ in range(10, 18):
        hourly.append(w)
        if rng.random() > 0.75:
            w = int(np.clip(w + rng.choice([-1, 1]), 0, 2))
    return t_max, hourly


def env_at(m, t_max, hourly, rng, real_temp=True):
    h = m / 60
    w = hourly[int(h) - 10]
    if real_temp:   # 일평균 + 낮 기온 상승(14:30 최고, 일평균보다 약 4.5℃ 높음)
        temp = t_max + 4.5 * np.cos((h - 14.5) / 24 * 2 * np.pi) - {0: 0, 1: 1.5, 2: 3.5}[w] + rng.normal(0, 0.3)
    else:
        temp = t_max - 6 * np.cos((h - 14) / 24 * 2 * np.pi) - 6 - {0: 0, 1: 1.5, 2: 3.5}[w] + rng.normal(0, 0.3)
    humid = {0: 45, 1: 65, 2: 92}[w] + rng.normal(0, 4)
    sun = max(0.0, np.sin((h - 7) / 11 * np.pi))
    light = 60000 * sun * {0: 1.0, 1: 0.4, 2: 0.15}[w] + rng.normal(0, 500)
    return w, round(temp, 1), int(np.clip(humid, 20, 100)), max(0, round(light))


def crowd_level(m, weekend):
    peak = np.exp(-((m - 14.5 * 60) / 90) ** 2)
    return round(float(peak * (1.0 if weekend else 0.45)), 2)


def leader_step(cur, dwell, m, ctx, rng, P):
    w, temp, light, rain_stopped, to_sunset, crowd = ctx
    to_feed = P["feed_time"] - m
    if P["feed_on"] and -20 <= to_feed <= 10 and w != 2:
        if cur != FEED_ZONE and rng.random() < 0.25:
            return FEED_ZONE
        if cur == FEED_ZONE and to_feed > -20:
            return cur
    a = 0.10
    a *= 1 + P["sunset_gain"] * np.exp(-max(to_sunset, 0) / 60)
    a *= 0.6 if light > 40000 else 1.0
    a *= 0.7 if temp > 25 else 1.0
    a *= 0.5 if temp < 3 else 1.0
    a *= P["rain_move"] if w == 2 else 1.0
    a *= 1.8 if rain_stopped else 1.0
    a *= 1 + P["crowd_move"] * crowd
    if HIDE[cur] and dwell > 90:
        a *= 1.8
    if VISIBLE[cur] and dwell > 40:
        a *= 1.8
    if rng.random() >= min(a, 0.7):
        return cur
    pull = 1.0
    pull *= 1 + P["sunset_hide"] * (1 - np.exp(-max(to_sunset, 0) / 120))
    pull *= 1.5 if light > 40000 else 1.0
    pull *= 1.5 if temp > 25 else 1.0
    pull *= P["rain_hide"] if w == 2 else 1.0
    pull *= 0.3 if rain_stopped else 1.0
    pull *= 1 + P["crowd_hide"] * crowd
    if VISIBLE[cur] and dwell > 40:
        pull *= 3.0
    if HIDE[cur] and dwell > 90:
        pull *= 0.3
    p = NEIGHBOR[cur] * np.where(HIDE == 1, pull, 1.0)
    return rng.choice(len(ZONES), p=p / p.sum())


def follower_step(cur_b, cur_a, rng, P):
    if cur_b != cur_a and rng.random() < P["follow"]:
        return cur_a
    if cur_b == cur_a and rng.random() < 0.01:
        p = NEIGHBOR[cur_b] / NEIGHBOR[cur_b].sum()
        return rng.choice(len(ZONES), p=p)
    return cur_b


def simulate(seed=0, params=None):
    P = dict(PARAMS, **(params or {}))
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(DAYS):
        date = START_DATE + dt.timedelta(days=d)
        weekend = int(date.weekday() >= 5)
        sunset = sunset_minute(date)
        t_max, hourly = day_weather(rng, date, P["real_temp"])
        a = b = rng.choice([0, 3])
        dwell_a, last_rain = 0, -999
        for m in range(10 * 60, 17 * 60):
            w, temp, humid, light = env_at(m, t_max, hourly, rng, P["real_temp"])
            if w == 2:
                last_rain = m
            rain_stopped = (w != 2) and (m - last_rain <= 40)
            crowd = crowd_level(m, weekend)
            on_display = int(not (P["cold_rule"] and temp < 0))
            if on_display:
                ctx = (w, temp, light, rain_stopped, sunset - m, crowd)
                new_a = leader_step(a, dwell_a, m, ctx, rng, P)
                dwell_a = dwell_a + 1 if new_a == a else 0
                a = new_a
                b = follower_step(b, a, rng, P)
            else:                                   # 방사 안 함: 실내(굴입구로 표기)에 머묾
                dwell_a = dwell_a + 1 if a == 0 else 0
                a = b = 0
            rows.append({
                "day": d, "date": date.isoformat(), "weekend": weekend,
                "time": f"{m // 60:02d}:{m % 60:02d}", "minute_of_day": m,
                "sunset_minute": sunset, "weather": WEATHERS[w], "temp": temp,
                "humidity": humid, "light": light, "crowd": crowd,
                "zone_A": ZONES[a], "zone_B": ZONES[b], "on_display": on_display,
                "visible_any": int(on_display and (VISIBLE[a] or VISIBLE[b])),
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    old = pd.read_csv("fake_porcupine_log.csv")
    chk = simulate(0, {"cold_rule": False, "real_temp": False})
    same = (chk[["zone_A", "zone_B", "visible_any", "temp"]].values == old[["zone_A", "zone_B", "visible_any", "temp"]].values).all()
    print("규칙 끈 버전이 기존 데이터와 같은가:", same)
    df = simulate(0)
    df.to_csv("fake_porcupine_log_v2.csv", index=False, encoding="utf-8-sig")
    print("0℃ 미만(관람 불가) 비율:", round(1 - df.on_display.mean(), 3),
          "| 관람 불가 시간이 있는 날:", int(df.groupby("day").on_display.min().eq(0).sum()), "/ 90")
    split = int(df.day.max() * 0.8)
    print("기온 평균 (학습 72일 / 시험 18일):", round(df[df.day <= split].temp.mean(), 1), "/", round(df[df.day > split].temp.mean(), 1),
          "| 월별 낮 평균:", df.groupby(df.date.str[5:7]).temp.mean().round(1).to_dict())
    print("보인 비율:", round(df.visible_any.mean(), 3), "(기존", round(old.visible_any.mean(), 3), ")")
