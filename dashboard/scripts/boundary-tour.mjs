/*
 * Boundary tour: captures one frame at every chapter boundary so the no-hard-
 * cuts check is visual. Scroll is settled (smooth-walked) before each capture.
 * Output: screenshots/int-check/xb-*.png
 */
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4185
const out = 'screenshots/int-check'
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 30000 })
  await page.waitForTimeout(2500)

  // smooth-walk to the target y (settles scrub), then capture
  const capture = async (name, targetY) => {
    await page.evaluate((y) => {
      const step = () => {
        const remaining = y - window.scrollY
        if (Math.abs(remaining) < 40) return
        window.scrollBy(0, Math.max(-500, Math.min(500, remaining * 0.25)))
        requestAnimationFrame(step)
      }
      step()
    }, targetY)
    await page.waitForFunction((y) => Math.abs(window.scrollY - y) < 60, null, targetY)
    await page.waitForTimeout(1600)
    await page.screenshot({ path: `${out}/${name}.png` })
    console.log(`${name} @ y${await page.evaluate(() => Math.round(window.scrollY))}`)
  }

  await capture('xb-hero-how', 3450)
  await capture('xb-how-demo', 6800)
  await capture('xb-demo-rising', 8850)
  await capture('xb-rising-spellbook', 12640)
  await capture('xb-spellbook-kiro', 13420)
  await capture('xb-kiro-explore', 15500)
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
