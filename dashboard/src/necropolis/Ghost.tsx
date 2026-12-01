/**
 * Ghost mascot, built in code rather than modeled: a lathe body that goes
 * from a rounded dome into a wavy tapering tail, with a vertex-shader cloth
 * wobble (head stable, tail sways), a verdigris fresnel rim, two dark oval
 * eyes and a small smile. It carries the Meshy lantern (mid LOD) with a warm
 * point light inside, so it can replace the floating explainer lantern and
 * appear in the gate hero. Self-contained: drop it as an r3f child and let
 * it hover where a lantern should.
 */
import { useMemo, useRef } from 'react'
import * as THREE from 'three'
import { useFrame, type ThreeElements } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'

const base = import.meta.env.BASE_URL

/** ghost proportions: taller than wide (~1 : 1.4), dome head on top */
const GHOST_H = 1.4
const DOME_R = 0.5
const DOME_Y = 0.9

/** lathe profile: points from the tail tip (y = 0) to the dome top (y = GHOST_H) */
function buildGhostProfile(): THREE.Vector2[] {
  const points: THREE.Vector2[] = []
  const ELLIPSE_B = 0.95 // vertical semi-axis of the underside, joined at the
  // dome's equator where both curves' slope is vertical — no crease ring
  for (let i = 0; i <= 64; i++) {
    const y = GHOST_H * (1 - i / 64)
    let r: number
    if (y > DOME_Y) {
      // round dome head: hemisphere of radius DOME_R centered at y = DOME_Y
      r = DOME_R * Math.sqrt(Math.max(0, 1 - ((y - DOME_Y) / DOME_R) ** 2))
    } else if (y > 0.1) {
      // body narrows from the dome's widest into the tail root (elliptical)
      const d = (DOME_Y - y) / ELLIPSE_B
      r = DOME_R * Math.sqrt(Math.max(0, 1 - d * d))
    } else {
      // the tail tapers to a rounded tip that the curl swings to one side
      const t = y / 0.1
      const root = DOME_R * Math.sqrt(Math.max(0, 1 - ((DOME_Y - 0.1) / ELLIPSE_B) ** 2))
      r = 0.055 + (root - 0.055) * t ** 0.8
    }
    points.push(new THREE.Vector2(Math.max(0.001, r), y))
  }
  return points
}

/**
 * Post-process the lathe: the tail end (and only it) gets a scalloped hem,
 * and the whole tail curls to one side, growing downward — a classic wisp.
 */
function applyHem(geometry: THREE.LatheGeometry): THREE.LatheGeometry {
  const pos = geometry.attributes.position as THREE.BufferAttribute
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i)
    const y = pos.getY(i)
    const z = pos.getZ(i)
    const yN = y / GHOST_H
    const theta = Math.atan2(z, x)
    // scalloped hem only at the tail end (gone by y ≈ 0.24)
    const hem = Math.max(0, 1 - y / 0.24) ** 1.5
    const scallop = 1 + 0.16 * hem * Math.sin(theta * 4 + 0.6)
    // tail curls to one side, with a slight 3D twist near the tip
    const curl = 0.34 * (1 - yN) ** 2
    pos.setX(i, x * scallop - curl)
    pos.setZ(i, z * scallop + 0.1 * (1 - yN) ** 3)
  }
  pos.needsUpdate = true
  geometry.computeVertexNormals()
  return geometry
}

/** wobble weight: 0 at the head (face stays readable) growing toward the tail */
const WOBBLE_WEIGHT_LINE = /* glsl */ `
  float yN = clamp(position.y / ${GHOST_H.toFixed(1)}, 0.0, 1.0);
  float wobbleW = 1.0 - smoothstep(0.62, 0.88, yN);
`

export default function Ghost(props: ThreeElements['group']) {
  const timeUniform = useMemo(() => ({ value: 0 }), [])
  const groupRef = useRef<THREE.Group>(null)

  const bodyGeometry = useMemo(() => applyHem(new THREE.LatheGeometry(buildGhostProfile(), 72)), [])

  const bodyMaterial = useMemo(() => {
    const material = new THREE.MeshPhysicalMaterial({
      color: '#ece7da',
      roughness: 0.52,
      metalness: 0.0,
      transparent: true,
      opacity: 0.9,
      depthWrite: true,
    })
    material.onBeforeCompile = (shader) => {
      shader.uniforms.uTime = timeUniform
      shader.uniforms.uRimColor = { value: new THREE.Color('#5ee6a2') }
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', `#include <common>
          uniform float uTime;
        `)
        .replace('#include <begin_vertex>', `#include <begin_vertex>
          ${WOBBLE_WEIGHT_LINE}
          transformed.x += sin(uTime * 1.9 + position.y * 3.2) * 0.045 * wobbleW * (0.35 + 0.65 * (1.0 - yN));
          transformed.z += sin(uTime * 1.4 + position.y * 4.6 + 1.1) * 0.035 * wobbleW;
        `)
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>
          uniform vec3 uRimColor;
        `)
        .replace(
          '#include <emissivemap_fragment>',
          `#include <emissivemap_fragment>
          // bone-white emissive floor, brightest at the top so the crown of the
          // dome never reads as lit-from-below under the dark stage lights.
          // Kept under the composer's 0.4 luminance threshold so the body
          // itself never blooms — the lantern is the only warm hot spot.
          float ghostTop = saturate(dot(normalize(vNormal), vec3(0.0, 1.0, 0.0)));
          totalEmissiveRadiance += vec3(0.5, 0.5, 0.47) * (0.16 + 0.26 * ghostTop);
          float ghostFres = pow(1.0 - saturate(dot(normalize(vNormal), normalize(vViewPosition))), 7.0);
          totalEmissiveRadiance += uRimColor * ghostFres * 1.9;
        `,
        )
    }
    // keep the injected program from being shared with unmodified materials
    material.customProgramCacheKey = () => 'ghost-body'
    return material
  }, [timeUniform])

  const lanternScene = useGLTF(`${base}models/lantern-mid.glb`).scene
  // scale the lantern so it reads as a carried hand lantern on this ghost
  const lantern = useMemo(() => {
    const cloned = lanternScene.clone(true)
    cloned.updateMatrixWorld(true)
    const box = new THREE.Box3().setFromObject(cloned)
    const size = box.getSize(new THREE.Vector3())
    const normalized = 0.26 / Math.max(0.01, size.x) // lantern ~0.26 wide relative to a 1-unit ghost
    cloned.scale.setScalar(normalized)
    cloned.updateMatrixWorld(true)
    const box2 = new THREE.Box3().setFromObject(cloned)
    const center2 = box2.getCenter(new THREE.Vector3())
    cloned.position.sub(center2) // re-origin the lantern to its center
    return cloned
  }, [lanternScene])

  useFrame(({ clock }) => {
    timeUniform.value = clock.elapsedTime
    const group = groupRef.current
    if (group) {
      // slow float: gentle lean from the bob, the shader does the cloth sway
      const time = clock.elapsedTime
      group.rotation.z = Math.sin(time * 0.6) * 0.03
      group.rotation.x = Math.sin(time * 0.45 + 1.3) * 0.02
    }
  })

  return (
    <group {...props}>
      <group ref={groupRef}>
        <mesh geometry={bodyGeometry} material={bodyMaterial} />
        {/* stubby capsule arm from the shoulder down to the lantern's handle */}
        <mesh
          position={[0.43, 0.73, 0.06]}
          rotation={[0, 0, 3.46]}
          material={bodyMaterial}
        >
          <capsuleGeometry args={[0.048, 0.14, 6, 14]} />
        </mesh>
        {/* face: two dark ovals + a small smile; the head barely wobbles */}
        <mesh position={[-0.16, 1.02, 0.44]} scale={[1.0, 1.45, 0.22]}>
          <sphereGeometry args={[0.055, 24, 16]} />
          <meshStandardMaterial color="#241f2c" roughness={0.6} />
        </mesh>
        <mesh position={[0.16, 1.02, 0.44]} scale={[1.0, 1.45, 0.22]}>
          <sphereGeometry args={[0.055, 24, 16]} />
          <meshStandardMaterial color="#241f2c" roughness={0.6} />
        </mesh>
        <mesh position={[0, 0.88, 0.46]} rotation={[0, 0, Math.PI + (Math.PI - Math.PI * 0.55) / 2]}>
          <torusGeometry args={[0.085, 0.011, 8, 28, Math.PI * 0.55]} />
          <meshStandardMaterial color="#241f2c" roughness={0.6} />
        </mesh>
        {/* carried lantern, mid LOD, warm point light bounded so the body
            keeps its bone-white (the light lives inside the glass) */}
        <group position={[0.46, 0.5, 0.1]}>
          <primitive object={lantern} />
          <pointLight color="#ffb168" intensity={0.8} distance={0.3} decay={2.4} />
        </group>
      </group>
    </group>
  )
}

for (const url of [`models/lantern-mid.glb`]) useGLTF.preload(url)