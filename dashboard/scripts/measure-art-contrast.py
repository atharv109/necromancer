"""Measures text-to-background contrast on the landed rising frame and writes it
into screenshots/necro-phase2a-art-manifest.json (key "contrast"), so the art
report reads the measured ratios instead of typed-in ones.

Method: WCAG 2.x relative luminance. The background is the 99th-percentile
luminance of the pixels in a 14 px band around each text box (the lightest 1%
is the worst case the text has to meet). Text colours are the CSS tokens.
Large text (the 221 counter) uses the 3:1 threshold; the rest use 4.5:1.

Run after: node scripts/screenshot-phase2a-art.mjs
Boxes are pixel boxes on the 1920x1080 rising frame.
"""
import json
import pathlib

import numpy as np
from PIL import Image

root = pathlib.Path(__file__).resolve().parent.parent
frame = root / "screenshots" / "necro-phase2a-art-rising.png"
manifest_path = root / "screenshots" / "necro-phase2a-art-manifest.json"

ASH = (0x8C, 0x82, 0x73)
BONE = (0xE8, 0xDF, 0xC9)
# --life-text = color-mix(verdigris 52%, bone), as in styles.css
LIFE = tuple(round(0.52 * v + 0.48 * w) for v, w in zip((0x4F, 0x7A, 0x6A), BONE))

# label, x0, y0, x1, y1, text colour, threshold
BOXES = [
    ("subtitle 'raised and proven by their own tests'", 820, 430, 1087, 454, BONE, 4.5),
    ("story line 'one stale file raised N packages'", 778, 1028, 1127, 1062, ASH, 4.5),
    ("eyebrow 'THE RISING'", 876, 210, 1027, 230, ASH, 4.5),
    ("counter (large text)", 846, 250, 1060, 380, LIFE, 3.0),
    ("story heading 'The versioneer Crypt'", 776, 838, 1128, 998, BONE, 4.5),
]


def linear(channel):
    c = channel / 255.0
    return np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def luminance(rgb):
    rgb = np.asarray(rgb, float)
    r, g, b = linear(rgb[..., 0]), linear(rgb[..., 1]), linear(rgb[..., 2])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


img = np.asarray(Image.open(frame).convert("RGB")).astype(float)
H, W, _ = img.shape
rows = []
for label, x0, y0, x1, y1, colour, threshold in BOXES:
    pad = 14
    X0, Y0, X1, Y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
    patch = img[Y0:Y1, X0:X1]
    inside = np.zeros(patch.shape[:2], bool)
    inside[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = True
    background = patch[~inside]
    worst_bg = float(np.percentile(luminance(background), 99))
    ratio = (float(luminance(colour)) + 0.05) / (worst_bg + 0.05)
    rows.append({"label": label, "ratio": round(ratio, 2), "threshold": threshold, "pass": ratio >= threshold})

manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
manifest["contrast"] = rows
manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
for row in rows:
    print(f"{row['label']}: {row['ratio']}:1 (needs {row['threshold']}:1) {'pass' if row['pass'] else 'FAIL'}")
