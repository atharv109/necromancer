import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4186
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 30000 })
  await page.waitForTimeout(2000)
  const crop = (name) => page.screenshot({ path: `screenshots/review-71d204ae/layers-${name}.png`, clip: { x: 0, y: 0, width: 360, height: 140 } })
  // stay at top of page (hero) — the user saw it on several screens including up here
  for (const sel of ['none', '.world-dawn', '.world-hills', '.world-ground', '.world-ground-risen']) {
    if (sel !== 'none') {
      await page.evaluate((s) => { document.querySelectorAll(s).forEach((el) => (el.style.visibility = 'hidden')) }, sel)
    }
    await crop(sel.replace(/[^a-z-]/g, '') || 'base')
    if (sel !== 'none') {
      await page.evaluate((s) => { document.querySelectorAll(s).forEach((el) => (el.style.visibility = '')) }, sel)
    }
  }
  console.log('done')
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
