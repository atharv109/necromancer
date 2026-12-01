/**
 * One-off: remove KHR_mesh_quantization from every Meshy GLB in public/models/
 * (full + mid + far, 13 models). GLTFLoader hands quantized buffers to CPU-side
 * extraction differently from the GPU path, which broke applyMatrix4-based
 * merges in models.ts (zero or scrambled positions). After this pass every
 * position/normal/uv is real float32 metric data and the raw loader path and
 * the extraction path agree.
 *
 * Run from dashboard/: node scripts/dequantize-models.mjs
 * Prints file, tris, bytes + the remaining extensionsUsed per file.
 */
import { spawnSync } from 'node:child_process'
import { existsSync, readFileSync, renameSync, statSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const modelsDir = path.join(dashboardRoot, 'public', 'models')
const cli = path.join(dashboardRoot, 'node_modules', '@gltf-transform', 'cli', 'bin', 'cli.js')
const tmp = path.join(modelsDir, '.deq-tmp.glb')

const MODELS = ['headstone-gothic', 'lantern', 'obelisk', 'celtic-cross', 'slab-cracked', 'gate', 'crypt',
  'rubble', 'fence', 'boulders', 'tree-dead', 'stump', 'sapling']
const suffixes = ['', '-mid', '-far']

function jsonOf(file) {
  const buf = readFileSync(file)
  const jsonLen = buf.readUInt32LE(12)
  return JSON.parse(buf.slice(20, 20 + jsonLen).toString())
}

for (const name of MODELS) {
  for (const suffix of suffixes) {
    const file = path.join(modelsDir, `${name}${suffix}.glb`)
    if (!existsSync(file)) continue
    const before = jsonOf(file)
    const hadQuant = (before.extensionsUsed ?? []).includes('KHR_mesh_quantization')
    const result = spawnSync(process.execPath, [cli, 'dequantize', file, tmp], { encoding: 'utf8' })
    if (result.status !== 0) {
      console.error(`dequantize ${name}${suffix} FAILED:\n${result.stdout}\n${result.stderr}`)
      process.exit(1)
    }
    renameSync(tmp, file)
    const after = jsonOf(file)
    const stillQuant = (after.extensionsUsed ?? []).includes('KHR_mesh_quantization')
    console.log(
      `${name}${suffix}: quantBefore=${hadQuant} quantAfter=${stillQuant} tris=${Math.round((after.meshes ?? []).reduce((s, m) => s + m.primitives.reduce((a, p) => a + after.accessors[p.indices].count / 3, 0), 0))} bytes=${statSync(file).size}`,
    )
  }
}
