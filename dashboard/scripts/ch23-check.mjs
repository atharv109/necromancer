/*
 * ch2+3 visitor check: real-wheel walk of the whole page, frames per chapter,
 * tally + rail verification. Output: screenshots/ch23-check/. node scripts/ch23-check.mjs
 */
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4183
const out = path.resolve('screenshots', 'ch23-check')
rmSync(out, { recursive: true, force: true })
mkdirSync(out, { recursive: true })

const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const errors = []
const result = { errors: [] }
let browser
try {
  browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`) })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-demo'), null, { timeout: 30000 })
  await page.waitForTimeout(1200)

  const state = () => page.evaluate(() => ({
    y: window.scrollY,
    doc: document.documentElement.scrollHeight,
    active: [...document.querySelectorAll('.rail button.active')].map((b) => b.dataset.ch),
    demoRaised: document.querySelector('.ch-demo')?.classList.contains('raised') ?? null,
    tally: document.querySelector('.demo-tally-num')?.textContent ?? null,
    captionOpacity: getComputedStyle(document.querySelector('.demo-caption') ?? document.body).opacity,
  }))

  const seen = { how: 0, demo: 0 }
  let lastY = -1
  for (let i = 0; i < 400; i++) {
    await page.mouse.wheel(0, 420)
    await page.waitForTimeout(140)
    const s = await state()
    const frac = s.y / Math.max(1, s.doc - 1080)
    // capture when the section's own box covers the viewport centre (rail lag-proof)
    const centre = await page.evaluate(() => {
      const mid = window.innerHeight / 2
      const covers = (sel) => {
        const el = document.querySelector(sel)
        if (!el) return false
        const r = el.getBoundingClientRect()
        return r.top <= mid && r.bottom >= mid
      }
      return { how: covers('.ch-how .how-stage'), demo: covers('.ch-demo') }
    })
    if (seen.how === 0 && centre.how) {
      seen.how = 1
      await page.waitForTimeout(900)
      await page.screenshot({ path: path.join(out, 'how-beats.png') })
    }
    if (seen.demo === 0 && centre.demo) {
      seen.demo = 1
      await page.waitForTimeout(2600)
      await page.screenshot({ path: path.join(out, 'demo-raised.png') })
    }
    if (frac >= 0.995 || s.y === lastY) break
    lastY = s.y
  }
  result.final = await state()
  result.caption = await page.evaluate(() => document.querySelector('.demo-caption')?.textContent?.trim() ?? null)
  await page.screenshot({ path: path.join(out, 'final.png') })

  const phone = await browser.newPage({ viewport: { width: 390, height: 844 } })
  phone.on('pageerror', (e) => errors.push(`phone pageerror: ${e.message}`))
  phone.on('console', (m) => { if (m.type() === 'error') errors.push(`phone console: ${m.text()}`) })
  await phone.goto(`http://127.0.0.1:${port}/`)
  await phone.waitForTimeout(1500)
  lastY = -1
  for (let i = 0; i < 300; i++) {
    await phone.mouse.wheel(0, 500)
    await phone.waitForTimeout(90)
    const s = await phone.evaluate(() => ({ y: window.scrollY, doc: document.documentElement.scrollHeight }))
    if (s.y + 844 >= s.doc - 4 || s.y === lastY) break
    lastY = s.y
  }
  await phone.waitForTimeout(2000)
  await phone.screenshot({ path: path.join(out, 'phone-demo.png') })
  await phone.close()

  result.errors = errors
  writeFileSync(path.join(out, 'ch23-check.json'), JSON.stringify(result, null, 2))
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
