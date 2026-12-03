import { chromium } from 'playwright'
import { preview } from 'vite'
// usage: node scripts/contrast2.mjs [selector]  (default .demo-tally-cap)
const sel = process.argv[2] ?? '.demo-tally-cap'
  const port = 4188
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 30000 })
  await page.waitForTimeout(2500)
  await page.evaluate((selArg) => {
    const sec = document.querySelector('.ch-demo')
    // the beat pills only exist once the box's own progress trigger has run:
    // jump the first beat into view first, then re-centre on the shown one
    const anchor = sec?.querySelector('.demo-why-beat') ?? sec?.querySelector(selArg)
    if (anchor) { const r = anchor.getBoundingClientRect(); window.scrollBy(0, r.top - 300) }
  }, sel)
  await page.waitForTimeout(900)
  const y = await page.evaluate((selArg) => {
    const cap = document.querySelector(selArg)
    if (!cap) return null
    const q = cap.getBoundingClientRect()
    return { x: Math.max(0, Math.round(q.left)), y: Math.round(q.top), w: Math.round(q.width), h: Math.round(q.height) }
  }, sel)
  const buf = await page.screenshot({ clip: { x: y.x, y: y.y, width: y.w, height: y.h } })
  const imgPage = await browser.newPage()
  const r = await imgPage.evaluate(async (data) => {
    const img = new Image()
    img.src = `data:image/png;base64,${data}`
    await img.decode()
    const c = document.createElement('canvas')
    c.width = img.width; c.height = img.height
    const g = c.getContext('2d', { willReadFrequently: true })
    g.drawImage(img, 0, 0)
    const d = g.getImageData(0, 0, img.width, img.height).data
    let dmin = 256, dAt = -1, bmax = -1, bAt = -1
    for (let i = 0; i < d.length; i += 4) {
      const L = 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]
      if (L < dmin) { dmin = L; dAt = i }
      if (L > bmax) { bmax = L; bAt = i }
    }
    const f = (v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4 }
    const lumAt = (i) => dAt < 0 ? NaN : 0.2126 * f(d[i]) + 0.7152 * f(d[i + 1]) + 0.0722 * f(d[i + 2])
    const L1 = lumAt(dAt), L2 = lumAt(bAt)
    return { dmin, bmax, L1, L2, ratio: ((Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05)).toFixed(2), w: img.width, h: img.height, alpha: [d[3], d[dAt + 3]] }
  }, buf.toString('base64'))
  console.log(JSON.stringify(r))
  await imgPage.close()
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
