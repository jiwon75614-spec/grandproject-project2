import csv
import datetime as dt
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hardware"))

import spot_bridge_1203 as sb

CONSTANT_PCT = 29.6
COLUMNS = [
    "ts", "t_s", "event", "animal", "detail",
    "site_ok", "board_a", "board_b",
    "state_porcupine", "state_macaque", "state_hyrax",
    "poll_ms", "open",
    "pct_model", "led_color", "shadow_persistence_pct", "shadow_constant_pct",
    "status", "latency_ms",
]
SHORT = {"african_porcupine": "state_porcupine", "japanese_macaque": "state_macaque", "rock_hyrax": "state_hyrax"}


class LoopLog:
    def __init__(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = folder / ("loop_log_%s.csv" % stamp)
        self.f = open(self.path, "w", newline="", encoding="utf-8-sig")
        self.w = csv.DictWriter(self.f, fieldnames=COLUMNS)
        self.w.writeheader()
        self.t0 = time.monotonic()
        self.lock = threading.Lock()

    def row(self, **kw):
        kw.setdefault("ts", dt.datetime.now().isoformat(timespec="milliseconds"))
        kw.setdefault("t_s", "%.3f" % (time.monotonic() - self.t0))
        with self.lock:
            self.w.writerow({k: kw.get(k, "") for k in COLUMNS})
            self.f.flush()

    def close(self):
        self.f.close()


LOG = None


def roles(bridge):
    r = {l.role for l in bridge.links}
    return int("A" in r), int("B" in r or "keys" in r)


def shadow_pct(state):
    return 100 if state == "VISIBLE" else 0 if state == "INVISIBLE" else ""


def install():
    orig_init = sb.Bridge.__init__
    orig_poll = sb.Bridge.poll
    orig_handle = sb.Bridge.handle
    orig_press = sb.Bridge.press
    orig_collect = sb.Bridge.collect
    orig_send_a = sb.Bridge.send_a
    orig_remove = sb.Bridge.remove

    def init(self, *a, **k):
        orig_init(self, *a, **k)
        self._lastStates = {i: "UNKNOWN" for i in sb.IDS}
        self._pollStart = {}
        self._pressAt = {}
        self._pctAt = {}
        inner = self.log

        def log(m):
            inner(m)
            LOG.row(event="console", detail=m)

        self.log = log

    def poll(self, now):
        job = self.poll_job
        finished = job is not None and job.done()
        orig_poll(self, now)
        if finished:
            try:
                states = job.result()
                ok = 1
            except Exception as e:
                states = {i: "UNKNOWN" for i in sb.IDS}
                ok = 0
            self._lastStates = dict(states)
            started = self._pollStart.pop(id(job), None)
            a, b = roles(self)
            row = dict(event="poll", site_ok=ok, board_a=a, board_b=b,
                       poll_ms="" if started is None else "%.0f" % ((time.monotonic() - started) * 1000))
            for i in sb.IDS:
                row[SHORT[i]] = states[i]
            LOG.row(**row)
        if self.poll_job is not None and self.poll_job is not job:
            self._pollStart[id(self.poll_job)] = time.monotonic()

    def handle(self, link, ev):
        kind = ev.get("event")
        if kind in ("button", "toggle", "ready"):
            LOG.row(event="rx_" + kind, animal=ev.get("id", ""), detail="%s %s" % (link.name, ev.get("board") or ev.get("fw") or ""),
                    open="" if kind != "toggle" else int(ev.get("open") is True))
        orig_handle(self, link, ev)

    def press(self, i):
        t = time.monotonic()
        orig_press(self, i)
        state = self._lastStates.get(i, "UNKNOWN")
        if not self.open[i]:
            LOG.row(event="decision", animal=i, open=0, status="REST", detail="press while closed",
                    shadow_persistence_pct=shadow_pct(state), shadow_constant_pct=CONSTANT_PCT,
                    latency_ms="%.0f" % ((time.monotonic() - t) * 1000))
            return
        self._pressAt[(i, self.seq[i])] = (t, state)

    def send_a(self, data):
        orig_send_a(self, data)
        if b'"pct"' in data:
            try:
                d = sb.json.loads(data.decode("ascii"))
                self._pctAt[d["id"]] = time.monotonic()
            except Exception:
                pass

    def collect(self):
        before = list(self.jobs)
        orig_collect(self)
        left = {id(fut) for _, _, fut in self.jobs}
        for i, seq, fut in before:
            if id(fut) in left:
                continue
            key = (i, seq)
            t, state = self._pressAt.pop(key, (None, "UNKNOWN"))
            if seq != self.seq[i]:
                LOG.row(event="decision", animal=i, status="SUPERSEDED", detail="older answer discarded")
                continue
            pred = fut.result()
            pct = sb.percent_of(pred)
            status = pred.get("prediction_status") if isinstance(pred, dict) else "NO_RESPONSE"
            sent = self._pctAt.get(i)
            LOG.row(event="decision", animal=i, open=1,
                    pct_model="" if pct is None else pct,
                    led_color="normal" if pct is None else sb.led_name(pct),
                    shadow_persistence_pct=shadow_pct(state), shadow_constant_pct=CONSTANT_PCT,
                    status=status,
                    latency_ms="" if t is None or sent is None else "%.0f" % ((sent - t) * 1000))

    def remove(self, link, why):
        LOG.row(event="disconnect", detail="%s %s" % (link.name, why))
        orig_remove(self, link, why)

    sb.Bridge.__init__ = init
    sb.Bridge.poll = poll
    sb.Bridge.handle = handle
    sb.Bridge.press = press
    sb.Bridge.send_a = send_a
    sb.Bridge.collect = collect
    sb.Bridge.remove = remove


def main():
    global LOG
    LOG = LoopLog(HERE / "logs")
    print("기록 파일: %s" % LOG.path, flush=True)
    install()
    LOG.row(event="start", detail=" ".join(sys.argv[1:]))
    try:
        sb.main(sys.argv[1:])
    except KeyboardInterrupt:
        pass
    finally:
        LOG.row(event="stop")
        LOG.close()
        print("기록을 저장했어요: %s" % LOG.path, flush=True)


if __name__ == "__main__":
    main()
