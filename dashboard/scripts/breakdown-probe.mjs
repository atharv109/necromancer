/** Scratch: per-mesh triangle breakdown at one beat. Usage: node scripts/breakdown-probe.mjs [p] */
import { chromium } from 'playwright'
const p = Number(process.argv[2] || '0.5')
const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11', '--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-features=CalculateNativeWinOcclusion'] })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await page.goto('http://localhost:4179/?measure=1&perf=1&dpr=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })
await page.waitForTimeout(2000)
await page.evaluate((p) => window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * p), { immediate: true, force: true }), p)
await page.waitForTimeout(3500)
const out = await page.evaluate(() => {
  const rows = []
  window.__necroScene?.traverse?.((o) => {})
  const scene = window.__necroScene
  if (!scene) return 'no __necroScene'
  scene.traverse((o) => {
    const g = o.geometry
    if (!g) return
    const inst = o.isInstancedMesh ? o.count : 1
    const tris = g.index ? g.index.count / 3 : g.attributes.position?.count / 3 || 0
    rows.push({ name: o.name || o.type, geom: g.name || '', type: o.isInstancedMesh ? 'instanced' : o.type, inst, tris: Math.round(tris), total: Math.round(tris * inst), visible: o.visible })
  })
  rows.sort((a, b) => b.total - a.total)
  return rows.slice(0, 30)
})
console.log(JSON.stringify(out, null, 1))
await browser.close().catch(() => {})
