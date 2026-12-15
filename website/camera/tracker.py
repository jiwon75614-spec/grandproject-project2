"""
포큐파인 위치 추정기
웹캠 검출 결과(동물 박스)를 받아서
  1) 지금 보이는지 / 안 보이는지  → 피지컬 맵 LED
  2) 보이면: 어느 구역인지 (박스 아래쪽 가운데 점이 어느 구역 안에 있나)
  3) 안 보이면: 어느 은신처에 숨었을지 추정
       - 사라지기 직전 위치가 어느 은신처 입구에 가까웠나
       - 직전 구역에서 각 은신처로 가는 평소 확률
       - 숨은 뒤 시간이 지나면 굴↔타이어 사이를 옮겼을 가능성도 조금씩 반영
  4) predict.py가 필요로 하는 state(zone_A, zone_B, prev_zone_A, dwell_A, recent_visible_ratio)를 만들어 줌

검출기(MegaDetector 등)와는 분리돼 있음. 검출기는 프레임마다 박스 목록만 넘겨주면 됨.
박스 형식: (x1, y1, x2, y2)  화면 픽셀 좌표
"""
import json
import math
from collections import deque

HIDDEN = ["굴입구", "타이어은신처"]

# 보이는 구역에서 각 은신처로 들어갈 평소 확률 (make_fake_data.py의 구역 연결과 같은 값)
# 기본값. 실제 방사장 배치가 다르면 zones 파일의 "hidden_prior"로 덮어씀
PRIOR_TO_HIDDEN = {
    "벽쪽모래": {"굴입구": 0.8, "타이어은신처": 0.2},
    "덤불더미": {"굴입구": 0.4, "타이어은신처": 0.6},
    "관람창앞": {"굴입구": 0.01, "타이어은신처": 0.99},
    None:       {"굴입구": 0.5, "타이어은신처": 0.5},   # 오늘 한 번도 못 봤을 때
}
ENTRANCE_SIGMA = 250      # 사라진 위치~입구 거리 민감도 (픽셀)
HIDDEN_SWITCH_PER_MIN = 0.03   # 숨어 있는 동안 굴↔타이어로 옮길 확률(분당)
LOST_GRACE_SEC = 30       # 이 시간 넘게 안 잡혀야 '숨었다'고 판단 (잠깐 놓친 것과 구분)
MATCH_DIST = 250          # 같은 개체로 이어 붙일 최대 이동 거리 (픽셀)


def point_in_poly(pt, poly):
    x, y = pt
    inside = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def foot_point(box):
    x1, y1, x2, y2 = box
    return ((x1 + x2) / 2, y2)


class Track:
    def __init__(self, name, pooled_hidden_zones=()):
        self.name = name
        self.visible = False
        self.point = None              # 마지막으로 본 위치
        self.last_seen = None          # 마지막으로 본 시각(초)
        self.zone = None               # 지금 구역 (보이면 실제, 숨으면 추정)
        self.prev_zone = None
        self.zone_since = 0.0          # 지금 구역에 들어온 시각
        self.last_visible_zone = None
        self.hidden_probs = None       # 숨었을 때 {굴입구: p, 타이어은신처: p}
        self.hidden_since = None
        self.pooled_hidden_zones = pooled_hidden_zones
        self.forecast_zone = None
        self.forecast_prev_zone = None
        self.forecast_since = 0.0

    def set_zone(self, z, t):
        if z != self.zone:
            self.prev_zone = self.zone if self.zone else z
            self.zone = z
            self.zone_since = t
        forecast_zone = "가려짐" if z in self.pooled_hidden_zones else z
        if forecast_zone != self.forecast_zone:
            self.forecast_prev_zone = self.forecast_zone or forecast_zone
            self.forecast_zone = forecast_zone
            self.forecast_since = t


class PorcupineTracker:
    def __init__(self, zones_path="zones.json", n_animals=2, lost_grace_sec=LOST_GRACE_SEC):
        with open(zones_path, encoding="utf-8") as config_file:
            cfg = json.load(config_file)
        self.zones = cfg["visible_zones"]
        self.entrances = cfg["hidden_entrances"]
        if len(self.entrances) != 2:
            raise ValueError("The tracker requires two hidden-location candidates")
        # 은신처 평소 확률: 구역 파일에 hidden_prior가 있으면 그 값을, 없으면 기존 기본값을 씀
        if set(self.entrances) == set(HIDDEN):
            self.hidden_zones = tuple(HIDDEN)
            self.prior = dict(PRIOR_TO_HIDDEN)
        else:
            # A different field layout has no measured shelter preference.
            self.hidden_zones = tuple(self.entrances)
            self.prior = {key: dict.fromkeys(self.hidden_zones, 0.5) for key in (*self.zones, None)}
        for k, v in cfg.get("hidden_prior", {}).items():
            if k.startswith("_"):
                continue
            key = None if k == "default" else k
            if key not in self.prior or not isinstance(v, dict) or set(v) != set(self.hidden_zones):
                raise ValueError("Invalid hidden_prior zone")
            if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or x < 0 for x in v.values()) or sum(v.values()) <= 0:
                raise ValueError("Invalid hidden_prior probabilities")
            self.prior[key] = {z: float(v[z]) / sum(v.values()) for z in self.hidden_zones}
        self.n_animals = n_animals
        self.pooled_hidden_zones = self.hidden_zones if cfg.get("pool_hidden_for_forecast") else ()
        self.lost_grace_sec = lost_grace_sec
        self.history = deque()          # (시각, 하나라도 보였나) 최근 30분
        self.reset()

    def reset(self, t=0.0):
        """A camera cut/reconnection starts a new observation; no invented continuity."""
        self.tracks = [Track(c, self.pooled_hidden_zones) for c in "AB"[:self.n_animals]]
        self.history.clear()
        self.t = t
        for tr in self.tracks:
            self._go_hidden(tr, t)

    # ---------- 내부 ----------
    def _zone_of(self, pt):
        for name, poly in self.zones.items():
            if point_in_poly(pt, poly):
                return name
        best = min(self.zones, key=lambda n: min(math.dist(pt, p) for p in self.zones[n]))
        return best                     # 구역 밖이면 가장 가까운 구역

    def _go_hidden(self, tr, t):
        prior = self.prior.get(tr.last_visible_zone, self.prior[None])
        probs = {}
        for h in self.hidden_zones:
            near = 1.0 if tr.point is None else math.exp(-(math.dist(tr.point, self.entrances[h]) / ENTRANCE_SIGMA) ** 2)
            probs[h] = prior[h] * (near + 0.01)
        s = sum(probs.values())
        tr.hidden_probs = {h: p / s for h, p in probs.items()}
        tr.hidden_since = t
        tr.visible = False
        tr.set_zone(max(tr.hidden_probs, key=tr.hidden_probs.get), t)

    def _update_hidden(self, tr, t):
        """두 은신 후보 사이 이동 가능성을 반영한다."""
        minutes = (t - tr.hidden_since) / 60
        stay = (1 + (1 - 2 * HIDDEN_SWITCH_PER_MIN) ** minutes) / 2
        p0 = tr.hidden_probs
        first, second = self.hidden_zones
        cur = {first: p0[first] * stay + p0[second] * (1 - stay),
               second: p0[second] * stay + p0[first] * (1 - stay)}
        tr.set_zone(max(cur, key=cur.get), t)
        return cur

    # ---------- 외부에서 부르는 함수 ----------
    def update(self, t, boxes):
        """t: 시각(초), boxes: 이번 프레임에서 검출된 동물 박스 목록"""
        self.t = t
        pts = [foot_point(b) for b in boxes]
        free = list(range(len(pts)))

        # 1) 보이던 개체 → 가장 가까운 박스와 연결 (가까운 쌍부터)
        # 2) 숨어 있던 개체가 다시 나옴 → 추정 은신처 입구와 가장 가까운 박스와 연결
        for group in ([tr for tr in self.tracks if tr.visible], [tr for tr in self.tracks if not tr.visible]):
            left = list(group)
            while left and free:
                def d(tr, k):
                    ref = tr.point if tr.visible else self.entrances[tr.zone]
                    return math.dist(pts[k], ref)
                tr, j = min(((tr, k) for tr in left for k in free), key=lambda x: d(*x))
                if tr.visible and d(tr, j) > MATCH_DIST:
                    break
                left.remove(tr)
                free.remove(j)
                tr.visible, tr.point, tr.last_seen = True, pts[j], t
                z = self._zone_of(pts[j])
                tr.last_visible_zone = z
                tr.hidden_probs = None
                tr.set_zone(z, t)

        # 3) 안 잡힌 개체 처리
        for tr in self.tracks:
            if tr.last_seen == t:
                continue
            if tr.visible and tr.last_seen is not None and t - tr.last_seen > self.lost_grace_sec:
                self._go_hidden(tr, t)
            elif not tr.visible:
                self._update_hidden(tr, t)

        any_vis = any(tr.visible for tr in self.tracks)
        self.history.append((t, any_vis))
        while self.history and t - self.history[0][0] > 30 * 60:
            self.history.popleft()
        return self.led_state()

    def led_state(self):
        """피지컬 맵 LED용: 하나라도 보이면 켬"""
        return {"visible": any(tr.visible for tr in self.tracks)}

    def animals(self):
        """디버그/웹 표시용: 개체별 상태"""
        out = []
        for tr in self.tracks:
            d = {"id": tr.name, "visible": tr.visible, "zone": tr.zone}
            if not tr.visible:
                d["hidden_probs"] = {k: round(v, 2) for k, v in self._update_hidden(tr, self.t).items()}
                d["hidden_for_sec"] = round(self.t - tr.hidden_since)
            out.append(d)
        return out

    def model_state(self):
        """predict.py의 predict_for_web(state=...)에 넣을 값 (time, sunset, weekend, crowd는 밖에서 채움)"""
        A, B = self.tracks[0], self.tracks[1]
        ratio = sum(v for _, v in self.history) / max(len(self.history), 1)
        return {
            "zone_A": A.zone, "zone_B": B.zone,
            "prev_zone_A": A.forecast_prev_zone or A.zone,
            "dwell_A": int((self.t - A.forecast_since) // 60),
            "recent_visible_ratio": round(ratio, 2),
        }
