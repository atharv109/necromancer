import { useEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { Text } from '@react-three/drei'
import * as THREE from 'three'
import { EX } from './chapters'
import { scrollState } from './scroll'
import { useModelGeometry } from './models'
import type { FeaturedRow } from './data'
import frakturWoff from '@fontsource/unifrakturmaguntia/files/unifrakturmaguntia-latin-400-normal.woff?url'
import monoWoff from '@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff?url'

/**
 * The ezodf explainer, acted out in 3D on a stage set just outside the entrance
 * gate, so no district prop shares its frame. The camera stays close — the stone
 * fills about 40% of the frame height — and dollies/orbits between the six beats
 * (see EXPLAIN_BEATS, consumed by Scene's camera rig), pulling back only at the
 * end. Each beat is driven by one local clock `t` over the chapter: 0 at its
 * top, 1 at its bottom. The name and the test tally are carved into the stone
 * face; the physical events of the story act on the stone itself: a real
 * fracture with a glowing edge (the stone leans into it), a lantern that floats
 * in and holds its beam on the crack, a rune ring whose glyphs rise and rotate,
 * and a wax seal stamped onto the face. Captions are DOM spans held in a fixed
 * lower-third line by CSS (see .necro-explain-label).
 */

const STAGE = { x: 0, z: 214 }
/** the ground point the beat shots face; the stone stands here */
const BEAT_LOOK: [number, number, number] = [0, 0, STAGE.z]
/** the wide pull-back at the end: it lands on the stone still standing in the
 * city, not on empty ground (Scene aims the shot with its own pitch) */
export const EXPLAIN_PULL = { pos: [0, 12, 252] as [number, number, number], look: [0, 1.2, 214] as [number, number, number] }

/**
 * Close-up poses for the six beats, in the explainer's local clock. Each `at`
 * sits at its beat's mid-point, so the camera drifts through every beat and
 * orbits between them; Scene maps `at` onto the chapter's scroll span. The
 * later beats keep the camera left of the stage so the moon (fixed far to the
 * north-west) stays off the stone's axis instead of glowing behind its head.
 * `pitch` aims each shot at the stone: the rig tilts the camera to
 * `cam.y + reach * pitch` over the pose's ground reach.
 */
type BeatPose = { at: number; pos: [number, number, number]; look: [number, number, number]; pitch: number }
export const EXPLAIN_BEATS: BeatPose[] = [
  { at: 0.02, pos: [-2.0, 1.75, 222.0], look: BEAT_LOOK, pitch: 0.004 },  // settle in, face on
  { at: 0.08, pos: [-1.7, 1.7, 221.4], look: BEAT_LOOK, pitch: 0.009 },   // beat 1: the tally, carved
  { at: 0.21, pos: [2.2, 2.0, 220.9], look: BEAT_LOOK, pitch: -0.024 },   // beat 2: the fog rolls past
  { at: 0.35, pos: [0, 2.05, 222.6], look: BEAT_LOOK, pitch: -0.033 },    // beat 3: wider, both decoys in frame
  { at: 0.49, pos: [-3.0, 1.7, 222.2], look: BEAT_LOOK, pitch: -0.028 },  // beat 4: the crack, moon clear of the stone
  { at: 0.65, pos: [-2.2, 1.2, 222.8], look: BEAT_LOOK, pitch: 0.037 },   // beat 5: low, ring and stone together
  { at: 0.81, pos: [-3.4, 1.85, 221.4], look: BEAT_LOOK, pitch: -0.023 }, // beat 6: the tally counts back
  { at: 0.88, pos: [-2.4, 1.9, 221.6], look: BEAT_LOOK, pitch: -0.022 },  // hold a beat
  // the pull-back: one gentle rise between the last beat and the wide pull,
  // so the spline's tangent at the end of the beats is not the pull's 60-unit jump
  { at: 0.945, pos: [0, 8, 230], look: BEAT_LOOK, pitch: -0.375 },        // rise off the stage
]

/**
 * Labels in DOM order; Necropolis renders them in this order and Explainer
 * matches them by index. `from`/`to` are beat bounds on the local clock. The
 * tally is carved into the stone, so it has no caption here.
 */
export const EXPLAIN_LABELS: { id: string; text: string; from: number; to: number }[] = [
  { id: 'alive', text: 'worked for years.', from: 0.02, to: 0.14 },
  { id: 'fog', text: 'Python 3.8 to 3.13.', from: 0.14, to: 0.28 },
  { id: 'dead', text: 'the others went dark.', from: 0.28, to: 0.42 },
  { id: 'crack', text: 'imports lxml, never declares it.', from: 0.42, to: 0.56 },
  { id: 'fix', text: 'one small, known fix.', from: 0.56, to: 0.74 },
  { id: 'proof', text: 'its own tests. unchanged.', from: 0.74, to: 0.88 },
  { id: 'pull', text: 'raised on Python 3.13.', from: 0.9, to: 1 },
]

const VERDIGRIS = new THREE.Color('#4F7A6A')
const BLACK = new THREE.Color('#000000')
const BONE = new THREE.Color('#E8DFC9')
/* the flip's colours: the oxblood death red dusted toward the palette's ash,
   the glyph red enough to read on dark stone at close range */
const CARVE_MAIN = '#121613'
const ASH_RED_MAIN = '#9C4432'
const ASH_RED_RIM = '#C97F5E'
const WAX = '#8C3626'
const WAX_RIM = '#6B241C'
const WARM = '#E8B06A'

/** the sliver of troika's Text the carve drives: mutable string, colour and material */
type TroikaText = THREE.Mesh & { text: string; color: string | THREE.Color; material: THREE.Material }

/** the names the 3.13 upgrade removed, drifting as faint glyphs inside the fog */
const FOG_GHOSTS = ['imp', 'cgi', 'distutils', 'pkg_resources', 'SafeConfigParser']

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))
const ramp = (t: number, a: number, b: number) => clamp01((t - a) / (b - a))

/** Seeded PRNG so the fog is the same mist on every load. */
function mulberry32(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** the halo that breathes over a living stone: a soft verdigris disc */
function haloTexture(): THREE.CanvasTexture {
  const size = 128
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const g = canvas.getContext('2d')!
  const grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  grad.addColorStop(0, 'rgba(127,208,171,0.32)')
  grad.addColorStop(0.55, 'rgba(79,122,106,0.12)')
  grad.addColorStop(1, 'rgba(79,122,106,0)')
  g.fillStyle = grad
  g.fillRect(0, 0, size, size)
  return new THREE.CanvasTexture(canvas)
}

/** one soft puff: a round low mist card, brightest at its centre */
function puffTexture(): THREE.CanvasTexture {
  const size = 128
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const g = canvas.getContext('2d')!
  const grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
  grad.addColorStop(0, 'rgba(112,152,134,0.55)')
  grad.addColorStop(0.55, 'rgba(88,118,106,0.22)')
  grad.addColorStop(1, 'rgba(79,122,106,0)')
  g.fillStyle = grad
  g.fillRect(0, 0, size, size)
  return new THREE.CanvasTexture(canvas)
}

/**
 * one rune: a few angular strokes, the sigil's handwriting, drawn once —
 * seeded, so the ring is the same ring on every load and every scrub back
 */
function runeTexture(seed: number): THREE.CanvasTexture {
  const size = 64
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const g = canvas.getContext('2d')!
  const rand = mulberry32(seed)
  g.strokeStyle = 'rgba(168,227,196,0.95)'
  g.lineWidth = 5
  g.lineCap = 'round'
  const px = (v: number) => 12 + v * 40
  g.beginPath()
  g.moveTo(px(rand() * 2), px(0))
  g.lineTo(px(rand() * 2), px(2))
  for (let k = 0, marks = 2 + Math.floor(rand() * 2); k < marks; k++) {
    g.moveTo(px(rand() * 2), px(rand() * 2))
    g.lineTo(px(rand() * 2), px(rand() * 2))
  }
  g.stroke()
  return new THREE.CanvasTexture(canvas)
}

/**
 * one ghost glyph: a removed import name, painted once and carried inside the
 * fog — small, low near the ground, and blurred, a memory rather than a sign
 */
function ghostTexture(name: string): { tex: THREE.CanvasTexture; width: number } {
  const height = 96
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = height
  const g = canvas.getContext('2d')!
  g.font = '600 54px "JetBrains Mono", monospace'
  const w = Math.ceil(g.measureText(name).width) + 48
  canvas.width = w
  canvas.height = height
  g.font = '600 54px "JetBrains Mono", monospace'
  g.filter = 'blur(3px)'
  g.fillStyle = 'rgba(198,226,210,0.5)'
  g.textBaseline = 'middle'
  g.fillText(name, 24, height / 2)
  return { tex: new THREE.CanvasTexture(canvas), width: w / height }
}

type Puff = { spawn: number; dur: number; x: number; y: number; z: number; w: number; h: number; phase: number }
type Ghost = { name: string; spawn: number; dur: number; x: number; y: number; h: number; z: number; phase: number }

/** the fog's life on the beat clock: it rises with beat 2 and is gone by beat 3 (t = 0.28) */
const FOG_WINDOW = { start: 0.1, end: 0.28 } as const

/** the lantern's flight: where it floats in from, where it holds */
const LANTERN_REST: [number, number, number] = [2.3, 2.7, STAGE.z + 2.2]
const LANTERN_FROM: [number, number, number] = [5.5, 5.0, STAGE.z + 6.5]

/** the fracture's slivers, in stone-group coordinates, right of the carved tally */
const CRACK_SLIVERS = [
  { x: 0.5, y: 1.95, w: 0.05, h: 0.7, rot: 0.06 },
  { x: 0.44, y: 1.42, w: 0.042, h: 0.62, rot: 0.5 },
  { x: 0.52, y: 1.0, w: 0.042, h: 0.55, rot: -0.3 },
  { x: 0.66, y: 1.72, w: 0.032, h: 0.34, rot: -1.1 },
]

const RUNE_COUNT = 9

/**
 * The stage: the ezodf stone with its decoys beside it, the name and the test
 * tally carved into the stone face, a rolling fog of low particles with the
 * removed import names ghosting inside it, a lantern that floats over the
 * fracture, a rune ring rising around the stone, and a wax seal. The ezodf row
 * supplies the carved numbers; without it the stone carries only the name.
 */
export default function Explainer({ labelsRef, ezodf }: { labelsRef: RefObject<HTMLDivElement | null>; ezodf?: FeaturedRow }) {
  const stone = useModelGeometry('gravestone-bevel')
  const round = useModelGeometry('gravestone-round')
  const wide = useModelGeometry('gravestone-wide')
  const lantern = useModelGeometry('lantern-candle')
  const stoneMat = useMemo(() => (stone.material as THREE.MeshStandardMaterial).clone(), [stone.material])
  const decoyMats = useMemo(
    () => [round.material, wide.material].map((m) => (m as THREE.MeshStandardMaterial).clone()),
    [round.material, wide.material],
  )
  const decoyBase = useMemo(() => decoyMats.map((m) => m.color.clone()), [decoyMats])
  const lanternMat = useMemo(() => (lantern.material as THREE.MeshStandardMaterial).clone(), [lantern.material])
  // a candle-warm tint over the kenney colormap; untinted the glass blooms neon green
  useEffect(() => {
    lanternMat.color.set('#A88A64')
    lanternMat.emissive.set('#3A2E1C')
    lanternMat.emissiveIntensity = 0.25
  }, [lanternMat])
  const stoneScale = 3.0 / stone.height
  const roundScale = 2.2 / round.height
  const wideScale = 2.0 / wide.height
  const lanternScale = 0.55 / lantern.height

  // ── the carve ────────────────────────────────────────────────────────────
  // the stone face, placed from the model's own bounding box so the text sits
  // just proud of the surface wherever the model happens to carry it; stone
  // coordinates (relative to the stone group, so the lean carries the carve)
  const face = useMemo(() => {
    const box = stone.geometry.boundingBox!
    return {
      rx: ((box.min.x + box.max.x) / 2) * stoneScale,
      rz: box.max.z * stoneScale + 0.02,
    }
  }, [stone.geometry, stoneScale])
  // the lit rim sits a half stroke down-and-across of the dark glyph, a
  // whisker closer to the lens: light from above catches the carve's lower edge
  const rimX = 0.012
  const rimY = -0.012
  const rimZ = 0.006
  // the tally is the row's test counts (beat 1 shows it whole, beat 3 reads 0,
  // beat 6 counts it back when the proof caption comes up); no row, no tally.
  // The number carries the flip and the count; the word "tests" stays carved beneath it.
  const before = ezodf?.before ?? null
  const after = ezodf?.after ?? null
  const fmt = useMemo(() => new Intl.NumberFormat(), [])
  const tallyMain = useRef<TroikaText>(null)
  const tallyRim = useRef<TroikaText>(null)
  const wordRim = useRef<TroikaText>(null)
  const nameRim = useRef<TroikaText>(null)
  const rimColor = useMemo(() => new THREE.Color(BONE), [])
  useEffect(() => {
    // troika's derived material carries a plain opacity; the rims read through it
    for (const ref of [nameRim, wordRim, tallyMain, tallyRim]) {
      const material = ref.current?.material as THREE.Material & { opacity: number } | undefined
      if (material) material.transparent = true
    }
    for (const [ref, opacity] of [[nameRim, 0.3], [wordRim, 0.3], [tallyRim, 0.28]] as const) {
      const material = ref.current?.material as THREE.Material & { opacity: number } | undefined
      if (material) material.opacity = opacity
    }
  }, [])

  // ── the halo ─────────────────────────────────────────────────────────────
  const haloTex = useMemo(haloTexture, [])
  const haloStoneRef = useRef<THREE.Sprite>(null)
  const haloARef = useRef<THREE.Sprite>(null)
  const haloBRef = useRef<THREE.Sprite>(null)

  // ── the fog ──────────────────────────────────────────────────────────────
  const puffTex = useMemo(puffTexture, [])
  const ghosts = useMemo<Ghost[]>(() => {
    const rand = mulberry32(9)
    return FOG_GHOSTS.map((name, i) => ({
      name,
      // staggered spawns inside the fog window, low over the ground, one lane
      // each so two ghosts never overlap
      spawn: 0.115 + rand() * 0.075,
      dur: 0.075,
      x: -8 + i * 4 + (rand() - 0.5) * 2,
      y: 0.35 + rand() * 0.7,
      h: 0.55 + rand() * 0.25,
      z: STAGE.z - 12 - rand() * 4 - i * 2,
      phase: rand() * Math.PI * 2,
    }))
  }, [])
  const ghostAtlas = useMemo(() => ghosts.map((ghost) => ghostTexture(ghost.name)), [ghosts])
  const runeAtlas = useMemo(() => Array.from({ length: RUNE_COUNT }, (_, i) => runeTexture(i * 7 + 3)), [])
  // capped on-screen width, so SafeConfigParser stays inside the stage
  const ghostWidths = useMemo(
    () => ghosts.map((ghost, i) => Math.min(3.4, ghost.h * ghostAtlas[i].width)),
    [ghosts, ghostAtlas],
  )
  const puffs = useMemo<Puff[]>(() => {
    const rand = mulberry32(4)
    return Array.from({ length: 40 }, (_, i) => {
      const w = 5 + rand() * 9
      // staggered spawns across the beat, so the fog passes in waves and the
      // last of it is gone by beat 3 (t = 0.28)
      return {
        spawn: Math.min(FOG_WINDOW.start + (i / 40) * 0.09 + rand() * 0.03, FOG_WINDOW.end - 0.06),
        dur: 0.05 + rand() * 0.03,
        x: (rand() - 0.5) * 34,
        y: 0.3 + rand() * 1.6,
        z: STAGE.z - 24 - rand() * 8,
        w,
        h: w * (0.34 + rand() * 0.2),
        phase: rand() * Math.PI * 2,
      }
    })
  }, [])
  const puffRefs = useRef<(THREE.Sprite | null)[]>([])
  const ghostRefs = useRef<(THREE.Sprite | null)[]>([])
  const runeRefs = useRef<(THREE.Sprite | null)[]>([])
  useEffect(() => () => {
    puffTex.dispose()
    haloTex.dispose()
    ghostAtlas.forEach(({ tex }) => tex.dispose())
    runeAtlas.forEach((tex) => tex.dispose())
  }, [puffTex, haloTex, ghostAtlas, runeAtlas])

  // ── the physical events ──────────────────────────────────────────────────
  const stoneRef = useRef<THREE.Group>(null)
  const crackDarkRef = useRef<THREE.Group>(null)
  const crackGlowRef = useRef<THREE.Group>(null)
  const ringRef = useRef<THREE.Mesh>(null)
  const sealRef = useRef<THREE.Mesh>(null)
  const sealRimRef = useRef<THREE.Mesh>(null)
  const lanternRef = useRef<THREE.Mesh>(null)
  const beamRef = useRef<THREE.Mesh>(null)
  const lampRef = useRef<THREE.PointLight>(null)
  // the lantern's beam: a soft additive cone, apex at the lantern, opening onto
  // the crack. mesh lookAt aims the object's +Z at the target, so the cone's
  // base is laid onto +Z by the rotation.
  const beamGeo = useMemo(() => {
    const geo = new THREE.ConeGeometry(0.42, 2.2, 14, 1, true)
    geo.translate(0, -1.1, 0)
    geo.rotateX(-Math.PI / 2)
    return geo
  }, [])
  // the shaft fades along its length (cone v=0 at the apex, 1 at the base) so it
  // reads as thrown light dying onto the crack, not a solid painted cone
  const beamTex = useMemo(() => {
    const canvas = document.createElement('canvas')
    canvas.width = 4
    canvas.height = 64
    const ctx = canvas.getContext('2d')!
    const grad = ctx.createLinearGradient(0, 0, 0, 64)
    grad.addColorStop(0, 'rgba(255,236,208,0.9)')
    grad.addColorStop(0.4, 'rgba(232,176,106,0.38)')
    grad.addColorStop(1, 'rgba(232,176,106,0)')
    ctx.fillStyle = grad
    ctx.fillRect(0, 0, 4, 64)
    return new THREE.CanvasTexture(canvas)
  }, [])
  useEffect(() => () => beamTex.dispose(), [beamTex])
  useEffect(() => {
    beamRef.current?.lookAt(0.4, 1.8, STAGE.z + face.rz)
  }, [face.rz])

  useFrame(() => {
    const p = scrollState.progress
    const t = clamp01((p - EX.start) / (EX.end - EX.start))

    // ALIVE → DARK. Beat 1: the stones keep their own material and breathe
    // under a soft verdigris halo. As the fog passes, the decoys' halos die
    // one by one, then ezodf's own.
    const alive = ramp(t, 0, 0.05)
    const fogFading = 1 - ramp(t, 0.24, 0.28)
    const dieA = ramp(t, 0.22, 0.275)
    const dieB = ramp(t, 0.245, 0.3)
    const dieStone = ramp(t, 0.285, 0.36)
    decoyMats.forEach((m, i) => {
      const die = i === 0 ? dieA : dieB
      m.emissive.copy(VERDIGRIS).multiplyScalar(0.2 * alive * (1 - die))
      m.color.copy(decoyBase[i]).lerp(BLACK, die)
    })

    // the fog: low puffs drift in from the horizon and roll across the stage,
    // scrub-tied to the beat so they pass and are gone, never lingering
    const fogOn = ramp(t, FOG_WINDOW.start, FOG_WINDOW.start + 0.02) * fogFading
    puffs.forEach((pf, i) => {
      const sprite = puffRefs.current[i]
      const material = sprite?.material as THREE.SpriteMaterial | undefined
      if (!sprite || !material) return
      const age = (t - pf.spawn) / pf.dur
      if (age < 0 || age > 1) {
        material.opacity = 0
        return
      }
      const sway = Math.sin(age * 5.2 + pf.phase) * 0.5
      sprite.position.set(pf.x + sway, pf.y + age * 0.5, pf.z + age * (STAGE.z + 4 - pf.z))
      material.opacity = 0.55 * fogOn * Math.sin(age * Math.PI)
    })
    ghosts.forEach((ghost, i) => {
      const sprite = ghostRefs.current[i]
      const material = sprite?.material as THREE.SpriteMaterial | undefined
      if (!sprite || !material) return
      const age = (t - ghost.spawn) / ghost.dur
      if (age < 0 || age > 1) {
        material.opacity = 0
        return
      }
      const sway = Math.sin(age * 4.2 + ghost.phase) * 0.3
      sprite.position.set(ghost.x + sway, ghost.y + age * 0.6, ghost.z + age * (STAGE.z - 2 - ghost.z))
      material.opacity = 0.3 * fogOn * Math.sin(age * Math.PI)
    })

    // the carved tally: whole before the flip, "0" in ash red through the
    // dark, counting 0 → whole again as the proof caption fades in — the count
    // starts a hair ahead of the caption (0.73 vs 0.74) so the tally is already
    // moving on the very frame the caption first shows
    const countK = ramp(t, 0.73, 0.86)
    if (tallyMain.current && tallyRim.current && before !== null && after !== null) {
      const flipped = t >= 0.28
      const text = !flipped || t >= 0.86
        ? fmt.format(after)
        : fmt.format(Math.round(before + (after - before) * countK))
      if (tallyMain.current.text !== text) {
        tallyMain.current.text = text
        tallyRim.current.text = text
      }
      const red = flipped && t < 0.73
      tallyMain.current.color = red ? ASH_RED_MAIN : CARVE_MAIN
      // the rim carries the read: bone while the stone is alive, red through
      // the dark, easing back to bone as the count lands
      rimColor.set(ASH_RED_RIM).lerp(BONE, flipped ? countK : 1)
      tallyRim.current.color = `#${rimColor.getHexString()}`
      ;(tallyRim.current.material as THREE.Material).opacity = red ? 0.55 : 0.28
    }

    // the fracture opens in the stone's face with beat 4: dark slivers with a
    // glowing edge, and the stone leans into it. the fix closes the fracture
    // and the stone straightens with the ring.
    const open = ramp(t, 0.42, 0.5)
    const straighten = ramp(t, 0.56, 0.64)
    const crackVis = open * (1 - straighten)
    if (stoneRef.current) {
      stoneRef.current.rotation.z = 0.055 * crackVis
      stoneRef.current.position.y = -0.16 * crackVis
    }
    for (const child of crackDarkRef.current?.children ?? []) {
      const mesh = child as THREE.Mesh
      const mat = mesh.material as THREE.MeshBasicMaterial | undefined
      if (mat) mat.opacity = 0.92 * crackVis
    }
    for (const child of crackGlowRef.current?.children ?? []) {
      const mesh = child as THREE.Mesh
      const mat = mesh.material as THREE.MeshBasicMaterial | undefined
      if (mat) mat.opacity = 0.6 * crackVis
    }

    // the lantern floats in over the fracture at the end of the crack, holds
    // its warm light and beam on the crack through the fix, and is gone
    // before the proof lands
    const lanternIn = ramp(t, 0.46, 0.54)
    const settle = 1 - (1 - lanternIn) ** 2
    const presence = settle * (1 - ramp(t, 0.83, 0.9))
    if (lanternRef.current) {
      lanternRef.current.visible = presence > 0.001
      lanternRef.current.position.set(
        LANTERN_FROM[0] + (LANTERN_REST[0] - LANTERN_FROM[0]) * settle,
        LANTERN_FROM[1] + (LANTERN_REST[1] - LANTERN_FROM[1]) * settle + Math.sin(t * 46) * 0.055 * presence,
        LANTERN_FROM[2] + (LANTERN_REST[2] - LANTERN_FROM[2]) * settle,
      )
    }
    if (lampRef.current) {
      if (lanternRef.current) lampRef.current.position.copy(lanternRef.current.position)
      lampRef.current.intensity = 3 * presence
    }
    if (beamRef.current) {
      ;(beamRef.current.material as THREE.MeshBasicMaterial).opacity = 0.07 * presence
      beamRef.current.visible = presence > 0.001
    }

    // the rune ring rises with the fix: the circle on the ground, the runes
    // around it rotating and rising on one scrub-tied envelope. the stone
    // straightens inside it.
    const ring = ramp(t, 0.56, 0.64) * (1 - ramp(t, 0.86, 0.96))
    if (ringRef.current) (ringRef.current.material as THREE.MeshBasicMaterial).opacity = 0.6 * ring
    const rise = Math.sin(clamp01((t - 0.56) / 0.4) * Math.PI)
    runeRefs.current.forEach((sprite, i) => {
      if (!sprite) return
      const angle = (i / RUNE_COUNT) * Math.PI * 2 + t * 2.2
      sprite.position.set(Math.cos(angle) * 3.4, 0.14 + rise * 1.3, STAGE.z + Math.sin(angle) * 3.4)
      ;(sprite.material as THREE.SpriteMaterial).opacity = 0.85 * ring * (0.35 + 0.65 * rise)
    })

    // the wax seal is stamped onto the face while the count runs: it comes on
    // big and high and presses down to the stone, a pulse of heat as it lands
    const sealE = ramp(t, 0.74, 0.82)
    const sealScale = 1 + (1 - sealE) * 1.2
    const sealOn = sealE > 0 ? Math.min(1, sealE * 3) : 0
    if (sealRef.current) {
      const mat = sealRef.current.material as THREE.MeshStandardMaterial
      mat.opacity = sealOn
      mat.emissiveIntensity = 0.35 + (1 - sealE) ** 2 * 0.5
      sealRef.current.scale.setScalar(sealScale)
      sealRef.current.position.z = face.rz + 0.04 + (1 - sealE) * 0.3
    }
    if (sealRimRef.current) {
      ;(sealRimRef.current.material as THREE.MeshStandardMaterial).opacity = sealOn
      sealRimRef.current.scale.setScalar(sealScale)
      sealRimRef.current.position.z = face.rz + 0.085 + (1 - sealE) * 0.3
    }

    // the halos: soft verdigris breath over each stone while it lives, and a
    // warmer one as the count lands and the seal goes on
    const halo = (sprite: THREE.Sprite | null, opacity: number) => {
      if (sprite) (sprite.material as THREE.SpriteMaterial).opacity = opacity
    }
    const countGlow = before !== null && after !== null ? countK : 0
    halo(haloStoneRef.current, 0.5 * alive * (1 - dieStone) + 0.28 * countGlow + 0.15 * sealE)
    halo(haloARef.current, 0.45 * alive * (1 - dieA))
    halo(haloBRef.current, 0.45 * alive * (1 - dieB))

    // the stone keeps its own material: a low emissive hum while it lives,
    // a little warmth as the count lands and the seal goes on
    stoneMat.emissive
      .copy(VERDIGRIS)
      .multiplyScalar(0.24 * alive * (1 - dieStone) + 0.3 * countGlow + 0.18 * sealE)

    // captions: one DOM span per beat, held in the lower third by CSS; the
    // only thing the scroll drives is each caption's clean fade
    const nodes = labelsRef.current?.children
    if (!nodes) return
    EXPLAIN_LABELS.forEach((label, i) => {
      const el = nodes[i] as HTMLElement | undefined
      if (!el) return
      // consecutive captions never overlap: the old fades out over its last
      // 0.02 exactly as the new fades in over its first
      const fade = Math.min(ramp(t, label.from, label.from + 0.02), 1 - ramp(t, label.to - 0.02, label.to))
      el.style.visibility = fade > 0 ? 'visible' : 'hidden'
      el.style.opacity = String(fade)
    })
  })

  return (
    <group>
      <mesh geometry={round.geometry} material={decoyMats[0]} position={[-6.5, 0, STAGE.z + 3]} rotation={[0, 0.3, 0]} scale={[roundScale, roundScale, roundScale]} castShadow receiveShadow />
      <mesh geometry={wide.geometry} material={decoyMats[1]} position={[6.2, 0, STAGE.z + 2]} rotation={[0, -0.2, 0]} scale={[wideScale, wideScale, wideScale]} castShadow receiveShadow />
      {/* the living stones' halos: soft verdigris breath, gone with the fog */}
      <sprite ref={haloStoneRef} position={[STAGE.x, 1.7, STAGE.z + face.rz + 0.4]} scale={[4.6, 5.2, 1]}>
        <spriteMaterial map={haloTex} transparent opacity={0} depthWrite={false} blending={THREE.AdditiveBlending} />
      </sprite>
      <sprite ref={haloARef} position={[-6.5, 1.15, STAGE.z + 3.4]} scale={[3.6, 4, 1]}>
        <spriteMaterial map={haloTex} transparent opacity={0} depthWrite={false} blending={THREE.AdditiveBlending} />
      </sprite>
      <sprite ref={haloBRef} position={[6.2, 1.05, STAGE.z + 2.4]} scale={[3.2, 3.6, 1]}>
        <spriteMaterial map={haloTex} transparent opacity={0} depthWrite={false} blending={THREE.AdditiveBlending} />
      </sprite>

      {/* the stone and everything on its face lean together */}
      <group ref={stoneRef} position={[STAGE.x, 0, STAGE.z]}>
        <mesh geometry={stone.geometry} material={stoneMat} scale={[stoneScale, stoneScale, stoneScale]} castShadow receiveShadow />
        {/* the fracture: dark slivers with a glowing edge, right of the tally */}
        <group ref={crackDarkRef}>
          {CRACK_SLIVERS.map((s, i) => (
            <mesh key={i} position={[s.x, s.y, face.rz - 0.012]} rotation={[0, 0, s.rot]}>
              <boxGeometry args={[s.w, s.h, 0.05]} />
              <meshBasicMaterial color="#050706" transparent opacity={0} depthWrite={false} />
            </mesh>
          ))}
        </group>
        <group ref={crackGlowRef}>
          {CRACK_SLIVERS.map((s, i) => (
            <mesh key={i} position={[s.x, s.y, face.rz - 0.004]} rotation={[0, 0, s.rot]}>
              <boxGeometry args={[s.w * 1.8, s.h * 1.04, 0.012]} />
              <meshBasicMaterial color={ASH_RED_RIM} transparent opacity={0} depthWrite={false} />
            </mesh>
          ))}
        </group>
        {/* the carve: name above, the tally (number over word) beneath; each glyph
            is a lit rim under a dark carve, and the flip recolours the number */}
        <Text ref={nameRim} font={frakturWoff} fontSize={0.62} anchorX="center" anchorY="middle" position={[face.rx + rimX, 2.02 + rimY, face.rz + rimZ]} color={BONE}>
          ezodf
        </Text>
        <Text font={frakturWoff} fontSize={0.62} anchorX="center" anchorY="middle" position={[face.rx, 2.02, face.rz]} color={CARVE_MAIN}>
          ezodf
        </Text>
        {before !== null && after !== null && (
          <>
            <Text ref={wordRim} font={monoWoff} fontSize={0.24} anchorX="center" anchorY="middle" position={[face.rx + rimX, 0.98 + rimY, face.rz + rimZ]} color={BONE}>
              tests
            </Text>
            <Text font={monoWoff} fontSize={0.24} anchorX="center" anchorY="middle" position={[face.rx, 0.98, face.rz]} color={CARVE_MAIN}>
              tests
            </Text>
            <Text ref={tallyRim} font={monoWoff} fontSize={0.44} anchorX="center" anchorY="middle" position={[face.rx + rimX * 1.6, 1.42 + rimY * 1.6, face.rz + rimZ * 1.6]} color={BONE}>
              {fmt.format(after)}
            </Text>
            <Text ref={tallyMain} font={monoWoff} fontSize={0.44} anchorX="center" anchorY="middle" position={[face.rx, 1.42, face.rz]} color={CARVE_MAIN}>
              {fmt.format(after)}
            </Text>
          </>
        )}
        {/* the wax seal, stamped onto the face below the word */}
        <mesh ref={sealRef} position={[0, 0.52, face.rz + 0.04]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.34, 0.37, 0.06, 24]} />
          <meshStandardMaterial color={WAX} roughness={0.5} emissive={WAX_RIM} emissiveIntensity={0} transparent opacity={0} />
        </mesh>
        <mesh ref={sealRimRef} position={[0, 0.52, face.rz + 0.085]}>
          <torusGeometry args={[0.21, 0.045, 8, 32]} />
          <meshStandardMaterial color={WAX_RIM} roughness={0.45} transparent opacity={0} />
        </mesh>
      </group>

      {/* the rune ring: the circle on the ground, runes rising and rotating around it */}
      <mesh ref={ringRef} position={[0, 0.06, STAGE.z]} rotation={[-Math.PI / 2, 0, 0]}>
        <torusGeometry args={[3.4, 0.04, 6, 64]} />
        <meshBasicMaterial color="#7fb8a0" transparent opacity={0} depthWrite={false} />
      </mesh>
      {Array.from({ length: RUNE_COUNT }, (_, i) => (
        <sprite key={i} ref={(sprite) => { runeRefs.current[i] = sprite }} scale={[0.5, 0.5, 1]}>
          <spriteMaterial map={runeAtlas[i]} transparent opacity={0} depthWrite={false} />
        </sprite>
      ))}

      {/* the lantern: floats in over the fracture, holds its beam on the crack */}
      <mesh ref={lanternRef} geometry={lantern.geometry} material={lanternMat} scale={[lanternScale, lanternScale, lanternScale]} />
      <mesh ref={beamRef} geometry={beamGeo} position={[LANTERN_REST[0], LANTERN_REST[1], LANTERN_REST[2]]}>
        <meshBasicMaterial map={beamTex} color="#ffffff" transparent opacity={0} depthWrite={false} blending={THREE.AdditiveBlending} side={THREE.DoubleSide} />
      </mesh>
      <pointLight ref={lampRef} color={WARM} distance={15} intensity={0} />

      {/* the fog: low puffs rolling from the horizon, the removed import names ghosting inside */}
      {puffs.map((pf, i) => (
        <sprite key={i} ref={(sprite) => { puffRefs.current[i] = sprite }} scale={[pf.w, pf.h, 1]}>
          <spriteMaterial map={puffTex} transparent opacity={0} depthWrite={false} />
        </sprite>
      ))}
      {ghosts.map((ghost, i) => (
        <sprite key={ghost.name} ref={(sprite) => { ghostRefs.current[i] = sprite }} scale={[ghostWidths[i], ghost.h, 1]}>
          <spriteMaterial map={ghostAtlas[i].tex} transparent opacity={0} depthWrite={false} rotation={Math.sin(ghost.phase) * 0.05} />
        </sprite>
      ))}
    </group>
  )
}
