/**
 * One-off: report the gothic headstone's front-face footprint from the GLB.
 * Parses glTF JSON + the first POSITION accessor (float32, may be indexed),
 * keeps vertices within 4mm of the max-z plane (the face), and prints an
 * occupancy histogram of (x, y) bins plus the recess depth profile, so the
 * carve/crack layout uses the real panel geometry.
 * Run: node scripts/panel-facts.mjs
 */
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const buf = readFileSync(path.join(root, 'public', 'models', 'headstone-gothic.glb'))
const jsonLen = buf.readUInt32LE(12)
const json = JSON.parse(buf.slice(20, 20 + jsonLen).toString())
const binStart = 20 + jsonLen + 8

const mesh = json.meshes[0]
const prim = mesh.primitives[0]
const posAcc = json.accessors[prim.attributes.POSITION]
const { componentType, count, bufferView: bvIdx, byteOffset: accOff = 0 } = posAcc
const bv = json.bufferViews[bvIdx]
const stride = bv.byteStride ?? 12
const off = binStart + (bv.byteOffset ?? 0) + accOff
const isFloat = componentType === 5126
console.log(`POSITION ${count} verts componentType=${componentType} stride=${stride} min=${JSON.stringify(posAcc.min)} max=${JSON.stringify(posAcc.max)}`)

const verts = []
for (let i = 0; i < count; i++) {
  const o = off + i * stride
  if (isFloat) verts.push([buf.readFloatLE(o), buf.readFloatLE(o + 4), buf.readFloatLE(o + 8)])
  else verts.push([null, null, null])
}
if (!isFloat) throw new Error('expected float32 POSITION after dequantize')

const zMax = Math.max(...verts.map((v) => v[2]))
const face = verts.filter((v) => zMax - v[2] < 0.004)
console.log(`zMax=${zMax.toFixed(4)} face verts (within 4mm): ${face.length}`)

const bins = 28
const xMin = Math.min(...face.map((v) => v[0]))
const xMax = Math.max(...face.map((v) => v[0]))
const yMin = Math.min(...face.map((v) => v[1]))
const yMax = Math.max(...face.map((v) => v[1]))
console.log(`face x ${xMin.toFixed(3)}..${xMax.toFixed(3)} y ${yMin.toFixed(3)}..${yMax.toFixed(3)}`)
const grid = Array.from({ length: bins }, () => Array(bins).fill(0))
for (const [x, y] of face) {
  const cx = Math.min(bins - 1, Math.floor(((x - xMin) / (xMax - xMin + 1e-9)) * bins))
  const cy = Math.min(bins - 1, Math.floor(((y - yMin) / (yMax - yMin + 1e-9)) * bins))
  grid[cy][cx]++ // row 0 = yMin (bottom), last row = top
}
console.log('y-up occupancy (count of face verts per bin; empty=.)')
for (let r = bins - 1; r >= 0; r--) {
  const y0 = yMin + ((r + 0.5) / bins) * (yMax - yMin)
  const line = grid[r].map((n) => (n > 400 ? '#' : n > 100 ? '+' : n > 10 ? '.' : ' ')).join('')
  console.log(`y=${y0.toFixed(2).padStart(5)} |${line}|`)
}
// x ruler under the grid
const ruler = Array.from({ length: bins }, (_, i) => (i < bins.length ? (xMin + ((i + 0.5) / bins) * (xMax - xMin)).toFixed(1).padEnd(1) : '')).join('')
console.log(`        |${'x bins'.padEnd(bins, ' ')}|`)
console.log(`   x: ${Array.from({ length: bins }, (_, i) => ((xMin + ((i + 0.5) / bins) * (xMax - xMin)) * 100).toFixed(0).padStart(3).slice(-1)).join('')}`)
// recessed board depth: histogram of z on the front half
const zs = verts.filter((v) => v[2] > zMax - 0.05).map((v) => v[2])
const hist = {}
for (const z of zs) {
  const k = z.toFixed(3)
  hist[k] = (hist[k] ?? 0) + 1
}
const top = Object.entries(hist).sort((a, b) => b[1] - a[1]).slice(0, 12)
console.log('front 50mm depth classes:', top.map(([z, n]) => `${z}:${n}`).join(' '))
