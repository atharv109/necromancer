/**
 * Model loader. Field props and hero stones are Meshy-generated GLBs (CC BY
 * 4.0) with full/mid/far LOD variants built by scripts/build-model-lods.mjs
 * (<name>.glb, <name>-mid.glb, <name>-far.glb). The Kenney Graveyard Kit (CC0)
 * pines stay for the tree line. Each GLB is one mesh + one material + one
 * embedded texture, so every model collapses to a merged BufferGeometry plus a
 * cloneable MeshStandardMaterial. Base is at y = 0 for every model.
 */
import { useMemo } from 'react'
import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { useGLTF } from '@react-three/drei'

const base = import.meta.env.BASE_URL

/** Meshy models and their LOD tiers; everything but the pines is Meshy */
export const MESHY_MODELS = [
  'headstone-gothic', 'lantern', 'obelisk', 'celtic-cross', 'slab-cracked', 'gate', 'crypt',
] as const

export type LodTier = 'full' | 'mid' | 'far'

export const modelUrl = (name: string, lod: LodTier = 'full') =>
  lod === 'full' ? `${base}models/${name}.glb` : `${base}models/${name}-${lod}.glb`

/** the Kenney pines (tree line only; the rest of the kit is no longer used) */
export const MODEL_FILES = ['pine', 'pine-crooked'] as const

const cache = new Map<string, { geometry: THREE.BufferGeometry; material: THREE.MeshStandardMaterial; height: number }>()

/**
 * Dequantize integer attributes to Float32 before any CPU-side matrix math:
 * Meshy's GLBs carry KHR_mesh_quantization buffers, and applyMatrix4 writes
 * transformed floats back into the integer backing array, where the quantization
 * scale (~1e-4) truncates every coordinate to zero — the mesh collapses to a
 * point. Raw primitives render fine (the shader decodes before the matrix
 * multiplies), the CPU path does not. Normalized integers dequantize by their
 * full-scale divisor; unnormalized ones copy raw (the node matrix carries the
 * quantization scale, same as the GPU path).
 */
function dequantize(geometry: THREE.BufferGeometry): THREE.BufferGeometry {
  for (const key of Object.keys(geometry.attributes)) {
    const attr = geometry.attributes[key] as THREE.BufferAttribute
    if (!(attr.array instanceof Float32Array)) {
      const divisor = attr.normalized
        ? attr.array instanceof Int8Array || attr.array instanceof Uint8Array ? 1 / 255 : 1 / 65535
        : 1
      const float = new Float32Array(attr.count * attr.itemSize)
      for (let i = 0; i < float.length; i++) float[i] = (attr.array as ArrayLike<number>)[i] * divisor
      geometry.setAttribute(key, new THREE.BufferAttribute(float, attr.itemSize, attr.normalized))
    }
  }
  return geometry
}

/**
 * Load one model LOD into (geometry, material, height). The scene is traversed
 * once, world-transformed, non-indexed for a safe merge, and cached per name|lod.
 */
export function useModelGeometry(name: string, lod: LodTier = 'full') {
  const scene = useGLTF(modelUrl(name, lod)).scene
  return useMemo(() => {
    const key = `${name}|${lod}`
    const cached = cache.get(key)
    if (cached) return cached
    const parts: THREE.BufferGeometry[] = []
    let source: THREE.MeshStandardMaterial | null = null
    scene.updateMatrixWorld(true)
    scene.traverse((child) => {
      const mesh = child as THREE.Mesh
      if (!(mesh as THREE.Mesh).isMesh) return
      parts.push(dequantize(mesh.geometry).clone().applyMatrix4(mesh.matrixWorld).toNonIndexed())
      const candidate = (Array.isArray(mesh.material) ? mesh.material[0] : mesh.material) as THREE.MeshStandardMaterial
      if (!source && candidate && candidate.isMeshStandardMaterial) source = candidate
    })
    const geometry = parts.length === 1 ? parts[0] : (mergeGeometries(parts, false) as THREE.BufferGeometry)
    geometry.computeBoundingBox()
    const box = geometry.boundingBox as THREE.Box3
    // dequantize() at build time left each model's origin mid-height (the node
    // matrix offset that used to carry it is now baked into the vertices); put
    // the base back at y = 0, which every placement in the scene assumes
    if (box.min.y !== 0) geometry.translate(0, -box.min.y, 0)
    geometry.computeBoundingBox()
    const box0 = geometry.boundingBox as THREE.Box3
    const height = Math.max(0.01, box0.max.y - box0.min.y)
    const material = (source ?? new THREE.MeshStandardMaterial()).clone() as THREE.MeshStandardMaterial
    if (!material.map) throw new Error(`model ${name} has no texture`)
    const result = { geometry, material, height }
    cache.set(key, result)
    return result
  }, [name, lod])
}

/** tinted clone of a model material; tints multiply the texture */
export function tintMaterial(source: THREE.MeshStandardMaterial, tint: string): THREE.MeshStandardMaterial {
  const material = source.clone() as THREE.MeshStandardMaterial
  material.color = new THREE.Color(tint)
  material.roughness = 0.93
  material.metalness = 0.02
  return material
}

/** headstone variants scaled to read as ~1 m graves */
export const GRAVE_TARGET_HEIGHT = 1.02

for (const name of MESHY_MODELS) {
  useGLTF.preload(modelUrl(name, 'mid'))
  useGLTF.preload(modelUrl(name, 'far'))
}
for (const name of MODEL_FILES) useGLTF.preload(modelUrl(name as string))
