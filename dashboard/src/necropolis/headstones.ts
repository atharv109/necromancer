/**
 * Deterministic necropolis layout. Named districts are patches carved into a
 * plain field; every headstone position is hashed from its population and its
 * own index, so the world is stable across builds and re-runs of the import.
 */
import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { GraveTally, NecroDistrict } from './data'

export type GraveState = 'alive' | 'dead' | 'risen'

export type Region = {
  label: string | null
  killer: string | null
  center: THREE.Vector2
  radius: number
  graves: { x: number; z: number; state: GraveState; tilt: number; spin: number }[]
  detailed: boolean
}

const GOLDEN = Math.PI * (3 - Math.sqrt(5))
const AREA_PER_GRAVE = 2.05
const ORBIT = 118
const PLAIN_INNER = 148
const AVENUE_HALF_WIDTH = 6.5
const AVENUE_Z_HALF = 118
export const hash32 = (seed: string, index: number, salt = 0): number => {
  let h = 2166136261
  const text = `${seed}:${salt}:${index}`
  for (let i = 0; i < text.length; i++) {
    h = Math.imul(h ^ text.charCodeAt(i), 16777619)
  }
  return (h >>> 0) / 4294967296
}

/** positions for one district patch — a jittered sunflower spiral */
function districtGraves(
  tally: GraveTally,
  killer: string,
  center: THREE.Vector2,
  radius: number,
): Region['graves'] {
  const total = tally.alive + tally.dead + tally.risen
  const order: number[] = Array.from({ length: total }, (_, i) => i)
  order.sort((a, b) => hash32(killer, a) - hash32(killer, b))
  const stateOf = new Map<number, GraveState>()
  let i = 0
  for (const source of order) {
    stateOf.set(source, i < tally.risen ? 'risen' : i < tally.risen + tally.alive ? 'alive' : 'dead')
    i++
  }
  return order.map((source) => {
    const r = radius * Math.sqrt((source + 0.5) / total)
    const angle = source * GOLDEN + (hash32(killer, source) - 0.5) * 0.7
    return {
      x: center.x + Math.cos(angle) * r,
      z: center.y + Math.sin(angle) * r,
      state: stateOf.get(source) ?? 'dead',
      tilt: (hash32(killer, source + 61) - 0.5) * 0.16,
      spin: hash32(killer, source + 62) * Math.PI * 2,
    }
  })
}

/**
 * The plain field: a ring from PLAIN_INNER out to a radius sized for its
 * count. A stride samples the population deterministically for weaker
 * devices. Seeded rejection keeps it out of the district patches, the
 * avenue, and the ring centre.
 */
function plainGraves(
  plain: GraveTally,
  pockets: { center: THREE.Vector2; radius: number }[],
  stride: number,
): { graves: Region['graves']; radius: number } {
  const total = plain.alive + plain.dead + plain.risen
  const drawn = stride > 1 ? Math.ceil(total / stride) : total
  const outer = Math.sqrt(PLAIN_INNER * PLAIN_INNER + (drawn * AREA_PER_GRAVE * 0.82) / Math.PI)
  const sources: number[] = []
  for (let i = 0; i < total; i += stride) sources.push(i)
  const shuffle = sources.slice().sort((a, b) => hash32('plain', a) - hash32('plain', b))
  const stateOf = new Map<number, GraveState>()
  const nAlive = Math.round((plain.alive * drawn) / (total || 1))
  const nRisen = Math.round((plain.risen * drawn) / (total || 1))
  let i = 0
  for (const source of shuffle) {
    stateOf.set(source, i < nRisen ? 'risen' : i < nRisen + nAlive ? 'alive' : 'dead')
    i++
  }
  const findHome = (source: number): { x: number; z: number } => {
    let x = 0
    let z = 0
    for (let attempt = 0; attempt < 36; attempt++) {
      if (attempt === 0) {
        const angle = hash32('plain', source, 0) * Math.PI * 2
        const radius = Math.sqrt(
          PLAIN_INNER * PLAIN_INNER + (outer * outer - PLAIN_INNER * PLAIN_INNER) * hash32('plain', source, 1),
        )
        x = Math.cos(angle) * radius
        z = Math.sin(angle) * radius
      } else {
        x = (hash32('plain', source, attempt * 2 + 2) - 0.5) * 2 * outer
        z = (hash32('plain', source, attempt * 2 + 3) - 0.5) * 2 * outer
      }
      const inPocket = pockets.some(({ center, radius }) => {
        const dx = x - center.x
        const dz = z - center.y
        return dx * dx + dz * dz < (radius + 1.6) * (radius + 1.6)
      })
      const offstage = Math.abs(z) > outer || Math.abs(x) > outer
      const inAvenue = Math.abs(x) < AVENUE_HALF_WIDTH && Math.abs(z) < AVENUE_Z_HALF
      if (offstage) continue
      if (!inPocket && !inAvenue) break
    }
    return { x, z }
  }
  const graves = sources.map((source) => {
    const home = findHome(source)
    return {
      x: home.x,
      z: home.z,
      state: stateOf.get(source) ?? 'dead',
      tilt: (hash32('plain', source, 90) - 0.5) * 0.2,
      spin: hash32('plain', source, 91) * Math.PI * 2,
    }
  })
  return { graves, radius: outer }
}

export function buildRegions(
  data: { districts: NecroDistrict[]; plain: GraveTally },
  stride = 1,
): Region[] {
  const named = data.districts.map((district, i) => {
    const count = district.alive + district.dead + district.risen
    const angle = (i / Math.max(1, data.districts.length)) * Math.PI * 2 - Math.PI / 2
    return {
      district,
      angle,
      center: new THREE.Vector2(Math.cos(angle) * ORBIT, Math.sin(angle) * ORBIT * 0.86),
      radius: Math.min(46, Math.max(7, Math.sqrt((count * AREA_PER_GRAVE) / Math.PI))),
    }
  })
  const pockets = named.map(({ center, radius }) => ({ center, radius }))
  const plain = plainGraves(data.plain, pockets, stride)
  const regions: Region[] = named.map(({ district, center, radius }) => ({
    label: district.label,
    killer: district.killer,
    center,
    radius,
    graves: districtGraves(district, district.killer, center, radius),
    detailed: true,
  }))
  regions.push({ label: null, killer: null, center: new THREE.Vector2(0, 0), radius: plain.radius, graves: plain.graves, detailed: false })
  return regions
}

/**
 * Headstone geometry: an arched slab on a stepped plinth. The far tier is a
 * plain box; both build once and feed InstancedMeshes (one draw per
 * bucket×state).
 */
export function slabGeometry(): THREE.BufferGeometry {
  const shape = new THREE.Shape()
  shape.moveTo(-0.62, 0)
  shape.lineTo(-0.62, 0.95)
  shape.absarc(0, 0.95, 0.62, Math.PI, 0, true)
  shape.lineTo(0.62, 0)
  shape.closePath()
  const slab = new THREE.ExtrudeGeometry(shape, { depth: 0.2, bevelEnabled: false, curveSegments: 8 })
  slab.translate(0, 0, -0.1)
  const plinth = new THREE.BoxGeometry(1.05, 0.18, 0.55)
  plinth.translate(0, -0.09, 0)
  // ExtrudeGeometry is non-indexed; the box must match or the merge refuses.
  const merged = mergeGeometries([slab, plinth.toNonIndexed()])
  if (!merged) throw new Error('headstone geometry merge failed')
  return merged
}

export function farGeometry(): THREE.BufferGeometry {
  return new THREE.BoxGeometry(0.95, 1.45, 0.3)
}
