import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMERA = HERE.parent
ROOT = CAMERA.parent
sys.path.insert(0, str(CAMERA))

import cv2
import numpy as np
from recorded_video import detect_cuts, segment_index
from tracker import MATCH_DIST, PorcupineTracker
from tracking_monitor import TrackingMonitor
import run_pipeline

ORIGINAL_TRACKER_SHA = "2bb26398963920c86da01fe285aca2bf8e6e9d93f129596610c68205ea6e60e4"
ZONES = str(CAMERA / "zones_video18_proposed.json")
UPLOADER = ROOT / "backend" / "spot_porcupine" / "camera_upload.py"


def box(x, y):
    return (x - 50, y - 80, x + 50, y)


class TrackerIntegrityTests(unittest.TestCase):
    def test_original_tracker_file_kept(self):
        p = ROOT / "original_ai" / "2_camera" / "tracker.py"
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), ORIGINAL_TRACKER_SHA)

    def test_without_hidden_prior_matches_original(self):
        """구역 파일에 hidden_prior가 없으면 수정본 tracker도 원본과 결정이 같아야 함"""
        import importlib.util
        spec = importlib.util.spec_from_file_location("orig_tracker", ROOT / "original_ai" / "2_camera" / "tracker.py")
        orig = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(orig)
        cfg = json.load(open(ZONES, encoding="utf-8"))
        cfg.pop("hidden_prior", None)
        with tempfile.TemporaryDirectory() as d:
            zp = os.path.join(d, "z.json")
            json.dump(cfg, open(zp, "w", encoding="utf-8"), ensure_ascii=False)
            a, b = PorcupineTracker(zp), orig.PorcupineTracker(zp)
            rng = random.Random(11)
            t = 0.0
            for _ in range(800):
                t += rng.choice([1.0, 1.0, 5.5, 40.0])
                boxes = [box(rng.uniform(0, 1280), rng.uniform(300, 720)) for _ in range(rng.choice([0, 0, 0, 1, 1, 2]))]
                self.assertEqual(a.update(t, boxes), b.update(t, boxes))
                self.assertEqual(a.model_state(), b.model_state())
                self.assertEqual(a.animals(), b.animals())

    def test_hidden_prior_from_zones_file_is_used(self):
        tr = PorcupineTracker(ZONES)
        self.assertEqual(tr.prior["관람창앞"], {"굴입구": 0.6, "타이어은신처": 0.4})
        self.assertEqual(tr.prior[None], {"굴입구": 0.5, "타이어은신처": 0.5})

    def test_monitor_never_changes_tracker_decisions(self):
        rng = random.Random(7)
        bare, wrapped = PorcupineTracker(ZONES), PorcupineTracker(ZONES)
        mon = TrackingMonitor(wrapped)
        t = 0.0
        for _ in range(600):
            t += rng.choice([1.0, 1.0, 5.5, 0.5])
            boxes = [box(rng.uniform(0, 1280), rng.uniform(300, 720)) for _ in range(rng.choice([0, 0, 1, 1, 2, 3]))]
            a = bare.update(t, boxes)
            b = mon.update(t, boxes, "w")
            mon.animals_detail()
            bare.animals()
            self.assertEqual(a, b)
            self.assertEqual(bare.model_state(), wrapped.model_state())
            self.assertEqual([(x.visible, x.zone) for x in bare.tracks], [(x.visible, x.zone) for x in wrapped.tracks])


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tr = PorcupineTracker(ZONES)
        self.m = TrackingMonitor(self.tr)

    def detail(self):
        a = self.m.animals_detail()
        return {x["id"]: x for x in a}, self.m.summary(a)

    def test_start_is_estimate_only(self):
        self.m.update(0.0, [], "t0")
        d, s = self.detail()
        self.assertEqual(s["visibility_basis"], "NOT_DETECTED")
        self.assertTrue(s["location_estimated"])
        self.assertEqual(d["A"]["zone_basis"], "PRIOR_ONLY")
        self.assertIn("NEVER_SEEN", d["A"]["flags"])
        self.assertIsNone(d["A"]["last_observed_zone"])

    def test_observed_then_grace_then_hidden_keeps_last_observation_separate(self):
        self.m.update(0.0, [box(1100, 600)], "t0")
        d, s = self.detail()
        self.assertEqual(s["visibility_basis"], "DETECTED")
        self.assertEqual(d["A"]["zone_basis"], "OBSERVED")
        self.assertEqual(d["A"]["zone"], "관람창앞")
        self.assertEqual(d["A"]["position_confidence"], 1.0)
        self.m.update(10.0, [], "t10")
        d, s = self.detail()
        self.assertEqual(s["visibility_basis"], "RECENT_DETECTION")
        self.assertIn("DETECTION_GAP", d["A"]["flags"])
        self.assertLess(d["A"]["position_confidence"], 1.0)
        self.m.update(45.0, [], "t45")
        d, s = self.detail()
        self.assertEqual(s["visibility_basis"], "NOT_DETECTED")
        self.assertEqual(d["A"]["zone_basis"], "ESTIMATED_HIDDEN")
        self.assertEqual(d["A"]["last_observed_zone"], "관람창앞")
        self.assertIn(d["A"]["estimated_hidden_zone"], ("굴입구", "타이어은신처"))
        self.assertNotEqual(d["A"]["estimated_hidden_zone"], d["A"]["last_observed_zone"])
        self.assertEqual(d["A"]["last_seen_at"], "t0")
        self.assertAlmostEqual(d["A"]["zone_seconds"]["observed"]["관람창앞"], 10.0)
        self.assertEqual(s["observation_status"], "HIDDEN")

    def test_far_jump_while_other_track_lingers_is_flagged_not_trusted(self):
        self.m.update(0.0, [box(100, 650)], "t0")
        self.m.update(1.0, [box(100 + MATCH_DIST + 400, 650)], "t1")
        d, s = self.detail()
        self.assertTrue(d["A"]["visible"] and d["B"]["visible"])
        self.assertIn("POSSIBLE_DUPLICATE", s["flags"])
        self.assertTrue(s["uncertain"])

    def test_extra_detections_and_segment_boundary_raise_uncertainty(self):
        self.m.update(0.0, [box(200, 650), box(600, 650), box(1100, 650)], "t0")
        _, s = self.detail()
        self.assertIn("EXTRA_DETECTIONS", s["flags"])
        self.m.update(40.0, [], "t40")
        _, s = self.detail()
        self.assertNotIn("EXTRA_DETECTIONS", s["flags"])
        self.m.segment_boundary(41.0)
        self.m.update(41.0, [], "t41")
        _, s = self.detail()
        self.assertIn("SEGMENT_BOUNDARY", s["flags"])
        self.assertTrue(s["uncertain"])


    def test_cut_resets_locations_dwell_history_and_grace(self):
        self.m.update(0, [box(1100,600)], 't0')
        self.m.update(10, [box(1100,600)], 't10')
        self.m.segment_boundary(100)
        self.m.update(100, [], 't100')
        d,s=self.detail()
        self.assertEqual(s['observation_status'],'UNKNOWN')
        self.assertEqual(s['history_seconds'],0)
        self.assertFalse(s['history_complete'])
        self.assertIsNone(d['A']['last_seen_at'])
        self.assertFalse(d['A']['visible'])
        self.assertEqual(self.tr.model_state()['dwell_A'],0)
        self.assertEqual(self.tr.model_state()['recent_visible_ratio'],0)
        self.assertEqual(len(self.tr.history),1)

    def test_detection_gap_is_unknown_not_confirmed_visible(self):
        self.m.update(0,[box(1100,600)],'t0')
        self.m.update(1,[],'t1')
        _,s=self.detail()
        self.assertEqual(s['observation_status'],'UNKNOWN')


def make_video(path, seconds=12, fps=10, cut_at=None):
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (320, 180))
    for i in range(seconds * fps):
        color = (40, 120, 200) if cut_at is None or i < cut_at * fps else (200, 60, 30)
        f = np.full((180, 320, 3), color, np.uint8)
        cv2.circle(f, (20 + i * 2, 120), 10, (255, 255, 255), -1)
        w.write(f)
    w.release()


class LiveCameraRunTests(unittest.TestCase):
    def test_recorded_run_writes_labelled_states_and_never_touches_real_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            video = tmp / "clip.mp4"
            make_video(video, cut_at=6)
            cache = tmp / "cache.jsonl"
            with open(cache, "w", encoding="utf-8") as f:
                for i in range(0, 120, 10):
                    dets = [{"cls": 0, "conf": 0.9, "xyxy": [200, 120, 260, 170]}] if i < 60 else []
                    f.write(json.dumps({"frame_index": i, "detections": dets}) + "\n")
            out = tmp / "out"
            r = subprocess.run([sys.executable, str(CAMERA / "live_camera.py"), "--camera", str(video), "--zones", ZONES,
                                "--out-dir", str(out), "--pace", "sample", "--det-cache", str(cache),
                                "--frame-log", str(out / "frames.jsonl")], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            state = json.loads((out / "live_state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["analysis"]["status"], "ENDED")
            self.assertEqual(state["source"]["type"], "RECORDED_VIDEO")
            self.assertEqual(state["analysis"]["detector_mode"], "CACHED_INFERENCE")
            self.assertEqual(len(state["animals"]), 2)
            self.assertEqual(state["visible"], any(a["visible"] for a in state["animals"]))
            for k in ("zone_A", "zone_B", "prev_zone_A", "dwell_A", "recent_visible_ratio"):
                self.assertIn(k, state["state"])
            self.assertTrue((out / "recorded_test_log.csv").exists())
            self.assertFalse((out / "real_porcupine_log.csv").exists())
            rows = [json.loads(x) for x in (out / "frames.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual([r["frame_index"] for r in rows], list(range(0, 120, 10)))
            self.assertTrue(rows[0]["visible"])
            self.assertEqual(state["source"]["segment_count"], 2)
            self.assertTrue(any("SEGMENT_BOUNDARY" in r["tracking"]["flags"] for r in rows))

    def test_cut_detection_finds_edit_boundary_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "clip.mp4"
            make_video(video, cut_at=6)
            cuts = detect_cuts(str(video))
            self.assertEqual(len(cuts), 1)
            self.assertAlmostEqual(cuts[0], 6.0, delta=0.15)
            self.assertEqual(segment_index(cuts, 5.0), 0)
            self.assertEqual(segment_index(cuts, 7.0), 1)


class PipelineCommandTests(unittest.TestCase):
    def test_paths_given_from_another_folder_are_passed_as_absolute(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "clips").mkdir()
            (base / "clips" / "demo.mp4").write_bytes(b"x")
            (base / "demo.cuts.json").write_text("{}", encoding="utf-8")
            (base / "md.jsonl").write_text("", encoding="utf-8")
            import argparse
            a = argparse.Namespace(camera="clips/demo.mp4", zones="zones_video18_proposed.json", pace="sample", serial=None,
                                   det_cache="md.jsonl", frame_log="logs/frames.jsonl", extra=["--cuts", "demo.cuts.json", "--every", "2"],
                                   site="http://127.0.0.1:8787/", heartbeat=10.0)
            cam, up = run_pipeline.build_commands(a, False, CAMERA / "run", base)
            arg = lambda flag: cam[cam.index(flag) + 1]
            self.assertEqual(arg("--camera"), str((base / "clips" / "demo.mp4").resolve()))
            self.assertEqual(arg("--zones"), "zones_video18_proposed.json")
            self.assertEqual(arg("--det-cache"), str((base / "md.jsonl").resolve()))
            self.assertEqual(arg("--frame-log"), str((base / "logs" / "frames.jsonl").resolve()))
            self.assertEqual(arg("--cuts"), str((base / "demo.cuts.json").resolve()))
            self.assertEqual(arg("--every"), "2")
            self.assertEqual(up[up.index("--site") + 1], "http://127.0.0.1:8787")
            live_cam, _ = run_pipeline.build_commands(argparse.Namespace(**{**vars(a), "camera": "0"}), True, CAMERA / "run", base)
            self.assertEqual(live_cam[live_cam.index("--camera") + 1], "0")


class Recorder(BaseHTTPRequestHandler):
    plan = []
    seen = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        Recorder.seen.append((self.headers.get("Authorization"), json.loads(body)))
        code = Recorder.plan.pop(0) if Recorder.plan else 200
        data = json.dumps({"ok": code == 200}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class UploaderTests(unittest.TestCase):
    def setUp(self):
        Recorder.plan, Recorder.seen = [], []
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.site = "http://127.0.0.1:%d" % self.server.server_port
        self.tmp = tempfile.TemporaryDirectory()
        self.file = Path(self.tmp.name) / "live_state.json"
        self.write(1, True)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def write(self, seq, visible, status="OK"):
        doc = {"updated": "2026-11-22T14:00:%02d.000" % (seq % 60), "seq": seq, "visible": visible,
               "animals": [{"id": "A", "visible": visible}, {"id": "B", "visible": False}],
               "state": {"zone_A": "관람창앞", "zone_B": "굴입구", "prev_zone_A": "벽쪽모래", "dwell_A": 0, "recent_visible_ratio": 0.5},
               "analysis": {"status": status}, "tracking": {"uncertain": False}}
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc), encoding="utf-8")
        os.replace(tmp, self.file)

    def run_once(self, plan):
        Recorder.plan = list(plan)
        env = {**os.environ, "PORCUPINE_API_TOKEN": "unit-token"}
        return subprocess.run([sys.executable, str(UPLOADER), "--file", str(self.file), "--site", self.site, "--once"],
                              capture_output=True, text=True, timeout=60, env=env)

    def test_once_success_duplicate_and_auth_failure(self):
        self.assertEqual(self.run_once([200]).returncode, 0)
        self.assertEqual(Recorder.seen[-1][0], "Bearer unit-token")
        self.assertEqual(self.run_once([409]).returncode, 0)
        self.assertEqual(self.run_once([401]).returncode, 1)
        self.assertEqual(self.run_once([500]).returncode, 1)

    def test_loop_retries_server_errors_skips_unchanged_and_sends_changes(self):
        Recorder.plan = [500, 500, 200]
        env = {**os.environ, "PORCUPINE_API_TOKEN": "unit-token"}
        p = subprocess.Popen([sys.executable, str(UPLOADER), "--file", str(self.file), "--site", self.site,
                              "--interval", "0.2", "--heartbeat", "30"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        try:
            deadline = time.time() + 20
            while time.time() < deadline and len(Recorder.seen) < 3:
                time.sleep(0.1)
            self.assertGreaterEqual(len(Recorder.seen), 3)
            n = len(Recorder.seen)
            self.write(2, True)
            time.sleep(1.5)
            self.assertEqual(len(Recorder.seen), n)
            self.write(3, False)
            deadline = time.time() + 10
            while time.time() < deadline and len(Recorder.seen) == n:
                time.sleep(0.1)
            self.assertEqual(Recorder.seen[-1][1]["seq"], 3)
            self.assertIsNone(p.poll())
        finally:
            p.terminate()
            p.wait(timeout=10)
            p.stdout.close()


if __name__ == "__main__":
    unittest.main()
