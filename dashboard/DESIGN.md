# Necromancer

## Concept card — Phase 1 (Necropolis)

```text
Idea:        Python 3.13 buried thousands of packages; this site is the necropolis where
             every death is autopsied and some graves are opened from above.
Metaphor:    A Victorian necropolis: engraved headstones, a coroner's ledger, a mortuary
             machine, and wax seals of office stamped on every case.
Signature:   The hero headstone cracks open as you scroll and the resurrection count
             climbs out of it; CSS scroll-driven animation, static without support.
Emotion:     Playful-spooky on the surface, sober and exact underneath.
Motion verb: Swell and settle, like earth heaving once and lying still.
Screenshot:  The cracked headstone with 161 rising in fraktur, oxblood cause bars glowing
             faintly behind it.
```

- Palette: `--ink #0E0C0B` ground, `--soot #1A1714` cards, `--bone #E8DFC9` text/headstones,
  `--ash #8C8273` secondary text and ledger rules, `--oxblood #7A1F1F` fills/seals/bars only
  (death), `--verdigris #4F7A6A` fills/seals only (life), `--brass #B08D57` links/highlights.
  Derived tints use `color-mix()` of these same tokens only.
- Type: `UnifrakturMaguntia` (Google Fonts, self-hosted via @fontsource) for headlines and big
  numbers only; `EB Garamond` for reading text; `JetBrains Mono` for code, versions, test counts.
- One committed dark theme. Text 20px and up at the 1920px recording size. Motifs: engraved
  headstones with chiselled text, ruled ledger lines, wax seals per tier, faint SVG paper grain.
- Motion: one clock (GSAP ticker for the count-up and the machine readout; CSS scroll-driven
  `view-timeline` timelines for the crack and reveals). No endless loops; the only repeated idle
  motion is the anatomy machine's, which is paused until the user picks a station or the figure
  is onscreen. Reduced motion: every final state shown immediately, animations disabled at the
  query level; the crack and reveals fall back to their end states when the browser lacks
  support (no animation declared without `@supports`).
- Scale of theatre: an in-project dashboard gets no loader, no WebGL; the craft budget goes to
  type, the engraved stone system, the ledger tables and one signature scroll moment.
- Single theme note: red means death and green means life everywhere; oxblood is never body
  text (it fails AA on ink), so spoken "death" text is set in bone or ash over oxblood fills.
