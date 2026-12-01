"""Key the magenta screens in art/silhouettes.png and art/foreground.png to alpha.

The magenta is not perfectly flat — there is a darker gradient at the bottom — so
the key is a magenta-ness score (how far G sits below the R/B envelope), not a
flat colour match. Kept pixels near the edge get despilled (R clamped toward the
B channel) so no pink fringe survives on the fence spikes or branch tips.

Exports (WebP with alpha, into public/art/):
  silhouettes.webp  (alpha ramp near the base line so the band melts into the ground)
  foreground.webp
  rune-ring.webp    (mag keyed with SOFT alpha + un-premultiply, glow halo kept)
  wax-seal.webp     (green screen keyed, green despilled from the red edges)
Evidence crops (what was keyed, on dark and light backgrounds) go to
screenshots/key-evidence/ (script-local, git-ignored).
"""
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent  # dashboard/
ART = ROOT / 'public' / 'art'
OUT = ROOT / 'screenshots' / 'key-evidence'

T1, T2 = 0.46, 0.78  # transparent below T1, opaque above T2 of the magenta score


def magenta_score(rgb: np.ndarray) -> np.ndarray:
    """1 = pure magenta, 0 = a real content colour: g sits far below the r/b envelope."""
    r, g, b = rgb[..., 0].astype(np.float32), rgb[..., 1].astype(np.float32), rgb[..., 2].astype(np.float32)
    peak = np.maximum(r, b)
    score = 1.0 - np.divide(g + 1, peak + 1)
    score = np.where(peak < 18, 0.0, score)
    return np.clip(score, 0.0, 1.0)


def keyed(path_in: Path, base_fade: bool, lift: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> Image.Image:
    img = Image.open(path_in).convert('RGB')
    rgb = np.asarray(img)
    score = magenta_score(rgb)
    alpha = np.clip((T2 - score) / (T2 - T1), 0.0, 1.0) ** 0.8
    if base_fade:
        h = alpha.shape[0]
        yy = np.linspace(0.0, 1.0, h)[:, None]
        # the painted mound tops below ~74% were reading as a ruler-straight
        # dark line against the fogged ground — the feet now melt out by 78%,
        # and their colour rides from the paint toward the fog's mist tone, so
        # what's left of the feet is haze, not a black veil
        ramp = 1.0 - smoothstep(0.60, 0.78, yy)
        alpha = alpha * ramp
        mist = np.float32([0x2b, 0x2a, 0x3d])
        veil = smoothstep(0.52, 0.74, yy)[..., None]
        rgbv = rgb.astype(np.float32)
        rgbv[...] = rgbv * (1.0 - veil) + mist * veil
        rgb = np.clip(rgbv, 0.0, 255.0).astype(np.uint8)
    out = rgb.astype(np.float32).copy()
    # despill: the paint is blue/teal, so any kept pixel with red outrunning blue
    # is spill — clamp red fully to the blue channel (warm stone highlights keep
    # r ≈ b, so nothing legitimate is lost)
    r, g, b = out[..., 0], out[..., 1], out[..., 2]
    out[..., 0] = np.where((alpha > 0.02) & (r > b), b, r)
    # the semi band (blends of twig-teal and screen-magenta) reads mauve: grey it
    # by pulling its green up to the r/b midpoint, so edges composite cleanly
    r2, g2, b2 = out[..., 0], out[..., 1], out[..., 2]
    semi = (alpha > 0.02) & (alpha < 0.99)
    out[..., 1] = np.where(semi, np.maximum(g2, (r2 + b2) * 0.5), g2)
    if lift != (0.0, 0.0, 0.0):
        # the frame art is near-black silhouette: over a night scene it reads as
        # nothing at all, so the kept pixels lift just above the ground tone
        keep = (alpha >= 0.02)[..., None]
        lift_px = np.float32([lift[0] * 255.0, lift[1] * 255.0, lift[2] * 255.0])
        out = np.where(keep, out * 0.88 + lift_px, out)
    alpha8 = (alpha * 255).astype(np.uint8)
    return Image.fromarray(np.dstack([out.astype(np.uint8), alpha8]), 'RGBA')


def composite(src: Image.Image, background: tuple[int, int, int]) -> Image.Image:
    bg = Image.new('RGB', src.size, background)
    bg.paste(src, (0, 0), src)
    return bg


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def key_rune(path_in: Path) -> Image.Image:
    """Green strokes + soft glow halo on a magenta screen.

    alpha = distance from magenta (no hard threshold: the halo survives as
    partial alpha), then each kept pixel is un-premultiplied against pure
    magenta, so no magenta fringe survives inside the glow: the observed
    colour is content*alpha + magenta*(1-alpha), so content is recovered.
    """
    rgb = np.asarray(Image.open(path_in).convert('RGB')).astype(np.float32)
    score = magenta_score(rgb)
    alpha = 1.0 - smoothstep(0.04, 0.55, score)
    magenta = np.float32([255.0, 0.0, 255.0])
    a3 = alpha[..., None]
    content = np.where(a3 > 0.04, (rgb - (1.0 - a3) * magenta) / np.maximum(a3, 0.04), 0.0)
    out = np.clip(content, 0.0, 255.0)
    alpha8 = (alpha * 255).astype(np.uint8)
    return Image.fromarray(np.dstack([out.astype(np.uint8), alpha8]), 'RGBA')


def key_seal(path_in: Path) -> Image.Image:
    """Red wax on a pure green screen. alpha = 1 - how green-dominant pixel is
    (white highlights sit at score 0 and survive), then the kept pixels'
    green is clipped to the r/b midpoint so no green fringe rides the rim."""
    rgb = np.asarray(Image.open(path_in).convert('RGB')).astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    peak = np.maximum(r, b)
    green = np.clip((g - peak) / 110.0, 0.0, 1.0)
    alpha = 1.0 - smoothstep(0.06, 0.5, green)
    out = rgb.copy()
    despill = (alpha > 0.02) & (g > (r + b) * 0.5)
    out[..., 1] = np.where(despill, (r + b) * 0.5, g)
    alpha8 = (alpha * 255).astype(np.uint8)
    return Image.fromarray(np.dstack([out.astype(np.uint8), alpha8]), 'RGBA')


def crop_composites(src: Image.Image, box: tuple[int, int, int, int], stem: str) -> None:
    piece = src.crop(box)
    for name, bg_col in (('dark', (14, 18, 24)), ('light', (232, 226, 210))):
        zoom = piece.resize((piece.width * 2, piece.height * 2), Image.NEAREST)
        composite(zoom, bg_col).save(OUT / f'{stem}-{name}.png')


def premultiply(img: Image.Image) -> Image.Image:
    """Bake rgb *= alpha so minification/mipmaps average premultiplied
    texels — the magenta-screen blend then stays magenta-free at every mip
    level (the band renders with CustomBlending One/OneMinusSrcAlpha)."""
    rgba = np.asarray(img).astype(np.float32)
    rgba[..., 0:3] *= rgba[..., 3:4] / 255.0
    return Image.fromarray(rgba.astype(np.uint8), 'RGBA')


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sil = keyed(ART / 'silhouettes.png', base_fade=True)
    fore = keyed(ART / 'foreground.png', base_fade=False, lift=(0.09, 0.11, 0.10))
    sil = premultiply(sil)
    sil.save(ART / 'silhouettes.webp', 'WEBP', quality=88, method=4)
    fore.save(ART / 'foreground.webp', 'WEBP', quality=90, method=4)
    runes = key_rune(ART / 'rune-ring-src.png')
    seal = key_seal(ART / 'wax-seal-src.png')
    runes = premultiply(runes)
    runes.save(ART / 'rune-ring.webp', 'WEBP', quality=90, method=4)
    seal.save(ART / 'wax-seal.webp', 'WEBP', quality=92, method=4)
    w, h = sil.size
    crop_composites(sil, (int(w * 0.30), int(h * 0.55), int(w * 0.46), int(h * 0.85)), 'fence')  # fence spikes
    crop_composites(sil, (int(w * 0.02), int(h * 0.18), int(w * 0.22), int(h * 0.72)), 'branch')  # tree branch
    crop_composites(sil, (int(w * 0.66), int(h * 0.35), int(w * 0.78), int(h * 0.80)), 'crypt')  # crypt + ivy
    fw, fh = fore.size
    crop_composites(fore, (int(fw * 0.03), int(fh * 0.03), int(fw * 0.40), int(fh * 0.45)), 'ivytips')
    crop_composites(fore, (int(fw * 0.55), int(fh * 0.55), int(fw * 0.98), int(fh * 0.98)), 'grass')
    rw, rh = runes.size
    crop_composites(runes, (int(rw * 0.62), int(rh * 0.02), int(rw * 0.95), int(rh * 0.32)), 'runehalo')  # halo edge
    crop_composites(seal, (int(rw * 0.25), int(rh * 0.70), int(rw * 0.75), int(rh * 0.98)), 'sealrim')  # drip edge
    for name in ('silhouettes.webp', 'foreground.webp', 'rune-ring.webp', 'wax-seal.webp'):
        print(f'{name} {(ART / name).stat().st_size} bytes')


if __name__ == '__main__':
    main()
