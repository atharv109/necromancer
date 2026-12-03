/*
 * Find the faint lighter rectangle at the viewport top-left (review item 7).
 * Reports whichever elements paint at (60..320, 5..60) at the page bottom.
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
  await page.waitForTimeout(2000)
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
  await page.waitForTimeout(2000)
  const hits = await page.evaluate(() => {
    const seen = new Set()
    const out = []
    for (const [x, y] of [[60, 20], [150, 25], [260, 30], [60, 50], [150, 55]]) {
      const stack = document.elementsFromPoint(x, y).slice(0, 6)
      for (const el of stack) {
        if (seen.has(el)) continue
        seen.add(el)
        const cs = getComputedStyle(el)
        const r = el.getBoundingClientRect()
        out.push({
          point: `${x},${y}`,
          tag: el.tagName,
          cls: (el.className || '').toString().slice(0, 60),
          rect: `l${Math.round(r.left)} t${Math.round(r.top)} w${Math.round(r.width)} h${Math.round(r.height)}`,
          bg: cs.backgroundColor,
          pos: cs.position,
          z: cs.zIndex,
          op: cs.opacity,
        })
      }
    }
    return out
  })
  console.log(JSON.stringify(hits, null, 2))
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
