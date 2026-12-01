import { useEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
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
 * face; captions stay DOM spans projected from the anchors below.
 */

const STAGE = { x: 0, z: 214 }
/** the ground point the beat shots face; the stone stands here */
const BEAT_LOOK: [number, number, number] = [0, 0, STAGE.z]
/** the wide pull-back at the end */
export const EXPLAIN_PULL = { pos: [0, 24, 292] as [number, number, number], look: [0, 0, 200] as [number, number, number] }

/**
 * Close-up poses for the six beats, in the explainer's local clock. Each `at`
 * sits at its beat's mid-point, so the camera drifts through every beat and
 * orbits between them; Scene maps `at` onto the chapter's scroll span. `pitch`
 * aims each shot at the stone: the rig tilts the camera to
 * `cam.y + reach * pitch` over the pose's ground reach.
 */
type BeatPose = { at: number; pos: [number, number, number]; look: [number, number, number]; pitch: number }
export const EXPLAIN_BEATS: BeatPose[] = [
  { at: 0.02, pos: [-2.0, 1.75, 222.0], look: BEAT_LOOK, pitch: 0.004 },  // settle in, face on
  { at: 0.08, pos: [-1.7, 1.7, 221.4], look: BEAT_LOOK, pitch: 0.009 },   // beat 1: the tally, carved
  { at: 0.21, pos: [2.2, 2.0, 220.9], look: BEAT_LOOK, pitch: -0.024 },   // beat 2: the fog rolls past
  { at: 0.35, pos: [0, 2.05, 222.6], look: BEAT_LOOK, pitch: -0.033 },    // beat 3: wider, both decoys in frame
  { at: 0.49, pos: [-2.2, 1.55, 221.3], look: BEAT_LOOK, pitch: 0.016 },  // beat 4: the crack
  { at: 0.65, pos: [2.2, 1.4, 221.0], look: BEAT_LOOK, pitch: 0.065 },    // beat 5: low, ring and stone together
  { at: 0.81, pos: [-1.1, 1.8, 221.1], look: BEAT_LOOK, pitch: -0.018 },  // beat 6: the tally counts back
  { at: 0.88, pos: [-0.8, 1.9, 221.6], look: BEAT_LOOK, pitch: -0.022 },  // hold a beat
  // the pull-back: one gentle rise between the last beat and the wide pull,
  // so the spline's tangent at the end of the beats is not the pull's 60-unit jump
  { at: 0.945, pos: [0, 8, 230], look: BEAT_LOOK, pitch: -0.375 },        // rise off the stage
]

type Anchor = 'stone' | 'fog' | 'decoy' | 'crack' | 'ring' | 'wide'

/**
 * Labels in DOM order; Necropolis renders them in this order and Explainer
 * matches them by index. `from`/`to` are beat bounds on the local clock.
 * The tally is carved into the stone, so it has no caption here.
 */
export const EXPLAIN_LABELS: { id: string; text: string; from: number; to: number; anchor: Anchor }[] = [
  { id: 'alive', text: 'worked for years.', from: 0.02, to: 0.14, anchor: 'stone' },
  { id: 'fog', text: 'Python 3.8 to 3.13.', from: 0.14, to: 0.28, anchor: 'fog' },
  { id: 'dead', text: 'the others went dark.', from: 0.28, to: 0.42, anchor: 'decoy' },
  { id: 'crack', text: 'imports lxml, never declares it.', from: 0.42, to: 0.56, anchor: 'crack' },
  { id: 'fix', text: 'one small, known fix.', from: 0.56, to: 0.74, anchor: 'ring' },
  { id: 'proof', text: 'its own tests. unchanged.', from: 0.74, to: 0.88, anchor: 'stone' },
  { id: 'pull', text: 'raised on Python 3.13.', from: 0.9, to: 1, anchor: 'wide' },
]

const ANCHORS: Record<Anchor, [number, number, number]> = {
  stone: [STAGE.x, 4.1, STAGE.z],
  fog: [STAGE.x, 5.2, STAGE.z - 16],
  decoy: [-6.5, 2.6, STAGE.z + 3],
  crack: [0.3, 1.9, STAGE.z + 0.6],
  ring: [0, 0.4, STAGE.z + 3.6],
  wide: [0, 8, STAGE.z],
}

const VERDIGRIS = new THREE.Color('#4F7A6A')
const BLACK = new THREE.Color('#000000')
const BONE = new THREE.Color('#E8DFC9')
/* the flip's colours: the oxblood death red dusted toward the palette's ash,
   the glyph red enough to read on dark stone at close range */
const CARVE_MAIN = '#121613'
const ASH_RED_MAIN = '#9C4432'
const ASH_RED_RIM = '#C97F5E'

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

/** one ghost glyph: a removed import name, painted once and carried in the fog */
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
  g.fillStyle = 'rgba(198,226,210,0.72)'
  g.textBaseline = 'middle'
  g.fillText(name, 24, height / 2)
  return { tex: new THREE.CanvasTexture(canvas), width: w / height }
}

type Puff = { spawn: number; dur: number; x: number; y: number; z: number; w: number; h: number; phase: number }
type Ghost = { name: string; spawn: number; dur: number; x: number; y: number; z: number; w: number; h: number; phase: number }

/** the fog's life on the beat clock: it rises with beat 2 and is gone by beat 3 (t = 0.28) */
const FOG_WINDOW = { start: 0.1, end: 0.28 } as const

/**
 * The stage: the ezodf stone with its decoys beside it, the name and the test
 * tally carved into the stone face, a rolling fog of low particles with the
 * removed import names ghosting inside it, a rune ring and a lantern. The
 * ezodf row supplies the carved numbers; without it the stone carries only
 * the name.
 */
export default function Explainer({ labelsRef, ezodf }: { labelsRef: RefObject<HTMLDivElement | null>; ezodf?: FeaturedRow }) {
  const camera = useThree((state) => state.camera)
  const size = useThree((state) => state.size)
  const stone = useModelGeometry('gravestone-bevel')
  const round = useModelGeometry('gravestone-round')
  const wide = useModelGeometry('gravestone-wide')
  const stoneMat = useMemo(() => (stone.material as THREE.MeshStandardMaterial).clone(), [stone.material])
  const decoyMats = useMemo(
    () => [round.material, wide.material].map((m) => (m as THREE.MeshStandardMaterial).clone()),
    [round.material, wide.material],
  )
  const decoyBase = useMemo(() => decoyMats.map((m) => m.color.clone()), [decoyMats])
  const anchor = useMemo(() => new THREE.Vector3(), [])
  const stoneScale = 3.0 / stone.height
  const roundScale = 2.2 / round.height
  const wideScale = 2.0 / wide.height

  // ── the carve ────────────────────────────────────────────────────────────
  // the stone face, placed from the model's own bounding box so the text sits
  // just proud of the surface wherever the model happens to carry it
  const face = useMemo(() => {
    const box = stone.geometry.boundingBox!
    const cx = ((box.min.x + box.max.x) / 2) * stoneScale
    const z = STAGE.z + box.max.z * stoneScale + 0.02
    return { cx, z }
  }, [stone.geometry, stoneScale])
  // the lit rim sits a half stroke down-and-across of the dark glyph, a
  // whisker closer to the lens: light from above catches the carve's lower edge
  const rimX = 0.012
  const rimY = -0.012
  const rimZ = 0.006
  // the tally is the row's test counts (beat 1 shows it whole, beat 3 reads 0,
  // beat 6 counts it back); no row, no tally. The number carries the flip and
  // the count; the word "tests" stays carved beneath it.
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

  // ── the fog ──────────────────────────────────────────────────────────────
  const puffTex = useMemo(puffTexture, [])
  const ghosts = useMemo<Ghost[]>(() => {
    const rand = mulberry32(9)
    return FOG_GHOSTS.map((name, i) => ({
      name,
      spawn: 0.115 + rand() * 0.075,
      dur: 0.075,
      x: (rand() - 0.5) * 22,
      y: 0.9 + rand() * 1.6,
      z: STAGE.z - 12 - rand() * 6 - i * 2,
      w: 4.2 + rand() * 2.2,
      h: 1.3 + rand() * 0.5,
      phase: rand() * Math.PI * 2,
    }))
  }, [])
  const ghostAtlas = useMemo(() => ghosts.map((ghost) => ghostTexture(ghost.name)), [ghosts])
  // capped on-screen width, so SafeConfigParser stays inside the stage
  const ghostWidths = useMemo(
    () => ghosts.map((ghost, i) => Math.min(7.2, ghost.h * ghostAtlas[i].width)),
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
        y: 0.35 + rand() * 2.4,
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
    ghostAtlas.forEach(({ tex }) => tex.dispose())
  }, [puffTex, ghostAtlas])

  const crackRef = useRef<THREE.Mesh>(null)
  const ringRef = useRef<THREE.Mesh>(null)
  const sealRef = useRef<THREE.Mesh>(null)
  const lampRef = useRef<THREE.PointLight>(null)

  useFrame(() => {
    const p = scrollState.progress
    const t = clamp01((p - EX.start) / (EX.end - EX.start))

    // ALIVE → DARK. Beat 1: the stone and the decoys glow softly in verdigris.
    // As the fog passes, the decoys' glow dies one by one, then ezodf's own.
    const alive = ramp(t, 0, 0.05)
    const fogFading = 1 - ramp(t, 0.24, 0.28)
    const dieA = ramp(t, 0.22, 0.275)
    const dieB = ramp(t, 0.245, 0.3)
    const dieStone = ramp(t, 0.285, 0.36)
    decoyMats.forEach((m, i) => {
      const die = i === 0 ? dieA : dieB
      m.emissive.copy(VERDIGRIS).multiplyScalar(0.8 * alive * (1 - die))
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
      material.opacity = 0.3 * fogOn * Math.sin(age * Math.PI)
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
      sprite.position.set(ghost.x + sway, ghost.y + age * 1.2, ghost.z + age * (STAGE.z - 2 - ghost.z))
      material.opacity = 0.45 * fogOn * Math.sin(age * Math.PI)
    })

    // the carved tally: whole before the flip, "0" in ash red through the
    // dark, counting 0 → whole again over the proof beat
    if (tallyMain.current && tallyRim.current && before !== null && after !== null) {
      const k = ramp(t, 0.755, 0.875)
      const flipped = t >= 0.28
      const text = !flipped || t >= 0.875
        ? fmt.format(after)
        : fmt.format(Math.round(before + (after - before) * k))
      if (tallyMain.current.text !== text) {
        tallyMain.current.text = text
        tallyRim.current.text = text
      }
      const red = flipped && t < 0.755
      tallyMain.current.color = red ? ASH_RED_MAIN : CARVE_MAIN
      // the rim carries the read: bone while the stone is alive, red through
      // the dark, easing back to bone as the count lands
      rimColor.set(ASH_RED_RIM).lerp(BONE, flipped ? k : 1)
      tallyRim.current.color = `#${rimColor.getHexString()}`
      ;(tallyRim.current.material as THREE.Material).opacity = red ? 0.55 : 0.28
    }

    // the crack opens in the stone's face once the import is read
    const crack = ramp(t, 0.42, 0.5)
    if (crackRef.current) crackRef.current.scale.y = Math.max(0.001, crack)

    // the rune ring and lantern come up for the fix, and go out when the proof lands
    const ring = ramp(t, 0.56, 0.64) * (1 - ramp(t, 0.86, 0.96))
    if (ringRef.current) (ringRef.current.material as THREE.MeshBasicMaterial).opacity = 0.6 * ring
    if (lampRef.current) lampRef.current.intensity = 3.5 * ring

    // the seal goes on the stone once the tests run unchanged
    const seal = ramp(t, 0.74, 0.82)
    if (sealRef.current) (sealRef.current.material as THREE.MeshBasicMaterial).opacity = 0.9 * seal

    // the stone glows while it lives, dies as the fog passes over it, and
    // warms back up as the count lands and the seal goes on
    const countGlow = before !== null && after !== null ? ramp(t, 0.755, 0.875) : 0
    stoneMat.emissive
      .copy(VERDIGRIS)
      .multiplyScalar(0.95 * alive * (1 - dieStone) + 0.45 * countGlow + 0.25 * seal)

    // labels: one DOM span per beat, projected from its anchor each frame
    const nodes = labelsRef.current?.children
    if (!nodes) return
    camera.updateMatrixWorld()
    EXPLAIN_LABELS.forEach((label, i) => {
      const el = nodes[i] as HTMLElement | undefined
      if (!el) return
      const fade = Math.min(ramp(t, label.from, label.from + 0.02), 1 - ramp(t, label.to - 0.02, label.to))
      const [ax, ay, az] = ANCHORS[label.anchor]
      anchor.set(ax, ay, az)
      const ndc = anchor.clone().project(camera)
      const onScreen = ndc.z < 1 && Math.abs(ndc.x) < 1 && Math.abs(ndc.y) < 1
      const empty = el.dataset.empty === 'true'
      const show = !empty && fade > 0 && onScreen
      el.style.visibility = show ? 'visible' : 'hidden'
      el.style.opacity = String(show ? fade : 0)
      el.style.transform = `translate(${((ndc.x + 1) / 2) * size.width}px, ${((1 - ndc.y) / 2) * size.height}px) translate(-50%, -50%)`
    })
  })

  return (
    <group>
      <mesh geometry={stone.geometry} material={stoneMat} position={[STAGE.x, 0, STAGE.z]} scale={[stoneScale, stoneScale, stoneScale]} castShadow receiveShadow />
      <mesh geometry={round.geometry} material={decoyMats[0]} position={[-6.5, 0, STAGE.z + 3]} rotation={[0, 0.3, 0]} scale={[roundScale, roundScale, roundScale]} castShadow receiveShadow />
      <mesh geometry={wide.geometry} material={decoyMats[1]} position={[6.2, 0, STAGE.z + 2]} rotation={[0, -0.2, 0]} scale={[wideScale, wideScale, wideScale]} castShadow receiveShadow />
      {/* the carve: name above, the tally (number over word) beneath; each glyph
          is a lit rim under a dark carve, and the flip recolours the number */}
      <Text ref={nameRim} font={frakturWoff} fontSize={0.62} anchorX="center" anchorY="middle" position={[face.cx + rimX, 2.02 + rimY, face.z + rimZ]} color={BONE}>
        ezodf
      </Text>
      <Text font={frakturWoff} fontSize={0.62} anchorX="center" anchorY="middle" position={[face.cx, 2.02, face.z]} color={CARVE_MAIN}>
        ezodf
      </Text>
      {before !== null && after !== null && (
        <>
          <Text ref={wordRim} font={monoWoff} fontSize={0.24} anchorX="center" anchorY="middle" position={[face.cx + rimX, 0.98 + rimY, face.z + rimZ]} color={BONE}>
            tests
          </Text>
          <Text font={monoWoff} fontSize={0.24} anchorX="center" anchorY="middle" position={[face.cx, 0.98, face.z]} color={CARVE_MAIN}>
            tests
          </Text>
          <Text ref={tallyRim} font={monoWoff} fontSize={0.44} anchorX="center" anchorY="middle" position={[face.cx + rimX * 1.6, 1.42 + rimY * 1.6, face.z + rimZ * 1.6]} color={BONE}>
            {fmt.format(after)}
          </Text>
          <Text ref={tallyMain} font={monoWoff} fontSize={0.44} anchorX="center" anchorY="middle" position={[face.cx, 1.42, face.z]} color={CARVE_MAIN}>
            {fmt.format(after)}
          </Text>
        </>
      )}
      <mesh ref={crackRef} position={[0.3, 1.9, STAGE.z + 0.6]} scale={[1, 0.001, 1]}>
        <boxGeometry args={[0.08, 1.7, 0.05]} />
        <meshBasicMaterial color="#0a0d0c" />
      </mesh>
      <mesh ref={sealRef} position={[0, 2.0, STAGE.z + 0.7]} rotation={[0, 0, 0]}>
        <torusGeometry args={[0.8, 0.05, 8, 40]} />
        <meshBasicMaterial color="#7fb8a0" transparent opacity={0} depthWrite={false} />
      </mesh>
      <mesh ref={ringRef} position={[0, 0.06, STAGE.z]} rotation={[-Math.PI / 2, 0, 0]}>
        <torusGeometry args={[3.4, 0.04, 6, 64]} />
        <meshBasicMaterial color="#7fb8a0" transparent opacity={0} depthWrite={false} />
      </mesh>
      <pointLight ref={lampRef} position={[0, 3.6, STAGE.z + 4]} color="#7fb8a0" distance={16} intensity={0} />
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
