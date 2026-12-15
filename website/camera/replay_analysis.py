"""Re-run tracking over recorded MegaDetector boxes. No ground-truth labels are read."""
import json
import math
from pathlib import Path
from tracker import LOST_GRACE_SEC, PorcupineTracker
from tracking_monitor import TrackingMonitor


def replay_records(records, zones_path, cuts=(), conf=0.1, reset_cuts=True, lost_grace_sec=LOST_GRACE_SEC):
    cfg = json.loads(Path(zones_path).read_text(encoding='utf-8'))
    tracker = PorcupineTracker(str(zones_path), lost_grace_sec=lost_grace_sec)
    monitor = TrackingMonitor(tracker)
    last_segment = None
    previous_t = -1
    for r in records:
        t = float(r['t'])
        if not math.isfinite(t) or t <= previous_t:
            raise ValueError('Detection timestamps must be finite and strictly increasing')
        previous_t = t
        segment = sum(c <= t + 1e-6 for c in cuts)
        if reset_cuts and last_segment is not None and segment != last_segment:
            monitor.segment_boundary(t)
        last_segment = segment
        w, h = r['w'], r['h']
        sx, sy = cfg['image_size'][0] / w, cfg['image_size'][1] / h
        boxes = []
        for d in r['detections']:
            if d['cls'] != 0 or d['conf'] < conf:
                continue
            x1, y1, x2, y2 = d['xyxy']
            if not all(math.isfinite(v) for v in (x1,y1,x2,y2)) or x2<=x1 or y2<=y1:
                continue
            boxes.append((x1*sx,y1*sy,x2*sx,y2*sy))
        monitor.update(t, boxes, None)
        animals = monitor.animals_detail()
        yield {'t':t,'frame_index':r['frame_index'],'segment_index':segment,
               'visible':any(a['visible'] for a in animals),'animals':animals,
               'state':tracker.model_state(),'tracking':monitor.summary(animals),
               'used_boxes':boxes,'conf_threshold':conf}


def load_recording(root, reset_cuts=True):
    root = Path(root)
    records = [json.loads(l) for l in (root/'camera/demo/porcupine_detections.jsonl').read_text().splitlines() if l.strip()]
    cuts = json.loads((root/'camera/demo/porcupine_demo.cuts.json').read_text())['cuts']
    return list(replay_records(records,root/'camera/zones_video18_proposed.json',cuts,reset_cuts=reset_cuts))
