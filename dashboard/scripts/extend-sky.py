"""Grow the sky wall upward: public/art/sky.png -> art/sky.webp + art/sky-a.webp.

Round-6 rules (fifth iteration):
1. the headroom above the rim is the MIRROR of the plate's top rows, but the
   painted moon's DISK is inpainted out of that mirror first (the plate's disk
   is fully inside the plate, so the mirror used to show a second, washed-out
   moon directly above the real one - the "tall oval" on the gate hero). The
   disk mask stops short of the halo, so the halo still mirrors and the rim
   stays pixel-continuous;
2. sky-a.webp (the wall's raw thetaStart-pi half) has disk AND halo inpainted
   back to cloud texture by cloning the plate's own clean sky from the same
   rows, shifted right (the horizon banding keeps its structure; stars are
   median-filtered out of the source first). The old erase left a flat pale
   block, and a pure diffusion fill left a smooth dark pit - only a clone
   restores texture. The mask is gated to start ~140 columns in (past the
   edge melt's reach), so the two textures' junction columns stay matched;
3. the 120-column junction strips used to blend to ONE flat night tone that is
   darker than the bright halo rows beside the moon - a flat vertical band in
   most wide shots. They now melt toward a wide per-row horizontal blur of the
   wall itself, so the strip carries the row's own cloud colour;
4. the columns still converge to one flat night colour across the headroom's
   top third, where the covering dome (Scene.tsx) takes over, and the dome and
   converge settle on the same printed tone.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent  # dashboard/
ART = ROOT / 'public' / 'art'

EXT_ROWS = 350  # keep in sync with SKY_EXT in src/necropolis/Scene.tsx
EDGE_FADE = 120  # columns melted at both junctions
MOON_U = 0.143   # the painted moon's column (keep in sync with SKY_MOON_U)
MOON_ROW = 157   # the disk's measured centre row in the plate
MOON_DISK_R = 105  # the measured bright disk radius (rows 55..259 measured)
DISK_FADE = 45   # disk mask soft edge width (head mirror only)
HALO_R = 275     # inpaint masks: disk + halo removed inside this radius
HALO_FADE = 85   # ...fading to untouched by this radius past it
COL_KEEP = 140   # columns kept identical between the pair (covers the edge
# melt's ~180-col reach so the junctions stay continuous; the disk rim starts
# at col ~205, so the gate is full before any disk content)


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blur_axis(arr: np.ndarray, axis: int, radius: int, passes: int = 2) -> np.ndarray:
    """Box blur along one axis with edge-replicate padding (cumsum), `passes` times."""
    out = arr
    nd = arr.ndim
    for _ in range(passes):
        r = radius
        # cumsum box over a shifted window: window centre range r..r+w
        if axis == 0:
            pad = np.pad(out, ((r + 1, r),) + ((0, 0),) * (nd - 1), mode='edge')
        else:
            pad = np.pad(out, ((0, 0),) + ((r + 1, r) if axis == 1 else (0, 0),)
                         + ((0, 0),) * (nd - 2), mode='edge')
        c = np.cumsum(pad, axis=axis, dtype=np.float64)
        hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
        lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
        out = (hi - lo) / (2 * r + 1)
    return out


def fill_rows(img: np.ndarray, mask: np.ndarray, radius: int = 140) -> np.ndarray:
    """Per-row normalized fill: each row's hole is filled from that row's own
    clean content either side (a small hole like the disk inherits the bright
    halo's left/right arcs, not the darker sky above/below). The mask itself
    drives the final composite, so the hole is fully replaced."""
    k = (1.0 - mask).astype(np.float32)
    est = blur_axis(img * k[..., None], 1, radius) \
        / np.maximum(blur_axis(k, 1, radius), 1e-6)[..., None]
    return img * (1.0 - mask)[..., None] + est * mask[..., None]


def clone_fill(img: np.ndarray, mask: np.ndarray, dx: int = 700, speckle: int = 5) -> np.ndarray:
    """Fill the erased moon region from the plate's own clean sky: the same
    rows sampled dx columns further right (so the horizon banding keeps its
    structure), stars median-filtered out of the source, blended in by the
    mask itself. The mask's right edge (col ~671) is far left of where the
    roll would wrap, so the source strip is always valid."""
    flat = np.asarray(
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(speckle))
    ).astype(np.float32)
    clone = np.roll(flat, -dx, axis=1)
    return img * (1.0 - mask)[..., None] + clone * mask[..., None]


def radial_mask(w: int, h: int, inner: float, outer: float, gate_col: np.ndarray | None = None) -> np.ndarray:
    """1 = inpaint inside `inner`, fading to 0 by `outer`, optionally column-gated."""
    cols = np.arange(w, dtype=np.float32)
    rows = np.arange(h, dtype=np.float32)
    dist = np.sqrt((cols[None, :] - MOON_U * w) ** 2 + (rows[:, None] - MOON_ROW) ** 2)
    mask = 1.0 - smoothstep(inner, outer, dist)
    if gate_col is not None:
        mask = mask * gate_col[None, :]
    return mask


def main() -> None:
    img = Image.open(ART / 'sky.png').convert('RGB')
    rgb = np.asarray(img).astype(np.float32)
    h, w = rgb.shape[0], rgb.shape[1]
    sky = np.median(rgb[0:8].reshape(-1, 3), axis=0) * 0.92

    cols = np.arange(w, dtype=np.float32)
    gate = smoothstep(float(COL_KEEP), COL_KEEP + 66.0, cols)

    # the raw half: disk AND halo returned to cloud texture (edge columns kept,
    # so the two textures' junction columns are the same pixels)
    ring = radial_mask(w, h, HALO_R, HALO_R + HALO_FADE, gate_col=gate)
    erased = clone_fill(rgb, ring)
    # the mirrored head of the moon half: only the disk goes, the halo mirrors on
    disk = radial_mask(w, h, MOON_DISK_R, MOON_DISK_R + DISK_FADE)
    head_src = fill_rows(rgb, disk)

    moon = build_wall(head_src, rgb, sky)
    alt = build_wall(erased, erased, sky)
    # the edge melt of each texture pulls from ~180 columns that are NOT kept
    # identical by the gate, so the shared junction columns drift apart (~4 lum
    # at col 0) and the seam hairlines in wide shots. Force the seam columns
    # back to the moon half's melted values: the two junctions stay
    # pixel-continuous and the 24-px sliver is inside the melted edge anyway.
    alt[:, :COL_KEEP] = moon[:, :COL_KEEP]

    save_wall(moon, ART / 'sky.webp')
    save_wall(alt, ART / 'sky-a.webp')


def build_wall(head_src: np.ndarray, plate: np.ndarray, sky: np.ndarray) -> np.ndarray:
    h, w = plate.shape[0], plate.shape[1]
    # vertical mirror about the rim: head row j (0 = wall top) shows plate
    # row (EXT_ROWS - 1 - j), so the rim row itself is the plate's first row
    src_rows = np.clip(EXT_ROWS - 1 - np.arange(EXT_ROWS), 0, h - 1)
    head = head_src[src_rows].copy()

    # converge to the flat night colour across the headroom's top third —
    # beyond anything the walk frames can see; the dome carries that colour
    rows = np.arange(EXT_ROWS, dtype=np.float32)
    converge = smoothstep(190.0, 330.0, rows)
    head = head * (1.0 - converge[:, None, None]) + sky[None, None, :] * converge[:, None, None]

    out = np.vstack([head, plate]).astype(np.float32)

    # melt both junction-adjacent edge strips over the WHOLE wall — but toward
    # a wide per-row horizontal blur of the wall itself, so the strip carries
    # the row's cloud colour instead of one flat darker tone
    cols = np.arange(w, dtype=np.float32)
    dist = np.minimum(cols, w - 1 - cols)
    edge = 1.0 - smoothstep(4.0, float(EDGE_FADE), dist)
    melted = blur_axis(out, axis=1, radius=90)
    out = out * (1.0 - edge)[None, :, None] + melted * edge[None, :, None]

    out = np.clip(out, 0.0, 255.0).astype(np.uint8)
    return out


def save_wall(out: np.ndarray, out_path: Path) -> None:
    Image.fromarray(out).save(out_path, 'WEBP', quality=82, method=4)
    print(f'{out_path.name} {out_path.stat().st_size} bytes {out.shape[1]}x{out.shape[0]}')


if __name__ == '__main__':
    main()
