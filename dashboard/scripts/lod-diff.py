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

fail = False
print(f"{'model':<22}{'ang':<5}{'lod':<6}{'meanDiff':>9}{'coverage':>10}")
for model in MODELS:
    # field-distance check (dist=4 render, angle a): the LOD's actual use —
    # silhouette must hold when the grave is small in frame
    full_d = np.asarray(Image.open(ROOT / f"{model}-full-d.png").convert("RGB"), dtype=np.int16)
    full_d_cov = float((np.abs(full_d.astype(int).sum(axis=2) - full_d[0, 0].sum()) > 24).mean())
    print(f"{'model':<22}{'d':<5}{'full':<6}{'—':>9}{full_d_cov:>10.3f}")
    for lod in ["mid", "far"]:
        img_d = np.asarray(Image.open(ROOT / f"{model}-{lod}-d.png").convert("RGB"), dtype=np.int16)
        cov_d = float((np.abs(img_d.astype(int).sum(axis=2) - full_d[0, 0].sum()) > 24).mean())
        diff_d = float(np.abs(img_d - full_d).mean())
        flag = ""
        if cov_d < full_d_cov * 0.8:
            flag = f"  <-- field-distance rejected: coverage {cov_d:.3f} vs full {full_d_cov:.3f}"
            fail = True
        print(f"{model:<22}{'d':<5}{lod:<6}{diff_d:>9.2f}{cov_d:>10.3f}{flag}")
    for angle in ANGLES:
        full = np.asarray(Image.open(ROOT / f"{model}-full-{angle}.png").convert("RGB"), dtype=np.int16)
        full_cov = float((np.abs(full.astype(int).sum(axis=2) - full[0, 0].sum()) > 24).mean())
        print(f"{model:<22}{angle:<5}{'full':<6}{'—':>9}{full_cov:>10.3f}")
        for lod in ["mid", "far"]:
            img = np.asarray(Image.open(ROOT / f"{model}-{lod}-{angle}.png").convert("RGB"), dtype=np.int16)
            diff = float(np.abs(img - full).mean())
            cov = float((np.abs(img.astype(int).sum(axis=2) - full[0, 0].sum()) > 24).mean())
            # a LOD is rejected if its silhouette lost most of the model area
            flag = ""
            if cov < full_cov * 0.75:
                flag = f"  <-- rejected: coverage {cov:.2f} vs full {full_cov:.2f}"
                fail = True
            print(f"{model:<22}{angle:<5}{lod:<6}{diff:>9.2f}{cov:>10.3f}{flag}")
print("\npass" if not fail else "\nFAIL: a LOD collapsed its silhouette", flush=True)
