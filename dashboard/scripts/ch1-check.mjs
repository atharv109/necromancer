/**
 * Chapter-1 visitor check: real mouse moves on the hero (the cursor ghost must
 * follow from first paint), real wheel scrolling through the pinned pass-through,
 * desktop + phone screenshots, and the .hero-meta box for the contrast measure.
 * Output: screenshots/ch1-check/ and ch1-check.json.
 * Run after: npm run build — node scripts/ch1-check.mjs
 */
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4182
const base = `http://127.0.0.1:${port}`
const out = path.resolve('screenshots', 'ch1-check')
rmSync(out, { recursive: true, force: true })
mkdirSync(out, { recursive: true })

const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const errors = []
let browser
const result = { errors: [] }
try {
  browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`) })
  await page.goto(`${base}/`)
  await page.waitForSelector('.home25d .ch-hero .hero-text')
  await page.waitForFunction(() => {
    const img = document.querySelector('.layer-sky img')
    return img && img.complete && img.naturalWidth > 0
  }, null, { timeout: 30000 })
  await page.waitForTimeout(800)

  // ghost visible at first paint
  const ghostAt = () => page.evaluate(() => {
    const g = document.querySelector('.home25d .ghost')
    const m = new DOMMatrixReadOnly(getComputedStyle(g).transform)
    return { x: m.m41, y: m.m42, opacity: parseFloat(getComputedStyle(g).opacity) }
  })
  result.ghostInitial = await ghostAt()
  // real mouse moves: to the gate centre, then elsewhere
  await page.mouse.move(1340, 700)
  await page.waitForTimeout(600)
  const at1 = await ghostAt()
  await page.mouse.move(560, 380)
  await page.waitForTimeout(700)
  const at2 = await ghostAt()
  result.ghostFollow = { afterGateMove: at1, afterSecondMove: at2 }

  await page.screenshot({ path: path.join(out, 'hero-desktop.png') })
  result.metaBox = await page.evaluate(() => {
    const r = document.querySelector('.home25d .hero-meta').getBoundingClientRect()
    return [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]
  })
  result.titleBox = await page.evaluate(() => {
    const r = document.querySelector('.home25d .hero-title').getBoundingClientRect()
    return [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]
  })

  // wheel scroll through the pinned hero and capture the doors opening
  const frames = []
  for (let i = 1; i <= 12; i++) {
    await page.mouse.wheel(0, 400)
    await page.waitForTimeout(180)
    if (i === 4 || i === 8) {
      await page.waitForTimeout(400)
      const name = `hero-scroll-${String(i).padStart(2, '0')}.png`
      await page.screenshot({ path: path.join(out, name) })
      frames.push(name)
    }
  }
  result.scrollFrames = frames

  // phone width
  const phone = await browser.newPage({ viewport: { width: 390, height: 844 } })
  phone.on('pageerror', (e) => errors.push(`phone pageerror: ${e.message}`))
  phone.on('console', (m) => { if (m.type() === 'error') errors.push(`phone console: ${m.text()}`) })
  await phone.goto(`${base}/`)
  await phone.waitForFunction(() => {
    const img = document.querySelector('.layer-sky img')
    return img && img.complete && img.naturalWidth > 0
  }, null, { timeout: 30000 })
  await phone.waitForTimeout(800)
  await phone.screenshot({ path: path.join(out, 'hero-phone.png') })
  await phone.close()

  result.errors = errors
  writeFileSync(path.join(out, 'ch1-check.json'), JSON.stringify(result, null, 2))
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
