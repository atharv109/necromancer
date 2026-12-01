"""Grow the sky wall upward: public/art/sky.png -> art/sky.webp + art/sky-a.webp.

Round-6 rules (fifth iteration):
1. the headroom above the rim is the MIRROR of the plate's top rows, but the
   painted moon's DISK is inpainted out of that mirror first (the plate's disk
   is fully inside the plate, so the mirror used to show a second, washed-out
   moon directly above the real one - the "tall oval" on the gate hero). The
   disk mask stops short of the halo, so the halo still mirrors and the rim
   stays pixel-continuous;
2. sky-a.webp (the wall's raw thetaStart-pi half) has its DISK + HALO erased
   to cloud texture - a kept halo around an erased disk read as a "dead moon"
   eclipse (reviewer round 6c). The placed content is the plate's own REAL
   PAINT - the moonless region from +700 columns, same rows, stars filtered
   out - with only its region-scale tone re-centred onto the target tone
   field (CLONE_LOW lowpass: cloud-scale wisps are kept, so the erased side
   is textured, never smooth - reviewer round 6e). The boundary is a
   NOISE-MODULATED radial mask: inside ERASE_INNER the disk+rim are fully
   erased (no crescent) and the ~160-px radial fade to cloud is wobbled by
   smooth seeded noise (never a straight line). Tone is PER-ROW (each row
   filled from its own clean columns - a wide 2D fill gave one flat dome
   whose top half read as a pale vertical column against the dark top sky)
   plus a radial GLOW continuation: the kept halo's excess over its row's
   cloud tone is inherited at full strength inside ERASE_INNER and decays to
   zero by ERASE_OUTER, so the erased side never dips below the arcs it
   borders. The junction columns (0..COL_KEEP) are forced identical to the
   moon half by a donor copy after the melt, which is what keeps the seam
   continuous - the erase mask needs no column gate;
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
EDGE_FADE = 56   # columns melted at both junctions (narrow: a 120-col melt made the junction strip smooth-blurry next to textured content - reviewer round 6f; the donor copy covers cols 0..140 for seam identity regardless of the melt width)
MOON_U = 0.143   # the painted moon's column (keep in sync with SKY_MOON_U)
MOON_ROW = 157   # the disk's measured centre row in the plate
MOON_DISK_R = 105  # the measured bright disk radius (rows 55..259 measured)
DISK_FADE = 45   # disk mask soft edge width (head mirror only)
# the sky-a erase covers DISK + HALO (reviewer round 6b: a kept halo around an
# erased disk read as a "dead moon" eclipse): everything inside ERASE_INNER is
# fully replaced (past the disk rim so no crescent rim survives the fade) and
# the fade runs to ERASE_OUTER so the halo fades out radially to the
# surrounding cloud tone. The junction columns stay identical: the fill tone
# is normalized diffusion relaxing from the hole's own rim, which at the gate
# boundary is the kept halo, so the glow continues smoothly with no step.
ERASE_INNER = 170   # full-replace radius (disk rim at 105 is well inside)
ERASE_OUTER = 330   # the mask reaches 0 here (arcs span ~140..280)
DISK_ERASE_FADE = ERASE_OUTER - ERASE_INNER  # kept for the radial_mask args
COL_KEEP = 140   # columns the donor copy forces identical to the moon half
# (see below); the disk rim starts at col ~205, so the erase fully covers the
# disk from the first non-donored column on
ROW_R = 520  # per-row tone radius: each row's hole tone comes from that row's
# clean content left/right (the sky is banded, so tone must vary with row -
# a 2D average gave one flat ~95-100 dome whose top half read as a pale
# vertical column against the dark top sky)
GLOW_STRIP = (COL_KEEP - 20, COL_KEEP)  # kept halo slice measured per row
GLOW_CAP = 1.8  # max multiplicative glow brightening (safety)
NOISE_PUSH = 110  # irregular-boundary push amplitude (texel px on the dist)
NOISE_CELL = 24   # noise wavelength (texel px)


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


def smooth_noise(h: int, w: int, cell: int = 24, seed: int = 17) -> np.ndarray:
    """Smooth deterministic random field in {-1..1} (bicubic upsample of a
    seeded uniform noise grid, so builds stay reproducible)."""
    rng = np.random.default_rng(seed)
    small = rng.uniform(-1.0, 1.0, size=(h // cell + 2, w // cell + 2)).astype(np.float32)
    img = Image.fromarray(((small + 1.0) * 127.5).clip(0, 255).astype(np.uint8), 'L')
    return (np.asarray(img.resize((w, h), Image.BICUBIC)).astype(np.float32) / 127.5 - 1.0)


def clone_source(img: np.ndarray, dx: int = 520, speckle: int = 9) -> np.ndarray:
    """The plate's own clean moonless sky, same rows, shifted dx columns right
    (so the horizon banding keeps its structure), stars median-filtered out.
    This is PAINT to place, not a tone field - all cloud structure is kept."""
    flat = np.asarray(
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(speckle))
    ).astype(np.float32)
    return np.roll(flat, -dx, axis=1)


def fill_rows_tone(img: np.ndarray, mask: np.ndarray, radius: int = 520) -> np.ndarray:
    """Per-row normalized tone field (RAW - not composited; the caller blends
    it by the mask so the glow scale applies to the replaced part only). The
    sky's tone is banded, so each row is filled from its own clean columns."""
    k = (1.0 - mask).astype(np.float32)
    return blur_axis(img * k[..., None], 1, radius, passes=2) \
        / np.maximum(blur_axis(k, 1, radius, passes=2), 1e-6)[..., None]


def radial_mask(w: int, h: int, inner: float, outer: float) -> np.ndarray:
    """1 = inpaint inside `inner`, fading to 0 by `outer`, centred on the moon."""
    cols = np.arange(w, dtype=np.float32)
    rows = np.arange(h, dtype=np.float32)
    dist = np.sqrt((cols[None, :] - MOON_U * w) ** 2 + (rows[:, None] - MOON_ROW) ** 2)
    return 1.0 - smoothstep(inner, outer, dist)


def main() -> None:
    img = Image.open(ART / 'sky.png').convert('RGB')
    rgb = np.asarray(img).astype(np.float32)
    h, w = rgb.shape[0], rgb.shape[1]
    sky = np.median(rgb[0:8].reshape(-1, 3), axis=0) * 0.92

    cols = np.arange(w, dtype=np.float32)

    # the raw half: DISK + HALO erased to plain cloud (a kept halo around an
    # erased disk read as a "dead moon"). The placed content is the plate's
    # own REAL PAINT - the moonless region from +700 columns, same rows - with
    # only its region-scale tone re-centred onto the per-row+glow target field
    # (CLONE_LOW lowpass keeps every cloud-scale wisp; the erased side is
    # textured, never smooth). The boundary is a NOISE-MODULATED radial mask:
    # inside ERASE_INNER the disk+rim are fully erased (no crescent), and the
    # 160-px fade to cloud is wobbled by smooth noise so no straight line is
    # visible anywhere (reviewer round 6e). Tone is PER-ROW (a wide 2D window
    # reads as a pale vertical column against the dark top sky) plus a radial
    # GLOW continuation: the kept halo's excess over its row's cloud tone is
    # inherited at full strength inside ERASE_INNER and decays to zero by
    # ERASE_OUTER. The junction columns stay identical through the donor copy
    # below (the melt strip it overrides never reaches the erased content).
    ring = radial_mask(w, h, ERASE_INNER, ERASE_OUTER)
    dist = np.sqrt((cols[None, :] - MOON_U * w) ** 2
                   + (np.arange(h, dtype=np.float32)[:, None] - MOON_ROW) ** 2)
    rowtone = fill_rows_tone(rgb, ring, radius=ROW_R)
    strip_lum = rgb[:, GLOW_STRIP[0]:GLOW_STRIP[1]].mean(axis=(1, 2))
    # hole tone luminance per row, over the widest fully-replaced band
    hole_lum = rowtone[:, 310 - 90:310 + 90].mean(axis=(1, 2)).clip(min=24.0)
    excess = np.clip(strip_lum - hole_lum, 0.0, None)
    falloff = 1.0 - smoothstep(ERASE_INNER, ERASE_OUTER, dist)
    glow = excess[:, None] * falloff
    scale = np.minimum(1.0 + glow / np.maximum(rowtone.mean(axis=2), 24.0), GLOW_CAP)
    target = rowtone * scale[..., None]
    # REAL PAINT placed over the hole: full clone content, only its PER-ROW
    # MEAN re-centred onto the target tone (no diffusion, no flat fill, no
    # blur soup - every wisp of the placed paint survives; the per-row scalar
    # alone is why the pale column cannot return)
    clone = clone_source(rgb)
    wgt = (ring * (ring > 0.55)).astype(np.float32)
    clone_row = (clone.mean(axis=2) * wgt).sum(axis=1) / np.maximum(wgt.sum(axis=1), 1.0)
    target_row = (rowtone.mean(axis=2) * wgt).sum(axis=1) / np.maximum(wgt.sum(axis=1), 1.0)
    corr = np.clip(target_row - clone_row, -20.0, 35.0)
    # the erased side inherits the arcs' cast near the junction (a glow tints):
    # the clone's own chroma blends toward the kept strip's per-row tint with
    # the same radial falloff; luminance keeps the per-row+glow structure
    clone_lum = np.maximum(clone.mean(axis=2), 24.0)
    base_tint = clone / clone_lum[..., None]
    strip_rgb = blur_axis(rgb[:, GLOW_STRIP[0]:GLOW_STRIP[1]].mean(axis=1), 0, 60)
    strip_tint = strip_rgb / np.maximum(strip_rgb.mean(axis=1), 24.0)[:, None]
    tint = base_tint * (1.0 - falloff[..., None]) + strip_tint[:, None, :] * falloff[..., None]
    content = (clone_lum[..., None] + corr[:, None, None]) * np.clip(tint, 0.8, 1.3)
    content = np.clip(content, 0.0, 255.0)
    # irregular boundary: the wobble only shapes the fade band - inside
    # ERASE_INNER the disk+rim stay fully erased (no crescent can return)
    noise = smooth_noise(h, w, cell=NOISE_CELL)
    fade_gate = smoothstep(150.0, 250.0, dist)
    nmask = 1.0 - smoothstep(ERASE_INNER, ERASE_OUTER,
                             dist + noise * (NOISE_PUSH * fade_gate))
    erased = np.clip(rgb * (1.0 - nmask[:, :, None]) + content * nmask[:, :, None],
                     0.0, 255.0)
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

    # converge to the flat night colour across the headroom's top third â€”
    # beyond anything the walk frames can see; the dome carries that colour
    rows = np.arange(EXT_ROWS, dtype=np.float32)
    converge = smoothstep(190.0, 330.0, rows)
    head = head * (1.0 - converge[:, None, None]) + sky[None, None, :] * converge[:, None, None]

    out = np.vstack([head, plate]).astype(np.float32)

    # melt both junction-adjacent edge strips over the WHOLE wall â€” but toward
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





