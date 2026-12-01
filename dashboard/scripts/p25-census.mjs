/** Scratch: FULL object census at a beat + one-real-frame renderer.info. */
import { chromium } from 'playwright'
const p = Number(process.argv[2] || '0.25')
const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11', '--disable-renderer-backgrounding', '--disable-features=CalculateNativeWinOcclusion'] })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await page.goto('http://localhost:4179/?measure=1&perf=1&dpr=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })
await page.waitForTimeout(2000)
await page.evaluate((p) => window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * p), { immediate: true, force: true }), p)
await page.waitForTimeout(3500)
const out = await page.evaluate(() => {
  const scene = window.__necroScene
  if (!scene) return 'no __necroScene'
  const rows = []
  scene.traverse((o) => {
    const g = o.geometry
    if (!g) return
    const inst = o.isInstancedMesh ? o.count : 1
    const tris = g.index ? g.index.count / 3 : g.attributes.position?.count / 3 || 0
    rows.push({ name: o.name || o.type, inst, tris: Math.round(tris), total: Math.round(tris * inst), visible: o.visible, isInst: !!o.isInstancedMesh })
  })
  return new Promise((resolve) => {
    const renderer = window.__necroRenderer
    renderer.info.autoReset = true
    renderer.info.reset()
    const orig = renderer.render.bind(renderer)
    let done = false
    renderer.render = (scene2, camera2) => {
      orig(scene2, camera2)
      if (renderer.info.render.calls > 60 && !done) {
        done = true
        renderer.render = orig
        resolve({ frame: { calls: renderer.info.render.calls, triangles: renderer.info.render.triangles }, objects: rows.length })
      }
    }
    setTimeout(() => resolve({ frame: null, objects: rows.length }), 6000)
  }).then((frameInfo) => {
    const tier = {}
    for (const r of rows) {
      const t = r.isInst && r.tris <= 20 ? 'box' : r.isInst && r.tris >= 400 && r.tris <= 560 ? 'far' : r.isInst && r.tris >= 900 && r.tris <= 2200 ? 'mid' : r.isInst ? 'instanced-other' : r.tris > 5000 ? 'hero/terrain' : 'detail'
      const b = (tier[t] ??= { objects: 0, instances: 0, trisIfAllDrawn: 0 })
      b.objects++; b.instances += r.inst; b.trisIfAllDrawn += r.total
    }
    return { ...frameInfo, tier }
  })
})
console.log(JSON.stringify(out, null, 1))
await browser.close().catch(() => {})
console.log('census done')
