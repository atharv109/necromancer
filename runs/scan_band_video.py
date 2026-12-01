"""Scan walk video crops for the near-black top band; print run ranges.

The crops frames-t300-*.png are 300x500 slices at x=1600 of every 4th video
frame of screenshots/visitor/video/visitor-scroll.mp4 (454.4s, 1818 crops).
Reports runs of consecutive crops (allowing small gaps) whose top 160 rows
are mostly near-black (sum<150) or mid-dark (sum<240), mapped to seconds.
"""
import os
import re

d = os.path.dirname(os.path.abspath(__file__))
vd = os.path.join(d, "..", "dashboard", "screenshots", "visitor", "video")
dur, n = 454.4, 1818

from PIL import Image

names = [x for x in os.listdir(vd) if re.fullmatch(r"frames-t300-\d+\.png", x)]
idxs = sorted(int(re.search(r"-(\d+)\.png", x).group(1)) for x in names)
n = len(idxs)
print(f"{n} crops, idx {idxs[0]}..{idxs[-1]}")

dark, mid = [], []
for name in names:
    idx = int(re.search(r"-(\d+)\.png", name).group(1))
    im = Image.open(os.path.join(vd, name)).convert("RGB")
    px = im.load()
    vals = [px[x, y] for y in range(0, 160, 4) for x in range(0, 300, 4)]
    avg = sum(sum(v) for v in vals) / len(vals)
    frac_dark = sum(1 for v in vals if sum(v) < 150) / len(vals)
    (dark if frac_dark > 0.55 else mid).append((idx, avg, frac_dark))


def runs(seq, gap=3):
    seq = sorted(seq, key=lambda x: x[0])
    out = []
    cur = None
    for idx, avg, fr in seq:
        if cur and idx - cur[1] <= gap:
            cur[1] = idx
        else:
            if cur:
                out.append(cur)
            cur = [idx, idx]
    if cur:
        out.append(cur)
    return out


for label, seq in [("near-black avg", dark), ("mid-dark", mid)]:
    print(label)
    seq = sorted(seq, key=lambda x: x[0])
    for a, b in runs(seq):
        members = [x for x in seq if a <= x[0] <= b]
        avgs = [m[2] for m in members]
        if not avgs:
            print(f"  frames {a}..{b} EMPTY MEMBERS (len {len(members)})")
            continue
        print(
            f"  frames {a}..{b} ({b - a + 1} crops) t={(a - 1) / n * dur:.1f}s..{(b) / n * dur:.1f}s"
            f" frac_dark min={min(avgs):.2f} max={max(avgs):.2f}"
        )
