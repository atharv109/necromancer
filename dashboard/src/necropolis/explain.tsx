import { useMemo, useRef, type RefObject } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import * as THREE from 'three'
import { EX } from './chapters'
import { scrollState } from './scroll'
import { useModelGeometry } from './models'

/**
 * The ezodf explainer, acted out in 3D on a stage set just outside the entrance
 * gate, so no district prop shares its frame. The camera is pinned on the stage
 * (see the explainer poses in Scene.tsx) while the six beats play out, then pulls
 * back. Each beat is driven by one local clock `t` over the chapter: 0 at its top,
 * 1 at its bottom. Labels are DOM spans projected from the 3D anchors below.
 */

const STAGE = { x: 0, z: 214 }
/** camera pinned on the stage for the beats, and the wide pull-back at the end */
export const EXPLAIN_CAMERA = { pos: [0, 1.5, 238] as [number, number, number], look: [0, 1.1, 214] as [number, number, number] }
export const EXPLAIN_PULL = { pos: [0, 24, 292] as [number, number, number], look: [0, 0, 200] as [number, number, number] }

type Anchor = 'stone' | 'fog' | 'decoy' | 'crack' | 'ring' | 'tally' | 'wide'

/**
 * Labels in DOM order; Necropolis renders them in this order and Explainer
 * matches them by index. `from`/`to` are beat bounds on the local clock.
 * The tally label's text is real data, supplied by Necropolis, and it is hidden
 * when the ezodf row is missing.
 */
export const EXPLAIN_LABELS: { id: string; text: string; from: number; to: number; anchor: Anchor }[] = [
  { id: 'alive', text: 'worked for years.', from: 0.02, to: 0.14, anchor: 'stone' },
  { id: 'fog', text: 'Python 3.8 to 3.13.', from: 0.14, to: 0.28, anchor: 'fog' },
  { id: 'dead', text: 'the others went dark.', from: 0.28, to: 0.42, anchor: 'decoy' },
  { id: 'crack', text: 'imports lxml, never declares it.', from: 0.42, to: 0.56, anchor: 'crack' },
  { id: 'fix', text: 'one small, known fix.', from: 0.56, to: 0.74, anchor: 'ring' },
  { id: 'proof', text: 'its own tests. unchanged.', from: 0.74, to: 0.88, anchor: 'stone' },
  { id: 'tally', text: '', from: 0.74, to: 0.88, anchor: 'tally' },
  { id: 'pull', text: 'raised on Python 3.13.', from: 0.9, to: 1, anchor: 'wide' },
]

const ANCHORS: Record<Anchor, [number, number, number]> = {
  stone: [STAGE.x, 4.1, STAGE.z],
  fog: [STAGE.x, 5.2, STAGE.z - 16],
  decoy: [-6.5, 2.6, STAGE.z + 3],
  crack: [0.3, 1.9, STAGE.z + 0.6],
  ring: [0, 0.4, STAGE.z + 3.6],
  tally: [0, 1.1, STAGE.z + 0.6],
  wide: [0, 8, STAGE.z],
}

const VERDIGRIS = new THREE.Color('#4F7A6A')
const BLACK = new THREE.Color('#000000')

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))
const ramp = (t: number, a: number, b: number) => clamp01((t - a) / (b - a))

/** soft verdigris mist for the fog wall: bright at its foot, fading out to its edges */
function fogTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 128
  const ctx = canvas.getContext('2d')!
  const g = ctx.createLinearGradient(0, 0, 0, 128)
  g.addColorStop(0, 'rgba(79,122,106,0)')
  g.addColorStop(0.6, 'rgba(79,122,106,0.55)')
  g.addColorStop(1, 'rgba(79,122,106,0.9)')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, 256, 128)
  const tex = new THREE.CanvasTexture(canvas)
  tex.anisotropy = 16
  return tex
}

/** the stage: the ezodf stone with its decoys beside it, a fog wall, a rune ring and a lantern */
export default function Explainer({ labelsRef }: { labelsRef: RefObject<HTMLDivElement | null> }) {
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
  const fogTex = useMemo(fogTexture, [])
  const fogRef = useRef<THREE.Mesh>(null)
  const crackRef = useRef<THREE.Mesh>(null)
  const ringRef = useRef<THREE.Mesh>(null)
  const sealRef = useRef<THREE.Mesh>(null)
  const lampRef = useRef<THREE.PointLight>(null)
  const anchor = useMemo(() => new THREE.Vector3(), [])
  const stoneScale = 3.0 / stone.height
  const roundScale = 2.2 / round.height
  const wideScale = 2.0 / wide.height

  useFrame(() => {
    const p = scrollState.progress
    const t = clamp01((p - EX.start) / (EX.end - EX.start))

    // the fog wall rises behind the stone as the milestones read
    const fog = ramp(t, 0.14, 0.26)
    if (fogRef.current) {
      fogRef.current.position.y = -4.5 + 8 * fog
      ;(fogRef.current.material as THREE.MeshBasicMaterial).opacity = 0.6 * fog
    }
    // the decoys go dark: same stone, colour drained to black
    const dark = ramp(t, 0.28, 0.4)
    decoyMats.forEach((m, i) => m.color.copy(decoyBase[i]).lerp(BLACK, dark))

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

    // the stone glows while it lives, dims when it breaks, and holds a green seal when mended
    const glow = 0.3 * (1 - 0.7 * crack) + 0.25 * seal
    stoneMat.emissive.copy(VERDIGRIS).multiplyScalar(glow)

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
      <mesh ref={fogRef} position={[STAGE.x, -4.5, STAGE.z - 16]} renderOrder={-0.5}>
        <planeGeometry args={[30, 8]} />
        <meshBasicMaterial map={fogTex} transparent opacity={0} depthWrite={false} fog={false} />
      </mesh>
    </group>
  )
}
