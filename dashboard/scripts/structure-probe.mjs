/** Scratch: print the (calls, tris) of 80 consecutive renderer.render calls at a beat. */
import { chromium } from 'playwright'
const q = process.argv[2] || 'dpr=1'
const p = Number(process.argv[3] || '0.5')
const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11', '--disable-renderer-backgrounding', '--disable-features=CalculateNativeWinOcclusion'] })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await page.goto(`http://localhost:4179/?measure=1&perf=1&${q}`, { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })
await page.waitForTimeout(2000)
await page.evaluate((p) => window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * p), { immediate: true, force: true }), p)
await page.waitForTimeout(3500)
const out = await page.evaluate(
  () =>
    new Promise((res) => {
      const renderer = window.__necroRenderer
      const samples = []
        renderer.info.autoReset = true
      const orig = renderer.render.bind(renderer)
      renderer.render = (scene, camera) => {
        orig(scene, camera)
        samples.push([renderer.info.render.calls, renderer.info.render.triangles, renderer.info.autoClear === undefined ? null : scene.isScene && scene.__tag ? scene.__tag : null, scene.isScene === true])
        if (samples.length >= 80) {
          renderer.render = orig
          res(samples)
        }
      }
      setTimeout(() => res(samples), 6000)
    }),
)
console.log(JSON.stringify(out))
await browser.close().catch(() => {})
