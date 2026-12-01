/**
 * One-cycle scene measure (scratch, uncommitted). At each beat, wraps the
 * renderer and samples exactly ONE composer cycle (40 calls), reporting the
 * scene pass (calls/tris), total pass count and total triangles per cycle.
 * Usage: node scripts/cycle-probe.mjs [dpr] [low]
 */
import { chromium } from 'playwright'

const dpr = process.argv[2] || '1'
const low = process.argv[3] === 'low' ? '&low=1' : ''
const browser = await chromium.launch({
  headless: false,
  args: [
    '--use-angle=d3d11',
    '--disable-renderer-backgrounding',
    '--disable-background-timer-throttling',
    '--disable-backgrounding-occluded-windows',
    '--disable-features=CalculateNativeWinOcclusion',
  ],
})
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await page.goto(`http://localhost:4179/?measure=1&perf=1&dpr=${dpr}${low}`, { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })
await page.waitForTimeout(2000)

for (const p of [0.25, 0.5, 0.79]) {
  await page.evaluate((p) => window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * p), { immediate: true, force: true }), p)
  await page.waitForTimeout(3500)
  const out = await page.evaluate(
    (p) =>
      new Promise((res) => {
        const renderer = window.__necroRenderer
        const samples = []
        renderer.info.autoReset = true
        const orig = renderer.render.bind(renderer)
        renderer.render = (scene, camera) => {
          const t0 = performance.now()
          orig(scene, camera)
          samples.push({
            ms: Math.round(performance.now() - t0),
            calls: renderer.info.render.calls,
            tris: renderer.info.render.triangles,
          })
          if (samples.length >= 40) {
            renderer.render = orig
            let tris = 0
            for (const s of samples) tris += s.tris
            const scenePass = samples.reduce((a, b) => (a.tris > b.tris ? a : b), samples[0])
            res({ p, cycles: 40, sceneCalls: scenePass.calls, sceneTris: scenePass.tris, cycleTris: tris, maxMs: Math.max(...samples.map((s) => s.ms)), perf: { ...window.__necroPerf } })
          }
        }
        setTimeout(() => res({ p, samples: samples.length, partial: true }), 6000)
      }),
    p,
  )
  console.log(JSON.stringify(out).slice(0, 400))
}
await browser.close().catch(() => {})
console.log('cycle-probe done')
