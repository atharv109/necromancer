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
  const probe = async (tag) => {
    const list = await page.evaluate(() => {
      const out = []
      for (const el of document.querySelectorAll('*')) {
        const r = el.getBoundingClientRect()
        if (r.width === 0 || r.height === 0) continue
        // anything that paints in the corner region at all
        if (r.left > 360 || r.top > 140 || r.right < 0 || r.bottom < 0) continue
        const cs = getComputedStyle(el)
        if (cs.position === 'static' && el.tagName !== 'IMG') continue
        out.push({
          t: `${el.tagName}.${(el.className || '').toString().slice(0, 40)}`,
          rect: `l${Math.round(r.left)} t${Math.round(r.top)} r${Math.round(r.right)} b${Math.round(r.bottom)}`,
          bg: cs.background.slice(0, 80),
          filter: cs.filter !== 'none' ? cs.filter : '',
          mask: cs.maskImage !== 'none' ? cs.maskImage.slice(0, 60) : '',
          blend: cs.mixBlendMode,
          op: cs.opacity,
          pos: cs.position,
          z: cs.zIndex,
        })
      }
      return out
    })
    console.log('===', tag, JSON.stringify(list, null, 1).slice(0, 4000))
  }
  await probe('at-top')
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
