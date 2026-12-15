"""
실제 관찰(2026-11-28, 14:42~16:22, 1분 간격 102장면, 사람 기록)로 모델 평가

정답: 관람객이 바로 알아볼 만큼 보이면 1 (덤불 뒤에 웅크림 = 안 보임)
모델: v2 합성 데이터 90일 전체로 학습한 모델 (배포 모델과 같은 방식, 17개 입력)
실제 구역 → 모델 구역 대응 (모델이 아직 옛 구역 이름으로 학습돼 있어서)
  가운데 모래 / 위치 미기록 보임 → 벽쪽모래(보임)   관람창앞 → 관람창앞(보임)   덤불 앞 → 덤불더미(보임)
  굴입구 → 굴입구(숨음)   덤불 뒤·검은 은신처·검은 관 → 타이어은신처(숨음)   모름 → 그 개체의 직전 숨은 곳(없으면 굴입구)
날씨: 맑음(촬영자 기록). 기온은 관측값을 구하지 못해 11℃(14:42)→8℃(16:22)로 가정하고 민감도 확인.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss
import predict as P
import sim_param as S

P.FORECAST_WEATHER_ERR = 0.0
P.FORECAST_TEMP_ERR = 0.0
COLS = P.BASE + P.HABIT
VIS_MAP = {"가운데 모래": "벽쪽모래", "관람창앞": "관람창앞", "덤불 앞 (몸 전체가 잘 보임)": "덤불더미",
           "검은 관 (밖에서 보임)": "벽쪽모래", "": "벽쪽모래"}
HID_MAP = {"굴입구": "굴입구", "덤불 뒤": "타이어은신처", "검은 은신처": "타이어은신처",
           "검은 관 (안 보임)": "타이어은신처"}


def build(lab, temp_start=11.0, temp_end=8.0):
    lab = lab.copy().fillna("")
    rows = []
    last_hidden = {"A": "굴입구", "B": "굴입구"}
    seg_id = {s: k for k, s in enumerate(dict.fromkeys(lab.segment))}
    for _, r in lab.iterrows():
        h, mi, se = map(int, r.real_time.split(":"))
        m = h * 60 + mi + se / 60
        c = int(r.visible_count)
        vz = [r.visible_zone_1, r.visible_zone_2]
        hz = [r.hidden_zone_1, r.hidden_zone_2]
        zones = []
        for k in range(2):
            who = "AB"[k]
            if k < c:
                zones.append(VIS_MAP.get(vz[k], "벽쪽모래"))
            else:
                hk = hz[k - c] if (k - c) < 2 else ""
                z = HID_MAP.get(hk, last_hidden[who])
                last_hidden[who] = z
                zones.append(z)
        frac = (m - (14 * 60 + 42)) / 100
        temp = temp_start + (temp_end - temp_start) * frac
        sun = max(0.0, np.sin((m / 60 - 7) / 11 * np.pi))
        rows.append({"day": seg_id[r.segment], "minute_of_day": m, "weather": "맑음", "temp": round(temp, 1),
                     "humidity": 45, "light": round(60000 * sun), "crowd": S.crowd_level(m, 1),
                     "weekend": 1, "sunset_minute": 17 * 60 + 15,
                     "zone_A": zones[0], "zone_B": zones[1], "visible_any": int(c > 0)})
    return pd.DataFrame(rows)


def evaluate(df, model, base_rate):
    pairs = P.make_pairs(P.prepare(df), 0)
    V = P.VISIBLE
    pairs["vis_now"] = ((V[pairs.zA.values] == 1) | (V[pairs.zB.values] == 1)).astype(int)
    pairs["p"] = model.predict_proba(pairs[COLS])[:, 1]
    out = []
    for n in P.HORIZONS:
        t = pairs[pairs.n == n]; y = t.target
        if len(t) == 0:
            continue
        out.append({"n": n, "pairs": len(t), "actual_visible_%": round(y.mean() * 100, 1),
                    "changes_%": round((t.vis_now != y).mean() * 100, 1),
                    "acc_model": round(((t.p > .5) == y).mean() * 100, 1),
                    "acc_persistence": round((t.vis_now == y).mean() * 100, 1),
                    "acc_always_hidden": round((y == 0).mean() * 100, 1),
                    "brier_model": round(brier_score_loss(y, t.p), 3),
                    "brier_persistence": round(brier_score_loss(y, t.vis_now), 3),
                    "brier_base_rate": round(brier_score_loss(y, np.full(len(y), base_rate)), 3),
                    "mean_p_when_visible": round(t.p[y == 1].mean() * 100, 1) if y.sum() else None,
                    "mean_p_when_hidden": round(t.p[y == 0].mean() * 100, 1)})
    return pd.DataFrame(out), pairs


if __name__ == "__main__":
    lab = pd.read_csv("field_labels_1128.csv", encoding="utf-8-sig")
    train_df = P.prepare(pd.read_csv("fake_porcupine_log_v2.csv"))
    tr = P.make_pairs(train_df, 0)
    model = P.train(tr, COLS)
    base = tr.target.mean()
    df = build(lab)
    print("실제 기록:", len(df), "분 | 보인 분:", int(df.visible_any.sum()),
          f"({df.visible_any.mean() * 100:.1f}%) | 학습 데이터 평균 보임 확률 {base * 100:.1f}%")
    res, pairs = evaluate(df, model, base)
    pd.set_option("display.width", 220)
    print(res.to_string(index=False))
    res.to_csv("field_eval_results.csv", index=False)
    pairs.to_csv("field_eval_pairs.csv", index=False)
    print("\n기온 가정 민감도 (10분 뒤 정확도 / Brier):")
    for a, b in [(6, 4), (11, 8), (15, 12)]:
        r, _ = evaluate(build(lab, a, b), model, base)
        x = r[r.n == 10].iloc[0]
        print(f"  {a}→{b}℃: 모델 {x.acc_model}% / {x.brier_model}  지속성 {x.acc_persistence}% / {x.brier_persistence}")
