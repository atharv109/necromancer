"""Grow the sky wall upward: public/art/sky.png -> art/sky.webp + art/sky-a.webp.

Round-5 rules (fourth iteration):
1. the headroom is the plate's top rows MIRRORED vertically about the rim, so
   the rim line is pixel-perfect continuous and the headroom carries real
   cloud texture instead of an 8-row smear that read as a flat dark disc;
2. sky-a.webp goes to the wall's raw (thetaStart pi) half, whose copy of the
   moon is erased — the disk is smeared into the sky with a wide blurred blend
   around it — so the wall holds the moon exactly once and no pose can ever
   catch the twin. sky.webp keeps the painted moon and goes to the flipped
   (pre-mirrored) half (plus a soft dimming of the mirrored disk top inside
   the headroom).
3. the columns converge to one flat night colour across the headroom's top
   third, where the covering dome (Scene.tsx) takes over;
4. both side edges of the whole wall fade to that same flat colour across the
   outer 120 columns: the mirrored pair's junctions sit on the plate's edge
   columns, so flattening them removes the junction seam and mirrored glow.
   The moon's columns are untouched — its halo starts ~158 px in.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent  # dashboard/
ART = ROOT / 'public' / 'art'

EXT_ROWS = 350  # keep in sync with SKY_EXT in src/necropolis/Scene.tsx
EDGE_FADE = 120  # columns faded to the flat night colour at both junctions
MOON_U = 0.143   # the painted moon's column (keep in sync with SKY_MOON_U)
MOON_ROW = 110   # the disk's centre row in the plate
MOON_R = 260     # the erase mask's outer radius around the disk


def main() -> None:
    img = Image.open(ART / 'sky.png').convert('RGB')
    rgb = np.asarray(img).astype(np.float32)
    h, w = rgb.shape[0], rgb.shape[1]
    sky = np.median(rgb[0:8].reshape(-1, 3), axis=0) * 0.92

    a = erase_moon(rgb.copy(), w, h)   # for the mirrored half: no moon at all
    write_wall(rgb, sky, w, h, ART / 'sky.webp', soften_moon_top=True)
    write_wall(a, sky, w, h, ART / 'sky-a.webp', soften_moon_top=False)


def erase_moon(plate: np.ndarray, w: int, h: int) -> np.ndarray:
    cx, cy = MOON_U * w, MOON_ROW
    cols = np.arange(w)
    blurred = gaussian2d_rows(plate, 170.0)
    dist = np.sqrt((cols[None, :] - cx) ** 2 + (np.arange(h)[:, None] - cy) ** 2)
    mask = smoothstep(MOON_R * 0.55, MOON_R, dist)[..., None]
    return plate * mask + blurred * (1.0 - mask)


def write_wall(plate: np.ndarray, sky: np.ndarray, w: int, h: int, out_path: Path,
               soften_moon_top: bool) -> None:
    # vertical mirror about the rim: head row j (0 = wall top) shows plate
    # row (EXT_ROWS - 1 - j), so the rim row itself is the plate's first row
    src_rows = np.clip(EXT_ROWS - 1 - np.arange(EXT_ROWS), 0, h - 1)
    head = plate[src_rows].copy()

    if soften_moon_top:
        # the artist cut the painted moon's disk with the plate's top edge, so
        # its mirror would kite above the painted moon: the mirrored disk core
        # is softened into the flat night tone (the halo mirrors freely)
        cols = np.arange(w)
        m = 1.0 - smoothstep(MOON_R * 0.4, MOON_R, np.abs(cols - MOON_U * w))
        lum = head.mean(axis=2)
        glow = np.clip((lum - 150.0) / 90.0, 0.0, 1.0) * 0.62 * m[None, :]
        head = head * (1.0 - glow[..., None]) + sky[None, None, :] * glow[..., None]

    # converge to the flat night colour across the headroom's top third —
    # beyond anything the walk frames can see; the dome carries that colour
    rows = np.arange(EXT_ROWS)
    converge = smoothstep(190.0, 330.0, rows.astype(np.float32))
    head = head * (1.0 - converge[:, None, None]) + sky[None, None, :] * converge[:, None, None]

    out = np.vstack([head, plate]).astype(np.float32)

    # flatten both junction-adjacent edge strips over the WHOLE wall
    cols = np.arange(w)
    dist = np.minimum(cols, w - 1 - cols).astype(np.float32)
    edge = 1.0 - smoothstep(4.0, float(EDGE_FADE), dist)
    out = out * (1.0 - edge)[None, :, None] + sky[None, None, :] * edge[None, :, None]

    out = np.clip(out, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(out).save(out_path, 'WEBP', quality=82, method=4)
    rgb8 = (np.clip(sky / 0.92, 0, 255)).astype(int)
    print(f'{out_path.name} {out_path.stat().st_size} bytes {w}x{out.shape[0]}')
    if out_path.name == 'sky.webp':
        print(f'flat night colour: #{rgb8[0]:02x}{rgb8[1]:02x}{rgb8[2]:02x}')


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def gaussian2d_rows(arr: np.ndarray, sigma: float) -> np.ndarray:
    r = int(np.ceil(sigma * 3))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    out = np.empty_like(arr)
    for y in range(arr.shape[0]):
        for c in range(3):
            out[y, :, c] = np.convolve(arr[y, :, c], k, mode='same')
    return out


if __name__ == '__main__':
    main()
