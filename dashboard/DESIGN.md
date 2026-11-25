# DESIGN.md — Necromancer dashboard (Kiroween 2026, Track B)

## Concept Card

- **Idea:** a graveyard of Python 2-era packages on the night of a harvest moon, where each
  tombstone is a real package the probe found dead on Python 3.13.
- **Metaphor:** revival rituals. A run's event file is the ritual transcript; replay mode
  performs it again in front of you. Evidence *rises from the soil* as it is revealed.
- **Signature:** the replay — panes fill in one event at a time against a badge strip that
  admits it is fixture data, while a progress ember burns along the timeline.
- **Emotion:** hushed, watchful, slightly amused. A necromancer at work, not a haunted house.
- **Motion verb:** *rise from the soil* — content drifts up 8–12px while unblurring; slow
  ember-flicker is the only ambient motion.
- **Screenshot frame:** `/` at 1920×1080 — eight tombstones on the hill under the moon,
  status-colored runes glowing through compression.

## Hard constraints (from the recording rules)

- Fixed design for exactly 1920×1080. Screen-recorded: compression-proof.
- Everything important ≥ 60px from every viewport edge (outer frame padding 64px).
- Font sizes ≥ 20px, hard floor. Dark Halloween theme.
- **One green** (`--alive`) for revived, **one red** (`--lost`) for failed. These two tokens
  are the only red/green in the system; diff additions/deletions reuse them with alpha.
- dead = plain grey tombstone; blocked = grey tombstone **with padlock**, visibly distinct
  from failed (cracked stone + red); reviving = pulsing; revived = green glow.

## Palette (named roles)

| role | token | hex |
|---|---|---|
| ground | `--ground` | `#0b0a12` (near-black violet) |
| ground 2 (hill/panes) | `--soil` | `#131022` |
| ink | `--bone` | `#efe9dc` (bone white) |
| muted | `--mist` | `#9088a6` |
| line | `--line` | `#2a2440` |
| accent (pumpkin) | `--ember` | `#e8863a` |
| alive (the one green) | `--alive` | `#37d67e` |
| lost (the one red) | `--lost` | `#e5484d` |

Moon: `#e9e2cf` at low alpha, radial glow top-right. Pure #000 avoided; #fff avoided.

## Type

- Display: **Pirata One** (blackletter, gravestone engraving) — page titles, package names,
  big counters. `@fontsource/pirata-one`.
- UI/body: **Space Grotesk** — labels, prose, chips. `@fontsource/space-grotesk` 400/500/700.
- Code/log: **JetBrains Mono** — diffs, output tails, spec paths, timestamps.
  `@fontsource/jetbrains-mono` 400/700.
- Floor 20px. Display tracking normal (blackletter hates negative tracking); UI labels 500,
  +0.04em. Fonts self-hosted via @fontsource so screenshots never depend on network.

## Grid & rhythm

- Fixed 1920×1080 stage, `--frame: 64px` outer padding on all sides.
- Graveyard: header block top-left; moon top-right; two staggered rows of tombstones on a
  hill; legend strip at the base. Stone grid: 4 columns × 2 rows, alternating y-offset 24px.
- Package page: topbar → verdict ribbon → rule-chip strip → 2×2 pane grid
  (I error · II rule / III diff / IV tests). Reading order matches the event order.

## Shape & motion

- One radius rule: stones and panes use 14px top / 4px bottom; chips are pills.
- One easing family: `cubic-bezier(.22,.8,.3,1)`; big reveals 600–800ms, micro 180–280ms.
- Ambient: fog layer drifting (90s), ember flicker (5s), moon halo (12s) — all under
  `prefers-reduced-motion` off-switch. No scroll-driven motion (fixed stage, no scrollbar).
- Idle state: ember flicker + fog keep the frame breathing while nothing moves the pointer,
  compression-safe (slow, low-contrast).

## Genericness test

A generic model would give purple-gradient blob + emoji tombstones. Changed: moon and fog are
subtle (≤ 8% alpha steps); blackletter only for display, never for data; statuses use
iconography (padlock, crack) not emoji; the "fixture data, not a real run" honesty strip is
part of the design, not a disclaimer.
