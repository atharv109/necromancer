/*
 * Chapter-boundary frame capture for the review pass. Jump+settle (scrub 0.6
 * catches up in ~1s), several points across every pair of chapters.
 * Output: screenshots/review-71d204ae/
 */
import { mkdirSync, rmSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4185
const out = path.resolve('screenshots', 'review-71d204ae')
rmSync(out, { recursive: true, force: true })
mkdirSync(out, { recursive: true })

const BOUNDS = [
  ['hero-how', 2600, 3200, 3600, 4100],
  ['how-demo', 6300, 6700, 7000, 7400],
  ['demo-rising', 8400, 8900, 9400],
  ['rising-spellbook', 12100, 12500, 12900, 13300],
  ['spellbook-kiro', 13500, 13900, 14300],
  ['kiro-explore', 14900, 15300, 15700, 16100],
]

const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  for (const [vp, tag] of [[{ width: 1920, height: 1080 }, 'desktop'], [{ width: 390, height: 844 }, 'phone']]) {
    const page = await browser.newPage({ viewport: vp })
    await page.goto(`http://127.0.0.1:${port}/`)
    await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 30000 })
    await page.waitForTimeout(2500)
    for (const [name, ...ys] of BOUNDS) {
      for (let i = 0; i < ys.length; i++) {
        await page.evaluate((y) => window.scrollTo(0, y), ys[i])
        await page.waitForTimeout(1700)
        const file = path.join(out, `${tag}-xb-${name}-${i + 1}.png`)
        await page.screenshot({ path: file })
      }
      console.log(`${tag}: ${name} done`)
    }
    // chapter middles for items 2/5/6 (wheel layout, ezodf beats, graves waves)
    for (const [name, y] of [['mid-how', 5000], ['mid-demo', 7600], ['mid-rising-25', 9640], ['mid-rising-50', 10500], ['mid-rising-75', 11350], ['mid-rising-100', 12200], ['mid-spellbook', 12700], ['mid-kiro-1', 14000], ['mid-kiro-2', 15100], ['mid-explore', 16000]]) {
      await page.evaluate((y2) => window.scrollTo(0, y2), y)
      await page.waitForTimeout(1700)
      await page.screenshot({ path: path.join(out, `${tag}-${name}.png`) })
    }
    await page.screenshot({ path: path.join(out, `${tag}-final.png`) })
    const sw = await page.evaluate(() => {
      window.scrollTo(0, 0)
      return document.documentElement.scrollWidth
    })
    console.log(`${tag}: scrollWidth=${sw} (viewport ${vp.width})`)
    await page.close()
    console.log(`${tag}: pass complete`)
  }
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
