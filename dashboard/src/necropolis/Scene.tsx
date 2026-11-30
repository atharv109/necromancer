import { useEffect, useMemo, useRef } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { Preload, Text } from '@react-three/drei'
import { EffectComposer, Bloom, Vignette, Noise } from '@react-three/postprocessing'
import { BlendFunction } from 'postprocessing'
import * as THREE from 'three'
import { buildRegions, slabGeometry, farGeometry, hash32, type Region, type GraveState } from './headstones'
import { BOUNDS, CH5, RISE_TRIGGER } from './chapters'
import { scrollState } from './scroll'
import type { NecroData } from './data'
import labelFontUrl from '@fontsource/unifrakturmaguntia/files/unifrakturmaguntia-latin-400-normal.woff?url'

declare global {
  interface Window {
    __necro?: { instances: number; drawCalls: number; pools: number }
  }
}

// Palette, resolved from the phase-1 CSS variables (no new colours).
const C = {
  ink: new THREE.Color('#0E0C0B'),
  soot: new THREE.Color('#1A1714'),
  bone: new THREE.Color('#E8DFC9'),
  ash: new THREE.Color('#8C8273'),
  verdigris: new THREE.Color('#4F7A6A'),
  brass: new THREE.Color('#B08D57'),
}

const ORBIT = 118
const CAPACITY = { full: 24000, sampled: 6000 } as const

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))

function bandLookup(progress: number): { band: number; u: number } {
  const bands = BOUNDS.length - 1
  const clamped = Math.min(0.9999, Math.max(0, progress))
  let band = 0
  while (band < bands - 1 && clamped >= BOUNDS[band + 1]) band++
  const start = BOUNDS[band]
  const u = (clamped - start) / (BOUNDS[band + 1] - start)
  return { band, u }
}

/** One pose per chapter boundary plus a mid-ch5 crane pose (index 5). */
function poseList(cryptCenter: { x: number; z: number }) {
  return [
    { at: 0, pos: [0, 62, 330], look: [0, 10, -30] },
    { at: null, pos: [0, 15, 150], look: [0, 2, 60] },
    { at: null, pos: [-78, 12, 38], look: [-40, 3, -70] },
    { at: null, pos: [66, 11, -30], look: [10, 3, -90] },
    { at: null, pos: [18, 11, -128], look: [0, 6, -170] },
    { at: null, pos: [0, 46, -185], look: [0, 6, -60] },
    { at: null, pos: [30, 9, -62], look: [cryptCenter.x, 3.5, cryptCenter.z] },
    { at: null, pos: [62, 17, 24], look: [cryptCenter.x, 4.5, cryptCenter.z] },
    { at: null, pos: [0, 21, 96], look: [cryptCenter.x, 4.5, cryptCenter.z] },
  ]
}

function CameraRig({ crypt }: { crypt: { x: number; z: number } }) {
  const { camera } = useThree()
  const poses = useMemo(() => poseList(crypt), [crypt.x, crypt.z])
  const posCurve = useMemo(
    () => new THREE.CatmullRomCurve3(poses.map((pose) => new THREE.Vector3(...pose.pos)), false, 'catmullrom', 0.4),
    [poses],
  )
  const lookCurve = useMemo(() => new THREE.CatmullRomCurve3(poses.map((pose) => new THREE.Vector3(...pose.look)), false, 'catmullrom', 0.4), [poses])
  useFrame(() => {
    const { band, u } = bandLookup(scrollState.progress)
    const n = poses.length - 1
    const t = (band + clamp01(u)) / n
    camera.position.copy(posCurve.getPoint(t))
    camera.lookAt(lookCurve.getPoint(t))
  })
  return null
}


type Grave = Region['graves'][number]

const LOD_SPLIT = 212
const RISE_HEIGHT = 2.7
const RISE_STAGGER = 3.2
const RISE_DURATION = 1.15

const easeInOut = (v: number) => (v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 2) / 2)

function splitBuckets(regions: Region[]): {
  pools: { key: string; detailed: boolean; state: GraveState; items: Grave[] }[]
  risen: (RisenEntryRaw & { bucketKey: string })[]
} {
  const pools: { key: string; detailed: boolean; state: GraveState; items: Grave[] }[] = []
  const risen: (RisenEntryRaw & { bucketKey: string })[] = []
  for (const region of regions) {
    for (const state of ['dead', 'alive', 'risen'] as GraveState[]) {
      const all = region.graves.filter((grave) => grave.state === state)
      if (state === 'risen') {
        all.forEach((item) => risen.push({ ...item, bucketKey: region.label ?? 'plain' }))
        continue
      }
      if (!all.length) continue
      const groups = region.detailed
        ? { near: all, far: [] as Grave[] }
        : {
            near: all.filter((grave) => Math.hypot(grave.x, grave.z) < LOD_SPLIT),
            far: all.filter((grave) => Math.hypot(grave.x, grave.z) >= LOD_SPLIT),
          }
      if (groups.near.length) pools.push({ key: `${region.label ?? 'plain'}|${state}|near`, detailed: region.detailed, state, items: groups.near })
      if (groups.far.length) pools.push({ key: `${region.label ?? 'plain'}|${state}|far`, detailed: false, state, items: groups.far })
    }
  }
  return { pools, risen }
}

type RisenEntryRaw = Grave & { bucketKey?: string }

/**
 * One InstancedMesh per (region bucket, state, LOD tier): one draw call per
 * tier. Matrices are written once at mount; the rising graves live in their
 * own pool so the per-frame work touches at most a small window of them.
 */
function StonePool({ bucket }: { bucket: { key: string; detailed: boolean; state: GraveState; items: Grave[] } }) {
  const ref = useRef<THREE.InstancedMesh>(null)
  const { far, detail } = useMemo(
    () => ({ far: bucket.detailed ? false : bucket.key.endsWith('far'), detail: bucket.detailed }),
    [bucket.detailed, bucket.key],
  )
  const geometry = useMemo(() => (detail ? slabGeometry() : farGeometry()), [detail, far])
  const material = useMemo(() => {
    const base = new THREE.MeshStandardMaterial({ roughness: 0.95, metalness: 0.05 })
    if (bucket.state === 'dead') {
      base.color.copy(C.soot).lerp(C.ash, 0.16)
    } else {
      base.color.copy(C.bone).lerp(C.ash, 0.22)
    }
    return base
  }, [bucket.state])
  useEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const scale = detail ? 1 : 0.94
    const mat4 = new THREE.Matrix4()
    const quat = new THREE.Quaternion()
    bucket.items.forEach((grave, i) => {
      quat.setFromEuler(new THREE.Euler(grave.tilt * 0.4, grave.spin, grave.tilt * 0.3))
      mat4.makeRotationFromQuaternion(quat)
      mat4.scale(new THREE.Vector3(scale * (0.82 + hash32('shade', i) * 0.3), scale * (0.8 + hash32('shade', i) * 0.36), scale))
      mat4.setPosition(grave.x, 0, grave.z)
      mesh.setMatrixAt(i, mat4)
    })
    mesh.instanceMatrix.needsUpdate = true
    mesh.computeBoundingSphere()
  })
  return (
    <instancedMesh ref={ref} args={[geometry, material, bucket.items.length]} frustumCulled />
  )
}

type RisenEntry = Grave & { delay: number }

/**
 * All brought-back graves in one InstancedMesh, raised in a fixed hash order
 * with the stagger capped so the per-frame matrix updates stay small.
 */
function RisingStones({ items, totalRisen }: { items: Grave[]; totalRisen: number }) {
  const ref = useRef<THREE.InstancedMesh>(null)
  const material = useRef<THREE.MeshStandardMaterial>(null)
  const clock = useRef(0)
  const started = useRef(-1)
  const geometry = useMemo(() => slabGeometry(), [])
  const entries = useMemo<RisenEntry[]>(() => {
    const shuffled = items
      .map((grave, i) => ({ grave, order: hash32('risen', i) }))
      .sort((a, b) => a.order - b.order)
    return shuffled.map((entry, i) => ({ ...entry.grave, delay: (i / Math.max(1, totalRisen)) * RISE_STAGGER }))
  }, [items, totalRisen])
  useEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const mat4 = new THREE.Matrix4()
    entries.forEach((grave) => {
      mat4.identity()
      mat4.scale(new THREE.Vector3(1, 0.62, 1))
      mat4.setPosition(grave.x, -0.9, grave.z)
    })
    mesh.instanceMatrix.needsUpdate = true
    mesh.computeBoundingSphere()
  }, [entries])
  useFrame((state) => {
    const mesh = ref.current
    if (!mesh || !material.current) return
    if (scrollState.progress >= RISE_TRIGGER) {
      if (started.current < 0) started.current = state.clock.elapsedTime
    } else if (started.current >= 0 && scrollState.progress < CH5.start - 0.05) {
      started.current = -1
      clock.current = 0
    }
    if (started.current < 0) return
    const t = state.clock.elapsedTime - started.current
    if (t < clock.current) return
    clock.current = t
    let touched = 0
    const mat4 = new THREE.Matrix4()
    const quat = new THREE.Quaternion()
    const scaleT = new THREE.Vector3()
    entries.forEach((grave, i) => {
      if (t < grave.delay || t > grave.delay + RISE_DURATION + 0.5) return
      const phase = clamp01((t - grave.delay) / RISE_DURATION)
      quat.setFromEuler(new THREE.Euler(grave.tilt * (1.4 + phase * 2.4) * (1 - phase * 0.9), grave.spin, grave.tilt))
      scaleT.set(1, 0.62 + easeInOut(phase) * 0.38, 1)
      mat4.compose(new THREE.Vector3(grave.x, easeInOut(phase) * RISE_HEIGHT, grave.z), quat, scaleT)
      mesh.setMatrixAt(i, mat4)
      touched++
    })
    if (touched) mesh.instanceMatrix.needsUpdate = true
    const risenFrac = clamp01(t / (RISE_STAGGER + RISE_DURATION))
    material.current.emissiveIntensity = 0.8 + risenFrac * 2.2
  })
  return (
    <instancedMesh ref={ref} args={[geometry, undefined, entries.length]} frustumCulled>
      <meshStandardMaterial
        ref={material}
        color={C.soot}
        emissive={C.verdigris}
        emissiveIntensity={0.8}
        roughness={0.85}
        metalness={0.2}
      />
    </instancedMesh>
  )
}

/**
 * The world: grounds, avenue, moonlight, exponential fog, haze, district
 * signs, the headstone pools and the rising. Post-processing is the minimal
 * set (bloom bounded to the verdigris glow, vignette, grain) and is left
 * off for sampled mobile runs.
 */
export type Caps = { mobile: boolean; reduced: boolean; measure: boolean }

export default function World({ data, caps }: { data: NecroData; caps: Caps }) {
  const stride = caps.mobile && data.total > CAPACITY.sampled ? Math.ceil(data.total / CAPACITY.sampled) : 1
  const regions = useMemo(() => buildRegions({ districts: data.districts, plain: data.plain }, stride), [data.districts, data.plain, stride])
  const { pools, risen } = useMemo(() => splitBuckets(regions), [regions])
  const crypt = data.districts.find((district) => district.killer === 'configparser / versioneer.py')
  const cryptCenter = useMemo(() => {
    if (crypt) {
      const i = data.districts.indexOf(crypt)
      const angle = (i / Math.max(1, data.districts.length)) * Math.PI * 2 - Math.PI / 2
      return { x: Math.cos(angle) * ORBIT, z: Math.sin(angle) * ORBIT * 0.86 }
    }
    return { x: 0, z: -118 }
  }, [crypt, data.districts])
  useFrame((state) => {
    if (!caps.measure) return
    window.__necro = {
      instances: pools.reduce((n, p) => n + p.items.length, 0) + risen.length,
      drawCalls: state.gl.info.render.calls,
      pools: pools.length + 1,
    }
  })
  return (
    <>
      <color attach="background" args={[C.ink]} />
      <fogExp2 attach="fog" args={[C.ink, 0.017]} />
      <hemisphereLight args={[C.bone, C.soot, 0.24]} />
      <directionalLight position={[-40, 120, -190]} intensity={0.5} color={C.bone} />
      <ambientLight intensity={0.12} color={C.ash} />
      {pools.map((bucket) => <StonePool key={bucket.key} bucket={bucket} />)}
      <RisingStones items={risen} totalRisen={data.broughtBack} />
      <Ground />
      <Avenue />
      <Haze />
      <Moon />
      <DistrictSigns regions={regions} />
      <CameraRig crypt={cryptCenter} />
      {!caps.mobile && !caps.reduced && (
        <EffectComposer multisampling={0}>
          <Bloom mipmapBlur intensity={1.4} luminanceThreshold={0.42} luminanceSmoothing={0.3} />
          <Vignette offset={0.26} darkness={0.72} />
          <Noise opacity={0.055} blendFunction={BlendFunction.OVERLAY} />
        </EffectComposer>
      )}
      <Preload all />
    </>
  )
}

function Ground() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} receiveShadow={false}>
      <planeGeometry attach="geometry" args={[2600, 2600]} />
      <meshStandardMaterial attach="material" color={C.ink} roughness={1} />
    </mesh>
  )
}

function Avenue() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
      <planeGeometry attach="geometry" args={[13, 236]} />
      <meshStandardMaterial attach="material" color={C.soot} roughness={1} />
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
      grad.addColorStop(0, 'rgba(232,223,201,0.95)')
      grad.addColorStop(0.35, 'rgba(232,223,201,0.35)')
      grad.addColorStop(1, 'rgba(232,223,201,0)')
      ctx2.fillStyle = grad
      ctx2.fillRect(0, 0, 128, 128)
    }
    return new THREE.CanvasTexture(canvas)
  }, [])
  return (
    <sprite position={[-70, 128, -430]} scale={[95, 95, 1]}>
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
      grad.addColorStop(0, 'rgba(140,130,115,0.16)')
      grad.addColorStop(1, 'rgba(140,130,115,0)')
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

function DistrictSigns({ regions }: { regions: Region[] }) {
  return (
    <>
      {regions.filter((region): region is Region & { label: string } => Boolean(region.label)).map((region) => {
        const outward = new THREE.Vector2(region.center.x, region.center.y).normalize()
        return (
          <Text
            key={region.label}
            font={labelFontUrl}
            fontSize={7.5}
            color={C.bone}
            anchorX="center"
            anchorY="middle"
            position={[region.center.x + outward.x * (region.radius + 11), 6.5, region.center.y + outward.y * (region.radius + 11)]}
            rotation={[0, Math.atan2(outward.x, outward.y), 0]}
            material-transparent
            material-opacity={0.85}
          >
            {region.label}
          </Text>
        )
      })}
    </>
  )
}

