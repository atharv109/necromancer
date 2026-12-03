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
  const stack = await page.evaluate(() => {
    const box = { x: 100, y: 30, w: 200, h: 50 } // the visible rectangle's footprint
    const out = []
    document.querySelectorAll('*').forEach((el) => {
      const r = el.getBoundingClientRect()
      if (r.width < 120 || r.height < 20) return
      if (r.left > box.x || r.top > box.y || r.right < box.x + 100 || r.bottom < box.y + 20) return
      const cs = getComputedStyle(el)
      out.push({
        t: `${el.tagName}.${(el.className || '').toString().slice(0, 34)}`,
        rect: `l${Math.round(r.left)} t${Math.round(r.top)} r${Math.round(r.right)} b${Math.round(r.bottom)}`,
        bg: cs.backgroundColor, bgImg: cs.backgroundImage.slice(0, 60),
        op: cs.opacity, vis: cs.visibility, clip: cs.clipPath !== 'none' ? cs.clipPath : '',
        color: cs.color, font: cs.fontSize,
      })
    })
    return out
  })
  console.log(JSON.stringify(stack, null, 1))
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
