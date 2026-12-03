import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4186
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const errs = []
  page.on('pageerror', (e) => errs.push(`PAGEERROR: ${e.message}\n${(e.stack || '').slice(0, 500)}`))
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') { const l = m.location(); errs.push(`${m.type()}: ${m.text().slice(0, 200)} @${l.url}:${l.lineNumber}:${l.columnNumber}`) } })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForTimeout(3500)
  const mounted = await page.evaluate(() => ({
    world: !!document.querySelector('.world-stage'),
    hero: !!document.querySelector('.ch-hero'),
    kiro: !!document.querySelector('.ch-kiro'),
    demoWhy: document.querySelectorAll('.demo-why-beat').length,
  }))
  console.log(JSON.stringify({ mounted, errs: errs.slice(0, 10) }, null, 1))
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
