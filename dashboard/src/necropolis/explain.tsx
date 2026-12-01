import { useEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { Text, useTexture } from '@react-three/drei'
import * as THREE from 'three'
import { EX } from './chapters'
import { scrollState } from './scroll'
import { useModelGeometry } from './models'
import Ghost from './Ghost'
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
  { at: 0.21, pos: [-2.6, 2.0, 221.0], look: BEAT_LOOK, pitch: -0.024 },  // beat 2: the fog rolls past, moon clear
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
const WARM = '#E8B06A'

/** the sliver of troika's Text the carve drives: mutable string, colour and material */
type TroikaText = THREE.Mesh & { text: string; color: string | THREE.Color; material: THREE.Material }

/** a flat ribbon (varying width) swept along a 2D centerline on the face plane */
function ribbonGeometry(pts: { x: number; y: number }[], halfWidths: number[]): THREE.BufferGeometry {
  const n = pts.length
  const dirs = pts.map((_, i) => {
    const a = pts[Math.max(0, i - 1)]
    const b = pts[Math.min(n - 1, i + 1)]
    const dx = b.x - a.x
    const dy = b.y - a.y
    const len = Math.hypot(dx, dy) || 1
    return { x: -dy / len, y: dx / len }
  })
  const shape = new THREE.Shape()
  const first = n - 1
  for (let i = 0; i < n; i++) {
    const x = pts[i].x + dirs[i].x * halfWidths[i]
    const y = pts[i].y + dirs[i].y * halfWidths[i]
    if (i === 0) shape.moveTo(x, y)
    else shape.lineTo(x, y)
  }
  for (let i = first; i >= 0; i--) {
    shape.lineTo(pts[i].x - dirs[i].x * halfWidths[i], pts[i].y - dirs[i].y * halfWidths[i])
  }
  shape.closePath()
  return new THREE.ShapeGeometry(shape, 4)
}

/**
 * the fracture: one jagged seam cut across the face — it enters at the panel's
 * top right, rides down the panel's right area in the clear column right of
 * the carve (the name's glyph envelope ends at x ~0.53; the seam stays
 * x 0.56..0.68 while it passes the name), then kicks left and sweeps
 * diagonally across the flat panel in the band between the tally's bottom and
 * the stone's bottom moulding, tailing off centre-left above the plinth. It
 * follows the row gaps, so it never crosses the "ezodf" glyphs or the tally.
 * The dark ribbons are the recess; the thin bright ones ride the same
 * centerline (the glowing edge inside the cut).
 */
function crackGeometries(): { dark: THREE.BufferGeometry[]; glow: THREE.BufferGeometry[] } {
  const rand = mulberry32(11)
  // waypoints down the seam; w = ribbon half-width at the anchor
  const anchors: { x: number; y: number; w: number }[] = [
    { x: 0.68, y: 2.4, w: 0.026 },
    { x: 0.62, y: 2.22, w: 0.07 },
    { x: 0.55, y: 2.05, w: 0.09 },
    { x: 0.62, y: 1.96, w: 0.05 },
    { x: 0.55, y: 1.72, w: 0.095 },
    { x: 0.6, y: 1.5, w: 0.055 },
    { x: 0.52, y: 1.24, w: 0.09 },
    { x: 0.57, y: 1.02, w: 0.05 },
    { x: 0.42, y: 0.9, w: 0.085 },
    { x: 0.05, y: 0.8, w: 0.09 },
    { x: -0.35, y: 0.71, w: 0.055 },
    { x: -0.58, y: 0.64, w: 0.03 },
    { x: -0.66, y: 0.52, w: 0.014 },
  ]
  const main: { x: number; y: number }[] = []
  const widths: number[] = []
  for (let i = 0; i < anchors.length - 1; i++) {
    const a = anchors[i]
    const b = anchors[i + 1]
    const steps = 5
    for (let s = 0; s < steps; s++) {
      const f = s / steps
      // jag: each midpoint sways around the anchor-to-anchor line
      const jag = s === 0 ? 0 : (rand() - 0.5) * 0.06
      main.push({
        x: a.x + (b.x - a.x) * f + (f > 0 && f < 1 ? jag : 0),
        y: a.y + (b.y - a.y) * f + (f > 0 && f < 1 ? (rand() - 0.5) * 0.03 : 0),
      })
      widths.push(a.w + (b.w - a.w) * f + (0.5 - Math.abs(f - 0.5)) * 0.012)
    }
  }
  main.push(anchors[anchors.length - 1])
  widths.push(anchors[anchors.length - 1].w)
  const dark: THREE.BufferGeometry[] = []
  const glow: THREE.BufferGeometry[] = []
  const strand = (pts: { x: number; y: number }[], w0: number, w1: number) => {
    const seg = pts.length - 1
    dark.push(ribbonGeometry(pts, pts.map((_, i) => w0 + (w1 - w0) * (i / seg))))
    glow.push(ribbonGeometry(pts, pts.map((_, i) => (w0 + (w1 - w0) * (i / seg)) * 0.5)))
  }
  strand(main, widths[0], widths[widths.length - 1])
  // branches fork at the two lateral kicks: one mid-face on the right column,
  // one at the diagonal sweep
  const branch = (from: number, dx: number, dy: number, w = 0.026) => {
    const p0 = main[from]
    const p1 = { x: p0.x + dx * 0.16, y: p0.y + dy * 0.2 }
    const p2 = { x: p1.x + dx * 0.13, y: p1.y + dy * 0.15 }
    strand([p0, p1, p2], w, 0.006)
  }
  branch(20, 0.55, 0.5)
  branch(38, -0.3, -0.55)
  branch(52, 0.5, -0.35, 0.02)
  return { dark, glow }
}

const CRACK = crackGeometries()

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
 * camera-shake shared state: the seal's stamp-in pulses this each frame and
 * Scene's CameraRig jitters the camera by it (a small, quick thud)
 */
export const sealShake = { amp: 0 }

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

/** the lantern's flight: where it floats in from, where it holds — close in
 * beside the stone, its beam crossing onto the fracture */
const LANTERN_REST: [number, number, number] = [1.7, 1.5, STAGE.z + 1.1]
const LANTERN_FROM: [number, number, number] = [4.6, 4.4, STAGE.z + 5.5]

/** bearer constants: where the ghost lantern-bearer hovers in beats 4-5; its
 * held lantern lands at LANTERN_REST (ghost local lantern offset × scale) */
const BEARER_POS: [number, number, number] = [1.3, 1.08, STAGE.z + 1.0]
const BEARER_SCALE = 0.85
const BEARER_LANTERN_OFFSET: [number, number, number] = [0.39, 0.42, 0.09]

/** how the painted rune ring rides on the fix envelope: spin speed (rad/s)
 * and the world size of the ring plane (its painted circle then has radius
 * ~0.94 of the plane's half-width) */
const RING_SPIN = 0.25
const RING_SIZE = 2.6

/**
 * The stage: the ezodf stone with its decoys beside it, the name and the test
 * tally carved into the stone face, a rolling fog of low particles with the
 * removed import names ghosting inside it, a lantern that floats over the
 * fracture, a rune ring rising around the stone, and a wax seal. The ezodf row
 * supplies the carved numbers; without it the stone carries only the name.
 */
export default function Explainer({ labelsRef, ezodf }: { labelsRef: RefObject<HTMLDivElement | null>; ezodf?: FeaturedRow }) {
  const stone = useModelGeometry('headstone-gothic', 'full')
  const round = useModelGeometry('obelisk', 'mid')
  const wide = useModelGeometry('celtic-cross', 'mid')
  const stoneMat = useMemo(() => (stone.material as THREE.MeshStandardMaterial).clone(), [stone.material])
  const decoyMats = useMemo(
    () => [round.material, wide.material].map((m) => (m as THREE.MeshStandardMaterial).clone()),
    [round.material, wide.material],
  )
  const decoyBase = useMemo(() => decoyMats.map((m) => m.color.clone()), [decoyMats])
  const stoneScale = 3.0 / stone.height
  const roundScale = 2.2 / round.height
  const wideScale = 2.0 / wide.height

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
  // the painted ring and seal (brief 2): keyed WebP images
  const base = import.meta.env.BASE_URL
  const runeTex = useTexture(`${base}art/rune-ring.webp`)
  const sealTex = useTexture(`${base}art/wax-seal.webp`)
  useMemo(() => {
    runeTex.colorSpace = THREE.SRGBColorSpace
    sealTex.colorSpace = THREE.SRGBColorSpace
  }, [runeTex, sealTex])
  useEffect(() => () => {
    runeTex.dispose()
    sealTex.dispose()
  }, [runeTex, sealTex])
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
  useEffect(() => () => {
    puffTex.dispose()
    haloTex.dispose()
    ghostAtlas.forEach(({ tex }) => tex.dispose())
  }, [puffTex, haloTex, ghostAtlas])

  // ── the physical events ──────────────────────────────────────────────────
  const stoneRef = useRef<THREE.Group>(null)
  const crackDarkRef = useRef<THREE.Group>(null)
  const crackGlowRef = useRef<THREE.Group>(null)
  const ringRef = useRef<THREE.Group>(null)
  const sealRef = useRef<THREE.Group>(null)
  const bearerRef = useRef<THREE.Group>(null)
  const lanternWorld = useMemo(() => new THREE.Vector3(), [])
  const beamRef = useRef<THREE.Mesh>(null)
  const lampRef = useRef<THREE.PointLight>(null)
  // the lantern's beam: a soft additive cone, apex at the lantern, opening onto
  // the crack. mesh lookAt aims the object's +Z at the target, so the cone's
  // base is laid onto +Z by the rotation.
  const beamGeo = useMemo(() => {
    const geo = new THREE.ConeGeometry(0.28, 1.2, 14, 1, true)
    geo.translate(0, -0.6, 0)
    geo.rotateX(-Math.PI / 2)
    return geo
  }, [])
  // the shaft: a soft cone of light — alpha fades along its length (bright at
  // the lantern, warm haze at the stone) and dies at grazing view angles, so
  // from the side it reads as thrown light, not a flat painted triangle
  const beamMat = useMemo(() => new THREE.ShaderMaterial({
    uniforms: { uOpacity: { value: 0 } },
    vertexShader: /* glsl */`
      varying float vAlong;
      varying float vEdge;
      void main() {
        vAlong = uv.y;
        vec3 viewNormal = normalize(normalMatrix * normal);
        vEdge = abs(viewNormal.z);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */`
      uniform float uOpacity;
      varying float vAlong;
      varying float vEdge;
      void main() {
        if (uOpacity <= 0.0) discard;
        float along = mix(0.95, 0.22, vAlong);
        float edge = pow(vEdge, 1.7);
        gl_FragColor = vec4(1.0, 0.93, 0.8, max(uOpacity * along * edge, 0.0));
      }
    `,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  }), [])
  useEffect(() => () => beamMat.dispose(), [beamMat])
  // the warm light that pools on the face where the beam lands, over the fracture
  const patchTex = useMemo(() => {
    const size = 128
    const canvas = document.createElement('canvas')
    canvas.width = size
    canvas.height = size
    const g = canvas.getContext('2d')!
    const grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2)
    grad.addColorStop(0, 'rgba(255,214,150,0.5)')
    grad.addColorStop(0.5, 'rgba(226,160,96,0.2)')
    grad.addColorStop(1, 'rgba(226,160,96,0)')
    g.fillStyle = grad
    g.fillRect(0, 0, size, size)
    return new THREE.CanvasTexture(canvas)
  }, [])
  useEffect(() => () => patchTex.dispose(), [patchTex])
  const crackAim = useMemo(() => new THREE.Vector3(0.6, 1.08, STAGE.z + face.rz), [face.rz])
  const patchRef = useRef<THREE.Sprite>(null)

  useFrame(({ clock }) => {
    const dt = Math.min(0.1, clock.getDelta())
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

    // the fracture opens in the stone's face with beat 4: a jagged dark seam
    // with a glowing edge, and the stone leans into it hard enough to read.
    // the fix closes the fracture; the stone straightens as the ring rises.
    const open = ramp(t, 0.42, 0.5)
    const rise = (1 - Math.cos(clamp01((t - 0.56) / 0.16) * Math.PI)) / 2
    const straighten = ramp(t, 0.56, 0.84)
    const crackVis = open * (1 - straighten)
    if (stoneRef.current) {
      stoneRef.current.rotation.z = 0.13 * crackVis
      stoneRef.current.position.y = -0.34 * crackVis
    }
    for (const child of crackDarkRef.current?.children ?? []) {
      const mesh = child as THREE.Mesh
      const mat = mesh.material as THREE.MeshBasicMaterial | undefined
      if (mat) mat.opacity = crackVis
    }
    for (const child of crackGlowRef.current?.children ?? []) {
      const mesh = child as THREE.Mesh
      const mat = mesh.material as THREE.MeshBasicMaterial | undefined
      if (mat) mat.opacity = 0.95 * crackVis
    }

    // the lantern floats in over the fracture at the end of the crack, holds
    // its warm light and beam on the crack through the fix, and is gone
    // before the proof lands
    const lanternIn = ramp(t, 0.46, 0.54)
    const settle = 1 - (1 - lanternIn) ** 2
    const presence = settle * (1 - ramp(t, 0.83, 0.9))
    if (bearerRef.current) {
      bearerRef.current.visible = presence > 0.001
      bearerRef.current.position.set(
        LANTERN_FROM[0] + (BEARER_POS[0] - LANTERN_FROM[0]) * settle,
        LANTERN_FROM[1] + (BEARER_POS[1] - LANTERN_FROM[1]) * settle + Math.sin(t * 46) * 0.055 * presence,
        LANTERN_FROM[2] + (BEARER_POS[2] - LANTERN_FROM[2]) * settle,
      )
    }
    lanternWorld.set(
      (bearerRef.current?.position.x ?? BEARER_POS[0]) + BEARER_LANTERN_OFFSET[0],
      (bearerRef.current?.position.y ?? BEARER_POS[1]) + BEARER_LANTERN_OFFSET[1],
      (bearerRef.current?.position.z ?? BEARER_POS[2]) + BEARER_LANTERN_OFFSET[2],
    )
    if (lampRef.current) {
      lampRef.current.position.copy(lanternWorld)
      lampRef.current.intensity = 4.5 * presence
    }
    if (beamRef.current) {
      // the beam hangs under the bearer's lantern and points at the fracture,
      // so the lit spot rides the crack the whole time
      if (presence > 0.001) {
        beamRef.current.position.copy(lanternWorld)
        beamRef.current.lookAt(crackAim)
        // the cone's own length is 1.2; stretch it along its axis so the base
        // always lands on the fracture, however far the bearer is mid-flight
        beamRef.current.scale.z = Math.max(0.2, beamRef.current.position.distanceTo(crackAim) / 1.2)
      }
      beamMat.uniforms.uOpacity.value = 0.35 * presence
      beamRef.current.visible = presence > 0.001
    }
    const patch = patchRef.current
    if (patch) (patch.material as THREE.SpriteMaterial).opacity = 0.5 * presence

    // the painted rune ring: a flat glowing circle lying around the stone's base,
    // spinning slowly, rising from the base to mid-height so it crosses the tally
    // on its way, fading as it arrives. the stone straightens inside it as it climbs.
    const ring = ramp(t, 0.56, 0.64) * (1 - ramp(t, 0.72, 0.80))
    // the band crosses the tally just before the proof beat and is gone by the
    // count's landing, so the tally reads clean through the count and seal
    const bandY = 0.15 + rise * 1.35
    if (ringRef.current) {
      ringRef.current.visible = ring > 0.001
      const ringMesh = ringRef.current.children[0] as THREE.Mesh
      ;(ringMesh.material as THREE.MeshBasicMaterial).opacity = 0.9 * ring
      ringRef.current.position.y = bandY
      ringMesh.rotation.y += dt * RING_SPIN
    }

    // the painted wax seal is stamped onto the face below the (re-spaced)
    // tally while the count runs: it arrives big and away from the stone and
    // presses in through a quick scale-down 1.4 → 1.0 and a small camera thud
    // as it lands. OPAQUE at all times (the alphaTest cutout carries the
    // shape; no opacity animation, no translucent ghost mid-stamp).
    const sealE = ramp(t, 0.74, 0.82)
    const sealScale = 1 + 0.4 * (1 - sealE)
    if (sealRef.current) {
      sealRef.current.visible = sealE > 0.001
      sealRef.current.scale.setScalar(sealScale)
      sealRef.current.position.z = face.rz + 0.035 + (1 - sealE) * 0.25
    }
    // the thud: a half-sine pulse peaking as the seal lands (sealE ~0.825)
    sealShake.amp = 0.055 * Math.sin(Math.PI * clamp01((sealE - 0.65) / 0.35))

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
      {/* the decoys cast onto the ground but do not receive: the moonlight's
          self-shadow over a 340-unit shadow camera mangled close-up faces into
          a dark D-arch (review item 6) */}
      <mesh geometry={round.geometry} material={decoyMats[0]} position={[-6.5, 0, STAGE.z + 3]} rotation={[0, 0.3, 0]} scale={[roundScale, roundScale, roundScale]} castShadow />
      <mesh geometry={wide.geometry} material={decoyMats[1]} position={[6.2, 0, STAGE.z + 2]} rotation={[0, -0.2, 0]} scale={[wideScale, wideScale, wideScale]} castShadow />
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
        <mesh geometry={stone.geometry} material={stoneMat} scale={[stoneScale, stoneScale, stoneScale]} castShadow />
        {/* the fracture: a jagged seam cut across the face — dark recessed
            ribbons (lifted off pure black so the fissure reads against the
            dying stone) with a thin glowing edge riding inside them */}
        <group ref={crackDarkRef}>
          {CRACK.dark.map((geo, i) => (
            <mesh key={i} geometry={geo} position={[0, 0, face.rz - 0.012]}>
              <meshBasicMaterial color="#2b1d14" transparent opacity={0} depthWrite={false} />
            </mesh>
          ))}
        </group>
        <group ref={crackGlowRef}>
          {CRACK.glow.map((geo, i) => (
            <mesh key={i} geometry={geo} position={[0, 0, face.rz - 0.004]}>
              <meshBasicMaterial color={ASH_RED_RIM} transparent opacity={0} depthWrite={false} />
            </mesh>
          ))}
        </group>
        {/* the carve: name above, the tally (number over word) beneath; each glyph
            is a lit rim under a dark carve, and the flip recolours the number.
            Re-spaced per review: the number grew (0.34 → 0.46), "tests" moved up
            onto the flat panel (0.8 sat on the bottom moulding), and the seal
            dropped onto the base below it */}
        <Text ref={nameRim} font={frakturWoff} fontSize={0.46} anchorX="center" anchorY="middle" position={[face.rx + rimX, 1.7 + rimY, face.rz + rimZ]} color={BONE}>
          ezodf
        </Text>
        <Text font={frakturWoff} fontSize={0.46} anchorX="center" anchorY="middle" position={[face.rx, 1.7, face.rz]} color={CARVE_MAIN}>
          ezodf
        </Text>
        {before !== null && after !== null && (
          <>
            <Text ref={wordRim} font={monoWoff} fontSize={0.17} anchorX="center" anchorY="middle" position={[face.rx + rimX, 0.92 + rimY, face.rz + rimZ]} color={BONE}>
              tests
            </Text>
            <Text font={monoWoff} fontSize={0.17} anchorX="center" anchorY="middle" position={[face.rx, 0.92, face.rz]} color={CARVE_MAIN}>
              tests
            </Text>
            <Text ref={tallyRim} font={monoWoff} fontSize={0.46} anchorX="center" anchorY="middle" position={[face.rx + rimX * 1.6, 1.22 + rimY * 1.6, face.rz + rimZ * 1.6]} color={BONE}>
              {fmt.format(after)}
            </Text>
            <Text ref={tallyMain} font={monoWoff} fontSize={0.46} anchorX="center" anchorY="middle" position={[face.rx, 1.22, face.rz]} color={CARVE_MAIN}>
              {fmt.format(after)}
            </Text>
          </>
        )}
        {/* the painted wax seal (wax-seal.webp), stamped onto the stone's base
            in clear space below "tests"; opaque cutout whose own baked reds
            and highlights carry the read (emissiveMap keeps the gloss visible
            under the lamp) */}
        <group ref={sealRef} position={[0, 0.36, face.rz + 0.035]} visible={false}>
          <mesh>
            <planeGeometry args={[0.5, 0.5]} />
            <meshStandardMaterial map={sealTex} transparent={false} alphaTest={0.35} roughness={0.32} color="#ffffff" emissiveMap={sealTex} emissive="#ffffff" emissiveIntensity={0.28} />
          </mesh>
        </group>
      </group>

      {/* the painted rune ring (rune-ring.webp): a flat glowing circle lying
          around the stone's base, rising base → mid-height and spinning slowly;
          additive so the green paint blooms over the scene */}
      <group ref={ringRef} position={[0, 0.15, STAGE.z]} rotation={[0.12, 0, 0]} visible={false}>
        <mesh>
          <planeGeometry args={[RING_SIZE, RING_SIZE]} />
          <meshBasicMaterial map={runeTex} transparent opacity={0} depthWrite={false} blending={THREE.CustomBlending} blendEquation={THREE.AddEquation} blendSrc={THREE.OneFactor} blendDst={THREE.OneFactor} side={THREE.DoubleSide} />
        </mesh>
      </group>

      {/* the ghost lantern-bearer: floats in beside the stone carrying the
          lantern-mid (its own warm light inside), its beam thrown onto the
          fracture — replaces the floating explainer lantern (beats 4-5) */}
      <group ref={bearerRef} position={BEARER_POS} visible={false}>
        <Ghost scale={BEARER_SCALE} />
      </group>
      {/* the beam hangs under the bearer's lantern and points at the fracture */}
      <mesh ref={beamRef} geometry={beamGeo} position={LANTERN_REST}>
        <primitive object={beamMat} attach="material" />
      </mesh>
      {/* the warm pool of light the beam leaves on the face, over the crack */}
      <sprite ref={patchRef} position={[0.6, 0.98, STAGE.z + face.rz + 0.03]} scale={[1.15, 1.35, 1]}>
        <spriteMaterial map={patchTex} transparent opacity={0} depthWrite={false} blending={THREE.AdditiveBlending} />
      </sprite>
      <pointLight ref={lampRef} color={WARM} distance={9} intensity={0} />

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
