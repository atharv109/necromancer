/*
 * Cold-reload determinism check (t7r's race): five full reloads; after each,
 * verify all four pins registered with correct, tiling starts and capture the
 * rising->spellbook boundary frame.
 */
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4187
mkdirSync('screenshots/review-71d204ae/cold', { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  for (let i = 1; i <= 5; i++) {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
    await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: 'load' })
    await page.waitForFunction(() => {
      return performance.now() > 600 || !!document.querySelector('.ch-kiro')
    }, null, { timeout: 30000 })
    await page.waitForTimeout(3200)
    const dump = await page.evaluate(() => {
      const ST = window.__ST
      const pins = ST ? ST.getAll().filter((t) => t.vars.pin) : []
      const s = (el) => Math.min(...pins.filter((p) => (p.trigger?.className || '').includes(el)).map((t) => Math.round(t.start)))
      const exp = pins.find((p) => (p.trigger?.className || '').includes('explore-pin'))
      const ris = pins.find((p) => (p.trigger?.className || '').includes('ch-rising'))
      return { count: ST ? ST.getAll().length : 0, pins: pins.length, rising: ris ? Math.round(ris.start) : -1, explore: exp ? Math.round(exp.start) : -1, doc: document.documentElement.scrollHeight }
    })
    // boundary frame at the rising->spellbook seam
    await page.evaluate(() => window.scrollTo(0, 12640))
    await page.waitForTimeout(1700)
    await page.screenshot({ path: `screenshots/review-71d204ae/cold/cold-${i}.png` })
    console.log(`reload ${i}: ${JSON.stringify(dump)}`)
    await page.close()
  }
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
