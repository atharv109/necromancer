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
