/*
 * Integration check: full top-to-bottom visitor wheel walk of the merged page.
 * Verifies the rail lights every mounted chapter in order, captures one frame
 * per chapter, and reports console errors. Output: screenshots/int-check/.
 */
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4184
const out = path.resolve('screenshots', 'int-check')
rmSync(out, { recursive: true, force: true })
mkdirSync(out, { recursive: true })

const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const errors = []
const result = { errors: [], chapters: [] }
let browser
try {
  browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`) })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 30000 })
  await page.waitForTimeout(1200)

  const state = () => page.evaluate(() => ({
    y: window.scrollY,
    doc: document.documentElement.scrollHeight,
    active: [...document.querySelectorAll('.rail button.active')].map((b) => b.dataset.ch),
    sections: [...document.querySelectorAll('.home25d .ch')].map((s) => ({ id: s.id, offsetTop: s.offsetTop, h: s.offsetHeight })),
    ghost: getComputedStyle(document.querySelector('.home25d .ghost') ?? document.body).opacity,
  }))

  const start = await state()
  result.sections = start.sections

  const seen = new Set(['hero'])
  let lastY = -1
  const seq = []
  for (let i = 0; i < 400; i++) {
    await page.mouse.wheel(0, 420)
    await page.waitForTimeout(140)
    const s = await state()
    const top = s.active[0]
    seq.push(`${s.y}:${s.active.join('+') || 'none'}`)
    const top2 = top
    if (top && !seen.has(top)) {
      seen.add(top)
      await page.waitForTimeout(1100)
      await page.screenshot({ path: path.join(out, `ch-${top}.png`) })
      const s2 = await state()
      result.chapters.push({ chapter: top, y: s2.y, active: s2.active })
    }
    const frac = s.y / Math.max(1, s.doc - 1080)
    if (frac >= 0.995 || s.y === lastY) break
    lastY = s.y
  }
  result.final = await state()
  result.seq = seq.filter((v, i, a) => a[i - 1] !== v)
  result.starts = await page.evaluate(() => {
    const ST = window.__ST
    if (!ST) return null
    return ST.getAll().map((t) => {
      const el = t.trigger
      return {
        t: el ? (el.className || '').toString().slice(0, 18) : '?',
        s: Math.round(typeof t.start === 'number' ? t.start : -1),
        e: Math.round(typeof t.end === 'number' ? t.end : -1),
        p: !!t.vars.pin,
      }
    })
  })
  await page.screenshot({ path: path.join(out, 'final.png') })

  const phone = await browser.newPage({ viewport: { width: 390, height: 844 } })
  phone.on('pageerror', (e) => errors.push(`phone pageerror: ${e.message}`))
  phone.on('console', (m) => { if (m.type() === 'error') errors.push(`phone console: ${m.text()}`) })
  await phone.goto(`http://127.0.0.1:${port}/`)
  await phone.waitForTimeout(1500)
  lastY = -1
  for (let i = 0; i < 400; i++) {
    await phone.mouse.wheel(0, 500)
    await phone.waitForTimeout(90)
    const s = await phone.evaluate(() => ({ y: window.scrollY, doc: document.documentElement.scrollHeight }))
    if (s.y + 844 >= s.doc - 4 || s.y === lastY) break
    lastY = s.y
  }
  await phone.waitForTimeout(1500)
  await phone.screenshot({ path: path.join(out, 'phone-final.png') })
  await phone.close()

  result.errors = errors
  writeFileSync(path.join(out, 'int-check.json'), JSON.stringify(result, null, 2))
  console.log(JSON.stringify(result, null, 2))
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
