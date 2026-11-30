# Necropolis Phase 2A — art pass report

Branch `dashboard`, worktree `C:/Users/athar/OneDrive/Desktop/necromancer-dashboard`, scope limited to `dashboard/`.
All timestamps today (2026-11-30 EST). Dispatched by t76: art pass before Phase B, following the user's Chrome review of Phase A.

## Assets and licenses

- **Kenney Graveyard Kit** (v5.0, downloaded from kenney.nl on 2026-11-30, signed URL
  `kenney.nl/download-link/…`). License file `License.txt` ships in the zip and reads, in full:

  > Graveyard Kit (5.0)
  > Created/distributed by Kenney (www.kenney.nl)
  > Creation date: 17-10-2025 11:00
  > License: (Creative Commons Zero, CC0)
  > http://creativecommons.org/publicdomain/zero/1.0/
  > You can use this content for personal, educational, and commercial purposes.
  > Support by crediting 'Kenney' or 'www.kenney.nl' (this is not a requirement)

- **Poly Haven — "Brown Mud Leaves 01"** ground texture (author Rob Tuytel), 1k JPG diffuse +
  OpenGL normal maps via `api.polyhaven.com`. Poly Haven's license page states: "Our assets are
  all licensed as **CC0**, which is effectively **Public Domain** even in jurisdictions that do
  not support the Public Domain." (polyhaven.com/license)
- Credit added to the site footer (`src/App.tsx`):
  "3D models: Kenney Graveyard Kit (CC0) · ground texture: Poly Haven (CC0)".
- Files copied into `dashboard/public/models/`: 5 headstone variants
  (`gravestone-bevel/round/wide/cross/decorative`), hero props (`crypt-large`, `fence-gate`,
  `border-pillar`, `pillar-square`), trees (`pine`, `pine-crooked`), lanterns
  (`lightpost-single`, `lightpost-double`) — 380 KB total — plus the two texture maps (2.6 MB).

## One grave per package — instance count

**Instance count: 27,173.** Computed by the import (`scripts/import-data.mjs`), deterministic
(two consecutive runs this session hashed identical over the whole `public/data` tree:
`50822cb63da05517` excluding the `runs/` events):

- population = every package with an era row **or** any funnel row (revive, rerun,
  behavior-revive, pre-funnel) — **one grave per normalized package name**, never one per run;
- state = the package's **latest verdict** tier: rerun rows supersede revive rows exactly as
  `probe/funnel/report.py`'s `latest_results()` overlays them (`import-data.mjs` keeps the same
  `latest` map, field-wise, and picks `record.rerun ?? record.revive` per record);
- verified against this morning's funnel data: 280 packages carry both revive and rerun rows,
  0 killer conflicts between them;
- killer from the latest merged verdict decides the district; unknown killer and never-broken
  packages share the unlabelled plain field.

The count changed from Phase A's 24,173 because the funnel advanced between sessions:
`origin/funnel-vultr` moved 973fc679 → cbadc771 → **ddde20b9** ("batch 9: 10012 checked,
3000 era baselines, 638 engine verdicts"). Per the standing rule the import is the source of
truth, so the world re-derived everything: 27,173 graves, 203 risen (equal to the import's
brought-back counter: 131 revived + 57 tests-modernized + 0 behavior-matched + 15 restored) —
the risen-instances == counter invariant still holds. Other import numbers on the page:
versioneer crypt story **43** packages; ezodf **0 → 730** tests (unchanged by the funnel move).

## Art direction shipped

- **Headstones**: 5 real CC0 GLB variants, instanced per variant (one InstancedMesh per
  variant × state × LOD; far tier stays a single cheap box per state). Varied rotation, tilt
  and ~0.8–1.1× height scale per grave, hashed (deterministic). Grave target height ≈ 1.02 m.
- **Lighting**: cold blue-violet night — fog and background `#0E1218` (exact brief value),
  moonlight directional `#A9B7E6` at intensity 2.4 with **soft shadows** (PCF, 2048 map) on
  near graves/props, dim hemisphere fill (#26304E sky / #14110E ground, 0.38), faint ambient
  (#1B2233 at 0.22). Dead stones: dark stone tint (`#8d939e` over the kit's colormap) with the
  moonlit rim from the directional light. Alive: pale bone tint. Risen: verdigris emissive
  (`#4F7A6A`) ramping to 1.7× with the rising, caught by the bloom (threshold 0.4) — an earlier
  3.2× cap blew the stones into flat mint blobs under bloom and was retuned (see judgment call 10).
- **Ground**: Poly Haven mud-leaves texture tiled 230× (≈11 m per tile) with a normal map,
  receiving shadows — no flat unlit plane. Avenue strip retained, darker.
- **Camera**: eye-level ≈1.6–2.2 m walk through nine scroll-anchored poses (the gate shot
  (hero), down the avenue, inside the rows for ch2, deeper into the field, the crypt approach,
  the ch5 crane (14 m over the Quarter, the one raised shot — kept for THE RISING), the rising
  itself at eye level east of the crypt patch, the crypt close-up from the north-west, out in
  the west rows). Free explore view available at `?view=explore` (capture-only debug param,
  inert on the normal page).
- **Hero props**: entrance gate (two `border-pillar`s + `fence-gate` + two low `pillar-square`
  markers at the avenue head), the versioneer crypt (`crypt-a`, closed mausoleum variant scaled
  to 3.4 m — the open `crypt-large` read as a ruined shell and was swapped — graves pushed out
  of a 4.4 m clearing), 20 pines (ring outside the field + two flanking the gate), 8 lantern
  lightposts alternating along the avenue.
- **Labels**: district names are drei `Billboard`s (always camera-facing, never mirrored),
  shown only while the camera is within 95 m **and** beyond 30 m of the sign (a closer sign
  would fill the frame), and not whenever the HTML owns the center of the screen — during the
  gate/hero shot and the ch5 story band (the rise counter + the two story cards), measured on
  every required frame. The versioneer crypt's own billboard is not drawn at all: its name is
  already the ch5 HTML story band, so a 3D sign for it could only ever overlap that text.
- **Hero title**: straight static Fraktur "Necromancer" — the per-letter kinetic curve/fade
  intro removed (markup and its GSAP tween deleted).
- **Preloader**: stray vertical line removed — it was the two 1 px inner-edge `box-shadow`
  seam lines on the gate panels (`src/styles.css`); both shadows deleted.
- **Curse chapter (2)**: not built (Phase B per the brief). Any label style visible today is
  the district billboards — controlled 4.2 m font size inside the ground band, no clipped
  glyphs (verified on frames).

## Frames captured (1920×1080, `scripts/screenshot-phase2a-art.mjs`)

Frames are captured on **hardware WebGL** (headed Chromium with `--use-angle=d3d11`,
Intel Iris Xe; headless+GPU does not composite into screenshots — measured white/flat PNGs
while every live hook read correctly). The Phase-A disclaimer — software-GL rasterization
(SwiftShader) numbers are NOT real GPU numbers — therefore still stands, but it applies to
the Phase A performance section, not these art frames.

Per-frame checks, each number read live off the settled frame (`window.__necroCam` /
`__necroVisible` / `__necroRise`, scroll driven through Lenis → measured progress under each
frame's target):

- `(a) necro-phase2a-art-hero.png` — progress 0, camera (0, 1.8, 164) exactly on the gate
  anchor; visible signs: none; straight "Necromancer" title over the gate shot. No numbers
  by design.
- `(b) necro-phase2a-art-curse.png` — measured progress 0.2114 (targets the 0.2157 page
  fraction; the ScrollTrigger offset runs it low), camera (8.5, 1.5, 149.4) on the
  inside-the-rows anchor; visible: "PEP 594 Catacombs", "imp Vault" — the Vault sign sits on
  the horizon, fog-faded, clear of the frame center. Ground-level rows; ch2 itself stays
  Phase B.
- `(d) necro-phase2a-art-crypt.png` — measured progress 0.7351 = exactly the crypt anchor
  (0.735), camera (50, 1.7, −62); visible signs: none; rise mid-flight at capture (t ≈ 3.3,
  emissive 1.48, graves ≈ 75% emerged) — the glowing patch at the crypt's base. Story line
  "one stale file raised **43** packages" = `versioneer.json.rows.length`.
- `(c) necro-phase2a-art-rising.png` — measured progress 0.6572 = exactly the east-approach
  anchor (0.655 bracket), camera (84.2, 1.6, −69.1); visible signs: none (ch5 band);
  rise fully landed (t ≈ 8.7), emissive cap **1.7**, the 203 risen glowing around the crypt
  patch. Counter **203** = `index.json.broughtBack` (131 + 57 + 0 + 15).
- `(e) necro-phase2a-art-explore.png` — free eye-level camera in the west rows
  (`?view=explore&measure=1` capture-only); cam null under free control; visible:
  "undeclared dependency Mausoleum", "test-expectation drift Garden" far and fog-faded,
  nothing overlapping any HTML (none is pinned in explore).
- on-screen ezodf story (ch5): **0 → 730** = `featured.json` (`before: 0`, `after: 730`).
- instance count from `window.__necro` = **27,173 instanced, drawCalls 1, pools 15**,
  asserted on the explore state dump; zero console errors asserted by the script.
- determinism: two consecutive runs produced identical per-frame camera/visible/rise numbers
  and pixel stats (min/avg/max gray, verdigris pixel counts) within ±1.

## Judgment calls

1. **Funnel ref advanced between Phase A and today** (973fc679 → cbadc771 → ddde20b9, batch 9
   with +3,000 era baselines). The world re-derived 27,173 / 203 / 43 per the "numbers come
   from the import" rule. No screen value was carried over from Phase A.
2. **Far headstones stay a box** — the brief's "4 to 6 headstone variants" governs the visible
   near ground; the far LOD tier (≥212 m radial, mostly masked by fog) keeps the simple box
   silhouette for draw-call discipline (15 pools total: one InstancedMesh per variant × state
   near + one per state far, measured by `window.__necro`). Visible variant choice is always
   a real GLB.
3. **THE RISING's camera is the one raised shot, and the capture frame is eye level.** The art
   brief asks for an eye-level walk with a composed shot per chapter; the mid-ch5 crane
   (14 m over the pkg_resources Quarter, the district with 41 of the 203 risen) was kept for
   the journey's pull-out, and the (c) capture itself sits at the new `at: 0.655` anchor:
   eye level, ~22 m east of the crypt patch, inside which the versioneer risen cluster glows —
   measured emissive 1.7 with the rise fully landed at capture time.
4. **District labels are constrained to composed shots.** Four measured rules landed: they
   hide during the gate shot (the "imp Vault" sign sits on the avenue axis 45 m ahead of the
   hero camera and read as stray glyphs through the gate), they hide across the ch5 story band
   (0.46–0.79) where the HTML story text is pinned center-screen and a 30–40 m billboard lands
   right on it (the round-5 rising frame reproduced exactly that), they hide when nearer than
   30 m (a sign that close fills the frame), and the versioneer crypt's own sign is never
   drawn (its name is the ch5 HTML story band; the round-3 crypt frame showed its billboard as
   a bloomed giant "Crypt" over the panel). Each sign's visibility is asserted per required
   frame via the measure-only `window.__necroVisible` readout.
5. **Grave-clearing at the crypt**: graves that would intersect the crypt footprint are pushed
   radially out of a 4.4 m clearing, deterministically, at load (not in the import): the
   world layout is view-side, the import counts graves only.
6. **`?view=explore`** is a capture-only debug camera (fixed eye-level pose inside the Vault
   rows). Chapter 6 itself stays empty until Phase B.
7. **Captures scroll through Lenis, not `window.scrollTo`.** Measured this session: the page's
   smooth-wheel loop (Lenis) does not adopt programmatic `window.scrollTo`, so
   `scrollState.progress` never moved and the earlier capture rounds shot frames at whatever
   progress the smoothed wheel happened to be at — which is why anchor poses and observed
   frames disagreed. The capture script now drives `window.__necroLenis.scrollTo(px,
   { immediate: true })` (exposed from `scroll.ts` under `?measure=1` only) and asserts the
   resulting camera position per frame via `window.__necroCam`, so every frame sits exactly on
   its anchor pose.
8. **Restored the missing `gsap.ticker.add(tick)` in `startScroll`** — found while probing the
   rise this session: the measure-mode unification of the tick left the tick *defined* and
   wired into the freeze/resume hooks and the cleanup, but never added to the gsap ticker, so
   a fresh load had Lenis alive and the R3F loop dead (Lenis scroll events fired;
   `window.__necroCam`/`__necro` were never written; the page would have shipped a black
   canvas). Calling the capture-only `__necroResume()` revived it — which pinpointed the
   missing add. One line restored in `scroll.ts`.
9. **The rise now runs on wall time (`performance.now`), not `state.clock.elapsedTime`.**
   Measured under the gsap-driven `advance()` loop: `elapsedTime` read 6,943 "seconds" about
   7 real seconds after the trigger, so every grave failed its `t > delay + 1.65` update
   window and stayed buried forever while the emissive still ramped (`__necroRise` looked
   healthy at 3.2) — i.e. the rising never visually ran in any prior capture round; only its
   material value moved. With wall time the same probe shows the risen instances grounded
   (y = 0, was −1.9) with `t` in real seconds.
10. **Rise rest pose + emissive retune.** The landed pose was `y = easeInOut × 2.7`
    (`RISE_HEIGHT`) — a permanent 2.7 m hover. Graves now emerge from `-scale` and rest at
    ground level (`RISE_HEIGHT` deleted). The emissive cap was retuned 3.2 → 1.7 after the
    first working rising frame showed the stones blowing out into flat mint pancakes under
    bloom; at 1.7 the headstone silhouettes read inside the glow (verified on the final
    frames).
11. **Headed capture.** Headless Chromium with `--use-angle=d3d11` does not composite GPU
    frames into `page.screenshot` (measured: crypt/rising PNGs plain white, curse completely
    flat, `__necroCam` correct the whole time — render state and composited pixels are
    different layers). The script launches headed from this pass on; capture-only scrollbar
    suppression added so the OS scrollbar does not sit on the frame edge. One transient
    compositor artifact (black bands growing with scroll depth, one run only) was reproduced
    by nothing — re-run identical measurements, full-bleed frames with pixel stats matching
    the previous run.

## What is missing or blocked

- Chapter 2 weapon names are NOT built (Phase B); only the billboards' style is fixed.
- Performance numbers for this pass are not asserted beyond the instance count — frame times
  from a headless-rasterized capture would not yield a meaningful GPU number; say so per the
  brief (the frames themselves are hardware-GL, see above; GPU profiling is Phase B work).
- Deploy is the lead's; nothing pushed outside `dashboard/`.
