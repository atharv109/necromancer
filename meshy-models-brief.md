# Brief: Meshy models, LODs, ghost mascot (necropolis)

Worktree: `C:\Users\athar\OneDrive\Desktop\necromancer-models`, branch `models` (cut from `dashboard` @ 254be081). App in `dashboard/`. Run `npm ci` in `dashboard/` first; this worktree has no node_modules.

ANOTHER WORKER (t7d) is editing Scene.tsx / explain.tsx / Necropolis.tsx on branch `dashboard` right now (round 5: sky, horizon, foreground). So work in TWO PHASES:

- **Phase A (now):** only NEW files plus `dashboard/public/models/`, `dashboard/scripts/`, `package.json` if a dev dependency is needed. Do NOT edit Scene.tsx, explain.tsx, Necropolis.tsx, models.ts or headstones.ts yet. Commit on `models`. Then `hc send t76 "phase A done: <one line>"` and WAIT for a message from t76 saying "phase B".
- **Phase B (after t76 says go):** `git rebase dashboard` (or merge), then integrate into the scene, verify, and deploy art-pass.

## Source models (user's Downloads, do NOT modify originals)
Files are `C:\Users\athar\Downloads\model (N).glb`. Ignore every .stl and the 17 MB `model.glb`. Identify each by the SHA-1's first 12 chars, NOT by name or size. Already verified by the reviewer; re-check with sha1sum when copying:
| sha1[:12] | file now | copy to `dashboard/public/models/` |
|---|---|---|
| 24762e1fe512 | model (1).glb | headstone-gothic.glb |
| 8e3b4fb63935 | model (2).glb | lantern.glb |
| 8fd08ba1eab4 | model (3).glb | obelisk.glb |
| 9901302f8da0 | model (4).glb | celtic-cross.glb |
| b42680e34f12 | model (5).glb | slab-cracked.glb |
| 53cdd8411e8e | model (6).glb (= model (7)) | gate.glb |
| 6ede53f04e36 | model (8).glb | crypt.glb |
Each is ~30k tris, 2K WebP texture, uses KHR_mesh_quantization + KHR_texture_transform + EXT_texture_webp. Make sure the GLTFLoader/useGLTF path handles all three (three's GLTFLoader supports them natively; verify that nothing like a custom loader or a Draco/meshopt config breaks them, and verify in the browser that textures show).
The crypt is detailed only on the front and sides: crypt shots stay front-on or three-quarter, never from behind.

## Phase A tasks
1. Copy + hash-verify the 7 models (8 names → 7 files).
2. **LODs** (script in `dashboard/scripts/`, gltf-transform + meshoptimizer `simplify`, keep the texture, keep the quantization/webp working): `<name>.glb` full (~30k) for hero close-ups (ezodf stone, gate, crypt); `<name>-mid.glb` ~3k; `<name>-far.glb` ~300-500 for the instanced field (graves: headstone-gothic, obelisk, celtic-cross, slab-cracked; lantern needs mid/far too). Far LODs can drop to a 512px texture. Print a table: file, tris, bytes. Look at each LOD rendered (e.g. a small three.js/puppeteer turntable PNG) and save the evidence; reject a LOD that collapses its silhouette.
3. **Ghost mascot in code** (new file, e.g. `dashboard/src/necropolis/Ghost.tsx`), NOT a model:
   - a smooth rounded dome flowing into a wavy tapering tail (lathe or deformed sphere/capsule);
   - a vertex shader for a gentle cloth wobble and tail sway;
   - fresnel rim glow in verdigris green, slight translucency;
   - bone-white body, two dark oval eyes, a small smile; chunky and friendly;
   - holds lantern.glb (mid LOD) with a warm point light inside.
   Render it alone on a test page/script and save PNG evidence at 3 angles.

## Phase B tasks (after "phase B" from t76)
1. Replace the Kenney models:
   - graves = headstone-gothic / obelisk / celtic-cross / slab-cracked as instanced variants (random rotation, scale, tilt; keep the existing tint variation);
   - gate = gate.glb (the recurring gate per chapter);
   - crypt = crypt.glb (check every crypt camera pose is front or three-quarter);
   - lamp posts + the explainer lantern = lantern.glb, with a warm point light inside the near ones (cap the number of real lights; fake the far ones with emissive).
2. LOD switching by distance (drei `<Detailed>` or a per-instance distance bucket for the instanced field). Show the triangle count on screen (dev overlay, `?stats`) and report it at the busiest frame, plus the total model download size.
3. ezodf explainer stone = headstone-gothic at hero size, with "ezodf" and the tally carved on its smooth face panel (re-fit the carve positions, crack, seal and rune ring to the new face; keep every explainer beat working).
4. Ghost: floats in the explainer as the lantern bearer in beats 4-5 (it replaces the floating lantern there) and appears in the gate hero. It must never cover the stone's face or the lower-third captions.
5. Remove the Kenney credit (App.tsx and wherever else) if no Kenney models remain, and delete unused Kenney .glb files. Add to the footer: "3D models made with Meshy (CC BY 4.0)".

## Rules
- Surgical changes; don't start other agents.
- `npm run build` green; visitor walk (`node scripts/visitor-scroll.mjs`) + `check-scroll-frames.py` + `measure-art-contrast.py` + `render-art-report.mjs`.
- LOOK at every walk frame zoomed in, plus the explainer beats, before claiming done. Report FPS before/after.
- Commit on `models`. Deploy ONLY in phase B, only the art-pass preview: `npx wrangler pages deploy dist --project-name necromancer-dashboard --branch art-pass` from `dashboard/`. No git push, no production deploy.

## Report
Write `meshy-models-report.md` (worktree root): what changed per item, the LOD table, the tri count at the busiest frame, the total model bytes, FPS, evidence paths, and an honest "still wrong" list. Then `hc send t76 "<one line + report path>"`.

## Phase A fixes (reviewer, after a29c4493); do these while you wait for "phase B"
1. **headstone-gothic-far is broken:** in contacts/headstone-gothic.png, the face panel collapses into a diagonal triangle (row 3). The silhouette diff can't catch interior collapse, so also compare the interior (e.g. per-pixel luminance diff inside the mask, or an edge map) and re-check EVERY far/mid LOD with it. Fix with seam/border locking or a higher target for that model; whatever the tris land at, the face must stay a clean flat panel.
2. **Ghost doesn't match the spec yet:**
   - The tail: it's a teardrop tapering to one point. The spec is a dome flowing into a WAVY tapering tail: a scalloped hem/curl that sways, offset to one side like a classic ghost wisp.
   - The colour: the dome reads tan/orange (the warm light washing it). Keep it bone-white: limit the lantern light's reach on the body, or use a bone-white emissive floor.
   - The translucency and the verdigris rim glow aren't visible; make the rim clearly green at the edges.
   - Holding the lantern: it floats beside the body. Add a small stubby arm or nub that holds the lantern's handle.
   - Chunkier and friendlier: slightly wider and squatter.
   Re-render the 3 angles and look at them.
Commit, hc send t76 "phase A fixes done: ...", and keep waiting for "phase B".

## Phase B review (reviewer, after ed41024e on art-pass)
Good: the gothic stone with the carving, the gate in the hero, the rune ring now reads as runes, the wax seal, the ghost carrying the lantern with a beam on the stone.
Fix:
1. **Black band at the top ~25% of the frame** in v-0452 (pull-back) and v-0931: new; not in t7d's round-5/6 walks. Find out whether it's a DOM panel or the canvas, and fix it. It isn't a sampling artifact if a visitor can see it.
2. **Ghost blown out:** in the explainer it reads as a glowing yellow-white blob (bloom + the lantern light). It should be bone-white with a visible GREEN rim, and the lantern the only warm hot spot. Exclude the body from bloom, or lower its emissive and the light's reach on it.
3. **Ghost missing from the gate hero** (brief item 4). Add it near the gate, small, clear of the title text.
4. **Crack:** it now reads as a thin vertical orange stick down the stone's right edge. Make it a real jagged fracture across the face panel (diagonal, through the panel, not along the edge, not crossing the "ezodf" glyphs).
5. **Tally layout on the gothic panel:** the number is small, "tests" sits on the panel's bottom moulding, and in the seal beat the wax seal covers "tests". Re-space: number bigger, "tests" on the flat panel, seal below "tests" on the base/plinth or the panel's bottom.
6. Contrast flakes: add the settle-wait in the walker (scripts/visitor-scroll.mjs), so contrast runs pass deterministically.
Merge dashboard again before the build (t7d is still fixing a sky seam visible in v-0792/v-0815; don't touch the sky). Deploy art-pass, append to the report, hc send t76.
