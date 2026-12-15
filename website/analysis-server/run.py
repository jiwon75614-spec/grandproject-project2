"""Run the existing Spot analyzer and uploader on a separate server."""
import argparse
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def read_credential(path):
    try:
        keys = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        token, url = keys["token"], keys["site_url"]
        address = urlsplit(url)
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError("Cannot read the Spot device connection file.") from None
    safe_origin = address.scheme == "https" or (
        address.scheme == "http" and address.hostname in {"localhost", "127.0.0.1", "::1"}
    )
    if (not isinstance(token, str) or not token.strip() or not safe_origin or not address.hostname
            or address.username is not None or address.path not in {"", "/"} or address.query or address.fragment):
        raise ValueError("The device connection file must name the Spot origin and contain its token.")
    return keys, url.rstrip("/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", required=True, help="Local MP4 or a network camera stream")
    parser.add_argument("--zones", required=True, type=Path)
    parser.add_argument("--weights", required=True, type=Path)
    parser.add_argument("--credential-file", required=True, type=Path)
    parser.add_argument("--device", default=os.environ.get("SPOT_ANALYSIS_DEVICE", "cpu"))
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--end", type=float)
    args = parser.parse_args()
    stream = args.camera.lower().startswith(("rtsp://", "http://", "https://"))
    if not stream and not Path(args.camera).is_file():
        parser.error("The MP4 file could not be found on the analysis server.")
    if not args.zones.is_file() or not args.weights.is_file():
        parser.error("Both the zone file and MegaDetector weights are required.")
    if (not math.isfinite(args.start) or args.start < 0
            or args.end is not None and (not math.isfinite(args.end) or args.end <= args.start)):
        parser.error("Use a non-negative start time and an end time after it.")
    if stream and (args.start or args.end is not None):
        parser.error("Start and end times apply to MP4 files.")
    try:
        keys, origin = read_credential(args.credential_file)
    except ValueError as error:
        parser.error(str(error))
    args.zones = args.zones.resolve()
    args.weights = args.weights.resolve()
    # The child processes inherit the secret; it never appears in argv or the image.
    os.environ["PORCUPINE_API_TOKEN"] = json.dumps(keys)
    source = args.camera if stream else str(Path(args.camera).resolve())
    pipeline_args = [
        str(ROOT / "camera/run_pipeline.py"), "--camera", source,
        "--zones", str(args.zones), "--site", origin, "--heartbeat", "2",
        "--max-restarts", "2",
    ]
    detector_args = ["--device", args.device, "--weights", str(args.weights), "--max-errors", "3"]
    if not stream:
        detector_args += ["--start", str(args.start)]
        if args.end is not None:
            detector_args += ["--end", str(args.end)]

    # A clean state directory prevents the uploader from sending a previous run's result.
    sys.path.insert(0, str(ROOT / "camera"))
    from run_pipeline import main as analyze
    with tempfile.TemporaryDirectory(prefix="spot-analysis-") as run_dir:
        sys.argv = [*pipeline_args, "--out-dir", run_dir, "--extra", *detector_args]
        raise SystemExit(analyze())


if __name__ == "__main__":
    main()
