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

/** lathe profile: points from the tail tip (y = 0) to the dome top (y = 1) */
function buildGhostProfile(): THREE.Vector2[] {
  const points: THREE.Vector2[] = []
  const DOME_R = 0.5
  for (let i = 0; i <= 60; i++) {
    const y = 1 - i / 60
    let r: number
    if (y > 0.5) {
      // upper half: hemisphere of radius DOME_R centered at y = 0.5
      r = DOME_R * Math.sqrt(Math.max(0, 1 - ((y - 0.5) / DOME_R) ** 2))
    } else {
      // lower half: tapering tail with a soft radial wave
      const t = y / 0.5
      r = DOME_R * t ** 1.35 * (1 + 0.13 * Math.sin((1 - t) * 7.5))
    }
    points.push(new THREE.Vector2(Math.max(0.001, r), y))
  }
  return points
}

/** wobble weight: 0 at the head (face stays readable) growing toward the tail */
const WOBBLE_WEIGHT_LINE = /* glsl */ `
  float yN = clamp(position.y, 0.0, 1.0);
  float wobbleW = 1.0 - smoothstep(0.62, 0.88, yN);
`

export default function Ghost(props: ThreeElements['group']) {
  const timeUniform = useMemo(() => ({ value: 0 }), [])
  const groupRef = useRef<THREE.Group>(null)

  const bodyGeometry = useMemo(() => new THREE.LatheGeometry(buildGhostProfile(), 72), [])

  const bodyMaterial = useMemo(() => {
    const material = new THREE.MeshPhysicalMaterial({
      color: '#ece7da',
      roughness: 0.52,
      metalness: 0.0,
      transparent: true,
      opacity: 0.94,
      depthWrite: true,
    })
    material.onBeforeCompile = (shader) => {
      shader.uniforms.uTime = timeUniform
      shader.uniforms.uRimColor = { value: new THREE.Color('#7fd6a4') }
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
          float ghostFres = pow(1.0 - saturate(dot(normalize(vNormal), normalize(vViewPosition))), 3.0);
          totalEmissiveRadiance += uRimColor * ghostFres * 1.15;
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
        {/* face: two dark ovals + a small smile; the head barely wobbles */}
        <mesh position={[-0.16, 0.66, 0.482]} scale={[1.0, 1.45, 0.35]}>
          <sphereGeometry args={[0.055, 24, 16]} />
          <meshStandardMaterial color="#241f2c" roughness={0.6} />
        </mesh>
        <mesh position={[0.16, 0.66, 0.482]} scale={[1.0, 1.45, 0.35]}>
          <sphereGeometry args={[0.055, 24, 16]} />
          <meshStandardMaterial color="#241f2c" roughness={0.6} />
        </mesh>
        <mesh position={[0, 0.52, 0.5]} rotation={[0, 0, Math.PI + (Math.PI - Math.PI * 0.55) / 2]}>
          <torusGeometry args={[0.085, 0.011, 8, 28, Math.PI * 0.55]} />
          <meshStandardMaterial color="#241f2c" roughness={0.6} />
        </mesh>
        {/* carried lantern, mid LOD, warm point light inside — hip height, clear of the face */}
        <group position={[0.42, 0.2, 0.2]}>
          <primitive object={lantern} />
          <pointLight color="#ffb168" intensity={2.4} distance={5.5} decay={1.8} />
        </group>
      </group>
    </group>
  )
}

for (const url of [`models/lantern-mid.glb`]) useGLTF.preload(url)
