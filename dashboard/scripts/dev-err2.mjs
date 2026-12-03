import { chromium } from 'playwright'
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const bad = []
  page.on('response', (r) => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url().slice(-90)}`) })
  const errs = []
  page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text().slice(0, 400)) })
  await page.goto('http://localhost:4190/')
  await page.waitForTimeout(5000)
  const html = await page.evaluate(() => document.body.children.length + ':' + !!document.querySelector('#root'))
  const rootHtml = await page.evaluate(() => (document.getElementById('root')?.innerHTML || '').slice(0, 300))
  console.log(JSON.stringify({ html, rootHtml, bad: bad.slice(0, 8), errs: errs.slice(0, 4) }, null, 1))
} finally { await browser.close() }
