import sys
import unittest
from pathlib import Path

CAMERA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAMERA))
from tracker import PorcupineTracker
from tracking_monitor import TrackingMonitor


class FieldZonesTests(unittest.TestCase):
    def test_team_layout_maps_boxes_and_uses_brush_rear_as_an_estimate(self):
        tracker = PorcupineTracker(CAMERA / "zones_field_1128.json")
        monitor = TrackingMonitor(tracker)
        self.assertEqual(tracker._zone_of((640, 760)), "관람창 앞")
        self.assertEqual(tracker._zone_of((1150, 570)), "가운데 모래")
        self.assertEqual(tracker._zone_of((560, 425)), "덤불 앞")
        monitor.update(1, [(520, 370, 600, 425)], "field test")
        self.assertEqual(tracker.model_state()["zone_A"], "덤불 앞")
        monitor.update(3, [], "field test")
        self.assertEqual(monitor.summary(monitor.animals_detail())["observation_status"], "UNKNOWN")
        monitor.update(32, [], "field test")
        animals = monitor.animals_detail()
        self.assertEqual(tracker.model_state()["zone_A"], "덤불 뒤")
        self.assertEqual(tracker.model_state()["prev_zone_A"], "덤불 앞")
        self.assertEqual(animals[0]["zone_basis"], "ESTIMATED_HIDDEN")
        self.assertEqual(monitor.summary(animals)["hidden_zones"], ["굴입구", "덤불 뒤"])
