/*
 * Walk-bug probe: does a sort+refresh pass fired while the page is scrolled
 * deep (inside or past a pin) corrupt later triggers' starts? Mirrors what a
 * late window 'load' event does during a slow visitor walk.
 */
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4186
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 30000 })
  await page.waitForTimeout(2500)

  const dump = async (tag) => {
    const r = await page.evaluate((t) => {
      const ST = window.__ST
      return {
        tag: t,
        y: window.scrollY,
        starts: ST.getAll().map((x) => ({
          t: (x.trigger?.className || '').toString().trim().split(/\s+/).slice(0, 2).join('.'),
          s: Math.round(x.start),
          e: Math.round(x.end),
          p: !!x.vars.pin,
        })),
      }
    }, tag)
    console.log(JSON.stringify(r))
  }

  await dump('fresh-load')

  // a late 'load' event while the visitor is parked inside the HOW pin
  await page.evaluate(() => window.scrollTo(0, 5000))
  await page.waitForTimeout(800)
  await page.evaluate(() => window.dispatchEvent(new Event('load')))
  await page.waitForTimeout(600)
  await dump('after-load-at-y5000')

  // same while parked past the rising pin
  await page.evaluate(() => window.scrollTo(0, 13000))
  await page.waitForTimeout(800)
  await page.evaluate(() => window.dispatchEvent(new Event('load')))
  await page.waitForTimeout(600)
  await dump('after-load-at-y13000')

  // and does an explicit sort+refresh heal it from here?
  await page.evaluate(() => { window.__ST.sort(); window.__ST.refresh() })
  await page.waitForTimeout(600)
  await dump('after-explicit-refresh-at-y13000')
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
