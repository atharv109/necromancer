import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4186
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const errs = []
  page.on('pageerror', (e) => errs.push(`${e.message}\n${(e.stack || '').slice(0, 1600)}`))
  await page.goto('http://localhost:4186/')
  await page.waitForTimeout(5000)
  console.log(errs.slice(0, 3).join('\n===').slice(0, 2600) || 'no pageerror')
} finally { await browser.close(); if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r()))) }
