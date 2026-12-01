/**
 * One-off beat check: jump to specific explainer beats + the gate hero and
 * screenshot each, to verify the ghost/crack/tally/seal review fixes.
 * Run: node scripts/beat-check.mjs (vite preview serving the fresh dist)
 */
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'

const out = 'C:/Users/athar/OneDrive/Desktop/necromancer-models/runs/beat-check'
mkdirSync(out, { recursive: true })

// EX window 0.1043..0.4724 -> local t of each explainer beat
const EX = { start: 170 / 1630, end: 770 / 1630 }
const beats = [
  ['t01-alive', EX.start + (EX.end - EX.start) * 0.02],
  ['t08-tally', EX.start + (EX.end - EX.start) * 0.08],
  ['t49-crack', EX.start + (EX.end - EX.start) * 0.49],
  ['t65-low', EX.start + (EX.end - EX.start) * 0.65],
  ['t81-proof-seal', EX.start + (EX.end - EX.start) * 0.81],
  ['pull', 0.465],
]

const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11'] })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
await page.goto('http://localhost:4179/?measure=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })

const lenis = await page.evaluate(() => window.__necroLenis.limit)
console.log('limit', lenis)

for (const [name, target] of beats) {
  await page.evaluate((t) => {
    window.__necroLenis.scrollTo(Math.round(t * window.__necroLenis.limit), { immediate: true, force: true })
  }, target)
  await page.waitForTimeout(1800)
  await page.screenshot({ path: `${out}/${name}.png`, timeout: 120000 })
  console.log(name, 'at', target.toFixed(4))
}

await browser.close()
console.log('beat-check done')
