"""Measures text-to-background contrast on every frame of the visitor walk.

Reads screenshots/visitor/visitor.json (written by scripts/visitor-scroll.mjs):
each frame lists its visible text runs with their box, colour, alpha and size.
For each run the background is the 99th-percentile luminance of the pixels in a
14 px band around the box, with every text run's box on the frame excluded (the
lightest 1% of real background is the worst case the text must meet), and the
text colour is composited over the median of that background.

WCAG 2.x relative luminance. Large text (>= 24 px, or >= 18.66 px bold) needs
3:1; everything else needs 4.5:1.

Writes screenshots/visitor/contrast.json and exits 1 on any failing run.
Run after: node scripts/visitor-scroll.mjs
"""
import json
import pathlib
import re
import sys

import numpy as np
from PIL import Image

root = pathlib.Path(__file__).resolve().parent.parent
vis = root / "screenshots" / "visitor"
data = json.loads((vis / "visitor.json").read_text(encoding="utf-8"))

RGBA = re.compile(r"rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)")
# Chrome reports colours that came from color-mix() as color(srgb r g b [/ a]) with 0..1 channels
SRGB = re.compile(r"color\(srgb\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*/\s*([\d.]+))?\)")


def parse_colour(text):
    m = RGBA.match(text)
    if m:
        rgb = np.array([float(m.group(i)) for i in (1, 2, 3)])
        alpha = float(m.group(4)) if m.group(4) else 1.0
        return rgb, alpha
    m = SRGB.match(text)
    if m:
        rgb = np.array([float(m.group(i)) * 255 for i in (1, 2, 3)])
        alpha = float(m.group(4)) if m.group(4) else 1.0
        return rgb, alpha
    raise ValueError(f"unhandled colour: {text}")


def luminance(rgb):
    c = np.asarray(rgb, float) / 255.0
    lin = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def threshold_for(size, weight):
    return 3.0 if size >= 24 or (size >= 18.66 and weight >= 700) else 4.5


rows = []
for frame in data["frames"]:
    img = np.asarray(Image.open(vis / frame["file"]).convert("RGB")).astype(float)
    H, W, _ = img.shape
    # every text run's box on this frame: neighbouring glyphs are not background
    text_mask = np.zeros((H, W), bool)
    for run in frame["texts"]:
        bx0, by0, bx1, by1 = run["box"]
        text_mask[by0:by1, bx0:bx1] = True
    for run in frame["texts"]:
        x0, y0, x1, y1 = run["box"]
        pad = 14
        X0, Y0, X1, Y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
        patch = img[Y0:Y1, X0:X1]
        background = patch[~text_mask[Y0:Y1, X0:X1]]
        if background.size == 0:
            continue
        worst_bg = float(np.percentile(luminance(background), 99))
        median_bg = np.median(background, axis=0)
        rgb, alpha = parse_colour(run["color"])
        blended = alpha * rgb + (1 - alpha) * median_bg
        ratio = (float(luminance(blended)) + 0.05) / (worst_bg + 0.05)
        threshold = threshold_for(run["size"], run["weight"])
        rows.append({
            "frame": frame["file"],
            "label": frame["label"],
            "text": run["text"],
            "ratio": round(ratio, 2),
            "threshold": threshold,
            "pass": ratio >= threshold,
        })

failures = [row for row in rows if not row["pass"]]
worst = min(rows, key=lambda row: row["ratio"] - row["threshold"]) if rows else None
summary = {
    "frames": len(data["frames"]),
    "runs": len(rows),
    "failures": len(failures),
    "worst": worst,
}
(vis / "contrast.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8")
print(f"frames {summary['frames']}, text runs {summary['runs']}, failures {summary['failures']}")
if worst:
    print(f"worst: {worst['ratio']}:1 (needs {worst['threshold']}:1) '{worst['text']}' on {worst['frame']}")
for row in failures:
    print(f"FAIL {row['ratio']}:1 (needs {row['threshold']}:1) '{row['text']}' on {row['frame']} [{row['label']}]")
sys.exit(1 if failures else 0)
