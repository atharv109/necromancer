/**
 * The necropolis world. Art pass: Kenney Graveyard Kit (CC0) GLB headstone
 * variants (one InstancedMesh per variant), cold blue-violet night with soft
 * moonlight shadows, textured ground (Poly Haven, CC0), eye-level camera
 * spline through composed chapter shots, hero props (gate, crypt, pines,
 * lightposts) and camera-facing district billboards. Far graves stay a cheap
 * instanced box. Post: bloom bounded to the verdigris glow, vignette, grain.
 */
import { Suspense, useEffect, useMemo, useRef } from 'react'
import { useFrame, useThree, useLoader } from '@react-three/fiber'
import { Billboard, Preload, Text } from '@react-three/drei'
import { EffectComposer, Bloom, Vignette, Noise } from '@react-three/postprocessing'
import { BlendFunction } from 'postprocessing'
import { TextureLoader } from 'three'
import * as THREE from 'three'
import { buildRegions, farGeometry, hash32, VARIANT_COUNT, type Region, type GraveState } from './headstones'
import { CH5, RISE_TRIGGER } from './chapters'
import { scrollState } from './scroll'
import type { NecroData } from './data'
import { useModelGeometry, GRAVE_TARGET_HEIGHT } from './models'
import labelFontUrl from '@fontsource/unifrakturmaguntia/files/unifrakturmaguntia-latin-400-normal.woff?url'

declare global {
  interface Window {
    __necro?: { instances: number; drawCalls: number; pools: number }
    __necroCam?: { progress: number; cam: [number, number, number] }
    __necroSigns?: { label: string; x: number; z: number }[]
    __necroVisible?: string[]
    __necroRise?: { progress: number; emissive: number; t: number }
    __necroScene?: unknown
  }
}

// Cold blue-violet night palette. Fog and background #0E1218 per the brief.
const C = {
  night: new THREE.Color('#0E1218'),
  moonlight: new THREE.Color('#A9B7E6'),
  hemiSky: new THREE.Color('#26304E'),
  hemiGround: new THREE.Color('#14110E'),
  ambient: new THREE.Color('#1B2233'),
  dead: new THREE.Color('#8d939e'),
  alive: new THREE.Color('#d8d4c6'),
  far: new THREE.Color('#4b505a'),
  verdigris: new THREE.Color('#4F7A6A'),
  bone: new THREE.Color('#E8DFC9'),
}

const ORBIT = 118
const CAPACITY = { full: 24000, sampled: 6000 } as const

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))

type Frame = { name: 'pine' | 'pine-crooked' | 'lightpost-single'; right: number; fwd: number; height: number }
type Pose = {
  at: number
  pos: [number, number, number]
  /** ground point the shot faces; only its x/z direction is used */
  look: [number, number, number]
  /** tan of the pitch: the shot is tilted up so the horizon sits near two-thirds height */
  pitch?: number
  /** foreground props at the frame edges, in the camera's right/forward axes */
  frame?: Frame[]
}

/**
 * Composed shots, one per chapter stop, low (≈1.2 m) and inside the graves.
 * Each shot stands in or beside a district patch so headstones fill the near
 * and middle of the frame. `at` is the scroll progress the pose is reached at.
 */
function poseList(): Pose[] {
  return [
    { at: 0,     pos: [0, 1.3, 164],  look: [0, 0, 50] },                                    // the gate (hero)
    { at: 0.12,  pos: [0, 1.2, 104],  look: [0, 0, -10], frame: [
      { name: 'pine', right: 7.5, fwd: 4, height: 9 },
      { name: 'pine-crooked', right: -8, fwd: 2, height: 8 },
    ] },                                                                                     // down the avenue
    { at: 0.216, pos: [-66.2, 1.2, 78.3], look: [-88.8, 0, 105], frame: [
      { name: 'pine', right: 5.2, fwd: 5, height: 9 },
      { name: 'lightpost-single', right: -4.5, fwd: 6, height: 3.2 },
    ] },                                                                                     // inside the Mausoleum rows (curse)
    { at: 0.315, pos: [0, 1.2, -96.5], look: [0, 0, -131.5], frame: [
      { name: 'pine-crooked', right: -5, fwd: 4.5, height: 8.5 },
    ] },                                                                                     // deeper: the Quarter
    { at: 0.4,   pos: [62.9, 1.3, -62.9], look: [69.4, 0, -82.1], frame: [
      { name: 'lightpost-single', right: 4.2, fwd: 3, height: 3.2 },
      { name: 'lightpost-single', right: -4.2, fwd: 3, height: 3.2 },
    ] },                                                                                     // approach to the crypt
    { at: 0.58,  pos: [26, 14, -148],  look: [0, 0, -102], pitch: -0.25 },                  // the crane (mid-ch5)
    { at: 0.655, pos: [-122.8, 1.2, -34.4], look: [-144.1, 0, -40.4], frame: [
      { name: 'pine', right: 5, fwd: 4, height: 10 },
      { name: 'pine-crooked', right: -6, fwd: 6, height: 9 },
    ] },                                                                                     // the rising, inside the Garden
    { at: 0.735, pos: [62.4, 1.2, -74.4], look: [69.4, 0, -82.1], frame: [
      { name: 'lightpost-single', right: 4.8, fwd: 2.5, height: 3.2 },
      { name: 'lightpost-single', right: -4.8, fwd: 2.5, height: 3.2 },
    ] },                                                                                     // the crypt close-up
    { at: 1,     pos: [-155, 1.2, 10], look: [-178, 0, -55] },                               // out in the west rows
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
  const posCurve = useMemo(
    () => new THREE.CatmullRomCurve3(poses.map((pose) => new THREE.Vector3(...pose.pos)), false, 'catmullrom', 0.4),
    [poses],
  )
  const lookCurve = useMemo(
    () => new THREE.CatmullRomCurve3(poses.map((pose) => new THREE.Vector3(...pose.look)), false, 'catmullrom', 0.4),
    [poses],
  )
  useFrame(() => {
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
    camera.position.copy(posCurve.getPoint(t))
    const target = lookCurve.getPoint(t)
    const reach = Math.hypot(target.x - camera.position.x, target.z - camera.position.z)
    const pitchA = poses[i].pitch ?? PITCH
    const pitchB = poses[i + 1].pitch ?? PITCH
    const pitch = pitchA + (pitchB - pitchA) * local
    camera.lookAt(target.x, camera.position.y + reach * pitch, target.z)
    window.__necroCam = {
      progress: +p.toFixed(4),
      cam: [+camera.position.x.toFixed(1), +camera.position.y.toFixed(1), +camera.position.z.toFixed(1)],
    }
  })
  return null
}

type Grave = Region['graves'][number]

const LOD_SPLIT = 212
const RISE_STAGGER = 3.2
const RISE_DURATION = 1.15

const easeInOut = (v: number) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 2) / 2)

const farBox = farGeometry()

type Pool = { variant: number; state: GraveState; far: boolean; items: Grave[] }

/**
 * Bucket every settled grave by (variant × state × LOD). Near graves draw
 * with their Kenney variant; far graves share one box geometry per state —
 * one draw call per bucket either way.
 */
function splitPools(regions: Region[]): { pools: Pool[]; risen: Grave[] } {
  const buckets = new Map<string, Pool>()
  const pools: Pool[] = []
  const risen: Grave[] = []
  const poolFor = (variant: number, state: GraveState, far: boolean) => {
    const key = `${variant}|${state}|${far ? 'far' : 'near'}`
    let pool = buckets.get(key)
    if (!pool) {
      pool = { variant, state, far, items: [] }
      buckets.set(key, pool)
      pools.push(pool)
    }
    return pool
  }
  for (const region of regions) {
    for (const grave of region.graves) {
      if (grave.state === 'risen') {
        risen.push(grave)
        continue
      }
      // every grave within the LOD split draws its Kenney variant; only the
      // distant silhouette falls back to the cheap box
      const far = Math.hypot(grave.x, grave.z) >= LOD_SPLIT
      poolFor(far ? 0 : grave.variant, grave.state, far).items.push(grave)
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

/** One settled variant pool: instanced, tinted by state, near ones cast shadows. */
function StonePool({ pool, model, dead, alive, index }: {
  pool: Pool
  model: { geometry: THREE.BufferGeometry; height: number }
  dead: THREE.Material
  alive: THREE.Material
  index: number
}) {
  const ref = useRef<THREE.InstancedMesh>(null!)
  const material = pool.far
    ? useMemo(() => new THREE.MeshStandardMaterial({ color: C.far, roughness: 0.95, metalness: 0.02 }), [])
    : pool.state === 'dead' ? dead : alive
  useEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const modelScale = pool.far ? 1 : GRAVE_TARGET_HEIGHT / model.height
    pool.items.forEach((grave, i) => placeGrave(mesh, i, grave, graveScale(grave, modelScale)))
    mesh.instanceMatrix.needsUpdate = true
    mesh.computeBoundingSphere()
  }, [pool, model])
  void index
  return (
    <instancedMesh
      ref={ref}
      args={[geometryOf(pool, model), material, pool.items.length]}
      frustumCulled
      castShadow={!pool.far}
      receiveShadow
    />
  )
}

function geometryOf(pool: Pool, model: { geometry: THREE.BufferGeometry }): THREE.BufferGeometry {
  return pool.far ? farBox : model.geometry
}

type RisenEntry = Grave & { delay: number }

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
    // the headstone silhouette inside the glow
    material.emissiveIntensity = 0.8 + risenFrac * 0.9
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

/** A hero prop: one Kenney model, scaled to a target height. */
function Prop({ name, position, rotationY = 0, height }: { name: string; position: [number, number, number]; rotationY?: number; height: number }) {
  const { geometry, material, height: modelHeight } = useModelGeometry(name)
  const scale = height / modelHeight
  return (
    <mesh
      geometry={geometry}
      material={material}
      position={position}
      rotation={[0, rotationY, 0]}
      scale={[scale, scale, scale]}
      castShadow
      receiveShadow
    />
  )
}

/** The entrance gate: two pillars and the gate leaf across the avenue head. */
function EntranceGate() {
  return (
    <group position={[0, 0, 150]}>
      <Prop name="border-pillar" position={[-3.7, 0, 0]} height={4.4} />
      <Prop name="border-pillar" position={[3.7, 0, 0]} height={4.4} />
      <Prop name="fence-gate" position={[0, 0, 0.2]} height={4.0} />
      <Prop name="pillar-square" position={[-6.1, 0, 0]} height={2.6} />
      <Prop name="pillar-square" position={[6.1, 0, 0]} height={2.6} />
    </group>
  )
}

/** Lantern lightposts along the avenue, alternating sides. */
function Lightposts() {
  const posts = useMemo(() => {
    const list: { position: [number, number, number]; model: 'lightpost-single' | 'lightpost-double'; id: number }[] = []
    const zs = [122, 84, 46, 8, -30, -68, -106, -140]
    zs.forEach((z, i) => {
      list.push({
        id: i,
        position: [i % 2 ? -6.4 : 6.4, 0, z],
        model: i % 3 === 2 ? 'lightpost-double' : 'lightpost-single',
      })
    })
    return list
  }, [])
  return (
    <>
      {posts.map((post) => (
        <Prop key={post.id} name={post.model} position={post.position} height={3.1} />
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
        <Prop key={item.key} name={item.name} position={item.position} rotationY={item.rotationY} height={item.height} />
      ))}
    </>
  )
}

/** Ground: Poly Haven mud-leaves (CC0), tiled; receives the moonlight shadows. */
function Ground() {
  const base = import.meta.env.BASE_URL
  const diff = useLoader(TextureLoader, `${base}models/brown_mud_leaves_01_diff_1k.jpg`)
  const normal = useLoader(TextureLoader, `${base}models/brown_mud_leaves_01_nor_gl_1k.jpg`)
  const material = useMemo(() => {
    ;[diff, normal].forEach((tex) => {
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping
      tex.repeat.set(230, 230)
    })
    diff.colorSpace = THREE.SRGBColorSpace
    return new THREE.MeshStandardMaterial({
      map: diff,
      normalMap: normal,
      normalScale: new THREE.Vector2(0.35, 0.35),
      color: new THREE.Color('#4a4e55'),
      roughness: 1,
      metalness: 0,
    })
  }, [diff, normal])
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

function Moon() {
  const tex = useMemo(() => {
    const canvas = document.createElement('canvas')
    canvas.width = 128
    canvas.height = 128
    const ctx2 = canvas.getContext('2d')
    if (ctx2) {
      const grad = ctx2.createRadialGradient(64, 64, 8, 64, 64, 64)
      grad.addColorStop(0, 'rgba(214,224,242,0.95)')
      grad.addColorStop(0.35, 'rgba(214,224,242,0.35)')
      grad.addColorStop(1, 'rgba(214,224,242,0)')
      ctx2.fillStyle = grad
      ctx2.fillRect(0, 0, 128, 128)
    }
    return new THREE.CanvasTexture(canvas)
  }, [])
  return (
    <sprite position={[-95, 128, -430]} scale={[95, 95, 1]}>
      <spriteMaterial map={tex} transparent depthWrite={false} fog={false} />
    </sprite>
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
    return new THREE.CanvasTexture(canvas)
  }, [])
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.7, 0]}>
      <planeGeometry attach="geometry" args={[760, 760]} />
      <meshBasicMaterial map={tex} transparent depthWrite={false} />
    </mesh>
  )
}

/** District names: billboards that always face the camera, shown while in shot. */
function capsSignsMeasure(): boolean {
  return new URLSearchParams(window.location.search).get('measure') === '1'
}

function DistrictSigns({ regions }: { regions: Region[] }) {
  const camera = useThree((state) => state.camera)
  const refs = useRef<(THREE.Group | null)[]>([])
  const signs = useMemo(
    // the versioneer crypt's name is carried by the ch5 HTML story band — a
    // 3D billboard for it can only ever overlap that text, so it is not drawn
    () => regions.filter((region): region is Region & { label: string } =>
      Boolean(region.label) && region.killer !== 'configparser / versioneer.py'),
    [regions],
  )
  useEffect(() => {
    if (!capsSignsMeasure()) return
    window.__necroSigns = signs.map((region) => {
      const outward = new THREE.Vector2(region.center.x, region.center.y).normalize()
      return {
        label: region.label,
        x: +(region.center.x + outward.x * (region.radius + 10)).toFixed(1),
        z: +(region.center.y + outward.y * (region.radius + 10)).toFixed(1),
      }
    })
  }, [signs])
  useFrame(() => {
    // hidden during the gate/hero shot (the title owns that frame) and while
    // the ch5 story band is pinned center-screen (a billboard at this range
    // would sit on the HTML text); visible only inside the composed range
    const p = scrollState.progress
    const hiddenBand = p < 0.09 || (p > 0.44 && p < 0.79)
    const visible: string[] = []
    signs.forEach((sign, i) => {
      const group = refs.current[i]
      if (!group) return
      const distance = camera.position.distanceTo(group.position)
      const show = !hiddenBand && distance < 95 && distance > 30
      group.visible = show
      if (show) visible.push(sign.label)
    })
    if (capsSignsMeasure()) window.__necroVisible = visible
  })
  return (
    <>
      {signs.map((region, i) => {
        const outward = new THREE.Vector2(region.center.x, region.center.y).normalize()
        const x = region.center.x + outward.x * (region.radius + 10)
        const z = region.center.y + outward.y * (region.radius + 10)
        return (
          <Billboard
            key={region.label}
            follow
            ref={(group) => { refs.current[i] = group as THREE.Group | null }}
            position={[x, 4.4, z]}
          >
            <Text
              font={labelFontUrl}
              fontSize={4.2}
              color={C.bone}
              anchorX="center"
              anchorY="middle"
              material-transparent
              material-opacity={0.88}
            >
              {region.label}
            </Text>
          </Billboard>
        )
      })}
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
      shadow-mapSize={[2048, 2048]}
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
 * Materials are shared clones of the bevel model's colormap material.
 */
function Models({ data, caps, pools, risen, regions, cryptCenter }: {
  data: NecroData
  caps: Caps
  pools: Pool[]
  risen: Grave[]
  regions: Region[]
  cryptCenter: { x: number; z: number }
}) {
  const m0 = useModelGeometry('gravestone-bevel')
  const m1 = useModelGeometry('gravestone-round')
  const m2 = useModelGeometry('gravestone-wide')
  const m3 = useModelGeometry('gravestone-cross')
  const m4 = useModelGeometry('gravestone-decorative')
  const models = [m0, m1, m2, m3, m4]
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
          key={`${pool.variant}|${pool.state}|${pool.far ? 'far' : 'near'}#${i}`}
          pool={pool}
          model={pool.far ? { geometry: farBox, height: 1 } : models[pool.variant]!}
          dead={materials.dead}
          alive={materials.alive}
          index={i}
        />
      ))}
      <RisingStones items={risen} totalRisen={data.broughtBack} models={models} material={materials.risen} />
      <Ground />
      <Avenue />
      <Haze />
      <Moon />
      <EntranceGate />
      <Prop name="crypt-a" position={[cryptCenter.x, 0, cryptCenter.z]} rotationY={0.35} height={3.4} />
      <Pines />
      <Framing />
      <Lightposts />
      <DistrictSigns regions={regions} />
    </>
  )
}

/**
 * The world: textured grounds, avenue, cold moonlight with soft shadows,
 * exponential fog, CC0 props, variant headstone pools, the rising, billboard
 * signs and the composed camera spline. Post — bloom on the verdigris glow,
 * vignette, grain — skips mobile and reduced motion.
 */
export type Caps = { mobile: boolean; reduced: boolean; measure: boolean }

export default function World({ data, caps }: { data: NecroData; caps: Caps }) {
  const scene = useThree((state) => state.scene)
  const stride = caps.mobile && data.total > CAPACITY.sampled ? Math.ceil(data.total / CAPACITY.sampled) : 1
  const regions = useMemo(() => buildRegions({ districts: data.districts, plain: data.plain }, stride), [data.districts, data.plain, stride])
  const cleared = useMemo(() => {
    // push graves off the camera's path: displaced, never removed, so every
    // package still stands in the world (the instance count is checked)
    const path = new THREE.CatmullRomCurve3(POSES.map((pose) => new THREE.Vector3(...pose.pos)), false, 'catmullrom', 0.4).getPoints(400)
    const clearSq = PATH_CLEARANCE * PATH_CLEARANCE
    for (const region of regions) {
      for (const grave of region.graves) {
        let best = Infinity
        let near = path[0]
        for (const point of path) {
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
  const { pools, risen } = useMemo(() => splitPools(cleared), [cleared])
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
      pools: pools.length + 5,
    }
  })
  return (
    <>
      <color attach="background" args={[C.night]} />
      <fogExp2 attach="fog" args={[C.night, 0.0105]} />
      <Suspense>
        <Models data={data} caps={caps} pools={pools} risen={risen} regions={cleared} cryptCenter={cryptCenter} />
      </Suspense>
      <CameraRig />
      {!caps.mobile && !caps.reduced && (
        <EffectComposer multisampling={0}>
          <Bloom mipmapBlur intensity={1.5} luminanceThreshold={0.4} luminanceSmoothing={0.3} />
          <Vignette offset={0.26} darkness={0.72} />
          <Noise opacity={0.055} blendFunction={BlendFunction.OVERLAY} />
        </EffectComposer>
      )}
      <Preload all />
    </>
  )
}
