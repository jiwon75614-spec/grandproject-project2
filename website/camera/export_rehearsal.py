"""Export the saved SPOT replay's model inputs for the visitor-isolated rehearsal."""
import json
from pathlib import Path
from replay_analysis import load_recording

ROOT = Path(__file__).resolve().parents[1]
START, END = 160, 280

if __name__ == "__main__":
    recording = load_recording(ROOT, reset_cuts=False)
    frames = [
        {"at": frame["t"], "visible": frame["visible"], "state": frame["state"]}
        for frame in recording
        if START <= frame["t"] <= END
    ]
    output = {"start": START, "end": END, "video_bytes": 316949565, "frames": frames}
    (ROOT / "worker/porcupine-rehearsal.json").write_text(
        json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8",
    )
