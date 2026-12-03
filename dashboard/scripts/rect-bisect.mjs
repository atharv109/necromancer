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
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
  await page.waitForTimeout(1500)
  const crop = (name) => page.screenshot({ path: `screenshots/review-71d204ae/bisect-${name}.png`, clip: { x: 0, y: 0, width: 360, height: 140 } })
  await crop('all')
  for (const sel of ['.world-grain', '.site-nav', '.rail', '.main-foot']) {
    const hidden = await page.evaluate((s) => {
      const els = [...document.querySelectorAll(s)]
      els.forEach((el) => (el.style.visibility = 'hidden'))
      return els.length
    }, sel)
    await crop(sel.replace(/[^a-z-]/g, ''))
    await page.evaluate((s) => { document.querySelectorAll(s).forEach((el) => (el.style.visibility = '')) }, sel)
    console.log(sel, 'hidden:', hidden)
  }
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
