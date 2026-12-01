"""Grow the sky wall upward: public/art/sky.png -> art/sky.webp with SKY_EXT
extra rows on top, so the walk's steepest up-looks (the gate hero) never clear
the plate's top rim — the raw 3:1 plate ends at ~35° elevation and the hero's
frame top reaches ~40°, which read as a dark band above the rim.

The extension is a per-column dimming continuation of the top rows: each
column keeps its own top colour (dark violet night sky, the moon's glow at the
left) and fades gently upward. The plate's own rows are untouched, so the
painted horizon keeps its world height and the moon keeps its elevation."""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent  # dashboard/
ART = ROOT / 'public' / 'art'

EXT_ROWS = 350  # keep in sync with SKY_EXT in src/necropolis/Scene.tsx


def main() -> None:
    img = Image.open(ART / 'sky.png').convert('RGB')
    rgb = np.asarray(img).astype(np.float32)
    top = rgb[0:6].mean(axis=0)  # per-column top colour, de-noised a little
    # the sky the extension gives way to: the top rows' median colour, slightly
    # darker — bright columns (the moon's halo touches the plate top) must NOT
    # keep running upward or the headroom reads as aurora streaks
    sky = np.median(top, axis=0) * 0.9
    rows = np.arange(EXT_ROWS)
    u = rows / EXT_ROWS
    blend = smoothstep(0.0, 48.0, rows.astype(np.float32))
    factor = 1.0 - 0.10 * u
    head = (top[None, :, :] * (1.0 - blend[:, None, None]) + sky[None, None, :] * blend[:, None, None]) * factor[:, None, None]
    head = np.clip(head, 0.0, 255.0)
    t = np.linspace(0.0, 1.0, 24)[:, None, None]
    head[0:24] = rgb[0] * (1.0 - t) + head[0:24] * t
    out = np.vstack([head, rgb]).astype(np.uint8)
    Image.fromarray(out).save(ART / 'sky.webp', 'WEBP', quality=82, method=4)
    print(f'sky.webp {(ART / "sky.webp").stat().st_size} bytes {out.shape[1]}x{out.shape[0]}')


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


if __name__ == '__main__':
    main()
