import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4186
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const errs = []
  const bad = []
  page.on('response', (r) => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url().slice(-70)}`) })
  page.on('pageerror', (e) => errs.push(`PAGEERROR: ${String(e.message).slice(0, 300)}`))
  page.on('console', (m) => { if (m.type() === 'error') errs.push(`console: ${m.text().slice(0, 250)}`) })
  await page.goto('http://127.0.0.1:4186/')
  for (const t of [500, 1500, 3000, 5000]) {
    await page.waitForTimeout(t === 500 ? 500 : 1000)
    const m = await page.evaluate(() => ({ w: !!document.querySelector('.world-stage'), h: !!document.querySelector('.ch-hero') }))
    console.log(t, JSON.stringify(m))
  }
  console.log('errs:', JSON.stringify(errs.slice(0, 6)))
  console.log('bad:', JSON.stringify(bad.slice(0, 8)))
} finally { await browser.close(); if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r()))) }
