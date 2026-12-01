# PERF BRIEF 2 + EXPLAINER TEXT (user, 2026-12-01 18:07). One deploy to art-pass for both.

## A. Laptop retest of d03286e3 (user's integrated-GPU laptop)
No context loss: the fallback work holds. But far below 50 fps:
- Hero: 7-9 fps (worst, and it's the first impression)
- Explainer: 17-19 fps
- pkg_resources Quarter: 24 fps
- Rising: 43-53 fps
AdaptiveDpr had already dropped the canvas to 1026x515 (~0.75x), so it looks soft AND is slow. Resolution isn't the bottleneck; geometry/draw calls are.

Make ALL of these now:
1. MID_SPLIT 12 -> 6.
2. Flat impostors (billboard sprites baked from the real models) for ALL far graves, not just the outer ones. One instanced draw call per variant.
3. Mid models 1.5k -> 800 tris.
4. Shorter view distance / camera far plane; fog hides the cut.
5. HERO specifically: it renders the whole field behind the gate. Only render what's visible through and around the gate; cull everything beyond the hero's view. The painted backdrop carries the distance.
6. Once fps is fixed, raise the DPR floor back to >= 1.0 so it's sharp again.
Target: 50+ fps on EVERY chapter on the laptop, at DPR >= 1.0.
Report: fps per chapter (hero, explainer, Quarter, crypt, Rising, explore) and triangles/draw calls for the hero.

## B. Explainer text (same deploy, text and labels only)
The explainer still doesn't explain: first-time visitors can't tell what the stone, fog and ghost ARE. Keep the 3D beats; add (a) labels on the objects and (b) one plain-English subtitle per beat. Max ~15 words each, lower-third safe zone, legible, readable with sound off. Replace the current captions with EXACTLY these:

Labels (small, attached to the object, appear when it enters):
- On the stone, under "ezodf": "a Python package"
- On the fog: "Python 3.13"
- Above the ghost when it arrives: "Necromancer"

Subtitles per beat:
1. ALIVE: "This is ezodf, a Python package for OpenDocument files."
2. FOG: "Time moved on. On a fresh Python 3.13 install, ezodf breaks."
3. DEAD (tally shows 0): "None of its 730 tests can even run."
4. GHOST + LANTERN: "Necromancer reads the crash and finds the cause: ezodf uses lxml but never declares it."
5. RUNES (r010): "It applies one small, known fix: declare the missing dependency."
6. SEAL + COUNT-UP: "Then it reruns ezodf's own tests, untouched. 730 pass."
PULL-BACK, before the Rising: "Same method, every package checked against its own tests."

Remove "worked for years." and the bare "imports lxml, never declares it." (now covered by beat 4). Numbers (730, 0) still come from the import (not hardcoded).
