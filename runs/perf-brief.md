# PERF BRIEF (user, 2026-12-01 13:04) - supersedes art work. Phase B round NOT approved.

Live test on user's laptop (Windows, Chrome, DPR 2.5): WebGL "Context Lost" twice within ~1 minute (console: THREE.WebGLRenderer: Context Lost at 12:54:38 and 12:55:21). Screen went black, then white with a broken-image icon, captions floating over nothing. After reload it hung forever on "Summoning... 100%". The black band and the ~10 fps are the same root cause: the GPU is overloaded. Performance is now #1 priority, ahead of all art work.

1. Budget: steady 50-60 fps on an integrated laptop GPU. Add r3f-perf (dev only) and report draw calls, triangles on screen, texture memory and fps at the busiest frame, BEFORE and AFTER.
2. Resolution: DPR max 1.5, drei <PerformanceMonitor> + <AdaptiveDpr> stepping down to 1.0 (or 0.75) under load. MSAA OFF on the composer (SMAA or FXAA instead). Bloom and N8AO at half resolution; N8AO off entirely on the low tier.
3. Shadows: only hero objects cast them, single small shadow map (1024), or bake contact shadows. Nothing instanced casts shadows. (Console: PCFSoftShadowMap removed, falls back to PCF anyway.)
4. Geometry: verify LODs actually engage and the far field uses the ~300-500 tri versions. Instanced field = ONE draw call per variant per LOD. Frustum culling on. Report triangles on screen.
5. Textures: KTX2/Basis for all model textures; 1K for instanced graves, 2K only for gate, crypt and the ezodf stone. Dispose of anything that leaves the camera path.
6. Context loss must never show a white page: on webglcontextlost swap to the static poster/fallback path instantly; the preloader must never hang. If WebGL is unavailable or blocked, show the poster version.
7. Fix shader warning X3595 (gradient instruction inside a loop; use textureLod/textureGrad or hoist the derivative out of the loop).

Then re-run the visitor walk and report the perf numbers. The user retests on their laptop. Only after it holds 50+ fps without context loss do we go back to crack, tally, seal, greeter.

## Addendum (user, 13:15)
- KTX2 deviation accepted. Do NOT install the native tool now. Measure first.
- Every Meshy model has ONLY a baseColor texture (no normal/roughness/AO), so the 2K->1K resize covers all texture memory. Confirm the ~90 MB measurement matches this.
- Decision rule after this pass (user retests on the laptop that lost context):
  - 50+ fps at busiest frame AND no context loss -> WebP stays; KTX2 is follow-up.
  - under ~40 fps OR any context loss -> KTX2 next, via WASM encoder (no native install).
- Headroom: six more models queued after this pass (tree-dead, stump, sapling, boulders, fence, rubble): ~6 more 1K textures (~25 MB with mipmaps) + their instanced draw calls, plus code-built grass, leaves, mist, fireflies. Report must give busiest-frame fps, draw calls, triangles, texture memory AND remaining budget for those additions.
- Order unchanged: baseline (r3f-perf + anti-throttle flags) -> perf changes -> re-measure -> forced context loss (poster fallback + no preloader hang) -> visitor walk -> commit + deploy art-pass. Delete runs/band-*. Send preview URL + before/after numbers.
