/**
 * Decimate field-variant far GLBs to the perf-brief's ~300-500 tri tier.
 * Scratch, uncommitted. Usage: node scripts/decimate-far.mjs <name-lod> [...]
 * obelisk/celtic-cross need simplifySloppy: Meshy bakes per-face normals so
 * every vertex is unique and nothing welds — sloppy hashes position only.
 * Silhouette-only tier (32-96 units in fog), so seams are fine.
 */
import { NodeIO, Accessor } from '@gltf-transform/core'
import { EXTTextureWebP, KHRTextureTransform } from '@gltf-transform/extensions'
import { weld, simplify, prune } from '@gltf-transform/functions'
const { MeshoptSimplifier } = await import('meshoptimizer')

const io = new NodeIO()
  .registerExtensions([EXTTextureWebP, KHRTextureTransform])
  .registerDependencies({ 'meshopt.decoder': [], 'meshopt.encoder': [] })

for (const name of process.argv.slice(2)) {
  const src = `public/models/${name}.glb`
  const doc = await io.read(src)
  const tris0 = doc
    .getRoot()
    .listMeshes()
    .flatMap((m) => m.listPrimitives())
    .reduce((n, p) => n + p.getIndices().getCount() / 3, 0)
  if (name.includes('far') || process.env.FORCE_SLOPPY) {
    for (const mesh of doc.getRoot().listMeshes()) {
      for (const prim of mesh.listPrimitives()) {
        await MeshoptSimplifier.ready
        const idx = Uint32Array.from(prim.getIndices().getArray())
        const pos = prim.getAttribute('POSITION').getArray().slice(0)
        const remap = MeshoptSimplifier.generatePositionRemap(pos, 3) // Int32Array[vertCount] -> compact id
        const remapped = Uint32Array.from(idx, (i) => remap[i])
        const target = Math.min(idx.length - 3, Math.max(Number(process.env.MINTRIS ?? 500), Math.round((idx.length / 3) * 0.09)) * 3)
        const [out] = MeshoptSimplifier.simplifySloppy(remapped, pos, 3, null, target, Number(process.env.SERR ?? 0.3))
        // survivors live in remap space; first original index per remap id keeps its attributes
        const first = new Map()
        for (let i = 0; i < remap.length; i++) if (!first.has(remap[i])) first.set(remap[i], i)
        const used = [...new Set(out)]
        const newId = new Map(used.map((v, i) => [v, i]))
        for (const semantic of prim.listSemantics()) {
          const attr = prim.getAttribute(semantic)
          const src2 = attr.getArray()
          const itemSize = attr.getElementSize()
          const dst = new Float32Array(used.length * itemSize)
          used.forEach((rid, i) => dst.set(src2.subarray(first.get(rid) * itemSize, (first.get(rid) + 1) * itemSize), i * itemSize))
          const fresh = doc.createAccessor()
          fresh.setType(attr.getType()).setArray(dst)
          prim.setAttribute(semantic, fresh)
        }
        const idxArr = Uint32Array.from(out, (v) => newId.get(v))
        const idxAcc = doc.createAccessor()
        idxAcc.setType('SCALAR').setArray(idxArr)
        prim.setIndices(idxAcc)
      }
    }
    doc.transform(prune())
  } else {
    await doc.transform(
      weld({}),
      simplify({ simplifier: MeshoptSimplifier, ratio: Number(process.env.RATIO ?? 0.05), error: Number(process.env.ERROR ?? 0.5) }),
    )
  }
  const prims = doc.getRoot().listMeshes().flatMap((mesh) => mesh.listPrimitives())
  let vertCount = 0
  let tris = 0
  for (const p of prims) {
    vertCount += p.getAttribute('POSITION').getCount()
    tris += p.getIndices().getCount() / 3
  }
  console.log(`${name}: ${Math.round(tris0)} -> ${tris} tris (${vertCount} verts)`)
  await io.write(src, doc)
}
await new Promise((r) => setTimeout(r, 1000))
console.log('decimate-far done')
