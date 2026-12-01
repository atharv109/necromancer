"""Rescan a walk video for the ink band (dark top strip + page squeeze).

Extracts top-left 700x450 crops at fps 4 with ffmpeg, then reports runs of
frames whose top 300px are mostly near-black (sum<150, >55% of samples), the
walk-band signature. Skips (and exits ok) if the video is missing.
Usage: python runs/rescan_band_video.py [video_path]
"""
import os
import re
import subprocess
import sys

from PIL import Image

video = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "dashboard", "screenshots", "visitor", "video", "visitor-scroll.mp4",
)
outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "band-rescan")
os.makedirs(outdir, exist_ok=True)

if not os.path.exists(video):
    print("video missing:", video)
    sys.exit(0)

# fps 4 crops of the top-left 700x450, 300px tall scan strip
for f in os.listdir(outdir):
    os.remove(os.path.join(outdir, f))
subprocess.run(
    ["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", "fps=4,crop=700:450:0:0",
     os.path.join(outdir, "b%04d.png")],
    check=True,
)
names = [x for x in os.listdir(outdir) if re.fullmatch(r"b\d{4}\.png", x)]
n = len(names)
dur = None
probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video], capture_output=True, text=True)
dur = float(probe.stdout.strip())

hits = []
for name in names:
    idx = int(re.search(r"(\d+)", name).group(1))
    im = Image.open(os.path.join(outdir, name)).convert("RGB")
    px = im.load()
    vals = [px[x, y] for y in range(0, 300, 4) for x in range(0, 700, 8)]
    frac = sum(1 for v in vals if sum(v) < 150) / len(vals)
    if frac > 0.55:
        hits.append((idx, frac))

runs = []
cur = None
for idx, frac in hits:
    if cur and idx - cur[1] <= 3:
        cur[1] = idx
    else:
        if cur:
            runs.append(cur)
        cur = [idx, idx]
if cur:
    runs.append(cur)

print(f"{len(names)} crops @fps4, video {dur:.1f}s")
print("band-like frames:", len(hits))
for a, b in runs:
    print(f"  frames {a}..{b} ({b - a + 1}) t={a / 4.0:.1f}s..{b / 4.0:.1f}s")
