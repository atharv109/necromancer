"""Round 7: one seamless 360 panorama from the plate -> art/sky-360.webp.

Reviewer order (painted-layers-brief.md): "Stop patching the mirrored pair.
Replace it with ONE seamless 360 panorama (single moon, a wide noise-blended
wrap of the plate's ends, single cylinder, no erase or clone)."

Design (4344 columns = 2x the plate):
- a feature's angular size on a cylinder is its fraction of the circumference,
  so mapping the 2172-wide plate once around 360 degrees would double the
  painted moon's size on screen. At 4344 the texel keeps its 1.012 world
  units (pi*SKY_R/2172 == 2*pi*SKY_R/4344), so the moon stays the same size,
  round, and SKY_H/SKY_CENTER in Scene.tsx keep their form.
- pan[:, :2172] = the FULL plate rotated by 1301 (pan[0] = plate[1301])
- pan[:, 2172:]  = a moonless 2172-column wrap band built ONLY from the
  plate's own real cloud/hill columns, cross-faded through each other over
  wide noise-modulated zones:
    S_A  = the plate's own cyclic continuation after plate[1300] (plate cols
           1301..1650) - real content until the chapel forces a hand-off
    S_X  = the plate's backtracked moonless stream (plate cols 600..2171)
    S_Y  = a phase-shifted moonless mid stream (plate cols 850..1655)
    S_T  = the plate's own ascending tail toward the wrap axis (plate cols
           1000..1300) - it LANDS on plate[1300] at the band's last column,
           one column before pan[0] = plate[1301], so the wrap seam is
           content-continuous by design
  the only painting is the cross-fades themselves (blends of real
  neighbours); no mirror, no diffusion fill, no clone patch, no straight
  line - every fade boundary is wobbled by smooth seeded noise.
- the headroom above the rim is the same column-aligned mirror + converge to
  the flat night colour as before (the disk is filled out of that mirror),
  but the old edge melt is gone: the panorama's edge columns meet in 3D and
  a melt would blur exactly the seam we must keep textured.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent  # dashboard/
ART = ROOT / 'public' / 'art'

EXT_ROWS = 350  # keep in sync with SKY_EXT in src/necropolis/Scene.tsx
PAN_W = 4344
PLATE_PAN = 2172  # the FULL plate spans pan cols [0, 2172): plate cols rotated by ROT
BAND_W = PAN_W - PLATE_PAN  # 2172
ROT = 1301  # the wrap axis: pan starts at plate col 1301 (moonless cloud
            # region); the band's tail is the plate's own ascending cols
            # [941..1301], so the wrap seam joins plate[1300] -> plate[1301]:
            # content-continuous by construction
MOON_U = 0.143
MOON_ROW = 157
MOON_DISK_R = 105
DISK_FADE = 45
PAN_MOON_COL = float(np.mod(MOON_U * 2172 - ROT, 2172))  # 1182

# band segments (band col c -> plate col). Phase: after pan col 2171 the plate's
# own cyclic order continues (A = plate[1301+c]), so A is the REAL continuation;
# the hand-off to the backtracked stream completes before the chapel columns
# (1660-1770) can enter A at any visible weight (A is uncapped - a cap would
# hold one column and streak the fade)
A_CAP = 1650.0
X_OFF = 150          # X(c) = plate[600 + c - 150], valid to c = 1721
X_START_P = 600
Y_OFF = 1420         # Y(c) = plate[850 + c - 1420], valid to c = 2225
Y_START_P = 850
T_OFF = 871          # T(c) = plate[c - 871]: ascending plate[1000..1300],
                     # lands on plate[1300] at c=2171; wraps to plate[1301] = pan[0]
# fades: (name, start, end, wobble px) - WIDE (>=300 col) noise-modulated fades,
# so no coherent straight boundary can form between differing streams
F_AX = (100.0, 400.0, 60.0)    # done by c=400: the chapel cannot enter A (>=7% weight)
F_XY = (1350.0, 1720.0, 60.0)  # backtracked stream -> mid stream (X ends 1721)
F_YT = (1780.0, 2140.0, 60.0)  # mid stream -> wrap tail
NOISE_CELL = 24
# J1 straddle: dissolve the plate's own end-step across the plate/band seam
J1_Centre = PLATE_PAN - 0.5
J1_HALF = 280.0
J1_WOBBLE = 50.0


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smooth_noise(h: int, w: int, cell: int = NOISE_CELL, seed: int = 17) -> np.ndarray:
    rng = np.random.default_rng(seed)
    small = rng.uniform(-1.0, 1.0, size=(h // cell + 2, w // cell + 2)).astype(np.float32)
    img = Image.fromarray(((small + 1.0) * 127.5).clip(0, 255).astype(np.uint8), 'L')
    return (np.asarray(img.resize((w, h), Image.BICUBIC)).astype(np.float32) / 127.5 - 1.0)


def fill_rows(img: np.ndarray, mask: np.ndarray, radius: int = 140) -> np.ndarray:
    k = (1.0 - mask).astype(np.float32)
    est = blur_axis(img * k[..., None], 1, radius) \
        / np.maximum(blur_axis(k, 1, radius), 1e-6)[..., None]
    return img * (1.0 - mask)[..., None] + est * mask[..., None]


def blur_axis(arr: np.ndarray, axis: int, radius: int, passes: int = 2) -> np.ndarray:
    out = arr
    nd = arr.ndim
    for _ in range(passes):
        r = radius
        if axis == 0:
            pad = np.pad(out, ((r + 1, r),) + ((0, 0),) * (nd - 1), mode='edge')
        else:
            pad = np.pad(out, ((0, 0),) + ((r + 1, r),) + ((0, 0),) * (nd - 2), mode='edge')
        c = np.cumsum(pad, axis=axis, dtype=np.float64)
        hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
        lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
        out = (hi - lo) / (2 * r + 1)
    return out


def take_cols(plate: np.ndarray, idx: np.ndarray) -> np.ndarray:
    return plate[:, np.clip(idx, 0, plate.shape[1] - 1).astype(np.int64)]


def main() -> None:
    plate = np.asarray(Image.open(ART / 'sky.png').convert('RGB')).astype(np.float32)
    h, w = plate.shape[0], plate.shape[1]
    sky = np.median(plate[0:8].reshape(-1, 3), axis=0) * 0.92
    band_i = np.arange(BAND_W, dtype=np.float32)

    # --- the wrap band, real paint only ---------------------------------
    # A: the plate's own cyclic continuation after the plate part's last col
    # (plate[1300]) - real content throughout the fade (uncapped)
    idx_A = np.mod(band_i + ROT, w)
    # X: backtracked moonless stream (plate cols 600..2171)
    idx_X = X_START_P + band_i - X_OFF
    # Y: a phase-shifted moonless mid stream
    idx_Y = Y_START_P + band_i - Y_OFF
    # T: the plate's own ascending columns up to the wrap axis, LANDing on
    # plate[1300] at c=2171 (the same column the panorama starts ONE past)
    idx_T = np.mod(band_i - T_OFF, w)

    seg_A = take_cols(plate, idx_A)
    seg_X = take_cols(plate, idx_X)
    seg_Y = take_cols(plate, idx_Y)
    seg_T = take_cols(plate, idx_T)

    n_ax = smooth_noise(h, BAND_W, seed=31)
    n_xy = smooth_noise(h, BAND_W, seed=47)
    n_yt = smooth_noise(h, BAND_W, seed=71)
    m_ax = smoothstep(F_AX[0], F_AX[1], band_i + n_ax * F_AX[2])
    m_xy = smoothstep(F_XY[0], F_XY[1], band_i + n_xy * F_XY[2])
    m_yt = smoothstep(F_YT[0], F_YT[1], band_i + n_yt * F_YT[2])
    band = seg_A * (1.0 - m_ax[..., None]) + seg_X * m_ax[..., None]
    band = band * (1.0 - m_xy[..., None]) + seg_Y * m_xy[..., None]
    band = band * (1.0 - m_yt[..., None]) + seg_T * m_yt[..., None]
    band = np.clip(band, 0.0, 255.0)

    pan = np.zeros((h, PAN_W, 3), np.float32)
    pan[:, :PLATE_PAN] = np.concatenate([plate[:, ROT:], plate[:, :ROT]], axis=1)
    pan[:, PLATE_PAN:] = band

    # --- J1 straddle across the plate/band seam -------------------------
    # (plate part ends pan[2171] = plate[1300]; the band's A phase continues
    # plate[1301..], so both sides are the plate's own column order)
    n_j1 = smooth_noise(h, PAN_W, seed=97)
    pan_i = np.arange(PAN_W, dtype=np.float32)
    zone = (pan_i >= J1_Centre - J1_HALF - 2) & (pan_i <= J1_Centre + J1_HALF + 2)
    zi = np.where(zone)[0]
    m1 = smoothstep(J1_Centre - J1_HALF, J1_Centre + J1_HALF,
                    pan_i[zi] + n_j1[:, zi] * J1_WOBBLE)
    plate_side = take_cols(plate, np.mod(pan_i[zi] + ROT, w))
    band_side = pan[:, pan_i[zi].astype(np.int64)]
    pan[:, zi] = plate_side * (1.0 - m1[..., None]) + band_side * m1[..., None]

    # --- the plate's own cyclic end-step (plate[2171] -> plate[0]) sits at
    # pan col PAN_W - 2*PLATE_PAN + ... = 2172 - ROT = 871 once rotated (the
    # plate is not panoramic: its right hills meet its left mist). Dissolve it
    # with a WIDE bump blend into a continuous moonless donor stream
    # (donor(p) = plate[p + 80] = plate cols [640..1110], one clean window,
    # no internal step): the content rises to ~92% donor over the step and
    # relaxes back to the plate's own columns by pan 1030, noise-modulated
    # so no coherent straight boundary can form (the moon's halo starts at
    # pan 1024 = plate col 153, clear of the zone)
    STEP_PAN = float(PLATE_PAN - ROT)  # 871
    SM_RISE = (560.0, 760.0)   # plate -> donor
    SM_FALL = (900.0, 1030.0)  # donor -> plate
    SM_TOP = 0.92
    n_sm = smooth_noise(h, PAN_W, seed=113)
    m_sm = smoothstep(SM_RISE[0], SM_RISE[1], pan_i) \
        * (1.0 - smoothstep(SM_FALL[0], SM_FALL[1], pan_i))
    m_sm = np.clip(m_sm * (1.0 + n_sm * 0.3), 0.0, 1.0) * SM_TOP
    donor = take_cols(plate, np.mod(pan_i + 80.0, w))
    pan = pan * (1.0 - m_sm[..., None]) + donor * m_sm[..., None]

    # --- headroom: column-aligned mirror, disk-filled, converge ---------
    cols = np.arange(PAN_W, dtype=np.float32)
    dist = np.sqrt((cols[None, :] - PAN_MOON_COL) ** 2
                   + (np.arange(h, dtype=np.float32)[:, None] - MOON_ROW) ** 2)
    t = np.clip((dist - MOON_DISK_R) / DISK_FADE, 0.0, 1.0)
    disk = 1.0 - t * t * (3.0 - 2.0 * t)
    head_src = fill_rows(pan, disk)
    src_rows = np.clip(EXT_ROWS - 1 - np.arange(EXT_ROWS), 0, h - 1)
    head = head_src[src_rows].copy()
    rows = np.arange(EXT_ROWS, dtype=np.float32)
    converge = smoothstep(190.0, 330.0, rows)
    head = head * (1.0 - converge[:, None, None]) + sky[None, None, :] * converge[:, None, None]
    out = np.vstack([head, pan])
    out = np.clip(out, 0.0, 255.0).astype(np.uint8)

    # --- checks ----------------------------------------------------------
    lum = out[EXT_ROWS:].mean(axis=2)  # panorama-row luminance
    mcol = int(PAN_MOON_COL)
    same = np.allclose(out[EXT_ROWS + 300, mcol - 4:mcol + 5].astype(np.int32),
                       plate[300, 306:315].astype(np.int32))
    print('moon integrity: pan col', mcol, '== plate col 311:', same,
          (out[EXT_ROWS + 300, mcol - 2:mcol + 3].astype(np.int32).tolist(),
           plate[300, 309:314].astype(np.int32).tolist()))
    for name, c1, c2 in (('wrap seam', PAN_W - 2, 1), ('J1 seam', PLATE_PAN - 8, PLATE_PAN + 8),
                         ('plate step (871)', int(STEP_PAN) - 8, int(STEP_PAN) + 8),
                         ('plate step (881)', int(STEP_PAN) + 2, int(STEP_PAN) + 14),
                         ('AX fade', 250 + PLATE_PAN, 400 + PLATE_PAN),
                         ('XY fade', 1580 + PLATE_PAN, 1700 + PLATE_PAN),
                         ('YT fade', 1920 + PLATE_PAN, 2050 + PLATE_PAN),
                         ('T zone', 2140 + PLATE_PAN, 2170 + PLATE_PAN)):
        d = np.abs(lum[:, c1] - lum[:, c2]).mean()
        print(f'  {name} cols {c1}->{c2}: mean |row delta| {d:5.1f}')
    grad = np.diff(lum[:, PLATE_PAN:], axis=1)
    sus = (np.abs(grad) > 2.0).mean(axis=0)
    worst = np.argsort(sus)[::-1][:5]
    print('  band: worst sustained column edges (frac rows |grad|>2):',
          [(int(c + PLATE_PAN), round(float(sus[c]), 2)) for c in worst])
    g2 = lum[:, -3:].mean(axis=1) - lum[:, :3].mean(axis=1)
    print(f'  wrap seam mean lum step: {np.abs(g2).mean():5.1f}')

    Image.fromarray(out).save(ART / 'sky-360.webp', 'WEBP', quality=82, method=4)
    print(f'sky-360.webp {out.shape[1]}x{out.shape[0]} '
          f'{(ART / "sky-360.webp").stat().st_size} bytes')
    # previews for LOOKING (pano half-scale, wrap pair, J1 zone)
    prev = Image.fromarray(out).resize((1400, int(1400 / PAN_W * out.shape[0])), Image.LANCZOS)
    prev.save('screenshots/d-test/r7-pano-small.png')
    wrap = out[EXT_ROWS:, -300:]
    Image.fromarray(np.concatenate([wrap, out[EXT_ROWS:, :300]], axis=1)) \
        .save('screenshots/d-test/r7-wrap-pair.png')
    Image.fromarray(out[EXT_ROWS:, PLATE_PAN - 320:PLATE_PAN + 320]) \
        .save('screenshots/d-test/r7-j1-zone.png')


if __name__ == '__main__':
    main()
