/**
 * Perf measurement probe (scratch, uncommitted). Launches Chrome with the
 * anti-throttle flags so rAF measures reality (perf brief), loads ?stats (old
 * build) or ?perf=1 (new build), and at three beats reports fps (2.5s rAF
 * count) + window.__necroStats / __necroPerf.
 * Usage: node scripts/perf-probe.mjs [old|new] [port]
 */
import { chromium } from 'playwright'

const target = process.argv[2] || 'new'
const port = process.argv[3] || '4179'
// 'old' [port] = local preview of the pre-perf dist; 'old:<url>' = any old build URL
const isOld = target === 'old' || target.startsWith('old:')
const base = target.startsWith('old:') ? target.slice(4) : `http://localhost:${port}`
const build = isOld ? 'old' : 'new'
const browser = await chromium.launch({
  headless: false,
  args: [
    '--use-angle=d3d11',
    '--disable-renderer-backgrounding',
    '--disable-background-timer-throttling',
    '--disable-backgrounding-occluded-windows',
    // Windows: native window occlusion detection throttles rAF for overlapped windows
    '--disable-features=CalculateNativeWinOcclusion',
  ],
})
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
// measure=1 arms the lenis hook + dpr override; stats on the old build, perf+ on the new
const query = isOld ? 'measure=1&stats=1' : 'measure=1&perf=1'
await page.goto(`${base}/?${query}`, { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })

const beats = [0.25, 0.5, 0.79]
for (const p of beats) {
  await page.bringToFront()
  await page.evaluate(
    (p) =>
      window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * p), { immediate: true, force: true }),
    p,
  )
  await page.waitForTimeout(2500)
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
  const statsKey = query === 'stats' ? '__necroStats' : '__necroPerf'
  const stats = await page.evaluate((key) => window[key] ?? null, statsKey)
  console.log(JSON.stringify({ build, p, fps, stats }))
}
await browser.close().catch(() => {})
console.log('perf-probe done')
