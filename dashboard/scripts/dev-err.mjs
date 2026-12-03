import { chromium } from 'playwright'
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const errs = []
  page.on('pageerror', (e) => errs.push(`PAGEERROR: ${e.message}\n${(e.stack || '').slice(0, 1200)}`))
  page.on('console', (m) => { if (m.type() === 'error') errs.push(`console: ${m.text().slice(0, 600)}`) })
  await page.goto('http://localhost:4190/')
  await page.waitForTimeout(4000)
  const mounted = await page.evaluate(() => ({
    world: !!document.querySelector('.world-stage'), hero: !!document.querySelector('.ch-hero'),
    kiro: !!document.querySelector('.ch-kiro'),
  }))
  console.log(JSON.stringify({ mounted, n: errs.length }))
  console.log(errs.slice(0, 6).join('\n---\n'))
} finally { await browser.close() }
