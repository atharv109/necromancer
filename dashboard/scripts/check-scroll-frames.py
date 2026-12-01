"""Measures every frame from sweep-scroll-frames.mjs and fails on an empty one.

A frame is empty when its sRGB mean is under 0.06 (about 15/255, near black).
The night scene is dark by design, so a dark sky alone is not flagged. Writes the per-frame numbers into
screenshots/sweep/sweep.json so the report can cite them.

Run after: node scripts/sweep-scroll-frames.mjs
"""
import json
import pathlib
import sys

import numpy as np
from PIL import Image

root = pathlib.Path(__file__).resolve().parent.parent
# usage: check-scroll-frames.py [manifest]; defaults to the sweep. The visitor walk
# writes screenshots/visitor/visitor.json with the same frame list shape.
sweep_path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else root / "screenshots" / "sweep" / "sweep.json"
sweep = json.loads(sweep_path.read_text(encoding="utf-8"))


def luminance(rgb):
    c = rgb / 255.0
    lin = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


empty = []
for frame in sweep["frames"]:
    img = np.asarray(Image.open(sweep_path.parent / frame["file"]).convert("RGB")).astype(float)
    srgb = img / 255.0
    frame["mean"] = round(float(srgb.mean()), 4)
    frame["spread"] = round(float(luminance(img).std()), 4)
    frame["empty"] = bool(frame["mean"] < 0.06)
    if frame["empty"]:
        empty.append(frame["file"])
    print(f"{frame['file']} progress {frame['progress']} mean {frame['mean']} spread {frame['spread']} {'EMPTY' if frame['empty'] else 'ok'}")

sweep_path.write_text(json.dumps(sweep, indent=2), encoding="utf-8")
if empty:
    print(f"check-scroll-frames: {len(empty)} empty frame(s): {', '.join(empty)}")
    sys.exit(1)
print(f"check-scroll-frames: {len(sweep['frames'])} frames, none empty")
