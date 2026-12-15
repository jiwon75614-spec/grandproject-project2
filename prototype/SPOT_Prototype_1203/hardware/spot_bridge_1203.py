import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PS_SCRIPT = HERE / "spot_tts.ps1"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DEFAULT_SITE = "https://wander-to-wonder-seoul.gladswift1024.chatgpt.site"
BAUD = 115200
IDS = ("african_porcupine", "japanese_macaque", "rock_hyrax")
NAMES = {"african_porcupine": "포큐파인", "japanese_macaque": "일본원숭이", "rock_hyrax": "바위너구리"}
WALK = {"african_porcupine": 8.19, "japanese_macaque": 7.70, "rock_hyrax": 8.23}
BUTTON_TO_ANIMAL = {"african_porcupine": "african_porcupine", "japanese_macaque": "rock_hyrax", "rock_hyrax": "japanese_macaque"}
PRESENTATIONS = ("feeding_soon", "wait_then_watch", "active_now")
EDGE_VOICE = "ko-KR-SunHiNeural"
EDGE_PITCH = "+13Hz"
EDGE_RATE = "+8%"
SAPI_PITCH = 5
VOLUME_BOOST = 2.5
SAMPLE = "포큐파인! 지금 볼 수 있는 확률은 54퍼센트예요."
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

SAY = "{name}! 지금 볼 수 있는 확률은 {pct}퍼센트예요."
SAY_REST = "{name}! 오늘은 쉬는 날이에요."
SAY_CLOSED = "{name}! 지금은 관람 시간이 아니에요."
SAY_NONE = "{name}! 지금은 확률을 불러올 수 없어요."

BOARD_A_FW = "spot-board-a-1207"
LED_FULL = 32
LED_GAMMA = 2.2
LED_STOP_PCT = (0, 55, 75, 100)
LED_STOP_HUE = (360, 334, 280, 240)


def decode(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("mbcs" if os.name == "nt" else "latin-1", "replace")


def fetch_json(url, timeout=8.0):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "Cache-Control": "no-store", "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {}
        return e.code, body


def as_number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def js_round(x):
    return int(x + 0.5)


def percent_of(pred):
    if not isinstance(pred, dict):
        return None
    p = as_number(pred.get("probability"))
    if p is None or not 0 <= p <= 1:
        return None
    return js_round(p * 100)


def led_level(x):
    if x <= 0:
        return 0
    if x >= 1:
        return LED_FULL
    return int(x ** LED_GAMMA * LED_FULL + 0.5)


def led_rgb(pct):
    s = 0
    while s < len(LED_STOP_PCT) - 2 and pct > LED_STOP_PCT[s + 1]:
        s += 1
    t = (pct - LED_STOP_PCT[s]) / (LED_STOP_PCT[s + 1] - LED_STOP_PCT[s])
    h = LED_STOP_HUE[s] + (LED_STOP_HUE[s + 1] - LED_STOP_HUE[s]) * t
    if h >= 300:
        return (LED_FULL, 0, led_level((360 - h) / 60))
    return (led_level((h - 240) / 60), 0, LED_FULL)


def led_name(pct):
    r, g, b = led_rgb(pct)
    if r == LED_FULL:
        return "빨강" if b == 0 else "빨강~핑크" if b <= 2 else "핑크" if b <= 9 else "핑크~보라"
    return "보라" if r >= 12 else "보라~파랑" if r >= 3 else "파랑"


def old_board_a_warning(fw):
    return "보드 A에 예전 스케치(%s)가 올라가 있어요. 이대로면 확률 색이 예전 빨강~보라~파랑으로 나오고, 일본원숭이와 바위너구리 3색 LED가 서로 바뀌어 켜져요. arduino\\spot_board_a_1203\\spot_board_a_1203.ino 를 보드 A에 다시 업로드해 주세요." % fw


def sentence(animal_id, pred, is_open=True):
    name = NAMES[animal_id]
    if not is_open:
        return SAY_REST.format(name=name)
    pct = percent_of(pred)
    if pct is not None:
        return SAY.format(name=name, pct=pct)
    if isinstance(pred, dict) and (pred.get("prediction_status") == "OUTSIDE_VIEWING_HOURS" or pred.get("level") == "CLOSED"):
        return SAY_CLOSED.format(name=name)
    return SAY_NONE.format(name=name)


def encode(animal_id, key, value):
    return (json.dumps({"id": animal_id, key: value}, separators=(",", ":")) + "\n").encode("ascii")


def parse_event(raw):
    try:
        text = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
        start = text.find("{")
        if start < 0:
            return None
        d = json.loads(text[start:].strip())
    except ValueError:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("event"), str) else None


class Site:
    def __init__(self, base, opener=fetch_json, sleep=time.sleep, wait_limit=20.0):
        self.base = base.rstrip("/")
        self.opener = opener
        self.sleep = sleep
        self.wait_limit = wait_limit

    def states(self):
        status, d = self.opener(self.base + "/api/animals")
        if status != 200 or not isinstance(d, dict) or not isinstance(d.get("animals"), list):
            raise RuntimeError("animals 응답 코드 %s" % status)
        out = {i: "UNKNOWN" for i in IDS}
        for a in d["animals"]:
            if not isinstance(a, dict) or a.get("animal_id") not in IDS:
                continue
            v = a.get("visibility")
            out[a["animal_id"]] = "UNKNOWN" if a.get("stale") else v if v in ("VISIBLE", "INVISIBLE") else "UNKNOWN"
        return out

    def predict(self, animal_id, presentation=None):
        q = {"animal_id": animal_id, "eta_minutes": "%.2f" % WALK[animal_id]}
        if presentation:
            q["presentation"] = presentation
        status, d = self.opener(self.base + "/api/predict?" + urllib.parse.urlencode(q))
        waited = 0.0
        while status == 202 and isinstance(d, dict) and d.get("request_id") and waited < self.wait_limit:
            self.sleep(0.6)
            waited += 0.6
            status, d = self.opener(self.base + "/api/porcupine/result?id=" + urllib.parse.quote(str(d["request_id"])))
        if status != 200 or not isinstance(d, dict):
            return None
        return d


class WindowsSpeaker:
    def __init__(self, voice_name="", rate=-1, log=print, pitch=0):
        self.voice_name = voice_name
        self.rate = rate
        self.pitch = pitch
        self.log = log
        self.proc = None
        self.lock = threading.Lock()

    def cmd(self):
        return ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(PS_SCRIPT)]

    def env(self, mode, text=""):
        e = dict(os.environ)
        e.update(SPOT_MODE=mode, SPOT_TEXT=text, SPOT_VOICE_LCID="412", SPOT_VOICE_NAME=self.voice_name, SPOT_VOICE_RATE=str(self.rate), SPOT_VOICE_PITCH=str(self.pitch))
        return e

    def run(self, mode, text="", timeout=60):
        r = subprocess.run(self.cmd(), env=self.env(mode, text), capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
        out = decode(r.stdout).strip()
        err = decode(r.stderr).strip()
        if r.returncode:
            out += "\n(PowerShell 종료 코드 %d)" % r.returncode
        return (out + ("\n" + err if err else "")).strip()

    def say(self, text):
        with self.lock:
            self.stop_locked()
            p = subprocess.Popen(self.cmd(), env=self.env("speak", text), stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
            self.proc = p
        threading.Thread(target=self.watch, args=(p,), daemon=True).start()

    def watch(self, p):
        out, err = p.communicate()
        with self.lock:
            replaced = self.proc is not p
            if not replaced:
                self.proc = None
        if replaced:
            return
        err = decode(err).strip()
        if p.returncode != 0 or err:
            self.log("음성 출력 실패 (종료 코드 %s): %s" % (p.returncode, err or decode(out).strip()))

    def stop_locked(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
        self.proc = None

    def speak_now(self, text):
        out = self.run("speak", text)
        print(out, flush=True)
        if "종료 코드" in out:
            raise RuntimeError(out)

    def close(self):
        with self.lock:
            self.stop_locked()


class EdgeSpeaker:
    def __init__(self, voice=EDGE_VOICE, pitch=EDGE_PITCH, rate=EDGE_RATE, fallback=None, log=print, cache_dir=None, player=None, boost=VOLUME_BOOST):
        self.voice = voice
        self.pitch = pitch
        self.rate = rate
        self.boost = boost
        self.fallback = fallback
        self.log = log
        self.cache = Path(cache_dir) if cache_dir else Path(tempfile.gettempdir()) / "spot_tts_cache"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.player = player or self.default_player
        self.lock = threading.Lock()
        self.token = 0
        self.proc = None
        self.failed_once = False

    def default_player(self, path):
        return [sys.executable, str(Path(__file__).resolve()), "--play-file", str(path), "--boost", str(self.boost)]

    def label(self):
        return "%s (톤 %s, 빠르기 %s, 소리 키우기 %s)" % (self.voice, self.pitch, self.rate, self.boost if self.boost > 0 else "끔")

    def mp3_for(self, text):
        key = hashlib.sha1(("%s|%s|%s|%s" % (self.voice, self.pitch, self.rate, text)).encode("utf-8")).hexdigest()[:20]
        path = self.cache / (key + ".mp3")
        if path.exists() and path.stat().st_size > 0:
            return path
        import edge_tts
        tmp = self.cache / ("%s.%d.%d.part" % (key, os.getpid(), threading.get_ident()))
        try:
            comm = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch, connect_timeout=5, receive_timeout=10)
        except TypeError:
            comm = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch)
        comm.save_sync(str(tmp))
        if not tmp.exists() or tmp.stat().st_size == 0:
            raise RuntimeError("음성 파일이 비어 있어요")
        os.replace(tmp, path)
        return path

    def play(self, path):
        return subprocess.Popen(self.player(path), stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)

    def speak_now(self, text):
        p = self.play(self.mp3_for(text))
        out, err = p.communicate()
        if p.returncode != 0:
            raise RuntimeError(decode(err).strip() or "재생 종료 코드 %d" % p.returncode)

    def prewarm(self, texts):
        def work():
            for t in texts:
                try:
                    self.mp3_for(t)
                except Exception:
                    return
        threading.Thread(target=work, daemon=True).start()

    def say(self, text):
        with self.lock:
            self.token += 1
            token = self.token
            self.stop_locked()
        threading.Thread(target=self.work, args=(token, text), daemon=True).start()

    def work(self, token, text):
        try:
            path = self.mp3_for(text)
        except Exception as e:
            with self.lock:
                current = token == self.token
            if not current:
                return
            if not self.failed_once:
                self.failed_once = True
                self.log("밝은 목소리를 만들지 못했어요 (%s: %s). 이번엔 기본 목소리로 말해요." % (type(e).__name__, e))
            if self.fallback is not None:
                self.fallback.say(text)
            return
        with self.lock:
            if token != self.token:
                return
            self.failed_once = False
            p = self.play(path)
            self.proc = p
        out, err = p.communicate()
        with self.lock:
            if self.proc is not p:
                return
            self.proc = None
        if p.returncode != 0:
            self.log("밝은 목소리 재생 실패 (종료 코드 %s): %s" % (p.returncode, decode(err).strip()))

    def stop_locked(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
        self.proc = None
        if self.fallback is not None:
            self.fallback.close()

    def close(self):
        with self.lock:
            self.token += 1
            self.stop_locked()


def boosted_wav(path, drive):
    import io
    import math
    import wave
    import miniaudio
    snd = miniaudio.decode_file(str(path), nchannels=1, sample_rate=24000)
    rate = snd.sample_rate
    try:
        import numpy as np
        x = np.frombuffer(snd.samples, dtype=np.int16).astype(np.float64) / 32768.0
        peak = float(np.abs(x).max()) if x.size else 0.0
        if peak > 0:
            x = x * (0.98 / peak)
            if drive > 0:
                x = np.tanh(drive * x) / math.tanh(drive)
        pcm = np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tobytes()
    except ImportError:
        from array import array
        samples = snd.samples
        peak = max((abs(v) for v in samples), default=0)
        k = 0.98 / peak if peak else 0.0
        if drive > 0:
            t = math.tanh(drive)
            f = lambda v: math.tanh(drive * v * k) / t
        else:
            f = lambda v: v * k
        pcm = array("h", (max(-32768, min(32767, int(round(32767 * f(v))))) for v in samples)).tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * 0.05) + pcm)
    return buf.getvalue()


def play_file(path, boost=0.0):
    if boost > 0:
        try:
            data = boosted_wav(path, boost)
            import winsound
            winsound.PlaySound(data, winsound.SND_MEMORY)
            return
        except Exception as e:
            print("소리 키우기 실패, 원래 크기로 재생: %s: %s" % (type(e).__name__, e), file=sys.stderr)
    from ctypes import create_unicode_buffer, windll, wintypes
    get_short = windll.kernel32.GetShortPathNameW
    get_short.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    get_short.restype = wintypes.DWORD
    buf = create_unicode_buffer(1024)
    short = buf.value if get_short(str(path), buf, 1024) else str(path)
    mci = windll.winmm.mciSendStringW
    for cmd in ('open "%s" type mpegvideo alias spotvoice' % short, "play spotvoice wait", "close spotvoice"):
        code = mci(cmd, None, 0, None)
        if code != 0:
            mci("close spotvoice", None, 0, None)
            raise SystemExit("MCI 오류 %d: %s" % (code, cmd))


def voice_test(a, sapi, log):
    tests = [
        ("1번: 지금 목소리 (Windows Heami)", lambda: WindowsSpeaker(a.voice_name, a.rate, log, 0).speak_now(SAMPLE)),
        ("2번: Heami 톤 올림 (인터넷 끊겼을 때 대신 쓰는 목소리)", lambda: WindowsSpeaker(a.voice_name, a.rate, log, a.sapi_pitch).speak_now(SAMPLE)),
    ]
    for pitch, name in (("+0Hz", "SunHi 원래 톤"), ("+13Hz", "SunHi 조금 밝게 (기본값)"), ("+30Hz", "SunHi 밝게"), ("+50Hz", "SunHi 아이처럼")):
        tests.append(("%d번: %s, 톤 %s" % (len(tests) + 1, name, pitch), (lambda p=pitch: EdgeSpeaker(a.edge_voice, p, a.edge_rate, None, log, boost=a.boost).speak_now(SAMPLE))))
    for title, run in tests:
        print(title, flush=True)
        try:
            run()
        except Exception as e:
            print("  실패: %s: %s" % (type(e).__name__, e), flush=True)
        time.sleep(0.6)
    print("마음에 드는 번호를 알려 주면 기본값을 바꿔 줄게요. 톤은 --edge-pitch +50Hz 처럼 바로 시험해 볼 수도 있어요.", flush=True)


class PrintSpeaker:
    def say(self, text):
        print("[말할 문장] " + text, flush=True)

    def speak_now(self, text):
        self.say(text)

    def close(self):
        pass


class SerialLink:
    def __init__(self, port):
        import serial
        self.name = port
        self.ser = serial.Serial(port, BAUD, timeout=0)
        self.buf = b""
        self.role = None
        self.opened_at = time.monotonic()
        self.warned = False

    def write(self, data):
        self.ser.write(data)

    def read_lines(self):
        chunk = self.ser.read(self.ser.in_waiting or 1)
        if chunk:
            self.buf += chunk
        lines = []
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            lines.append(line)
        if len(self.buf) > 512:
            self.buf = b""
        return lines

    def close(self):
        self.ser.close()


class KeyLink:
    def __init__(self):
        self.name = "keyboard"
        self.role = "keys"
        self.opened_at = time.monotonic()
        self.warned = True
        self.open = {i: True for i in IDS}
        self.queue = []
        self.lock = threading.Lock()
        try:
            import msvcrt
            self.msvcrt = msvcrt
        except ImportError:
            self.msvcrt = None
            threading.Thread(target=self.read_stdin, daemon=True).start()

    def read_stdin(self):
        for line in sys.stdin:
            with self.lock:
                self.queue.extend(ch for ch in line if ch in "123456")

    def read_lines(self):
        keys = []
        if self.msvcrt is not None:
            while self.msvcrt.kbhit():
                ch = self.msvcrt.getwch()
                if ch in "123456":
                    keys.append(ch)
        else:
            with self.lock:
                keys, self.queue = self.queue, []
        out = []
        for k in keys:
            n = int(k)
            if n <= 3:
                out.append(json.dumps({"event": "button", "id": IDS[n - 1]}).encode("ascii"))
            else:
                i = IDS[n - 4]
                self.open[i] = not self.open[i]
                out.append(json.dumps({"event": "toggle", "id": i, "open": self.open[i]}).encode("ascii"))
        return out

    def write(self, data):
        pass

    def close(self):
        pass


class Bridge:
    def __init__(self, site, speaker, presentation=None, interval=2.0, log=print, clock=time.monotonic, pool=None):
        self.site = site
        self.speaker = speaker
        self.presentation = presentation
        self.interval = interval
        self.log = log
        self.clock = clock
        self.pool = pool or ThreadPoolExecutor(max_workers=4)
        self.links = []
        self.open = {i: True for i in IDS}
        self.known = {i: False for i in IDS}
        self.seq = {i: 0 for i in IDS}
        self.jobs = []
        self.poll_job = None
        self.next_poll = 0.0
        self.site_ok = None
        self.started = clock()
        self.missing_warned = False

    def add(self, link):
        self.links.append(link)

    def names(self):
        return {l.name for l in self.links}

    def remove(self, link, why):
        self.log("%s 연결이 끊겼어요 (%s). 3초마다 다시 연결해요." % (link.name, why))
        try:
            link.close()
        except Exception:
            pass
        if link in self.links:
            self.links.remove(link)

    def send_a(self, data):
        for link in list(self.links):
            if link.role == "A":
                try:
                    link.write(data)
                except OSError as e:
                    self.remove(link, e)

    def handle(self, link, ev):
        kind = ev.get("event")
        i = ev.get("id")
        if kind == "ready":
            board = ev.get("board")
            if link.role != "keys":
                link.role = board
            self.log("보드 %s 준비됨 (%s, %s)" % (board or "?", link.name, ev.get("fw")))
            if board == "A":
                self.next_poll = 0.0
                if ev.get("fw") != BOARD_A_FW:
                    self.log(old_board_a_warning(ev.get("fw")))
        elif kind == "toggle" and i in IDS:
            if link.role is None:
                link.role = "A"
            is_open = ev.get("open") is True
            if not self.known[i] or self.open[i] != is_open:
                self.log("토글: %s %s" % (NAMES[i], "운영" if is_open else "휴무"))
            if self.open[i] != is_open:
                self.seq[i] += 1
            self.open[i] = is_open
            self.known[i] = True
        elif kind == "button" and i in IDS:
            if link.role is None:
                link.role = "B"
            self.press(BUTTON_TO_ANIMAL[i])

    def press(self, i):
        self.seq[i] += 1
        if not self.open[i]:
            text = sentence(i, None, is_open=False)
            self.log("버튼: %s | 휴무 | 말함: %s" % (NAMES[i], text))
            self.speaker.say(text)
            return
        self.log("버튼: %s | 확률 요청 중" % NAMES[i])
        self.jobs.append((i, self.seq[i], self.pool.submit(self.ask, i)))

    def ask(self, i):
        try:
            return self.site.predict(i, self.presentation)
        except Exception as e:
            self.log("확률 요청 실패 (%s: %s)" % (type(e).__name__, e))
            return None

    def collect(self):
        left = []
        for i, seq, fut in self.jobs:
            if not fut.done():
                left.append((i, seq, fut))
                continue
            if seq != self.seq[i]:
                continue
            pred = fut.result()
            pct = percent_of(pred)
            self.send_a(encode(i, "pct", -1 if pct is None else pct))
            text = sentence(i, pred)
            status = pred.get("prediction_status") if isinstance(pred, dict) else "NO_RESPONSE"
            self.log("%s | 확률 %s | LED %s | 상태 %s | 말함: %s" % (NAMES[i], "-" if pct is None else "%d%%" % pct, "평소 색" if pct is None else led_name(pct), status, text))
            self.speaker.say(text)
        self.jobs = left

    def poll(self, now):
        if self.poll_job is not None and self.poll_job.done():
            try:
                states = self.poll_job.result()
                if self.site_ok is not True:
                    self.log("사이트 연결됨: %s" % ", ".join("%s %s" % (NAMES[i], states[i]) for i in IDS))
                self.site_ok = True
            except Exception as e:
                states = {i: "UNKNOWN" for i in IDS}
                if self.site_ok is not False:
                    self.log("사이트 응답 없음 (%s: %s). 3색 LED는 노랑(알 수 없음)으로 보내요." % (type(e).__name__, e))
                self.site_ok = False
            for i in IDS:
                self.send_a(encode(i, "state", states[i]))
            self.poll_job = None
        if self.poll_job is None and now >= self.next_poll:
            self.poll_job = self.pool.submit(self.site.states)
            self.next_poll = now + self.interval

    def check_boards(self, now):
        for link in self.links:
            if link.role is None and not link.warned and now - link.opened_at > 6:
                link.warned = True
                self.log("%s 에서 아직 보드 신호가 없어요. 보드 B는 켜질 때와 버튼을 누를 때만 신호를 보내니, 버튼을 하나 눌러 보세요. 눌러도 반응이 없으면 SPOT 1203 스케치가 올라간 보드인지, D0·D1 핀에 선이 꽂혀 있지 않은지 확인해 주세요." % link.name)
        if not self.missing_warned and now - self.started > 8:
            self.missing_warned = True
            roles = {l.role for l in self.links}
            if "A" not in roles:
                self.log("보드 A(토글 + 3색 LED)가 아직 연결되지 않았어요.")
            if "B" not in roles and "keys" not in roles:
                self.log("보드 B(버튼 + 길 LED)가 아직 연결되지 않았어요.")

    def tick(self):
        now = self.clock()
        for link in list(self.links):
            try:
                lines = link.read_lines()
            except OSError as e:
                self.remove(link, e)
                continue
            for raw in lines:
                ev = parse_event(raw)
                if ev:
                    self.handle(link, ev)
        self.collect()
        self.poll(now)
        self.check_boards(now)


def usb_ports():
    from serial.tools import list_ports
    return [p.device for p in list_ports.comports() if p.vid is not None]


def make_speaker(a, log):
    if a.print_only:
        return PrintSpeaker()
    if os.name != "nt":
        raise SystemExit("목소리는 Windows에서만 나와요. 다른 컴퓨터에서는 --print-only 로 시험하세요.")
    if not PS_SCRIPT.exists():
        raise SystemExit("spot_tts.ps1 이 spot_bridge_1203.py 와 같은 폴더에 있어야 해요.")
    sapi = WindowsSpeaker(a.voice_name, a.rate, log, a.sapi_pitch)
    if a.engine == "sapi":
        return sapi
    try:
        import edge_tts
    except ImportError:
        log("edge-tts가 설치돼 있지 않아서 기본 목소리(Heami)로 말해요. 설치: ..\\SPOT\\.py313\\python.exe -m pip install edge-tts")
        return sapi
    boost = a.boost
    if boost > 0:
        try:
            import miniaudio
        except ImportError:
            log("소리 키우기 도구(miniaudio)가 없어서 원래 크기로 말해요. 설치: ..\\SPOT\\.py313\\python.exe -m pip install -r hardware\\requirements.txt")
            boost = 0
    return EdgeSpeaker(a.edge_voice, a.edge_pitch, a.edge_rate, sapi, log, boost=boost)


def check_site(base):
    site = Site(base)
    try:
        states = site.states()
        print("/api/animals 정상: " + ", ".join("%s %s" % (NAMES[i], states[i]) for i in IDS), flush=True)
    except Exception as e:
        print("/api/animals 실패 (%s: %s)" % (type(e).__name__, e), flush=True)
    for i in IDS:
        try:
            pred = site.predict(i)
        except Exception as e:
            print("%s 예측 실패 (%s: %s)" % (NAMES[i], type(e).__name__, e), flush=True)
            continue
        pct = percent_of(pred)
        status = pred.get("prediction_status") if isinstance(pred, dict) else "NO_RESPONSE"
        print("%s | 걷는 시간 %.2f분 | 확률 %s | LED %s | 상태 %s" % (NAMES[i], WALK[i], "-" if pct is None else "%d%%" % pct, "평소 색" if pct is None else led_name(pct), status), flush=True)


def led_test(a, log):
    values = [min(100, max(0, v)) for v in a.led_test] or list(range(0, 101, 10))
    try:
        ports = list(a.ports) if a.ports else usb_ports()
    except Exception as e:
        log("포트 목록을 읽지 못했어요 (%s)" % e)
        return
    links = []
    for p in ports:
        try:
            links.append(SerialLink(p))
        except Exception as e:
            log("%s 를 열지 못했어요 (%s). 시리얼 모니터나 run_spot_1203.bat 창이 열려 있으면 닫아 주세요." % (p, e))
    board = None
    is_open = {}
    end = time.monotonic() + 8
    try:
        while time.monotonic() < end and (board is None or len(is_open) < len(IDS)):
            for link in links:
                for raw in link.read_lines():
                    ev = parse_event(raw)
                    if not ev:
                        continue
                    if ev.get("event") == "ready" and ev.get("board") == "A":
                        board = link
                        log("보드 A 준비됨 (%s, %s)" % (link.name, ev.get("fw")))
                        if ev.get("fw") != BOARD_A_FW:
                            log(old_board_a_warning(ev.get("fw")))
                    elif ev.get("event") == "toggle" and ev.get("id") in IDS:
                        board = board or link
                        is_open[ev["id"]] = ev.get("open") is True
            time.sleep(0.02)
        if board is None:
            log("보드 A를 찾지 못했어요. USB 케이블과 포트를 확인해 주세요.")
            return
        closed = [NAMES[i] for i in IDS if is_open.get(i) is False]
        if closed:
            log("휴무 쪽 토글: %s. 이 동물 LED는 꺼진 채로 있어요. 운영 쪽으로 올리고 다시 시험해 주세요." % ", ".join(closed))
        log("LED 색 시험: 세 동물 LED가 같은 색으로 %.1f초씩 깜빡여요. 카드 색과 비교해 보세요." % a.led_step)
        for v in values:
            for i in IDS:
                board.write(encode(i, "pct", v))
            r, g, b = led_rgb(v)
            log("%3d%%: %s (빨강 %d, 파랑 %d / %d단계)" % (v, led_name(v), r, b, LED_FULL))
            stop = time.monotonic() + a.led_step
            while time.monotonic() < stop:
                for link in links:
                    link.read_lines()
                time.sleep(0.02)
        log("시험 끝. 10초 뒤 LED가 평소 색으로 돌아가요.")
    finally:
        for link in links:
            try:
                link.close()
            except Exception:
                pass


def main(argv=None):
    ap = argparse.ArgumentParser(description="SPOT 1203: 버튼을 누르면 웹사이트 확률을 3색 LED와 한국어 목소리로 알려 주는 프로그램")
    ap.add_argument("--ports", nargs="*", help="보드 A, B의 COM 포트 (예: COM5 COM6, 순서 상관없음). 안 쓰면 USB 포트를 자동으로 찾음")
    ap.add_argument("--site", default=DEFAULT_SITE, help="웹사이트 주소 (기본: 운영 사이트)")
    ap.add_argument("--presentation", choices=PRESENTATIONS, help="웹사이트 발표 시나리오와 같은 값으로 예측")
    ap.add_argument("--interval", type=float, default=2.0, help="보임/안 보임 확인 간격(초)")
    ap.add_argument("--rate", type=int, default=-1, help="기본 목소리(Heami) 말 빠르기 -10~10")
    ap.add_argument("--engine", choices=("edge", "sapi"), default="edge", help="edge = 밝은 온라인 목소리(SunHi), sapi = Windows 기본 목소리(Heami)")
    ap.add_argument("--edge-voice", default=EDGE_VOICE, help="온라인 목소리 이름")
    ap.add_argument("--edge-pitch", default=EDGE_PITCH, help="온라인 목소리 톤 (예: +13Hz)")
    ap.add_argument("--edge-rate", default=EDGE_RATE, help="온라인 목소리 빠르기 (예: +8%%)")
    ap.add_argument("--sapi-pitch", type=int, default=SAPI_PITCH, help="기본 목소리 톤 -10~10")
    ap.add_argument("--boost", type=float, default=VOLUME_BOOST, help="SunHi 소리 키우기 세기 (0 = 원래 크기, 2.5 = 기본, 4 = 아주 크게)")
    ap.add_argument("--voice-test", action="store_true", help="목소리 후보 여섯 가지를 차례로 들려줌")
    ap.add_argument("--play-file", help=argparse.SUPPRESS)
    ap.add_argument("--voice-name", default="", help="목소리 이름 일부 (예: Heami)")
    ap.add_argument("--keys", action="store_true", help="키보드 1·2·3 = 파란·노란·빨간 버튼, 4·5·6 = 포큐파인·일본원숭이·바위너구리 휴무 토글 흉내")
    ap.add_argument("--print-only", action="store_true", help="소리 대신 문장을 화면에 출력")
    ap.add_argument("--say", nargs="?", const="포큐파인! 지금 볼 수 있는 확률은 45퍼센트예요.", help="이 문장을 한 번 말하고 끝냄 (소리 시험, 문장을 안 쓰면 예시 문장)")
    ap.add_argument("--voices", action="store_true", help="이 컴퓨터의 목소리 목록")
    ap.add_argument("--check", action="store_true", help="웹사이트 확률 세 동물 확인")
    ap.add_argument("--led-test", nargs="*", type=int, metavar="PCT", help="보드 A 3색 LED에 확률 색을 차례로 띄움 (값을 안 쓰면 0, 10, ..., 100)")
    ap.add_argument("--led-step", type=float, default=3.0, help="--led-test 에서 색 하나를 보여 주는 시간(초)")
    ap.add_argument("--list-ports", action="store_true", help="USB로 연결된 포트 목록")
    ap.add_argument("--run-seconds", type=float, default=0, help="시험용: 이 시간 뒤 종료")
    a = ap.parse_args(argv)
    log = lambda m: print(time.strftime("%H:%M:%S ") + m, flush=True)

    if a.play_file:
        play_file(a.play_file, a.boost)
        return

    if a.list_ports:
        from serial.tools import list_ports
        for p in list_ports.comports():
            print("%s | %s | USB %s" % (p.device, p.description, "예" if p.vid is not None else "아니오"), flush=True)
        return
    if a.check:
        check_site(a.site)
        return
    if a.led_test is not None:
        led_test(a, log)
        return
    speaker = make_speaker(a, log)
    sapi = speaker.fallback if isinstance(speaker, EdgeSpeaker) else speaker
    if isinstance(sapi, WindowsSpeaker):
        if a.voices:
            print(sapi.run("list"), flush=True)
            return
        probe = sapi.run("probe")
        print(probe, flush=True)
        if "NOVOICE" in probe:
            print("한국어 목소리를 못 찾았어요. 설정 > 시간 및 언어 > 음성 > 음성 추가에서 한국어를 추가하세요.", flush=True)
    if a.voice_test:
        if not isinstance(sapi, WindowsSpeaker):
            raise SystemExit("목소리 비교는 Windows에서만 돼요.")
        voice_test(a, sapi, log)
        return
    if isinstance(speaker, EdgeSpeaker):
        print("목소리: %s, 인터넷이 끊기면 Heami(톤 %+d)" % (speaker.label(), a.sapi_pitch), flush=True)
    if a.say:
        try:
            speaker.speak_now(a.say)
        except Exception as e:
            print("밝은 목소리 실패 (%s: %s). 기본 목소리로 말해요." % (type(e).__name__, e), flush=True)
            if sapi is not speaker:
                sapi.speak_now(a.say)
        return
    if isinstance(speaker, EdgeSpeaker):
        speaker.prewarm([f.format(name=NAMES[i]) for f in (SAY_REST, SAY_NONE, SAY_CLOSED) for i in IDS])

    site = Site(a.site)
    bridge = Bridge(site, speaker, presentation=a.presentation, interval=a.interval, log=log)
    if a.keys:
        bridge.add(KeyLink())
    print("사이트: %s | 포트: %s%s" % (site.base, " ".join(a.ports) if a.ports else "자동 찾기", " | 키보드 1·2·3 파란·노란·빨간 버튼, 4·5·6 휴무 토글" if a.keys else ""), flush=True)
    print("끝내려면 Ctrl+C", flush=True)

    failed = set()
    started = time.monotonic()
    next_scan = 0.0
    no_port_warned = False
    try:
        while True:
            now = time.monotonic()
            if a.run_seconds and now - started > a.run_seconds:
                break
            if now >= next_scan:
                next_scan = now + 3.0
                try:
                    ports = list(a.ports) if a.ports else usb_ports()
                except Exception as e:
                    ports = []
                    log("포트 목록을 읽지 못했어요 (%s)" % e)
                if not ports and not a.keys and not no_port_warned:
                    no_port_warned = True
                    log("USB로 연결된 보드를 못 찾았어요. 케이블을 확인해 주세요.")
                for p in ports:
                    if p in bridge.names():
                        continue
                    try:
                        bridge.add(SerialLink(p))
                        failed.discard(p)
                        log("%s 열림 (보드 확인 중)" % p)
                    except Exception as e:
                        if p not in failed:
                            failed.add(p)
                            log("%s 를 열지 못했어요 (%s). 아두이노 IDE 시리얼 모니터나 다른 프로그램이 쓰고 있으면 닫아 주세요." % (p, e))
            bridge.tick()
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        for link in list(bridge.links):
            try:
                link.close()
            except Exception:
                pass
        speaker.close()
        bridge.pool.shutdown(wait=False)


if __name__ == "__main__":
    main()
