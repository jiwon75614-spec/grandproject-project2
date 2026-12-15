import math

from tracker import MATCH_DIST

HOLD_SEC = 30
CROSS_DIST = MATCH_DIST / 2
UNCERTAIN_BELOW = 0.6
HOLD_FLAGS = ("CROSSING", "POSSIBLE_DUPLICATE", "EXTRA_DETECTIONS", "IDENTITY_GUESS", "SEGMENT_BOUNDARY")


class TrackingMonitor:
    def __init__(self, tracker):
        self.tracker = tracker
        self.names = [tr.name for tr in tracker.tracks]
        self.prev_t = None
        self.started_t = None
        self.t = 0.0
        self.seen = {n: False for n in self.names}
        self.last_seen_at = {n: None for n in self.names}
        self.last_seen_t = {n: None for n in self.names}
        self.last_seen_point = {n: None for n in self.names}
        self.last_observed_zone = {n: None for n in self.names}
        self.observed_sec = {n: {} for n in self.names}
        self.estimated_sec = {n: {} for n in self.names}
        self.until = {}
        self.track_flags = {n: set() for n in self.names}
        self.matched = set()
        self.boxes_in_frame = 0
        self.last_observed_at = None
        self.last_observed_t = None

    def _hold(self, flag, t, names=()):
        self.until[flag] = t + HOLD_SEC
        for n in names:
            self.until[(flag, n)] = t + HOLD_SEC

    def _active(self, flag, name=None):
        key = flag if name is None else (flag, name)
        return key in self.until and self.until[key] >= self.t

    def segment_boundary(self, t):
        self.tracker.reset(t)
        self.__init__(self.tracker)
        self.started_t = t
        self._hold("SEGMENT_BOUNDARY", t, self.names)

    def update(self, t, boxes, wall_iso):
        tracks = self.tracker.tracks
        if self.started_t is None:
            self.started_t = t
        before = {tr.name: (tr.visible, tr.zone) for tr in tracks}
        if self.prev_t is not None and t > self.prev_t:
            dt = t - self.prev_t
            for tr in tracks:
                vis, zone = before[tr.name]
                bucket = self.observed_sec if tr.name in self.matched else self.estimated_sec
                bucket[tr.name][zone] = bucket[tr.name].get(zone, 0.0) + dt
        result = self.tracker.update(t, boxes)
        self.t = t
        self.prev_t = t
        self.boxes_in_frame = len(boxes)
        self.matched = {tr.name for tr in tracks if tr.last_seen == t}
        for tr in tracks:
            self.track_flags[tr.name] = set()
            if tr.name in self.matched:
                self.seen[tr.name] = True
                self.last_seen_at[tr.name] = wall_iso
                self.last_seen_t[tr.name] = t
                self.last_seen_point[tr.name] = [round(tr.point[0], 1), round(tr.point[1], 1)]
                self.last_observed_zone[tr.name] = tr.zone
        if self.matched:
            self.last_observed_at = wall_iso
            self.last_observed_t = t
        if len(boxes) > len(tracks):
            self._hold("EXTRA_DETECTIONS", t)
        vis_matched = [tr for tr in tracks if tr.name in self.matched and tr.visible]
        if len(vis_matched) >= 2:
            a, b = vis_matched[0], vis_matched[1]
            if math.dist(a.point, b.point) < CROSS_DIST:
                self._hold("CROSSING", t, [a.name, b.name])
        for tr in tracks:
            was_visible, _ = before[tr.name]
            if tr.name in self.matched and not was_visible:
                others = [o for o in tracks if o is not tr]
                if all(not before[o.name][0] for o in others):
                    if any(self.seen[o.name] for o in others):
                        self._hold("IDENTITY_GUESS", t, [tr.name] + [o.name for o in others])
                for o in others:
                    if before[o.name][0] and o.name not in self.matched and o.visible:
                        self._hold("POSSIBLE_DUPLICATE", t, [tr.name, o.name])
        return result

    def _position_confidence(self, tr, probs):
        n = tr.name
        if tr.visible and n in self.matched:
            c = 1.0
            if self._active("CROSSING", n) or self._active("POSSIBLE_DUPLICATE", n):
                c = 0.6
            return c
        if tr.visible:
            age = self.t - (tr.last_seen if tr.last_seen is not None else self.t)
            return round(max(0.4, 1.0 - 0.6 * age / self.tracker.lost_grace_sec), 2)
        p = max(probs.values()) if probs else 0.5
        return round(p * (1.0 if self.seen[n] else 0.5), 2)

    def animals_detail(self):
        base = self.tracker.animals()
        out = []
        for tr, d in zip(self.tracker.tracks, base):
            n = tr.name
            probs = d.get("hidden_probs") or {}
            if tr.visible and n in self.matched:
                basis = "OBSERVED"
            elif tr.visible:
                basis = "RECENT_OBSERVATION"
            elif self.seen[n]:
                basis = "ESTIMATED_HIDDEN"
            else:
                basis = "PRIOR_ONLY"
            flags = sorted(f for f in HOLD_FLAGS if self._active(f, n))
            if not self.seen[n]:
                flags.append("NEVER_SEEN")
            if tr.visible and n not in self.matched:
                flags.append("DETECTION_GAP")
            ago = None if self.last_seen_t[n] is None else round(self.t - self.last_seen_t[n], 1)
            d.update({
                "zone_basis": basis,
                "last_observed_zone": self.last_observed_zone[n],
                "last_seen_at": self.last_seen_at[n],
                "last_seen_sec_ago": ago,
                "last_seen_point": self.last_seen_point[n],
                "estimated_hidden_zone": None if tr.visible else tr.zone,
                "position_confidence": self._position_confidence(tr, probs),
                "current_zone_dwell_sec": int(self.t - tr.zone_since),
                "zone_seconds": {
                    "observed": {k: round(v, 1) for k, v in self.observed_sec[n].items()},
                    "estimated": {k: round(v, 1) for k, v in self.estimated_sec[n].items()},
                },
                "flags": flags,
            })
            out.append(d)
        return out

    def recent_ratio(self, window_sec):
        h = [v for t, v in self.tracker.history if self.t - t <= window_sec]
        return round(sum(h) / len(h), 3) if h else None

    def summary(self, animals):
        conf = {a["id"]: a["position_confidence"] for a in animals}
        active = sorted(f for f in HOLD_FLAGS if self._active(f))
        lead = self.names[0]
        uncertain = bool(active) or any(c < UNCERTAIN_BELOW for c in conf.values())
        if self.matched:
            basis = "DETECTED"
        elif any(tr.visible for tr in self.tracker.tracks):
            basis = "RECENT_DETECTION"
        else:
            basis = "NOT_DETECTED"
        return {
            "confidence": round(min(conf.values()), 2),
            "history_seconds": round(max(0, self.t - self.started_t), 1) if self.started_t is not None else 0,
            "history_complete": self.started_t is not None and self.t - self.started_t >= 1800,
            "position_confidence": conf,
            "uncertain": uncertain,
            "flags": active,
            "visibility_basis": basis,
            "observation_status": "VISIBLE" if self.matched else "UNKNOWN" if basis == "RECENT_DETECTION" or not any(self.seen.values()) else "HIDDEN",
            "location_estimated": any(not tr.visible for tr in self.tracker.tracks),
            "boxes_in_frame": self.boxes_in_frame,
            "lost_grace_sec": self.tracker.lost_grace_sec,
            "hidden_zones": list(self.tracker.hidden_zones),
        }
