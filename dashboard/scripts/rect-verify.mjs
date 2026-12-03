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
  const crop = (n) => page.screenshot({ path: `screenshots/review-71d204ae/verify-${n}.png`, clip: { x: 0, y: 0, width: 360, height: 140 } })
  await crop('top')
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
  await page.waitForTimeout(1800)
  await crop('bottom')
  const r = await page.evaluate(() => {
    const s = document.querySelector('.world-grain')?.getBoundingClientRect()
    return s ? `l${Math.round(s.left)} t${Math.round(s.top)} r${Math.round(s.right)} b${Math.round(s.bottom)}` : 'missing'
  })
  console.log('grain rect:', r)
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
