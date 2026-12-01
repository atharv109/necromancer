/**
 * FPS probe: headed (like the walk), ?measure=1; at three busy beats along the
 * page, counts requestAnimationFrame ticks for 2.5s and prints frames/sec.
 * Scratch measurement script (uncommitted). Run: node scripts/fps-probe.mjs
 */
import { chromium } from 'playwright'

const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11'] })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await page.goto('http://localhost:4179/?measure=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })

// three samples: mid EX (busy stone beat), pull-back, late chapter rising
const beats = [0.25, 0.45, 0.85]
for (const p of beats) {
  await page.evaluate(
    (p) =>
      window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * p), { immediate: true, force: true }),
    p,
  )
  await page.waitForTimeout(2200)
  await page.bringToFront()
  await page.waitForTimeout(500)
  const fps = await page.evaluate(
    () =>
      new Promise((resolve) => {
        let n = 0
        const t0 = performance.now()
        const tick = () => {
          n++
          if (performance.now() - t0 < 2500) requestAnimationFrame(tick)
          else resolve(Math.round((n / (performance.now() - t0)) * 1000))
        }
        requestAnimationFrame(tick)
      }),
  )
  console.log(`p=${p} fps=${fps}`)
}
await browser.close().catch(() => {})
console.log('fps-probe done')
