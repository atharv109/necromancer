# PROPS BRIEF (user, 2026-12-01 16:33): new Meshy models and code-built ambience

You work ONLY in this worktree: `C:/Users/athar/OneDrive/Desktop/necromancer-props`, branch `models-props` (cut from `models` @ 09b1736e).
Another worker (t7f) is mid perf pass on `models` in `necromancer-models`. Do NOT touch that folder, do NOT merge into `models`, do NOT deploy, do NOT push.
Machine is tight: ~17 GB disk, ~2.6 GB free RAM. No walk videos. Keep browser/ffmpeg runs short and close them. One `npm ci` in dashboard/ is fine.

## Perf rules (read `necromancer-models/runs/perf-brief.md` for context)
Performance is the #1 priority. Everything below counts against the budget: target 50-60 fps on an integrated laptop GPU, no WebGL context loss.
- Texture pipeline = same as the current field graves: gltf-transform, **WebP**, 1K for instanced props (KTX2 is deferred; do NOT install native toktx).
- Same LOD tiers as the field graves (near/mid/far); far tier ~300-500 tris.
- Instance everything except the hero trees: one draw call per variant per LOD, chunked spatially so frustum culling works. No instanced object casts shadows.
- All new things (props + ambience) sit behind the existing low-tier toggle (off or reduced on low tier).

## Models (same Meshy licence/credit as the existing ones; add them to the credits)
Find the source GLBs by SHA-1 (first 12 hex chars). Look in `C:/Users/athar/Downloads` first, then the repo. Copy to `dashboard/public/models/`:
- `0c234e965dab` -> `rubble.glb`: a FLAT cutout (paper-thin from the side). Only ever place it LYING FLAT on the ground as a toppled broken grave, never upright.
- `a6e9fe294ea8` -> `fence.glb`: tile it along the edges of the cemetery and districts.
- `89c143c5a751` -> `boulders.glb`: scatter, random rotation/scale.
- `7eb24a957989` -> `tree-dead.glb`: the hero framing tree, 2-4 placed near the camera path to frame shots, plus a few far.
- `5c9cb5a0c962` -> `stump.glb`: scatter near trees.
- `3e3f092466a1` -> `sapling.glb`: scattered filler between graves.
If a hash isn't found, stop and report. Don't guess.

## In code (no models)
- Instanced grass tufts with a wind-sway vertex shader.
- Drifting leaves: a few hundred particles.
- Low ground-mist sprites between the graves.
- A few slow fireflies in verdigris near the risen graves.
All cheap, all on the low-tier toggle.

## Report (`dashboard/PROPS-REPORT.md`)
For each addition: draw calls, triangles on screen and texture MB, measured with the perf probe in measure mode at DPR 1.5 and on the low tier (anti-throttle Chrome flags as in the perf brief). Give one combined delta vs `models` @ 09b1736e at the busiest beat. Include a few still screenshots (no video) showing rubble lying flat, the fence line and the hero trees framing the path. Build green, existing checks green. Commit on `models-props`. When done or blocked, report with `hc send t76`.
