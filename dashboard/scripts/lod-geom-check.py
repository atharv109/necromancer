"""Geometric deviation check: does a mid/far LOD still match the full mesh?

Run from dashboard/:
  uv run --with trimesh --with scipy --with numpy python -I scripts/lod-geom-check.py
Samples points on the LOD surface, then measures exact point-to-triangle
distance to the full model's surface (candidates pruned by a KD-tree over the
full mesh's triangle centroids, exact distance over the k=32 nearest). Collapse
artifacts (gothic face panel) deviate far more than clean LODs (~0.2-1% of
radius vs ~8%+).
"""
from pathlib import Path

import numpy as np
import scipy.spatial

import trimesh

ROOT = Path(__file__).resolve().parents[1] / "public" / "models"
MODELS = ["headstone-gothic", "lantern", "obelisk", "celtic-cross", "slab-cracked", "gate", "crypt"]
SAMPLES = 8000


def pointTriDist(points, tri, tree, k=32):
    """exact point-to-triangle distances via k nearest triangle centroids."""
    out = np.empty(points.shape[0])
    _, idx = tree.query(points, k=k, workers=-1)
    for row in range(points.shape[0]):
        cand = tri[idx[row]]      # (k,3,3)
        p = points[row]
        ap = p - cand[:, 0, :]
        abv = cand[:, 1] - cand[:, 0]
        acv = cand[:, 2] - cand[:, 0]
        d20 = (ap * abv).sum(1)
        d21 = (ap * acv).sum(1)
        d00 = (abv * abv).sum(1)
        d01 = (abv * acv).sum(1)
        d11 = (acv * acv).sum(1)
        denom = d00 * d11 - d01 * d01
        safe = np.where(np.abs(denom) < 1e-18, 1.0, denom)
        v = (d11 * d20 - d01 * d21) / safe
        w = (d00 * d21 - d01 * d20) / safe
        inside = (v >= 0) & (w >= 0) & (v + w <= 1) & (np.abs(denom) >= 1e-18)
        proj = cand[:, 0] + v[:, None] * abv + w[:, None] * acv
        plane_d = np.linalg.norm(p - proj, axis=1)
        e_ab = _segDist(p, cand[:, 0], cand[:, 1])
        e_ac = _segDist(p, cand[:, 0], cand[:, 2])
        e_bc = _segDist(p, cand[:, 1], cand[:, 2])
        e_min = np.minimum(np.minimum(e_ab, e_ac), e_bc)
        d = np.where(inside, np.minimum(plane_d, e_min), e_min)
        out[row] = d.min()
    return out


def _segDist(p, a, b):
    """point p (3,) to k segments a,b (k,3)"""
    abv = b - a
    ae = p[None, :] - a
    t = np.clip(
        (ae * abv).sum(1) / np.maximum((abv * abv).sum(1), 1e-12),
        0.0, 1.0)
    closest = a + t[:, None] * abv
    return np.linalg.norm(p - closest, axis=1)


fail = False
print(f"{'model':<22}{'lod':<6}{'meanDev%':>10}{'p95Dev%':>10}{'maxDev%':>10}")
for model in MODELS:
    full_scene = trimesh.load(ROOT / f"{model}.glb", force="mesh")
    full = trimesh.Trimesh(full_scene.vertices, full_scene.faces, process=False)
    center = full.bounds.mean(axis=0)
    radius = float(np.linalg.norm(full.vertices - center, axis=1).max())
    full_tris = np.stack(
        [full.vertices[full.faces[:, 0]], full.vertices[full.faces[:, 1]], full.vertices[full.faces[:, 2]]],
        axis=1)
    centroids = full_tris.mean(axis=1)
    tree = scipy.spatial.cKDTree(centroids)
    for lod in ["mid", "far"]:
        s = trimesh.load(ROOT / f"{model}-{lod}.glb", force="mesh")
        mesh = trimesh.Trimesh(s.vertices, s.faces, process=False)
        # joint normalization: use the FULL model's frame for both meshes
        mesh.apply_translation(center - mesh.bounds.mean(axis=0))
        scale = (full.extents.max() / mesh.extents.max()) if mesh.extents.max() > 0 else 1.0
        mesh.apply_scale(scale)
        points, _ = trimesh.sample.sample_surface(mesh, SAMPLES)
        dist = pointTriDist(points, full_tris, tree)
        mean, p95, mx = float(dist.mean()), float(np.percentile(dist, 95)), float(dist.max())
        mp, pp, xp = (100 * mean / radius, 100 * p95 / radius, 100 * mx / radius)
        flag = ""
        if mp > 1.5 or pp > 5.0:
            flag = "  <-- rejected (surface deviated from full)"
            fail = True
        print(f"{model:<22}{lod:<6}{mp:>10.2f}{pp:>10.2f}{xp:>10.2f}{flag}")
print("\npass" if not fail else "\nFAIL: a LOD's surface deviates from the full model", flush=True)
