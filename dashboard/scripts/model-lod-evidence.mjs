/**
 * Turntable evidence for the Meshy LODs.
 *
 * Serves lodcheck.html through the vite dev server, screenshots each model/lod/angle
 * (7 models x 3 LODs x 3 angles), then reports per (model, angle) the mean absolute
 * pixel difference of each LOD against the full model — a silhouette/texture drift
 * signal; a LOD whose silhouette collapses shows up as a large diff.
 *
 * Run from dashboard/: node scripts/model-lod-evidence.mjs [model]
 * PNGs land in ../runs/meshy-evidence/lods/. A MODEL argument limits one run
 * to that model so a capture can be chunked per model (one browser per process);
 * all 7 models run when the argument is omitted.
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'
import { chromium } from 'playwright'

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const worktreeRoot = path.resolve(dashboardRoot, '..')
const outDir = path.join(worktreeRoot, 'runs', 'meshy-evidence', 'lods')
mkdirSync(outDir, { recursive: true })

const modelFilter = process.argv[2] ?? null
const MODELS = ['headstone-gothic', 'lantern', 'obelisk', 'celtic-cross', 'slab-cracked', 'gate', 'crypt']
  .filter((model) => !modelFilter || model === modelFilter)
const LODS = ['full', 'mid', 'far']
const angles = ['a', 'b', 'c']

const server = await createServer({
  root: dashboardRoot,
  server: { host: '127.0.0.1', port: 5184, strictPort: true },
  logLevel: 'error',
})
await server.listen()
const base = 'http://127.0.0.1:5184'

// vite resolves deps on first request; wait until it actually answers
for (let i = 0; i < 240; i++) {
  try {
    const res = await fetch(base)
    if (res.ok) break
  } catch {}
  await new Promise((resolve) => setTimeout(resolve, 500))
}
if (!(await fetch(base).then((r) => r.ok).catch(() => false))) throw new Error('vite dev server never answered')

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 560, height: 560 } })
page.on('pageerror', (error) => console.error('pageerror:', error.message))
page.on('console', (m) => { if (m.type() === 'error') console.error('console.error:', m.text()) })
const diffs = []
try {
  for (const model of MODELS) {
    // field-distance framing (far away, small on screen): where far LODs actually
    // run in the instanced graveyard; the close frames document the LOD's limit
    for (const [lod, angle] of [['full', 'a'], ['mid', 'a'], ['far', 'a']]) {
      const url = `${base}/lodcheck.html?model=${model}&lod=${lod}&angle=${angle}&dist=4`
      await page.goto(url, { timeout: 90000 })
      const note = page.locator('#note')
      try {
        await note.getByText(/^ready\|/).waitFor({ timeout: 90000 })
      } catch {
        console.error(`TIMEOUT at ${url}, note="${await note.innerText()}"`)
        throw new Error(`no ready for ${model}/${lod}/${angle} field`)
      }
      const label = (await note.innerText()).trim()
      await page.evaluate(() => { (document.getElementById('note') ?? {}).textContent = '' })
      await page.screenshot({ path: path.join(outDir, `${model}-${lod}-d.png`) })
      diffs.push({ model, lod, angle: 'd', label, pngPath: path.join(outDir, `${model}-${lod}-d.png`) })
    }
    for (const lod of LODS) {
      for (const angle of angles) {
        const url = `${base}/lodcheck.html?model=${model}&lod=${lod}&angle=${angle}`
        await page.goto(url, { timeout: 90000 })
        const note = page.locator('#note')
        try {
          await note.getByText(/^ready\|/).waitFor({ timeout: 90000 })
        } catch {
          console.error(`TIMEOUT at ${url}, note="${await note.innerText()}"`)
          throw new Error(`no ready for ${model}/${lod}/${angle}`)
        }
        const label = (await note.innerText()).trim()
        // hide the overlay note so evidence frames contain only the render
        await page.evaluate(() => { (document.getElementById('note') ?? {}).textContent = '' })
        const pngPath = path.join(outDir, `${model}-${lod}-${angle}.png`)
        await page.screenshot({ path: pngPath })
        console.log(`${label}`)
        diffs.push({ model, lod, angle, label, pngPath })
      }
  }
  }
} finally {
  await browser.close()
  if (server.httpServer) await new Promise((resolve) => server.httpServer.close(resolve))
}

// pixel drift vs the full LOD is computed by scripts/lod-diff.py (PIL)
writeFileSync(path.join(outDir, 'turntable-log.json'), JSON.stringify(diffs, null, 2))
console.log(`evidence: ${outDir} (${diffs.length} frames)`)
// the finally block closed browser + server, but vite/playwright handles can
// keep the process alive on Windows; exit explicitly so chunked runs return
process.exit(0)
