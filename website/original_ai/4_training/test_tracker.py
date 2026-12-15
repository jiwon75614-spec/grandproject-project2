"""
위치 추정기 시험 (가짜 카메라)
fake_porcupine_log.csv의 '진짜 위치'로 가짜 웹캠 검출 결과를 만들고,
추정기가 위치를 얼마나 맞히는지 확인.

가짜 카메라 규칙
- 10초마다 1프레임
- 보이는 구역에 있으면 그 구역 안 아무 데나 박스 생성, 10% 확률로 검출 실패
- 숨기 직전 / 숨었다가 나온 직후 프레임은 70% 확률로 그 은신처 입구 근처에 찍힘
  (실제로도 굴에 들어가려면 굴 입구로 걸어가야 하니까)
"""
import json
import random
import numpy as np
import pandas as pd
from tracker import PorcupineTracker, point_in_poly, HIDDEN
import predict as P

random.seed(0)
cfg = json.load(open("zones.json", encoding="utf-8"))
VZ, ENT = cfg["visible_zones"], cfg["hidden_entrances"]


def random_point(zone):
    poly = VZ[zone]
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    while True:
        pt = (random.uniform(min(xs), max(xs)), random.uniform(min(ys), max(ys)))
        if point_in_poly(pt, poly):
            return pt


def near(pt):
    return (pt[0] + random.gauss(0, 50), pt[1] + random.gauss(0, 30))


def box(pt):
    return (pt[0] - 40, pt[1] - 60, pt[0] + 40, pt[1])


def run_day(g):
    trk = PorcupineTracker("zones.json")
    zA, zB = g["zone_A"].tolist(), g["zone_B"].tolist()
    res = []
    for i in range(len(g)):
        for s in range(6):
            t = i * 60 + s * 10
            boxes = []
            for zs in (zA, zB):
                z = zs[i]
                nxt = zs[i + 1] if i + 1 < len(zs) else z
                prv = zs[i - 1] if i > 0 else z
                if z in HIDDEN:
                    # 은신처 → 다른 은신처로 옮길 땐 바닥을 가로지르며 잠깐 보임 (첫 20초)
                    if prv in HIDDEN and prv != z and s <= 1 and random.random() > 0.10:
                        a, b = ENT[prv], ENT[z]
                        f = (0.5, 0.9)[s]
                        boxes.append(box(near((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))))
                    continue
                if s >= 4 and nxt in HIDDEN and random.random() < 0.7:
                    pt = near(ENT[nxt])
                elif s <= 1 and prv in HIDDEN and random.random() < 0.7:
                    pt = near(ENT[prv])
                else:
                    pt = random_point(z)
                if random.random() > 0.10:
                    boxes.append(box(pt))
            trk.update(t, boxes)
        st = trk.model_state()
        res.append({"led": trk.led_state()["visible"], "est": (st["zone_A"], st["zone_B"]),
                    "true": (zA[i], zB[i]), "state": st})
    return res


def match_score(est, true):
    """A/B 이름이 뒤바뀌어도 되게, 더 잘 맞는 쪽으로 맞춰서 비교"""
    a = (est[0] == true[0]) + (est[1] == true[1])
    b = (est[0] == true[1]) + (est[1] == true[0])
    return est if a >= b else (est[1], est[0])


if __name__ == "__main__":
    log = pd.read_csv("fake_porcupine_log.csv")
    days = sorted(log["day"].unique())[-18:]          # 학습에 안 쓴 마지막 18일
    led_ok, n = 0, 0
    hid_ok = hid_n = base_ok = 0
    vis_ok = vis_n = 0
    states = []
    for d in days:
        g = log[log["day"] == d].reset_index(drop=True)
        for i, r in enumerate(run_day(g)):
            n += 1
            led_ok += r["led"] == bool(g["visible_any"][i])
            est = match_score(r["est"], r["true"])
            for e, tz in zip(est, r["true"]):
                if tz in HIDDEN:
                    hid_n += 1
                    hid_ok += e == tz
                    base_ok += tz == "굴입구"
                else:
                    vis_n += 1
                    vis_ok += e == tz
            states.append({"day": d, "i": i, **r["state"]})

    print("=== 위치 추정기 성능 (가짜 카메라, 18일) ===")
    print(f"LED 보임/안 보임 맞힘: {led_ok / n:.1%}")
    print(f"보일 때 구역 맞힘: {vis_ok / vis_n:.1%}")
    print(f"숨었을 때 은신처 맞힘: {hid_ok / hid_n:.1%}  (그냥 '굴'이라고 찍으면 {base_ok / hid_n:.1%})")

    # --- 연결 시험: 추정 위치로 예측 vs 진짜 위치로 예측 ---
    df = P.prepare(log)
    split = int(df["day"].max() * 0.8)
    model = P.train(P.make_pairs(df[df["day"] <= split], 0), P.BASE + P.HABIT)
    test = P.make_pairs(df[df["day"].isin(days)], 1)
    est_df = pd.DataFrame(states)
    zi = {z: i for i, z in enumerate(P.ZONES)}
    # make_pairs와 같은 순서(일자별 → N별 → 분)로 추정값을 끼워 넣음
    rows = []
    for d in days:
        e = est_df[est_df["day"] == d].reset_index(drop=True)
        for nn in P.HORIZONS:
            rows.append(e.iloc[:-nn])
    est_rows = pd.concat(rows, ignore_index=True)
    test_est = test.copy()
    test_est["zA"] = est_rows["zone_A"].map(zi).values
    test_est["zB"] = est_rows["zone_B"].map(zi).values
    test_est["prev_zA"] = est_rows["prev_zone_A"].map(zi).values
    test_est["dwell"] = est_rows["dwell_A"].values
    test_est["recent_vis"] = est_rows["recent_visible_ratio"].values
    cols = P.BASE + P.HABIT
    print("\n=== 다음 행선지 예측까지 연결 (보일지 맞힌 비율) ===")
    print("N분 뒤 | 진짜 위치를 알 때 | 카메라로 추정한 위치")
    for nn in P.HORIZONS:
        m = test["n"] == nn
        print(f"{nn:>5} | {P.accuracy(model, cols, test[m]):>14.1%} | {P.accuracy(model, cols, test_est[m]):>16.1%}")
