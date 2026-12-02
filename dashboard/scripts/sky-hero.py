"""Build public/art/sky-hero.webp for the 2.5D hero from the clean plate sky.png.

sky.webp (untouched, still has the WebGL wall's mirrored headroom stack) shows a
lighter box top-left and a hard horizontal seam ~1/3 down in the DOM hero. The
hero only needs ONE 16:9 viewport, so:
- canvas = plate width x plate width * 9/16 (2172x1222): the plate fills the
  frame with no cover-crop at 16:9 (the moon and church both stay visible);
- the headroom is built from a CLEAN cloud band of the plate (x 760..1460 —
  moon halo and church both avoided), star-filtered, blurred, stretched to full
  width and per-row darkened toward near-black at the top; no mirrored content
  can ghost-repeat the moon or the church;
- the plate is alpha-pasted over the headroom with a 60px linear ramp, so the
  join is a feathered cross-fade: no straight line anywhere.

Run from dashboard/: python scripts/sky-hero.py
"""
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
PLATE = ROOT / 'public' / 'art' / 'sky.png'
OUT = ROOT / 'public' / 'art' / 'sky-hero.webp'

plate = Image.open(PLATE).convert('RGB')
W, H = plate.size
HEAD = round(W * 9 / 16) - H          # 2172x1222 -> 498 headroom
FADE = 60

# clean source band: plain cloud arcs between the moon halo (x<750) and the church (x>1550)
band = plate.crop((760, 0, 1460, 300)).filter(ImageFilter.MedianFilter(9))
band = band.filter(ImageFilter.GaussianBlur(4))
head = band.resize((W, HEAD + FADE), Image.LANCZOS).filter(ImageFilter.GaussianBlur(10))

# per-row darken: smooth 0.30 at the canvas top -> 1.0 at the join (no banding)
t = np.linspace(0.0, 1.0, HEAD + FADE)[:, None, None]           # 0 top, 1 join
gain = 0.30 + (1.0 - 0.30) * (t ** 1.35)
head_img = Image.fromarray((np.asarray(head, dtype=np.float32) * gain).clip(0, 255).astype(np.uint8), 'RGB')

canvas = Image.new('RGB', (W, H + HEAD))
canvas.paste(head_img, (0, 0))

# alpha-paste the plate over the headroom: first FADE rows of the plate ramp in
mask = Image.new('L', (W, H))
ramp = [round(255 * (y / (FADE - 1)) ** 1.2) for y in range(FADE)]
# row-major: every pixel of row y carries ramp[y]
mask.putdata([v for v in ramp for _ in range(W)] + [255] * (H - FADE) * W)
canvas.paste(plate, (0, HEAD), mask)

canvas.save(OUT, 'WEBP', quality=84, method=6)
print(f'sky-hero.webp: {canvas.size[0]}x{canvas.size[1]} headroom {HEAD}')
shot = Path(__file__).resolve().parents[1] / 'screenshots' / 'ch1-fixes' / 'after-sky-hero-full.png'
r = subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(OUT),
                    '-vf', 'scale=720:-1', str(shot)], check=False)
print('preview crop written' if r.returncode == 0 else f'preview crop failed rc={r.returncode}')
