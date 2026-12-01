## 9. Perf round (brief: runs/perf-brief.md; user laptop lost WebGL context twice + white page + hung preloader)

**Commits e9ed69d8 → 2511f770 (branch models). Deploy: pending post-walk, art-pass only.**

### Root cause of the laptop failure (analysis)
At the widest beats the pre-perf page drew **187.5M scene triangles in one pass over ~262 render calls**, with ~234MB of albedo VRAM (10 × 2048² WebP decoded to RGBA), MSAA×2 on the composer, PCFSoft shadows over the whole frustum with every instanced grave casting, and DPR up to 2.5 — far beyond an integrated laptop GPU. Context loss + white page + 100%-preloader hang are the standard death sequence for that load; the white page and the preloader hang were OUR bugs (no context-lost fallback; no-renderer paths waited on a renderer that could never report ready).

### Instruments (committed under dashboard/scripts/)
- `cycle-probe.mjs` — one composer cycle at three beats: main-scene-pass calls/tris, per-cycle totals, `__necroPerf`; args: dpr, `low`. Chromium launched with the anti-throttle flags (`--disable-renderer-backgrounding`, `--disable-background-timer-throttling`, `--disable-backgrounding-occluded-windows`, `--disable-features=CalculateNativeWinOcclusion`) so rAF readings are real.
- `structure-probe.mjs` — per-render-call dump (main pass vs composer quads vs support passes).
- `breakdown-probe.mjs` / `p25-census.mjs` — per-object census by tier + one-real-frame `renderer.info`.
- `context-loss-probe.mjs`, `failure-probe.mjs` — forced `WEBGL_lose_context` swap, reload-after-loss, `--disable-webgl` poster path.
- `decimate-far.mjs` — GLB decimation (meshopt weld+simplify, `simplifySloppy` for per-face-normal meshes).
- r3f-perf dev HUD behind `?perf=1`; `PerfProbe` reports fps/calls/tris/programs/textures/texMB (deduped traversal) to `window.__necroPerf`. Known footgun documented: PerfProbe sets `renderer.info.autoReset = false` for frame aggregation, which makes *later* per-call counters cumulative — structure/cycle probes re-enable `autoReset` before sampling.

### BEFORE / AFTER (one-cycle instrument; main pass separate; beats = widest p25 / mid p50 / tall p79)

| Metric | BEFORE (aa717304 geometry, dpr1) | AFTER dpr1 | AFTER dpr1.5 | AFTER low tier |
|---|---|---|---|---|
| Scene tris, main pass | 187.6M / 187.5M / 176.9M | 10.3M / 4.0M / 2.3M | same (geometry-bound) | same |
| Draw calls, main pass | 262 / 213 / 117 (incl. instanced shadow casters) | 682 / 383 / 113–115 | same | 682 / 383 / ~115 (programs 39→22: N8AO off) |
| Full-cycle extras | shadow+AO+~28 one-tri composer quads | 1 support pass [66 calls/5.7k tris] + ~30 one-tri quads; shadow casters now hero-only, inside main pass | same | AO pass gone |
| Texture MB | ~234MB model VRAM (10 × 2048² albedo; per-GLB arithmetic) | **148.5MB deduped total** incl. sky + canvas procedural (10 GLBs ≤1024; 3 hero fulls kept 2048 per budget) | same | same |
| fps (this desktop, GPU-bound proxy — laptop is the judge) | ~1 render / 2.8 s | 10–15 (p25) / 23 (p50) / 29 (p79) | 8/21/21 | 14/25/31 |

### p25 per-pool/tier breakdown (one real frame: 682 drawn calls, 10,290,197 tris; census of 770 alive chunk objects, ~88 frustum-culled this frame)

| Tier | Objects | Instances | Tris if drawn | Note |
|---|---|---|---|---|
| mid corridor (mid GLB, ≤12u off path) | 141 chunk meshes | 3,461 | 5.37M | biggest remaining; on-path corridor |
| far band (far GLB ~430–460 tris, 12–48u) | 210 chunk meshes | 11,139 | 4.94M | |
| box silhouettes (>48u, 12 tris) | 236 chunk meshes | 16,602 | 0.20M | |
| detail props (posts, ferns, etc.) | 178 meshes | — | 0.11M | |
| hero/terrain (gate, crypt, ground, sky) | 5 meshes | — | 0.10M | |

"682 calls all culled-chunk extras" — correction of my mid-round wording: **682 IS the real drawn-call count for that frame** (measured `renderer.info.render.calls` on one frame, census above). Culling works — it is why p50/p79 fall to 4.0M/2.3M — but the p25 framing is a wide district shot, so ~90% of chunks are inside the frustum and legitimately draw. The chunk meshes dropped out of the count are the ~88 behind the camera.

### Fixes shipped
1. **dpr** capped 1.5; drei `PerformanceMonitor` + `AdaptiveDpr` step 1.5→1.25→1→0.75 under load, recovery back up; `?tier=low` pins the bottom.
2. **Composer**: MSAA off (`multisampling={0}` + SMAA), Bloom half-res mipmap, N8AO half-res and fully off on the low tier.
3. **Shadows**: instanced/non-hero casters off, PCF (PCFSoft removed), shadow casters = heroes (gate, crypt, greeter) inside the main pass.
4. **Geometry**: LOD corridor bands 60/212 → **12/48**; far GLBs decimated to **429–464 tris each** (gothic/obelisk/celtic/slab; obelisk+celtic needed `simplifySloppy` — Meshy bakes per-face normals so nothing welds); four field mid GLBs decimated to ~1.1–2.0k tris (their 2048 textures re-pinned to 1024 — the restore from aa717304 briefly reverted that; verified texMB 148.5 again); **field pools chunked into 36-unit grid InstancedMeshes** so frustum culling actually works per instance (a pool's bounding sphere covers the whole yard otherwise).
5. **Textures**: WebP 1K instanced / 2K hero; KTX2 = follow-up per the addendum decision rule (no native install; WASM encoder attempt not reached — listed under next cuts' era).
6. **Context loss**: `webglcontextlost` listener → poster swap the same frame (dark ink bg, never white — verified with forced `loseContext()`; 8/8 screenshot samples stable); **reload after forced context loss reopens in 3.3s** (no preloader hang); **`--disable-webgl`**: this path WAS the laptop's "Summoning… 100%" hang — the gate waited on a renderer-report that never fires without a canvas; fixed by opening the gate on data for no-renderer paths (reduced-motion, blocked WebGL, dead context). Verified: poster shows, 0 canvases, gate detached.
7. **X3595**: source = N8AO 2.1.0's depth-normal prepass (latest release; vendor-side). One-time compile warning, not an error; low tier dodges it entirely. Documented at the composer site in Scene.tsx; re-check on any n8ao upgrade.
8. **Poster band** (t76 review): the faint full-width band above the tagline was the poster's own ground ellipse (`rx=420` clipped at both SVG edges); removed, verified.

### Headroom for the 6 queued props + code-built set (t7d is building them off 09b1736e)
- **Textures:** ~33MB more if all six land at 1K (6 × 5.6MB GPU) → total ~181MB. Still acceptable for integrated GPUs; anything at 2K costs 22.4MB and should be hero-only.
- **Draw calls:** instanced props follow the chunked-pool pattern → +a few tens of calls on the widest shots, culled per chunk like graves.
- **Tris:** busiest beat is 10.3M; props entering the far band at ≤460 tris and mid corridor at ≤1.5k add ~1–2M if counts mirror graves. Code-built grass/leaves/mist/fireflies are the risky ones — quads are cheap per unit but thousands of instances add calls fast; recommend gating the heaviest systems behind the low tier (same flag as N8AO) and re-measuring at p25 after each landing.

### Cheapest next cuts if the laptop misses 50 fps (NOT implemented — retest decides)
1. **MID_SPLIT 12 → 6** (one constant): mid instances scale with corridor area → est. **−3.5 to −4M tris at p25** (5.37M → ~1.4M). Risk: near-field graves lose detail beyond ~6u of the path.
2. **Impostor outer far band (24–48u):** replace ~460-tri far GLB chunks with 2-tri camera-facing billboards → est. **−3 to −3.5M at p25**. Medium work (new atlas + shader), biggest robustness win for low tiers.
3. **Camera far plane 1500 → ~350** (SkyPlates already carry the horizon; fog flattens beyond ~300): small tris (−0.2M box tier) but −100+ chunk calls and cheaper AO prepasses.
4. **Settled risen graves drawn by the pools** (far/box geometry) instead of the 4 mid-GLB rise meshes until RISE_TRIGGER, with the geometry swap masked by the rise animation: **−0.3M at p25**, near-zero visual cost pre-rise.
5. **Decimate mids harder (~1.5k → ~800 tris):** mid 5.37M → ~2.8M; visible cost on closeup beats (rise beat), so only under a confirmed laptop fail.

All five together would take p25 from 10.3M to roughly 2–3M. None are committed; the laptop retest (decision rule: 50+ fps and no context loss → WebP stays; under ~40 or any loss → KTX2 via WASM next) decides.
