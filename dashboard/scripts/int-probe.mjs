/*
 * Focused probe: scroll to a few positions (instant, no lenis smoothing race),
 * dump each section's viewport rect, computed position and rail state.
 */
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4185
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
let browser
try {
  browser = await chromium.launch({ headless: true })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 30000 })
  await page.waitForTimeout(1200)

  const dumpStarts = () => page.evaluate(() => {
    const ST = window.__ST
    if (!ST) return 'none'
    return JSON.stringify(ST.getAll().map((t) => {
      const el = t.trigger
      const docTop = el ? Math.round(el.getBoundingClientRect().top + window.scrollY) : -1
      return {
        t: el ? (el.className || '').toString().slice(0, 22) : String(t.vars.trigger).slice(0, 22),
        docTop,
        s: Math.round(typeof t.start === 'number' ? t.start : -1),
        e: Math.round(typeof t.end === 'number' ? t.end : -1),
        p: !!t.vars.pin,
      }
    }))
  })
  console.log('BEFORE:', await dumpStarts())
  await page.evaluate(() => window.__ST.refresh())
  await page.waitForTimeout(300)
  const after1 = await dumpStarts()
  console.log('AFTER1:', after1)
  await page.evaluate(() => { window.__ST.sort(); window.__ST.refresh() })
  await page.waitForTimeout(300)
  console.log('AFTER2:', await dumpStarts())
  const layout = await page.evaluate(() => ({
    doc: document.documentElement.scrollHeight,
    kids: [...document.querySelector('.home25d').children].map((el) => ({
      c: el.className.toString().slice(0, 30),
      top: Math.round(el.getBoundingClientRect().top + window.scrollY),
      h: Math.round(el.getBoundingClientRect().height),
    })),
  }))
  console.log('LAYOUT:', JSON.stringify(layout))

  for (const y of [299, 2000, 5273, 8200]) {
    await page.evaluate((yy) => {
      window.lenisProbe?.stop?.()
      window.scrollTo(0, yy)
    }, y)
    await page.waitForTimeout(700)
    const d = await page.evaluate(() => ({
      y: Math.round(window.scrollY),
      sections: [...document.querySelectorAll('.home25d .ch')].map((s) => {
        const r = s.getBoundingClientRect()
        return {
          id: s.id,
          top: Math.round(r.top),
          bottom: Math.round(r.bottom),
          pos: getComputedStyle(s).position,
          spacerH: s.parentElement?.classList?.contains('pin-spacer') ? s.parentElement.offsetHeight : null,
        }
      }),
      active: [...document.querySelectorAll('.rail button.active')].map((b) => b.dataset.ch),
      replica: (() => {
        const mid = window.innerHeight * 0.5
        const hit = []
        document.querySelectorAll('.home25d .ch').forEach((section) => {
          const r = section.getBoundingClientRect()
          if (r.top <= mid && r.bottom > mid) hit.push(section.id)
        })
        return hit
      })(),
      stCount: (() => {
        const ST = window.__ST
        if (!ST) return 'none'
        return JSON.stringify(ST.getAll().map((t) => ({
          trig: String(t.vars.trigger).slice(0, 22),
          start: Math.round(typeof t.start === 'number' ? t.start : -1),
          end: Math.round(typeof t.end === 'number' ? t.end : -1),
          pin: !!t.vars.pin,
        })))
      })(),
      lenis: !!document.querySelector('.home25d')?._lenis,
    }))
    console.log(JSON.stringify(d))
  }
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
