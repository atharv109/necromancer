/*
 * Full-page swipe on iPhone 13 WebKit. Build first, then:
 *   node scripts/qa/touch-swipe.mjs [--video <dir>]
 * Playwright WebKit has no native swipe, so each swipe is touch events plus
 * finger-sized scroll steps and decaying momentum. That drives the page's own
 * touch code, but not iOS's compositor or toolbar.
 */
import { readFile } from 'node:fs/promises'
import { webkit, devices } from 'playwright'
import { preview } from 'vite'

const video = process.argv.includes('--video') ? process.argv[process.argv.indexOf('--video') + 1] : null
const src = await readFile(new URL('../snap-check.mjs', import.meta.url), 'utf8')
const probe = new Function(src.slice(src.indexOf('const probe ='), src.indexOf('const server =')) + '\nreturn probe')()

const port = 4305
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true }, logLevel: 'silent' })
const browser = await webkit.launch()
const errors = []
try {
  const context = await browser.newContext({ ...devices['iPhone 13'], ...(video && { recordVideo: { dir: video, size: devices['iPhone 13'].viewport } }) })
  const page = await context.newPage()
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForSelector('.ch-explore')
  await page.waitForTimeout(3500)

  const swipe = (distance) => page.evaluate(async (distance) => {
    const frame = () => new Promise((r) => setTimeout(r, 16))
    const target = document.elementFromPoint(innerWidth / 2, innerHeight / 2) ?? document.body
    const fire = (type) => target.dispatchEvent(new Event(type, { bubbles: true }))
    fire('touchstart')
    for (let i = 0; i < 10; i++) { window.scrollBy(0, distance / 10); fire('touchmove'); await frame() }
    fire('touchend')
    for (let v = distance / 12; Math.abs(v) > 1; v *= 0.9) { window.scrollBy(0, v); await frame() }
    return target.isConnected
  }, distance)

  let stuck = 0
  for (let i = 0; i < 80; i++) {
    const before = await page.evaluate(() => Math.round(scrollY))
    const connected = await swipe(i % 3 === 2 ? 130 : 280)
    await page.waitForTimeout(1500)
    const r = await page.evaluate(probe)
    const moved = Math.round(r.y) - before
    console.log(i, 'y', Math.round(r.y), 'moved', moved, 'at', r.at, connected ? '' : 'TARGET-REMOVED', r.bad.slice(0, 3).join(' | '))
    if (r.bad.length) {
      // late, or stopped for good?
      let ms = 1500, late = r
      while (late.bad.length && ms < 8000) { await page.waitForTimeout(500); ms += 500; late = await page.evaluate(probe) }
      console.log('   ', late.bad.length ? `NEVER RESTS y=${Math.round(late.y)} ${late.bad[0]}` : `rests by ${ms}ms at y=${Math.round(late.y)} ${late.at}`)
    }
    if (r.y >= r.max - 3) { console.log('REACHED END', r.max); break }
    stuck = moved < 3 ? stuck + 1 : 0
    if (stuck === 3) { console.log('STUCK at', Math.round(r.y), 'of', r.max); break }
  }
  console.log('errors', JSON.stringify(errors))
  await context.close()
  if (video) console.log('video', await page.video().path())
} finally {
  await browser.close()
  await new Promise((r) => server.httpServer.close(r))
}
