"""Compare each LOD turntable PNG against the full model's PNG.

Run from dashboard/: python scripts/lod-diff.py
Reads PNGs from ../runs/meshy-evidence/lods/ (written by model-lod-evidence.mjs)
and prints a per (model, angle) table of mean absolute pixel difference vs `full`,
plus model silhouette coverage (fraction of non-background pixels).

A LOD that collapsed its silhouette would show a coverage metric drop plus a big
mean diff on the affected angle.
"""
from pathlib import Path

from PIL import Image

import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "runs" / "meshy-evidence" / "lods"
MODELS = ["headstone-gothic", "lantern", "obelisk", "celtic-cross", "slab-cracked", "gate", "crypt"]
LODS = ["full", "mid", "far"]
ANGLES = ["a", "b", "c"]

def erode(mask, passes=2):
    out = mask
    for _ in range(passes):
        out = out & np.roll(out, 1, 0) & np.roll(out, -1, 0) & np.roll(out, 1, 1) & np.roll(out, -1, 1)
    return out


def edgeDensity(img, mask):
    """fraction of eroded-interior pixels that carry an edge (lum gradient > 20).
    A collapsed face panel loses its interior detail edges; density falls."""
    if not mask.any():
        return None, None
    lum = img.astype(float).mean(axis=2)
    gy, gx = np.gradient(lum)
    edges = np.hypot(gx, gy) > 20
    interior = erode(mask, 2)
    if not interior.any():
        return None, None
    return float(edges[interior].mean()), interior


def metrics(img, ref):
    """(meanDiff, coverage, interiorDiff, edgeRatio) — edgeRatio compares the
    LOD's interior edge density with the full model's; a collapsed face panel
    (diagonal-triangle artifact) loses its interior detail edges, which
    silhouette coverage alone misses."""
    mask = (np.abs(img.astype(int).sum(axis=2) - ref[0, 0].sum()) > 24) | (
        np.abs(ref.astype(int).sum(axis=2) - ref[0, 0].sum()) > 24)
    cov = float(mask.mean())
    interior = float(np.mean(np.abs(img - ref).mean(axis=2)[mask])) if mask.any() else 0.0
    lod_edges, interior_mask = edgeDensity(img, mask)
    full_edges, _ = edgeDensity(ref, mask)
    edge_ratio = (lod_edges / full_edges) if (lod_edges is not None and full_edges) else None
    return float(np.abs(img - ref).mean()), cov, interior, edge_ratio


fail = False
print(f"{'model':<22}{'ang':<5}{'lod':<6}{'meanDiff':>9}{'coverage':>10}{'interior':>10}")
for model in MODELS:
    # field-distance check (dist=4 render, angle a): the LOD's actual use —
    # silhouette AND interior (face panel) must hold when the grave is small
    full_d = np.asarray(Image.open(ROOT / f"{model}-full-d.png").convert("RGB"), dtype=np.int16)
    _, full_d_cov, _, full_d_edge = metrics(full_d, full_d)
    print(f"{'model':<22}{'d':<5}{'full':<6}{'—':>9}{full_d_cov:>10.3f}{'—':>10}{'—':>8}")
    for lod in ["mid", "far"]:
        img_d = np.asarray(Image.open(ROOT / f"{model}-{lod}-d.png").convert("RGB"), dtype=np.int16)
        diff_d, cov_d, int_d, edge_d = metrics(img_d, full_d)
        flag = ""
        if cov_d < full_d_cov * 0.8 or int_d > 26:
            flag = f"  <-- field-distance rejected: cov {cov_d:.3f}/{full_d_cov:.3f}, interior {int_d:.1f}, edge {edge_d if edge_d is None else round(edge_d, 2)}"
            fail = True
        print(f"{model:<22}{'d':<5}{lod:<6}{diff_d:>9.2f}{cov_d:>10.3f}{int_d:>10.1f}{(('--') if edge_d is None else f'{edge_d:>8.2f}')}{flag}")
    for angle in ANGLES:
        full = np.asarray(Image.open(ROOT / f"{model}-full-{angle}.png").convert("RGB"), dtype=np.int16)
        _, full_cov, _, _ = metrics(full, full)
        print(f"{model:<22}{angle:<5}{'full':<6}{'—':>9}{full_cov:>10.3f}{'—':>10}{'—':>8}")
        for lod in ["mid", "far"]:
            img = np.asarray(Image.open(ROOT / f"{model}-{lod}-{angle}.png").convert("RGB"), dtype=np.int16)
            diff, cov, interior, edge_ratio = metrics(img, full)
            # a LOD is rejected if its silhouette lost area or its interior
            # drifted. Interior COLLAPSE (panel folding to a plane) is not
            # detectable in pixels; lod-geom-check.py owns that, geometrically.
            flag = ""
            er = f"{edge_ratio:>8.2f}" if edge_ratio is not None else "      —"
            if cov < full_cov * 0.75 or interior > 26:
                flag = f"  <-- rejected: cov {cov:.2f}/{full_cov:.2f}, interior {interior:.1f}, edge {edge_ratio if edge_ratio is None else round(edge_ratio, 2)}"
                fail = True
            print(f"{model:<22}{angle:<5}{lod:<6}{diff:>9.2f}{cov:>10.3f}{interior:>10.1f}{er}{flag}")
print("\npass" if not fail else "\nFAIL: a LOD collapsed its silhouette", flush=True)
