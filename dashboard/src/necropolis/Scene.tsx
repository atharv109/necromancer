/**
 * The necropolis world. Art pass: Kenney Graveyard Kit (CC0) GLB headstone
 * variants (one InstancedMesh per variant, tinted per grave), a painted
 * gradient sky, procedural moss ground, soft moonlight shadows, eye-level
 * camera spline through composed chapter shots, hero props (gate, crypt,
 * pines, lightposts), low-poly tufts and rocks, and district labels drawn in
 * the DOM above the canvas. Far graves stay a cheap instanced box. Post:
 * bloom bounded to the verdigris glow, light vignette, grain.
 */
import { Suspense, useEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { Preload, useTexture, Detailed } from '@react-three/drei'
import { EffectComposer, Bloom, Vignette, Noise, N8AO, SMAA } from '@react-three/postprocessing'
import { BlendFunction } from 'postprocessing'
import { Perf as R3fPerf } from 'r3f-perf'
import * as THREE from 'three'
import { buildRegions, farGeometry, hash32, VARIANT_COUNT, type Region, type GraveState } from './headstones'
import { isSignedDistrict } from './labels'
import { CH5, EX, RISE_TRIGGER, RISING_SHOT, mapAuthored } from './chapters'
import Explainer, { EXPLAIN_BEATS, EXPLAIN_PULL, sealShake } from './explain'
import { scrollState } from './scroll'
import type { NecroData } from './data'
import { useModelGeometry, GRAVE_TARGET_HEIGHT, type LodTier } from './models'
import Ghost from './Ghost'

declare global {
  interface Window {
    __necro?: { instances: number; drawCalls: number; pools: number }
    __necroCam?: { progress: number; cam: [number, number, number] }
    __necroVisible?: string[]
    __necroRise?: { progress: number; emissive: number; t: number }
    __necroScene?: unknown
  }
}

// Violet night palette, graded toward the painted sky plate (brief 2): the
// fog/background meets the plate's near-black bottom (~#15171F), and the
// moonlight and hemisphere bounce read violet like the painted moon.
const C = {
  night: new THREE.Color('#121320'),
  /** the exp2 fog settles distant ground into this washed violet-grey mist
   * instead of near-black, so the wide shots' flats read as a floor and the
   * band's feet melt into it (the plate's own horizon mist is lighter still) */
  mist: new THREE.Color('#2b2a3d'),
  moonlight: new THREE.Color('#B2B0DC'),
  hemiSky: new THREE.Color('#2A3452'),
  hemiGround: new THREE.Color('#161320'),
  ambient: new THREE.Color('#1C1A30'),
  dead: new THREE.Color('#8d939e'),
  alive: new THREE.Color('#d8d4c6'),
  far: new THREE.Color('#4b505a'),
  verdigris: new THREE.Color('#4F7A6A'),
  bone: new THREE.Color('#E8DFC9'),
}

const ORBIT = 118
/** per-grave tint multiplier target: stone grey drifting toward moss */
const MOSS = new THREE.Color(0.78, 0.9, 0.72)
const CAPACITY = { full: 24000, sampled: 6000 } as const

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))

type Frame = { name: 'pine' | 'pine-crooked' | 'lantern'; right: number; fwd: number; height: number }
type Pose = {
  at: number
  pos: [number, number, number]
  /** ground point the shot faces; only its x/z direction is used */
  look: [number, number, number]
  /** tan of the pitch: the shot is tilted up so the horizon sits near two-thirds height */
  pitch?: number
  /** foreground props at the frame edges, in the camera's right/forward axes */
  frame?: Frame[]
  /**
   * The camera holds still between this pose and the next when both are held,
   * so a shot can stay on screen for a whole chapter instead of only at its stop.
   */
  hold?: boolean
}

/**
 * Composed shots, one per chapter stop, low (≈1.2 m). A district shot stands
 * just outside its patch and faces inward, so the graves fill the middle and
 * foreground; the rising stands inside the Garden's rim and faces outward at
 * the risen graves, which the outer rim holds. `at` is the scroll progress the
 * pose is reached at.
 */
function poseList(): Pose[] {
  return [
    { at: 0,     pos: [0, 1.3, 164],  look: [0, 0, 50], pitch: 0 },                          // the gate (hero): level shot so no corner grazes the headroom; the mirrored half's copy of the moon is erased (art/sky-a.webp), so no twin can enter the frame
    { at: mapAuthored(0.12),  pos: [0, 1.2, 104],  look: [0, 0, -10], frame: [
      { name: 'pine', right: 7.5, fwd: 4, height: 9 },
      { name: 'pine-crooked', right: -8, fwd: 2, height: 8 },
    ] },                                                                                     // down the avenue
    // the ezodf explainer: the camera orbits the stone close-up through the
    // beats, then pulls back only at the chapter's end
    ...EXPLAIN_BEATS.map((beat) => ({
      at: EX.start + (EX.end - EX.start) * beat.at,
      pos: beat.pos,
      look: beat.look,
      pitch: beat.pitch,
    })),
    // the pull-back lands on the stone in the city: pitched down from the
    // horizon so the stone is the subject, the graves around it
    { at: EX.end, pos: EXPLAIN_PULL.pos, look: EXPLAIN_PULL.look, pitch: -0.24 },
    { at: mapAuthored(0.216), pos: [-78.4, 1.2, 92.8], look: [-69.4, 0, 82.1], frame: [
      { name: 'pine', right: 5.2, fwd: 5, height: 9 },
      { name: 'lantern', right: -4.5, fwd: 6, height: 3.2 },
    ] },                                                                                     // the Mausoleum, faced inward (curse)
    // the Quarter, faced inward: held across the whole chapter, no prop in the frame
    { at: mapAuthored(0.27),  pos: [0, 1.2, -118.2], look: [0, 0, -101.5], hold: true },
    { at: mapAuthored(0.315), pos: [0, 1.2, -118.2], look: [0, 0, -101.5], hold: true },
    { at: mapAuthored(0.36),  pos: [0, 1.2, -118.2], look: [0, 0, -101.5], hold: true },
    { at: mapAuthored(0.4),   pos: [62.9, 1.3, -62.9], look: [69.4, 0, -82.1], frame: [
      { name: 'lantern', right: 4.2, fwd: 3, height: 3.2 },
      { name: 'lantern', right: -4.2, fwd: 3, height: 3.2 },
    ] },                                                                                     // approach to the crypt
    { at: mapAuthored(0.58),  pos: [26, 14, -148],  look: [0, 0, -102], pitch: -0.25 },                  // the crane (mid-ch5)
    { at: RISING_SHOT, pos: [-127.7, 1.2, -35.75], look: [-185.5, 0, -51.9] },              // the rising: Garden rim, faced outward
    { at: mapAuthored(0.8),   pos: [62.4, 1.2, -74.4], look: [69.4, 0, -82.1], frame: [
      { name: 'lantern', right: 4.8, fwd: 2.5, height: 3.2 },
      { name: 'lantern', right: -4.8, fwd: 2.5, height: 3.2 },
    ] },                                                                                     // the crypt close-up
    // out in the west rows. One moon centred (the mirrored pair still paints
    // its twin 51° away, and this look puts it past the left frame edge), and
    // the pitch raised enough that the painted moon sits fully inside the
    // frame instead of grazing the top rim
    { at: 1,     pos: [-155, 1.2, 10], look: [-162.2, 0, -58.5], pitch: 0.055 },
  ]
}

const POSES = poseList()
/** tan(9.8°): the default shot tilt; the horizon lands at two-thirds height */
const PITCH = 0.173
/** keep graves this far from the camera's path so the walker is never inside one */
const PATH_CLEARANCE = 2.2

function CameraRig() {
  const { camera } = useThree()
  const poses = POSES
  const heldLook = useMemo(() => new THREE.Vector3(), [])
  const posCurve = useMemo(
    () => new THREE.CatmullRomCurve3(poses.map((pose) => new THREE.Vector3(...pose.pos)), false, 'catmullrom', 0.4),
    [poses],
  )
  const lookCurve = useMemo(
    () => new THREE.CatmullRomCurve3(poses.map((pose) => new THREE.Vector3(...pose.look)), false, 'catmullrom', 0.4),
    [poses],
  )
  useFrame(({ clock }) => {
    if (new URLSearchParams(window.location.search).get('view') === 'explore') {
      camera.position.set(-150, 1.6, 40)
      camera.lookAt(-196, 1, -40)
      return
    }
    const p = clamp01(scrollState.progress)
    const n = poses.length - 1
    // find the pose bracket and remap progress onto the curve parameter
    let i = 0
    while (i < n - 1 && p > poses[i + 1].at) i++
    const span = poses[i + 1].at - poses[i].at
    const local = clamp01((p - poses[i].at) / (span || 1))
    const t = (i + local) / n
    // between two held poses the camera stays put; the spline would drift off them
    const still = poses[i].hold === true && poses[i + 1].hold === true
    if (still) camera.position.set(...poses[i].pos)
    else camera.position.copy(posCurve.getPoint(t))
    const target = still ? heldLook.set(...poses[i].look) : lookCurve.getPoint(t)
    const reach = Math.hypot(target.x - camera.position.x, target.z - camera.position.z)
    const pitchA = poses[i].pitch ?? PITCH
    const pitchB = poses[i + 1].pitch ?? PITCH
    const pitch = pitchA + (pitchB - pitchA) * local
    camera.lookAt(target.x, camera.position.y + reach * pitch, target.z)
    window.__necroCam = {
      progress: +p.toFixed(4),
      cam: [+camera.position.x.toFixed(1), +camera.position.y.toFixed(1), +camera.position.z.toFixed(1)],
    }
    // the seal's stamp thud: a tiny positional jitter while the pulse is live.
    // Applied after the __necroCam readout so captures stay reproducible.
    if (sealShake.amp > 0.0005) {
      const w = clock.elapsedTime * 55
      camera.position.x += sealShake.amp * Math.sin(w * 2.3) * 0.7
      camera.position.y += sealShake.amp * Math.sin(w * 1.9 + 1.4) * 0.5
    }
  })
  return null
}

/** Dev overlay (?stats): live triangle/draw-call count + total GLB bytes. */
function StatsProbe() {
  const enabled = useMemo(() => new URLSearchParams(window.location.search).has('stats'), [])
  const elRef = useRef<HTMLDivElement | null>(null)
  const renderRef = useRef({ triangles: 0, calls: 0 })
  const bytesRef = useRef(-1)
  const frameRef = useRef(0)
  const gl = useThree((state) => state.gl)
  useEffect(() => {
    if (!enabled) return
    const el = document.createElement('div')
    el.id = 'necro-stats'
    el.style.cssText = 'position:fixed;top:10px;left:10px;z-index:50;font:600 12px "JetBrains Mono",monospace;color:#9fe8c4;background:rgba(10,10,18,0.82);padding:6px 9px;border-radius:6px;pointer-events:none;white-space:pre'
    elRef.current = el
    document.body.appendChild(el)
    // gl.info is reset at the start of each render, so anything read inside
    // useFrame sees the reset state; wrap the renderer's own call and sample
    // the counts after the frame has actually been drawn. The post chain
    // (EffectComposer) then draws its fullscreen composite quad over the info
    // as a 1-tri/1-call render, so keep only real scene draws (many calls).
    const renderer = gl as THREE.WebGLRenderer
    const orig = renderer.render.bind(renderer)
    renderer.render = (scene: THREE.Scene, camera: THREE.Camera) => {
      orig(scene, camera)
      const info = renderer.info.render
      if (info.calls > 1) renderRef.current = { triangles: info.triangles, calls: info.calls }
    }
    return () => {
      renderer.render = orig
      el.remove()
      elRef.current = null
    }
  }, [enabled, gl])
  useFrame(() => {
    if (!enabled) return
    frameRef.current++
    if (bytesRef.current < 0 || frameRef.current % 30 === 0) {
      bytesRef.current = performance.getEntriesByType('resource')
        .filter((entry) => entry.name.endsWith('.glb'))
        .reduce((sum, entry) => sum + ((entry as PerformanceResourceTiming).encodedBodySize || (entry as PerformanceResourceTiming).decodedBodySize || (entry as PerformanceResourceTiming).transferSize || 0), 0)
    }
    const render = renderRef.current
    if (elRef.current) {
      elRef.current.textContent = `tris ${render.triangles.toLocaleString()} · calls ${render.calls} · glb ${(bytesRef.current / 1024).toFixed(0)} kB`
    }
    ;(window as { __necroStats?: { triangles: number; calls: number; bytes: number } }).__necroStats = {
      triangles: render.triangles,
      calls: render.calls,
      bytes: bytesRef.current,
    }
  })
  return null
}

/**
 * Perf instrument (?perf=1): every 0.5s publishes renderer reality — fps
 * (self-clocked, for the anti-throttle probe launch), draw calls, triangles,
 * programs and total texture VRAM (sums every material's image sizes at 4
 * bytes/px + 33% mips; every model texture is albedo-only WebP).
 */
export type NecroPerf = { fps: number; calls: number; triangles: number; programs: number; textures: number; texMB: number }
declare global {
  interface Window { __necroPerf?: NecroPerf }
}
function PerfProbe() {
  const enabled = useMemo(() => new URLSearchParams(window.location.search).has('perf'), [])
  const gl = useThree((state) => state.gl)
  const scene = useThree((state) => state.scene)
  const tRef = useRef({ last: performance.now(), frames: 0, since: 0 })
  // gl.info resets at the start of each render; aggregate every render call
  // that belongs to the same useFrame tick (scene + all composer passes)
  const frameRef = useRef(0)
  const accRef = useRef({ frame: -1, triangles: 0, calls: 0 })
  useEffect(() => {
    if (!enabled) return
    const renderer = gl as unknown as THREE.WebGLRenderer
    const orig = renderer.render.bind(renderer)
    renderer.render = (sceneArg: THREE.Scene, cameraArg: THREE.Camera) => {
      orig(sceneArg, cameraArg)
      const info = renderer.info.render
      const acc = accRef.current
      if (acc.frame !== frameRef.current) {
        acc.frame = frameRef.current
        acc.triangles = 0
        acc.calls = 0
      }
      acc.triangles += info.triangles
      acc.calls += info.calls
    }
    return () => {
      renderer.render = orig
    }
  }, [enabled, gl])
  useFrame(() => {
    if (!enabled) return
    // the accumulated render calls of the PREVIOUS tick (all passes of that
    // frame) are what this publish reports
    const previous = { ...accRef.current }
    accRef.current = { frame: frameRef.current, triangles: 0, calls: 0 }
    frameRef.current++
    const t = tRef.current
    const now = performance.now()
    t.frames++
    t.since = now - t.last
    if (t.since < 500) return
    const fps = Math.round((t.frames / t.since) * 1000)
    t.last = now
    t.frames = 0
    // unique textures only: dedupe material->texture pairs across meshes
    const seen = new Set<THREE.Texture>()
    let texMB = 0
    let count = 0
    scene.traverse((child) => {
      const mesh = child as THREE.Mesh
      if (!((mesh as THREE.Mesh).isMesh && mesh.material)) return
      const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material]
      for (const material of materials) {
        const standard = material as THREE.MeshStandardMaterial
        for (const tex of [standard.map, standard.normalMap, standard.roughnessMap, standard.aoMap, standard.emissiveMap]) {
          if (!tex || seen.has(tex)) continue
          seen.add(tex)
          const image = tex.image as { width?: number; height?: number } | undefined
          if (!image?.width || !image?.height) continue
          // 4 bytes/px + ~33% mipmap chain; cube faces none here (no env maps)
          texMB += (image.width * image.height * 4) / 1048576 * 1.33
          count++
        }
      }
    })
    const info = (gl as unknown as THREE.WebGLRenderer).info
    window.__necroPerf = {
      fps,
      calls: previous.calls,
      triangles: previous.triangles,
      programs: info.programs ? info.programs.length : 0,
      textures: count,
      texMB: Math.round(texMB * 10) / 10,
    }
  })
  return null
}

type Grave = Region['graves'][number]

const LOD_SPLIT = 48
/** graves closer than MID_SPLIT to the camera path draw the Meshy mid GLB
 * (~3k tris); mid-range graves draw the far GLB (decimated to ~430-460 tris
 * for the perf brief's 300-500 target); beyond LOD_SPLIT the silhouette falls
 * back to the cheap box. The corridor bands are distance-to-path, so a huge
 * band made EVERY wide shot draw its whole middle tier (~25M extra tris). */
const MID_SPLIT = 12
const RISE_STAGGER = 3.2
const RISE_DURATION = 1.15

const easeInOut = (v: number) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 2) / 2)

const farBox = farGeometry()

type Pool = { variant: number; state: GraveState; far: boolean; tier: Tier; items: Grave[] }
/** tier of the per-instance distance buckets; the tier picks the drawn LOD */
type Tier = 'mid' | 'lo' | 'box'

/**
 * Bucket every settled grave by (variant × state × tier). Distance to the
 * camera path (not to the centre) decides the tier, so a grave draws its
 * near tier only where the walk actually gets close to it. One draw call
 * per bucket either way.
 */
function splitPools(regions: Region[], path: THREE.Vector3[]): { pools: Pool[]; risen: Grave[] } {
  const buckets = new Map<string, Pool>()
  const pools: Pool[] = []
  const risen: Grave[] = []
  const poolFor = (variant: number, state: GraveState, tier: Tier) => {
    const key = `${variant}|${state}|${tier}`
    let pool = buckets.get(key)
    if (!pool) {
      pool = { variant, state, far: tier === 'box', tier, items: [] }
      buckets.set(key, pool)
      pools.push(pool)
    }
    return pool
  }
  const LOD_SPLIT_2 = LOD_SPLIT * LOD_SPLIT
  const tierOf = (grave: Grave): Tier => {
    let best = Infinity
    for (const point of path) {
      const d2 = (grave.x - point.x) ** 2 + (grave.z - point.z) ** 2
      if (d2 < best) best = d2
    }
    if (best < MID_SPLIT * MID_SPLIT) return 'mid'
    if (best < LOD_SPLIT_2) return 'lo'
    return 'box'
  }
  for (const region of regions) {
    for (const grave of region.graves) {
      if (grave.state === 'risen') {
        risen.push(grave)
        continue
      }
      const tier = tierOf(grave)
      poolFor(grave.variant, grave.state, tier).items.push(grave)
    }
  }
  return { pools, risen }
}

const mat4 = new THREE.Matrix4()
const quat = new THREE.Quaternion()
const euler = new THREE.Euler()

function graveScale(grave: Grave, modelScale: number): number {
  return modelScale * (0.82 + hash32('shade', grave.x * 7 + grave.z) * 0.3)
}

function placeGrave(mesh: THREE.InstancedMesh, index: number, grave: Grave, scale: number) {
  quat.setFromEuler(euler.set(grave.tilt * 0.4, grave.spin, grave.tilt * 0.3))
  mat4.makeRotationFromQuaternion(quat)
  mat4.scale(new THREE.Vector3(scale, scale * (0.8 + hash32('shade', grave.z * 3) * 0.36), scale))
  mat4.setPosition(grave.x, 0, grave.z)
  mesh.setMatrixAt(index, mat4)
}

/** the field chunk grid: a pool's bounding sphere spans the whole yard, so
 * three.js would frustum-cull it wholesale — split each pool into cell-sized
 * InstancedMeshes so off-screen chunks actually drop out (review item: culling
 * was doing nothing per instance) */
const CHUNK_CELL = 36

/** One settled variant pool: instanced, tinted by state, chunked by grid cell.
 * Nothing instanced casts shadows (perf brief 3: hero objects only), the
 * ground keeps receiving. */
function StonePool({ pool, model, dead, alive, index }: {
  pool: Pool
  model: { geometry: THREE.BufferGeometry; height: number }
  dead: THREE.Material
  alive: THREE.Material
  index: number
}) {
  const chunks = useMemo(() => {
    const map = new Map<string, Grave[]>()
    for (const grave of pool.items) {
      const key = `${Math.floor(grave.x / CHUNK_CELL)}:${Math.floor(grave.z / CHUNK_CELL)}`
      const list = map.get(key)
      if (list) list.push(grave)
      else map.set(key, [grave])
    }
    return [...map.values()]
  }, [pool])
  const material = pool.far
    ? useMemo(() => new THREE.MeshStandardMaterial({ color: C.far, roughness: 0.95, metalness: 0.02 }), [])
    : pool.state === 'dead' ? dead : alive
  return chunks.map((chunk, ci) => (
    <PoolChunk key={ci} pool={pool} chunk={chunk} model={model} material={material} index={index * 97 + ci} />
  ))
}

function PoolChunk({ pool, chunk, model, material, index }: {
  pool: Pool
  chunk: Grave[]
  model: { geometry: THREE.BufferGeometry; height: number }
  material: THREE.Material
  index: number
}) {
  const ref = useRef<THREE.InstancedMesh>(null!)
  useEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const modelScale = pool.far ? 1 : GRAVE_TARGET_HEIGHT / model.height
    const tint = new THREE.Color()
    chunk.forEach((grave, i) => {
      placeGrave(mesh, i, grave, graveScale(grave, modelScale))
      // stone grey to moss: a per-grave multiplier on the shared material, no photo maps
      const k = hash32('tint', Math.floor(grave.x * 13 + grave.z * 7))
      mesh.setColorAt(i, tint.setRGB(1, 1, 1).lerp(MOSS, k * 0.5))
    })
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
    mesh.instanceMatrix.needsUpdate = true
    mesh.computeBoundingSphere()
  }, [pool, model, chunk])
  void index
  return (
    <instancedMesh
      ref={ref}
      args={[geometryOf(pool, model), material, chunk.length]}
      frustumCulled
      receiveShadow
    />
  )
}

function geometryOf(pool: Pool, model: { geometry: THREE.BufferGeometry }): THREE.BufferGeometry {
  return pool.far ? farBox : model.geometry
}

type RisenEntry = Grave & { delay: number }

/** verdigris mist: brightest at its base, thinning upward and to its edges */
/** max anisotropy on every canvas texture so grazing ground and headstone edges stay sharp */
const crisp = (tex: THREE.CanvasTexture): THREE.CanvasTexture => {
  tex.anisotropy = 16
  return tex
}

function mistTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 128
  const g = canvas.getContext('2d')
  if (g) {
    g.translate(128, 128)
    g.scale(1, 2)
    const grad = g.createRadialGradient(0, 0, 0, 0, 0, 128)
    grad.addColorStop(0, 'rgba(120,226,186,0.9)')
    grad.addColorStop(0.5, 'rgba(79,160,130,0.35)')
    grad.addColorStop(1, 'rgba(79,122,106,0)')
    g.fillStyle = grad
    g.fillRect(-128, -128, 256, 256)
  }
  return crisp(new THREE.CanvasTexture(canvas))
}

/**
 * Low mist lit green between the risen headstones. Cards stand on the ground
 * among the stones and face the rising camera, so the light comes up from the
 * graves rather than from a band in the sky. They fade in through the rise,
 * are additive and do not write depth, so the stones stay in front of them.
 */
function RisingMist({ items }: { items: Grave[] }) {
  const matRef = useRef<THREE.MeshBasicMaterial>(null)
  const rising = POSES.find((pose) => pose.at === RISING_SHOT)
  const tex = useMemo(mistTexture, [])
  useEffect(() => () => tex.dispose(), [tex])
  const cards = useMemo(() => {
    if (!rising || items.length === 0) return []
    const [cx, , cz] = rising.pos
    const step = Math.max(1, Math.floor(items.length / 22))
    return items.filter((_, i) => i % step === 0).slice(0, 22).map((grave, i) => {
      const dx = cx - grave.x
      const dz = cz - grave.z
      return {
        key: i,
        x: grave.x + (hash32('mist', i, 1) - 0.5) * 6,
        z: grave.z + (hash32('mist', i, 2) - 0.5) * 6,
        yaw: Math.atan2(dx, dz),
        width: 12 + hash32('mist', i, 3) * 10,
      }
    })
  }, [items, rising])
  useFrame(() => {
    const k = clamp01((scrollState.progress - RISE_TRIGGER) / (RISING_SHOT - RISE_TRIGGER))
    if (matRef.current) matRef.current.opacity = 0.7 * easeInOut(k)
  })
  return (
    <>
      {cards.map((card) => (
        <mesh key={card.key} position={[card.x, 2.2, card.z]} rotation={[0, card.yaw, 0]} renderOrder={-0.5}>
          <planeGeometry args={[card.width, 4.4]} />
          <meshBasicMaterial ref={card.key === 0 ? matRef : undefined} map={tex} transparent opacity={0} depthWrite={false} blending={THREE.AdditiveBlending} fog={false} />
        </mesh>
      ))}
    </>
  )
}

/**
 * The rising: all brought-back graves in five variant meshes, raised in a
 * fixed hash order with the stagger capped so per-frame matrix updates
 * stay small. Verdigris emissive ramps as the ground gives them up.
 */
function RisingStones({ items, totalRisen, models, material }: {
  items: Grave[]
  totalRisen: number
  models: { geometry: THREE.BufferGeometry; height: number }[]
  material: THREE.MeshStandardMaterial
}) {
  const clock = useRef(0)
  const started = useRef(-1)
  const meshRefs = useRef<(THREE.InstancedMesh | null)[]>([])
  const byVariant = useMemo(() => {
    const groups: RisenEntry[][] = Array.from({ length: VARIANT_COUNT }, () => [])
    const shuffled = items
      .map((grave, i) => ({ grave, order: hash32('risen', i) }))
      .sort((a, b) => a.order - b.order)
    shuffled.forEach((entry, i) => {
      groups[entry.grave.variant]?.push({ ...entry.grave, delay: (i / Math.max(1, totalRisen)) * RISE_STAGGER })
    })
    return groups
  }, [items, totalRisen])
  useEffect(() => {
    byVariant.forEach((group, variant) => {
      const mesh = meshRefs.current[variant]
      const model = models[variant]
      if (!mesh || !model) return
      const modelScale = GRAVE_TARGET_HEIGHT / model.height
      group.forEach((grave, i) => {
        mat4.identity()
        const scale = graveScale(grave, modelScale)
        mat4.scale(new THREE.Vector3(scale, scale * 0.62, scale))
        mat4.setPosition(grave.x, -scale, grave.z)
        mesh.setMatrixAt(i, mat4)
      })
      mesh.instanceMatrix.needsUpdate = true
      mesh.computeBoundingSphere()
    })
  }, [byVariant, models])
  useFrame(() => {
    if (scrollState.progress >= RISE_TRIGGER) {
      // wall time: state.clock.elapsedTime is unreliable under the
      // gsap-driven advance() loop (measured thousands of seconds within
      // moments of load), which froze the rise before it ever ran
      if (started.current < 0) started.current = performance.now()
    } else if (started.current >= 0 && scrollState.progress < CH5.start - 0.05) {
      started.current = -1
      clock.current = 0
      material.emissiveIntensity = 0
    }
    if (started.current < 0) return
    const t = (performance.now() - started.current) / 1000
    if (t < clock.current) return
    clock.current = t
    let touched = 0
    byVariant.forEach((group, variant) => {
      const mesh = meshRefs.current[variant]
      const model = models[variant]
      if (!mesh || !model) return
      const modelScale = GRAVE_TARGET_HEIGHT / model.height
      group.forEach((grave, i) => {
        if (t < grave.delay || t > grave.delay + RISE_DURATION + 0.5) return
        const phase = clamp01((t - grave.delay) / RISE_DURATION)
        const scale = graveScale(grave, modelScale)
        quat.setFromEuler(euler.set(grave.tilt * (1.4 + phase * 2.4) * (1 - phase * 0.9), grave.spin, grave.tilt))
        const grown = scale * (0.62 + easeInOut(phase) * 0.38)
        mat4.compose(new THREE.Vector3(grave.x, -scale * (1 - easeInOut(phase)), grave.z), quat, new THREE.Vector3(scale, grown, scale))
        mesh.setMatrixAt(i, mat4)
        touched++
      })
    })
    if (touched) {
      byVariant.forEach((_, variant) => {
        const mesh = meshRefs.current[variant]
        if (mesh) mesh.instanceMatrix.needsUpdate = true
      })
    }
    const risenFrac = clamp01(t / (RISE_STAGGER + RISE_DURATION))
    // 3.2 blew the stones into flat mint blobs under bloom; ~1.7 keeps
    // the headstone silhouette inside the glow. After the rise completes the
    // glow tapers back: at the crypt close-up range a 1.7 emissive face read
    // as a flat mint patch, and the settled rows read better as dim moss.
    const settled = clamp01((t - (RISE_STAGGER + RISE_DURATION)) / 1.8)
    material.emissiveIntensity = 0.8 + risenFrac * 0.9 - settled * 0.85
    if (window.__necro) {
      window.__necroRise = {
        progress: +scrollState.progress.toFixed(4),
        emissive: +material.emissiveIntensity.toFixed(2),
        t: +t.toFixed(2),
      }
    }
  })
  return (
    <>
      {byVariant.map((group, variant) => {
        const model = models[variant]
        return group.length > 0 && model ? (
          <instancedMesh
            key={variant}
            ref={(mesh) => { meshRefs.current[variant] = mesh }}
            args={[model.geometry, material, group.length]}
            frustumCulled
          />
        ) : null
      })}
    </>
  )
}

/** A hero prop: one model, scaled to a target height. Shadows on: hero only
 * (perf brief 3) — this component is the gate/crypt/hero path; the pines,
 * framing props and lantern posts draw through Propless silhouettes below. */
function Prop({ name, position, rotationY = 0, height, lod = 'full', cast = false }: {
  name: string
  position: [number, number, number]
  rotationY?: number
  height: number
  lod?: LodTier
  cast?: boolean
}) {
  const model = useModelGeometry(name, lod)
  const scale = height / model.height
  return (
    <mesh
      geometry={model.geometry}
      material={model.material}
      position={position}
      rotation={[0, rotationY, 0]}
      scale={[scale, scale, scale]}
      castShadow={cast}
      receiveShadow
    />
  )
}

/** three-tier LOD distances for the hero props (drei Detailed) */
const PROP_LOD_DISTANCES = [0, 60, 150]

/** A hero prop with real distance LOD: full → mid → far (drei <Detailed>). */
function LodProp({ name, position, rotationY = 0, height, distances = PROP_LOD_DISTANCES }: {
  name: string
  position: [number, number, number]
  rotationY?: number
  height: number
  distances?: number[]
}) {
  const full = useModelGeometry(name, 'full')
  const mid = useModelGeometry(name, 'mid')
  const far = useModelGeometry(name, 'far')
  const s = (model: { height: number }) => height / model.height
  return (
    <Detailed distances={distances} position={position} rotation={[0, rotationY, 0]}>
      <mesh geometry={full.geometry} material={full.material} scale={[s(full), s(full), s(full)]} castShadow receiveShadow />
      <mesh geometry={mid.geometry} material={mid.material} scale={[s(mid), s(mid), s(mid)]} castShadow receiveShadow />
      <mesh geometry={far.geometry} material={far.material} scale={[s(far), s(far), s(far)]} />
    </Detailed>
  )
}
/**
 * A hanging Meshy lantern on a dark post — the lamppost read. Near posts carry
 * one of the capped warm point lights; the rest fake the glow with the shared
 * lantern material's emissive.
 */
function LanternPost({ position, rotationY = 0, height = 3.1, lit = false }: {
  position: [number, number, number]
  rotationY?: number
  height?: number
  lit?: boolean
}) {
  const lantern = useModelGeometry('lantern', 'mid')
  const postMat = useMemo(() => new THREE.MeshStandardMaterial({ color: '#241f2e', roughness: 0.85, metalness: 0.3 }), [])
  const scale = 0.5 / lantern.height
  const lampY = height - 0.32
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <mesh position={[0, height / 2, 0]} material={postMat}>
        <cylinderGeometry args={[0.05, 0.075, height, 8]} />
      </mesh>
      <mesh geometry={lantern.geometry} material={lantern.material} position={[0, lampY, 0]} scale={[scale, scale, scale]} />
      {lit && <pointLight position={[0, lampY, 0]} color="#ffb168" intensity={2.4} distance={7} decay={2} />}
    </group>
  )
}

/** The entrance gate: one Meshy gate with distance LOD. */
function EntranceGate() {
  return (
    <group position={[0, 0, 150]}>
      <LodProp name="gate" position={[0, 0, 0]} height={5.2} />
    </group>
  )
}

/** Lantern lightposts along the avenue, alternating sides. */
function Lightposts() {
  const posts = useMemo(() => {
    const list: { position: [number, number, number]; id: number }[] = []
    const zs = [122, 84, 46, 8, -30, -68, -106, -140]
    zs.forEach((z, i) => {
      list.push({ id: i, position: [i % 2 ? -6.4 : 6.4, 0, z] })
    })
    return list
  }, [])
  return (
    <>
      {posts.map((post) => (
        <LanternPost key={post.id} position={post.position} height={3.1} lit={post.id < 4} />
      ))}
    </>
  )
}

/**
 * Lanterns along the empty stretch from the curse shot to the Quarter, one
 * row on each side of the path, so the walk has something to read as it goes.
 */
function PathLanterns() {
  const lanterns = useMemo(() => {
    const from = POSES.find((pose) => pose.at === mapAuthored(0.216))
    const to = POSES.find((pose) => pose.at === mapAuthored(0.315))
    if (!from || !to) return []
    const [x0, , z0] = from.pos
    const [x1, , z1] = to.pos
    const dx = x1 - x0
    const dz = z1 - z0
    const len = Math.hypot(dx, dz) || 1
    // perpendicular to the path, in the ground plane
    const px = -dz / len
    const pz = dx / len
    const list: { key: number; position: [number, number, number] }[] = []
    for (let i = 1; i <= 9; i++) {
      const t = i / 10
      const side = i % 2 ? 1 : -1
      list.push({
        key: i,
        position: [x0 + dx * t + px * 9 * side, 0, z0 + dz * t + pz * 9 * side],
      })
    }
    return list
  }, [])
  return (
    <>
      {lanterns.map((lantern) => (
        <LanternPost key={lantern.key} position={lantern.position} height={3.2} />
      ))}
    </>
  )
}

/** Deterministic pine ring outside the grave field, plus two at the gate. */
function Pines() {
  const pines = useMemo(() => {
    const list: { x: number; z: number; model: 'pine' | 'pine-crooked'; height: number; rotY: number; id: number }[] = []
    for (let i = 0; list.length < 18 && i < 60; i++) {
      const angle = hash32('pines', i, 1) * Math.PI * 2
      const radius = 196 + hash32('pines', i, 2) * 46
      const x = Math.cos(angle) * radius
      const z = Math.sin(angle) * radius
      if (Math.abs(x) < 14) continue
      list.push({
        id: i,
        x, z,
        model: hash32('pines', i, 3) > 0.5 ? 'pine' : 'pine-crooked',
        height: 6.5 + hash32('pines', i, 4) * 4,
        rotY: hash32('pines', i, 5) * Math.PI * 2,
      })
    }
    return list
  }, [])
  return (
    <>
      {pines.map((pine) => (
        <Prop key={pine.id} name={pine.model} position={[pine.x, 0, pine.z]} rotationY={pine.rotY} height={pine.height} />
      ))}
      <Prop name="pine" position={[-9.5, 0, 154]} height={7.5} />
      <Prop name="pine-crooked" position={[9.5, 0, 152]} height={6.2} />
    </>
  )
}

/**
 * Foreground framing: trunks, lightposts and the like placed at the frame
 * edges of each composed shot, in that shot's own right/forward axes so they
 * stay at the same place in the frame as the camera moves through the shot.
 */
function Framing() {
  const items = useMemo(() => POSES.flatMap((pose, pi) => (pose.frame ?? []).map((frame, fi) => {
    const dx = pose.look[0] - pose.pos[0]
    const dz = pose.look[2] - pose.pos[2]
    const len = Math.hypot(dx, dz) || 1
    const fx = dx / len
    const fz = dz / len
    const rx = -fz
    const rz = fx
    return {
      key: `${pi}-${fi}`,
      name: frame.name,
      position: [pose.pos[0] + rx * frame.right + fx * frame.fwd, 0, pose.pos[2] + rz * frame.right + fz * frame.fwd] as [number, number, number],
      height: frame.height,
      rotationY: hash32('frame', pi * 10 + fi) * Math.PI * 2,
    }
  })), [])
  return (
    <>
      {items.map((item) => (
        item.name === 'lantern'
          ? <LanternPost key={item.key} position={item.position} rotationY={item.rotationY} height={item.height} />
          : <Prop key={item.key} name={item.name} position={item.position} rotationY={item.rotationY} height={item.height} />
      ))}
    </>
  )
}

/** Procedural ground: a dark moss-and-earth canvas painted once and tiled, with fine grain. */
function groundTexture(): THREE.CanvasTexture {
  const size = 512
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const g = canvas.getContext('2d')
  if (g) {
    g.fillStyle = '#1d2219'
    g.fillRect(0, 0, size, size)
    // soft moss and earth patches; each is drawn at the tile's wrap offsets so the repeat has no seam
    for (let i = 0; i < 420; i++) {
      const x = hash32('ground', i, 1) * size
      const y = hash32('ground', i, 2) * size
      const r = 14 + hash32('ground', i, 3) * 70
      const moss = hash32('ground', i, 4) > 0.45
      const grad = g.createRadialGradient(0, 0, 0, 0, 0, r)
      grad.addColorStop(0, moss ? 'rgba(51,67,42,0.6)' : 'rgba(61,49,36,0.5)')
      grad.addColorStop(1, 'rgba(0,0,0,0)')
      g.fillStyle = grad
      for (const dx of [-size, 0, size]) {
        for (const dy of [-size, 0, size]) {
          g.save()
          g.translate(x + dx, y + dy)
          g.fillRect(-r, -r, r * 2, r * 2)
          g.restore()
        }
      }
    }
    // fine grain so the ground reads as a surface, not a gradient
    const img = g.getImageData(0, 0, size, size)
    let seed = 7
    for (let i = 0; i < img.data.length; i += 4) {
      seed = (seed * 16807) % 2147483647
      const grain = (seed / 2147483647 - 0.5) * 20
      img.data[i] += grain
      img.data[i + 1] += grain
      img.data[i + 2] += grain * 0.8
    }
    g.putImageData(img, 0, 0)
  }
  const tex = crisp(new THREE.CanvasTexture(canvas))
  tex.colorSpace = THREE.SRGBColorSpace
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping
  tex.repeat.set(230, 230)
  return tex
}

/**
 * Brief 2 — painted parallax layers: the sky plate and the silhouette band
 * replace the procedural dome, its stars and the moon sprite. Both are flat
 * painted strips keyed to alpha in scripts/key-magenta.py, wrapped on
 * cylinders centred on the world: the sky is a 3:1 panorama on two mirrored
 * 180° halves (mirrored-pair junctions meet on identical edge columns, so the
 * not-seamless plate never shows an edge), the silhouettes one mirrored tile
 * stream on a full ring. Both sit beyond the exp2 fog's reach (~150 world
 * units), so fog is off and their bases blend with the fog line by their own
 * baked alpha ramps instead.
 */
const SKY_R = 700
/** the painted moon's column in the plate (~14% from the left) and the
 * bearing the old moon sprite sat at, which the moonlight still matches */
const SKY_MOON_U = 0.143
const SKY_MOON_YAW = Math.atan2(-95, -430)
/** the mirror axes sit on the plate's left edge column (the edge strip is
 * nearly flat blue-grey mist, so the axis is unreadable); both junctions
 * therefore meet on that column, and the second moon lands 51° from the
 * first — a bearing only the rising shot's yaw ever faces */
const SKY_YAW = SKY_MOON_YAW - Math.PI * (1 - SKY_MOON_U)
/** the plate bottom sits this far above the ground: above the fov top of the
 * walk's farthest wall distance, but low enough that the painted moon reads
 * near its old sprite elevation */
const SKY_LIFT = 120
/** synthesized headroom above the plate, in plate pixels: the gate hero's
 * up-look cleared the plate's top rim and read a dark band, so scripts/
 * extend-sky.py grows the wall upward out of the top rows' per-column
 * continuation (the rim line vanishes entirely; the columns converge to one
 * flat night colour only in the headroom's top third) — and beyond the wall's
 * top the covering dome takes over, so no pose can ever see past the plate
 * into the void */
const SKY_EXT = 350
const SKY_H = ((Math.PI * SKY_R) / 2172) * (724 + SKY_EXT)
/** the wall grows upward only, so the painted horizon keeps its world height */
const SKY_CENTER = SKY_LIFT + (SKY_H - (Math.PI * SKY_R) / 3) / 2
/** the headroom's converged top colour (scripts/extend-sky.py prints it);
 * the dome and the flattened junction edges settle into it */
const SKY_NIGHT = '#363350'

function SkyPlates() {
  const maxAniso = useThree((state) => state.gl.capabilities.getMaxAnisotropy())
  const raw = useTexture([
    `${import.meta.env.BASE_URL}art/sky.webp`,    // the moon lives here; it goes to the mirrored half
    `${import.meta.env.BASE_URL}art/sky-a.webp`,  // its copy on the raw half is erased in scripts/extend-sky.py,
  ])                                              // so the wall holds the moon once regardless of pose
  const [plate, alt] = useMemo(() => {
    const [a, b] = raw
    for (const t of [a, b]) {
      t.colorSpace = THREE.SRGBColorSpace
      t.anisotropy = Math.min(16, maxAniso)
      t.wrapS = THREE.RepeatWrapping
    }
    return [a, b]
  }, [raw, maxAniso])
  // the cylinder is seen from inside, which mirrors u: half A carries the
  // pre-mirrored plate so it reads left-to-right (the painted moon lives in
  // this half), half B the moon-erased plate (reads mirrored), and the two
  // junction columns then match. The u wrap needs RepeatWrapping —
  // ClampToEdge would smear the junction columns.
  const flipped = useMemo(() => {
    const tex = plate.clone()
    tex.wrapS = THREE.RepeatWrapping
    tex.repeat.x = -1
    tex.needsUpdate = true
    return tex
  }, [plate])
  const height = SKY_H // a 3:1 plate plus headroom on one half circumference
  return (
    <group position={[0, SKY_CENTER, 0]} rotation={[0, SKY_YAW, 0]}>
      <mesh renderOrder={-1}>
        <cylinderGeometry args={[SKY_R, SKY_R, height, 64, 1, true, 0, Math.PI]} />
        <meshBasicMaterial map={flipped} side={THREE.BackSide} fog={false} />
      </mesh>
      <mesh renderOrder={-1}>
        <cylinderGeometry args={[SKY_R, SKY_R, height, 64, 1, true, Math.PI, Math.PI]} />
        <meshBasicMaterial map={alt} side={THREE.BackSide} fog={false} />
      </mesh>
      {/* the dome: past the wall's top rim the columns have already converged
      to the flat night colour, so the seam is unreadable from any pose */}
      <mesh renderOrder={-1} position={[0, SKY_H / 2, 0]}>
        <sphereGeometry args={[SKY_R, 32, 24, 0, Math.PI * 2, 0, Math.PI / 2]} />
        <meshBasicMaterial color={SKY_NIGHT} side={THREE.BackSide} fog={false} depthWrite={false} />
      </mesh>
    </group>
  )
}

/**
 * The silhouette strip (dead trees, fence, angels, crypt) as one horizon ring:
 * a full cylinder around the 3D field, the strip mirrored end-to-end so the
 * repeats read as alternations rather than copies. Its baked base ramp melts
 * the feet into the fogged ground; the wall's own bottom is buried below.
 */
const BAND_R = 340
const BAND_TILES = 34
const BAND_H = (2 * Math.PI * BAND_R) / BAND_TILES / 3 // the strip is 3:1
function SilhouetteBand() {
  const maxAniso = useThree((state) => state.gl.capabilities.getMaxAnisotropy())
  const strip = useTexture(`${import.meta.env.BASE_URL}art/silhouettes.webp`)
  useMemo(() => {
    strip.colorSpace = THREE.SRGBColorSpace
    strip.anisotropy = Math.min(16, maxAniso)
    strip.wrapS = THREE.MirroredRepeatWrapping
    strip.repeat.x = BAND_TILES
  }, [strip, maxAniso])
  // the baked fade leaves residual alpha in the strip's last rows, and the
  // premultiplied blending keeps it visible: a 1px bright line along the
  // bottom rim, tilted wherever the camera sits off the band's centre. Force
  // the alpha to zero across the rim's bottom 4% in the shader so the melt
  // ends at nothing instead of an edge.
  const material = useMemo(() => {
    const mat = new THREE.MeshBasicMaterial({ map: strip, side: THREE.BackSide, transparent: true, depthWrite: false, fog: false })
    mat.blending = THREE.CustomBlending
    mat.blendEquation = THREE.AddEquation
    mat.blendSrc = THREE.OneFactor
    mat.blendDst = THREE.OneMinusSrcAlphaFactor
    mat.onBeforeCompile = (shader) => {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <alphatest_fragment>',
        '#include <alphatest_fragment>\n\tdiffuseColor.a *= smoothstep(0.0, 0.04, vMapUv.y);',
      )
    }
    return mat
  }, [strip])
  return (
    // positioned so the strip's baked fade-out (16% up from its bottom) ends at the ground line
    <mesh position={[0, BAND_H * 0.34, 0]} material={material}>
      <cylinderGeometry args={[BAND_R, BAND_R, BAND_H, 96, 1, true]} />
    </mesh>
  )
}

function Ground() {
  const material = useMemo(() => new THREE.MeshStandardMaterial({ map: groundTexture(), color: '#d9c7a0', roughness: 1, metalness: 0 }), [])
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} receiveShadow material={material}>
      <planeGeometry attach="geometry" args={[2600, 2600]} />
    </mesh>
  )
}

function Avenue() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, 0]}>
      <planeGeometry attach="geometry" args={[13, 320]} />
      <meshStandardMaterial attach="material" color={C.hemiGround} roughness={1} />
    </mesh>
  )
}

function Haze() {
  const tex = useMemo(() => {
    const canvas = document.createElement('canvas')
    canvas.width = 256
    canvas.height = 256
    const ctx2 = canvas.getContext('2d')
    if (ctx2) {
      const grad = ctx2.createRadialGradient(128, 128, 20, 128, 128, 128)
      grad.addColorStop(0, 'rgba(130,150,185,0.14)')
      grad.addColorStop(1, 'rgba(130,150,185,0)')
      ctx2.fillStyle = grad
      ctx2.fillRect(0, 0, 256, 256)
    }
    return crisp(new THREE.CanvasTexture(canvas))
  }, [])
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.7, 0]}>
      <planeGeometry attach="geometry" args={[760, 760]} />
      <meshBasicMaterial map={tex} transparent depthWrite={false} />
    </mesh>
  )
}

/** Measurement hook: the capture scripts read which district labels are on screen. */
function capsSignsMeasure(): boolean {
  return new URLSearchParams(window.location.search).get('measure') === '1'
}

/**
 * District names as DOM labels above the canvas, placed by projecting each
 * district's anchor every frame. Nothing in the 3D scene can cover them. The
 * spans are rendered by Necropolis in the same order as `signs` below.
 */
function DistrictLabels({ regions, labelsRef }: { regions: Region[]; labelsRef: RefObject<HTMLDivElement | null> }) {
  const camera = useThree((state) => state.camera)
  const size = useThree((state) => state.size)
  // the versioneer crypt's name is carried by the ch5 HTML story band, so it has no label here
  const signs = useMemo(() => regions.filter((region) => isSignedDistrict(region.killer, region.label)), [regions])
  const anchor = useMemo(() => new THREE.Vector3(), [])
  useFrame(() => {
    const nodes = labelsRef.current?.children
    if (!nodes) return
    camera.updateMatrixWorld()
    // hidden during the gate/hero shot (the title owns that frame) and while the
    // ch5 story band is pinned center-screen; visible only inside the composed range
    const p = scrollState.progress
    // authored bands, mapped past the explainer. From the rising on, the pinned story copy (ch5, ch6, ch7) owns the frame, so no district name is drawn over it. The explainer's stage has none either.
    const hiddenBand = p < mapAuthored(0.09) || p > mapAuthored(0.44) || (p >= EX.start - 0.02 && p < EX.end)
    const visible: string[] = []
    signs.forEach((region, i) => {
      const el = nodes[i] as HTMLElement | undefined
      if (!el || !region.label) return
      // the far side of the district from the camera: a camera standing outside
      // the rim would otherwise put the name behind its own lens
      const toCamera = new THREE.Vector2(camera.position.x - region.center.x, camera.position.z - region.center.y)
      const len = toCamera.length()
      const away = len > 1 ? toCamera.multiplyScalar(-1 / len) : new THREE.Vector2(region.center.x, region.center.y).normalize()
      anchor.set(region.center.x + away.x * (region.radius + 10), 4.4, region.center.y + away.y * (region.radius + 10))
      const distance = camera.position.distanceTo(anchor)
      const ndc = anchor.clone().project(camera)
      const onScreen = ndc.z < 1 && Math.abs(ndc.x) < 1 && Math.abs(ndc.y) < 1
      const show = !hiddenBand && distance < 95 && distance > 30 && onScreen
      el.style.visibility = show ? 'visible' : 'hidden'
      el.style.transform = `translate(${((ndc.x + 1) / 2) * size.width}px, ${((1 - ndc.y) / 2) * size.height}px) translate(-50%, -50%)`
      if (show) visible.push(region.label)
    })
    if (capsSignsMeasure()) window.__necroVisible = visible
  })
  return null
}

/** Low-poly grass tufts and rocks: a fixed scatter kept off the avenue. */
const TUFT_COLORS = ['#3b4a2c', '#2f3d26', '#4a5330', '#2a3324']
const ROCK_COLORS = ['#4a4a46', '#3c3d3a', '#55524a']
const tuftGeometry = new THREE.ConeGeometry(0.42, 1.1, 4, 1).translate(0, 0.55, 0)
const rockGeometry = new THREE.IcosahedronGeometry(0.6, 0)

type Scatterer = { x: number; z: number; spin: number; tilt: number; size: number; stretch: number; color: string }

function scatter(salt: string, count: number, size: number, palette: string[]): Scatterer[] {
  const list: Scatterer[] = []
  for (let i = 0; i < count; i++) {
    const angle = hash32(salt, i, 1) * Math.PI * 2
    const radius = 14 + Math.sqrt(hash32(salt, i, 2)) * 220
    const x = Math.cos(angle) * radius
    const z = Math.sin(angle) * radius
    if (Math.abs(x) < 8) continue
    list.push({
      x,
      z,
      spin: hash32(salt, i, 3) * Math.PI * 2,
      tilt: (hash32(salt, i, 4) - 0.5) * 0.4,
      size: size * (0.6 + hash32(salt, i, 5) * 0.8),
      stretch: 0.8 + hash32(salt, i, 6) * 0.5,
      color: palette[Math.floor(hash32(salt, i, 7) * palette.length) % palette.length]!,
    })
  }
  return list
}

function ScatterSet({ items, geometry, lift }: { items: Scatterer[]; geometry: THREE.BufferGeometry; lift: number }) {
  const ref = useRef<THREE.InstancedMesh>(null!)
  const material = useMemo(() => new THREE.MeshStandardMaterial({ color: '#ffffff', flatShading: true, roughness: 1 }), [])
  useEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const position = new THREE.Vector3()
    const scale = new THREE.Vector3()
    const color = new THREE.Color()
    items.forEach((item, i) => {
      quat.setFromEuler(euler.set(item.tilt, item.spin, 0))
      mat4.compose(position.set(item.x, lift, item.z), quat, scale.set(item.size, item.size * item.stretch, item.size))
      mesh.setMatrixAt(i, mat4)
      mesh.setColorAt(i, color.set(item.color))
    })
    mesh.instanceMatrix.needsUpdate = true
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
  }, [items, lift])
  return <instancedMesh ref={ref} args={[geometry, material, items.length]} frustumCulled />
}

function Scatter() {
  const tufts = useMemo(() => scatter('tuft', 900, 0.9, TUFT_COLORS), [])
  const rocks = useMemo(() => scatter('rock', 160, 0.7, ROCK_COLORS), [])
  return (
    <>
      <ScatterSet items={tufts} geometry={tuftGeometry} lift={0} />
      <ScatterSet items={rocks} geometry={rockGeometry} lift={0.2} />
    </>
  )
}

function Moonlight({ shadows }: { shadows: boolean }) {
  return (
    <directionalLight
      position={[-85, 110, -160]}
      intensity={2.4}
      color={C.moonlight}
      castShadow={shadows}
      shadow-mapSize={[1024, 1024]}
      shadow-camera-near={20}
      shadow-camera-far={460}
      shadow-camera-left={-170}
      shadow-camera-right={170}
      shadow-camera-top={170}
      shadow-camera-bottom={-170}
      shadow-bias={-0.0004}
      shadow-normalBias={0.5}
    />
  )
}

/** tinted clones of a model material; tints multiply the colormap */
function tintOf(base: THREE.MeshStandardMaterial, tint: THREE.Color): THREE.MeshStandardMaterial {
  const material = base.clone() as THREE.MeshStandardMaterial
  material.color = tint.clone()
  material.roughness = 0.93
  material.metalness = 0.02
  return material
}

/**
 * Materials are shared clones of each variant's texture material. Graves draw
 * the Meshy mid GLB close-in and the far GLB mid-range (per-instance distance
 * buckets over the camera path); the box tier is silhouette only.
 */
function Models({ data, caps, pools, risen, cryptCenter }: {
  data: NecroData
  caps: Caps
  pools: Pool[]
  risen: Grave[]
  cryptCenter: { x: number; z: number }
}) {
  const m0 = useModelGeometry('headstone-gothic', 'mid')
  const m1 = useModelGeometry('obelisk', 'mid')
  const m2 = useModelGeometry('celtic-cross', 'mid')
  const m3 = useModelGeometry('slab-cracked', 'mid')
  const f0 = useModelGeometry('headstone-gothic', 'far')
  const f1 = useModelGeometry('obelisk', 'far')
  const f2 = useModelGeometry('celtic-cross', 'far')
  const f3 = useModelGeometry('slab-cracked', 'far')
  const models = [m0, m1, m2, m3]
  const farModels = [f0, f1, f2, f3]
  const geometryFor = (pool: Pool) =>
    pool.tier === 'box' ? { geometry: farBox, height: 1 } : (pool.tier === 'mid' ? models : farModels)[pool.variant]!
  const materials = useMemo(() => ({
    dead: tintOf(m0.material, C.dead),
    alive: tintOf(m0.material, C.alive),
    risen: (() => {
      const material = m0.material.clone() as THREE.MeshStandardMaterial
      material.color = new THREE.Color('#88909a')
      material.emissive = C.verdigris.clone()
      material.emissiveIntensity = 0
      material.roughness = 0.8
      return material
    })(),
  }), [m0.material])
  return (
    <>
      <hemisphereLight args={[C.hemiSky, C.hemiGround, 0.38]} />
      <ambientLight intensity={0.22} color={C.ambient} />
      <Moonlight shadows={!caps.mobile} />
      {pools.map((pool, i) => (
        <StonePool
          key={`${pool.variant}|${pool.state}|${pool.tier}#${i}`}
          pool={pool}
          model={geometryFor(pool)}
          dead={materials.dead}
          alive={materials.alive}
          index={i}
        />
      ))}
      <RisingMist items={risen} />
      <RisingStones items={risen} totalRisen={data.broughtBack} models={models} material={materials.risen} />
      <Suspense fallback={null}>
        <SkyPlates />
        <SilhouetteBand />
      </Suspense>
      <Ground />
      <Scatter />
      <Avenue />
      <Haze />
      <EntranceGate />
      <LodProp name="crypt" position={[cryptCenter.x, 0, cryptCenter.z]} rotationY={0.35} height={3.4} />
      <Pines />
      <Framing />
      <Lightposts />
      <PathLanterns />
      {/* the gate greeter: the ghost mascot hovers beside the gate in the hero
          shot — right of the right pillar, fully clear of the title text */}
      <Ghost position={[6.9, 2.0, 149]} scale={1.2} />
    </>
  )
}

/**
 * The world: textured grounds, avenue, cold moonlight with soft shadows,
 * exponential fog, CC0 props, variant headstone pools, the rising, DOM district
 * labels and the composed camera spline. Post — bloom on the verdigris glow,
 * light vignette, grain — skips mobile and reduced motion.
 */
export type Caps = { mobile: boolean; reduced: boolean; measure: boolean; low?: boolean }

export default function World({ data, caps, labelsRef, explainRef }: { data: NecroData; caps: Caps; labelsRef: RefObject<HTMLDivElement | null>; explainRef: RefObject<HTMLDivElement | null> }) {
  const scene = useThree((state) => state.scene)
  const stride = caps.mobile && data.total > CAPACITY.sampled ? Math.ceil(data.total / CAPACITY.sampled) : 1
  const regions = useMemo(() => buildRegions({ districts: data.districts, plain: data.plain }, stride), [data.districts, data.plain, stride])
  const pathPoints = useMemo(
    () => new THREE.CatmullRomCurve3(POSES.map((pose) => new THREE.Vector3(...pose.pos)), false, 'catmullrom', 0.4).getPoints(400),
    [],
  )
  const cleared = useMemo(() => {
    // push graves off the camera's path: displaced, never removed, so every
    // package still stands in the world (the instance count is checked)
    const clearSq = PATH_CLEARANCE * PATH_CLEARANCE
    for (const region of regions) {
      for (const grave of region.graves) {
        let best = Infinity
        let near = pathPoints[0]
        for (const point of pathPoints) {
          const d2 = (grave.x - point.x) ** 2 + (grave.z - point.z) ** 2
          if (d2 < best) { best = d2; near = point }
        }
        if (best < clearSq && best > 1e-6) {
          const d = Math.sqrt(best)
          grave.x = near.x + ((grave.x - near.x) / d) * PATH_CLEARANCE
          grave.z = near.z + ((grave.z - near.z) / d) * PATH_CLEARANCE
        }
      }
    }
    // carve a clearing for the versioneer crypt hero prop
    const crypt = regions.find((region) => region.killer === 'configparser / versioneer.py')
    if (!crypt) return regions
    for (const grave of crypt.graves) {
      const dx = grave.x - crypt.center.x
      const dz = grave.z - crypt.center.y
      const dist = Math.hypot(dx, dz)
      if (dist < 4.4 && dist > 0.001) {
        const push = (4.4 - dist) / dist
        grave.x += dx * push
        grave.z += dz * push
      }
    }
    return regions
  }, [regions])
  const { pools, risen } = useMemo(() => splitPools(cleared, pathPoints), [cleared, pathPoints])
  const crypt = data.districts.find((district) => district.killer === 'configparser / versioneer.py')
  const cryptCenter = useMemo(() => {
    if (crypt) {
      const i = data.districts.indexOf(crypt)
      const angle = (i / Math.max(1, data.districts.length)) * Math.PI * 2 - Math.PI / 2
      return { x: Math.cos(angle) * ORBIT, z: Math.sin(angle) * ORBIT * 0.86 }
    }
    return { x: 0, z: -118 }
  }, [crypt, data.districts])
  useFrame(() => {
    if (!caps.measure) return
    if (scene && !window.__necroScene) window.__necroScene = scene
    window.__necro = {
      instances: pools.reduce((n2, p) => n2 + p.items.length, 0) + risen.length,
      drawCalls: 1,
      pools: pools.length + VARIANT_COUNT,
    }
  })
  return (
    <>
      <color attach="background" args={[C.night]} />
      <fogExp2 attach="fog" args={[C.mist, 0.0095]} />
      <Suspense>
        <Models data={data} caps={caps} pools={pools} risen={risen} cryptCenter={cryptCenter} />
      </Suspense>
      <Suspense>
        <Explainer labelsRef={explainRef} ezodf={data.ezodf} />
      </Suspense>
      <CameraRig />
      <StatsProbe />
      <PerfProbe />
      {new URLSearchParams(window.location.search).has('perf') && <R3fPerf position="top-right" />}
      <DistrictLabels regions={cleared} labelsRef={labelsRef} />
      {!caps.mobile && !caps.reduced && (
        <EffectComposer multisampling={0}>
          {/* MSAA costs 2-8 samples per composer surface pixel on integrated
              GPUs; SMAA does the smoothing in one cheap pass instead. N8AO
              steps off entirely on the low perf tier. Shader warning X3595
              ("gradient instruction inside a loop") is emitted by N8AO 2.1.0's
              depth-normal prepass (latest release, 2026-11); it is a one-time
              compile warning, not an error — the low tier dodges it entirely.
              Re-check on any n8ao upgrade. */}
          <SMAA />
          {!caps.low && <N8AO halfRes aoRadius={3} intensity={0.75} />}
          <Bloom mipmapBlur resolutionScale={0.5} intensity={1.5} luminanceThreshold={0.4} luminanceSmoothing={0.3} />
          <Vignette offset={0.26} darkness={0.6} />
          <Noise opacity={0.055} blendFunction={BlendFunction.OVERLAY} />
        </EffectComposer>
      )}
      <Preload all />
    </>
  )
}
