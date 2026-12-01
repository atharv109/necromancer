/**
 * Build LOD variants for the Meshy models in public/models/.
 *
 * For every `<name>.glb` (~30k tris, KHR_mesh_quantization + KHR_texture_transform +
 * EXT_texture_webp) this emits `<name>-mid.glb` (~3k tris) and `<name>-far.glb`
 * (~400 tris, texture resized to 512px), via gltf-transform (weld -> simplify,
 * meshoptimizer simplifier). The full-size model is left untouched.
 *
 * Run from dashboard/: node scripts/build-model-lods.mjs
 * Prints a table: file, tris, bytes.
 */
import { spawnSync } from 'node:child_process'
import { copyFileSync, mkdirSync, readFileSync, rmSync, statSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const modelsDir = path.join(dashboardRoot, 'public', 'models')
const tmpDir = path.join(modelsDir, '.lod-tmp')
const cli = path.join(dashboardRoot, 'node_modules', '@gltf-transform', 'cli', 'bin', 'cli.js')

/** tris in a GLB, straight from its JSON chunk (index accessor counts / 3) */
function triCount(file) {
  const buf = readFileSync(file)
  const jsonLen = buf.readUInt32LE(12)
  const json = JSON.parse(buf.slice(20, 20 + jsonLen).toString())
  return Math.round(
    (json.meshes ?? []).reduce((sum, mesh) =>
      mesh.primitives.reduce((acc, prim) => {
        const accessor = json.accessors[prim.indices]
        return acc + (accessor ? accessor.count : 0) / 3
      }, sum), 0),
  )
}

function run(args) {
  const result = spawnSync(process.execPath, [cli, ...args], { encoding: 'utf8' })
  if (result.status !== 0) {
    throw new Error(`gltf-transform ${args[0]} failed:\n${result.stdout}\n${result.stderr}`)
  }
}

/**
 * Weld + simplify, repeated: each round perturbs vertices enough that split
 * seam vertices snap back to identical positions and weld can merge them,
 * so the next round simplifies further. Topology is still the floor.
 * Stops once the triangle count is within 25% of the target.
 */
function simplifyItr(sourceFile, outFile, targetTris, error, maxRounds) {
  const weldedA = path.join(tmpDir, 'welded-a.glb')
  const weldedB = path.join(tmpDir, 'welded-b.glb')
  const simplified = path.join(tmpDir, 'simplified.glb')
  let current = sourceFile
  for (let i = 0; i < maxRounds; i++) {
    const currentTris = triCount(current)
    if (currentTris <= targetTris * 1.25) break
    const ratio = Math.min(1, targetTris / currentTris)
    run(['weld', current, i % 2 === 0 ? weldedA : weldedB])
    current = i % 2 === 0 ? weldedA : weldedB
    run(['simplify', current, simplified, '--ratio', ratio.toFixed(4), '--error', error])
    current = simplified
  }
  copyFileSync(current, outFile)
}

const MODELS = ['headstone-gothic', 'lantern', 'obelisk', 'celtic-cross', 'slab-cracked', 'gate', 'crypt']
// (lod, target tris, simplified texture max width, weld+simplify rounds, error)
// far's first run at a 400-tri target collapsed thin silhouettes (gothic arch,
// gate bars, crypt wings); 1200 keeps the field-grave silhouettes intact.
// gate/crypt are hero models: their far LODs need a higher target to hold the
// gate bars / crypt wings (see lod-diff.py)
const TARGETS = [
  ['mid', 3000, null, 2, '0.01'],
  ['far', 1200, 512, 3, '1'],
]
const HERO_FAR_TARGET = { gate: 2400, crypt: 2400, 'headstone-gothic': 2400 }
// gothic far collapsed its face panel at error 1.0 (interior drift, not silhouette);
// hero models simplify with a tighter error bound so the panel keeps its volume,
// lantern's thin frame drifted 3.6% mean off the full mesh at error 1.0 — every
// flagged model keeps a deviation cap so the geometric check stays in the clean band
const FAR_ERROR = { gate: '0.02', crypt: '0.02', lantern: '0.02', 'headstone-gothic': '0.008' }

mkdirSync(tmpDir, { recursive: true })
const rows = []
try {
  for (const name of MODELS) {
    const source = path.join(modelsDir, `${name}.glb`)
    const tris = triCount(source)
    rows.push({ file: `${name}.glb`, tris, bytes: statSync(source).size })
    for (const [lod, target, maxWidth, rounds, error] of TARGETS) {
      const thisTarget = lod === 'far' ? (HERO_FAR_TARGET[name] ?? target) : target
      const thisError = lod === 'far' ? (FAR_ERROR[name] ?? error) : error
      simplifyItr(source, path.join(tmpDir, 'simplified.glb'), thisTarget, thisError, rounds)
      const simplified = path.join(tmpDir, 'simplified.glb')
      let out = simplified
      if (maxWidth) {
        const resized = path.join(tmpDir, 'resized.glb')
        run(['resize', simplified, resized, '--width', maxWidth, '--height', maxWidth])
        out = resized
      }
      const dest = path.join(modelsDir, `${name}-${lod}.glb`)
      rmSync(dest, { force: true })
      copyFileSync(out, dest)
      rows.push({ file: `${name}-${lod}.glb`, tris: triCount(dest), bytes: statSync(dest).size })
    }
  }
} finally {
  rmSync(tmpDir, { recursive: true, force: true })
}

const width = Math.max(...rows.map((r) => r.file.length))
const trisW = Math.max(...rows.map((r) => String(r.tris).length))
const bytesW = Math.max(...rows.map((r) => String(r.bytes).length))
for (const row of rows) {
  console.log(
    `${row.file.padEnd(width)}  tris: ${String(row.tris).padStart(trisW)}  bytes: ${String(row.bytes).padStart(bytesW)}`,
  )
}
