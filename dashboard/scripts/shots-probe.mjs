/** Scratch: screenshots at given scroll beats. Usage: node scripts/shots-probe.mjs 0.25 0.5 ... */
import { chromium } from 'playwright'
const beats = process.argv.slice(2).map(Number)
const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11', '--disable-renderer-backgrounding', '--disable-features=CalculateNativeWinOcclusion'] })
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } })
await page.goto('http://localhost:4179/?measure=1&perf=1&dpr=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })
await page.waitForTimeout(2000)
for (const p of beats) {
  await page.evaluate((p) => window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * p), { immediate: true, force: true }), p)
  await page.waitForTimeout(3500)
  await page.screenshot({ path: `../runs/chunk-v-${Math.round(p * 10000)}.png` })
  const perf = await page.evaluate(() => ({ ...window.__necroPerf }))
  console.log(JSON.stringify({ p, perf }))
}
await browser.close().catch(() => {})
console.log('shots done')
