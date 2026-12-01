/**
 * Kenney Graveyard Kit (CC0) loader: each GLB is one mesh + one material +
 * one embedded colormap, so every model collapses to a merged BufferGeometry
 * plus a cloneable MeshStandardMaterial. Base is at y = 0 for every model.
 */
import { useMemo } from 'react'
import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { useGLTF } from '@react-three/drei'

const base = import.meta.env.BASE_URL

export const MODEL_FILES = [
  'gravestone-bevel', 'gravestone-round', 'gravestone-wide',
  'gravestone-cross', 'gravestone-decorative',
  'crypt-a', 'fence-gate', 'border-pillar', 'pillar-square',
  'pine', 'pine-crooked', 'lightpost-single', 'lightpost-double',
  'lantern-candle',
] as const

export const modelUrl = (name: string) => `${base}models/${name}.glb`

const cache = new Map<string, { geometry: THREE.BufferGeometry; material: THREE.MeshStandardMaterial; height: number }>()

/**
 * Load one model into (geometry, material, height). The scene is traversed
 * once, world-transformed, non-indexed for a safe merge, and cached per name.
 */
export function useModelGeometry(name: string) {
  const scene = useGLTF(modelUrl(name)).scene
  return useMemo(() => {
    const cached = cache.get(name)
    if (cached) return cached
    const parts: THREE.BufferGeometry[] = []
    let source: THREE.MeshStandardMaterial | null = null
    scene.updateMatrixWorld(true)
    scene.traverse((child) => {
      const mesh = child as THREE.Mesh
      if (!(mesh as THREE.Mesh).isMesh) return
      parts.push(mesh.geometry.clone().applyMatrix4(mesh.matrixWorld).toNonIndexed())
      const candidate = (Array.isArray(mesh.material) ? mesh.material[0] : mesh.material) as THREE.MeshStandardMaterial
      const material2 = candidate as THREE.MeshStandardMaterial | null
      if (!source && material2 && material2.isMeshStandardMaterial) source = material2
    })
    const geometry = parts.length === 1 ? parts[0] : (mergeGeometries(parts, false) as THREE.BufferGeometry)
    geometry.computeBoundingBox()
    const box = geometry.boundingBox as THREE.Box3
    const height = Math.max(0.01, box.max.y - box.min.y)
    const material = (source ?? new THREE.MeshStandardMaterial()).clone() as THREE.MeshStandardMaterial
    if (!material.map) throw new Error(`model ${name} has no colormap`)
    const result = { geometry, material, height }
    cache.set(name, result)
    return result
  }, [name])
}

/** tinted clone of a model material; tints multiply the colormap */
export function tintMaterial(source: THREE.MeshStandardMaterial, tint: string): THREE.MeshStandardMaterial {
  const material = source.clone() as THREE.MeshStandardMaterial
  material.color = new THREE.Color(tint)
  material.roughness = 0.93
  material.metalness = 0.02
  return material
}

/** headstone variants scaled to read as ~1 m graves */
export const GRAVE_TARGET_HEIGHT = 1.02

for (const name of MODEL_FILES) useGLTF.preload(modelUrl(name))
