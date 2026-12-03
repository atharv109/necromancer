/*
 * Pixel contrast for text over paintings, where axe can only answer "incomplete".
 * Usage: node scripts/qa/contrast.mjs <baseUrl> [width height]
 * Glyphs are made transparent (backgrounds and text shadows stay), then each text
 * box is compared with its own colour. Reported: the 10th-percentile pixel ratio.
 */
import { chromium } from 'playwright'

const base = new URL(process.argv[2] ?? 'http://localhost:4305').origin
const viewport = { width: Number(process.argv[3] ?? 1440), height: Number(process.argv[4] ?? 900) }
const browser = await chromium.launch()
const page = await browser.newPage({ viewport, reducedMotion: 'reduce' })
let failures = 0

for (const path of ['/', '/ledger', '/versioneer', '/kiro', '/pkg/ezodf', '/nope-404']) {
  await page.goto(base + path)
  await page.locator('h1').first().waitFor({ state: 'attached' })
  await page.waitForTimeout(2500)
  const worst = new Map()
  const height = await page.evaluate(() => document.documentElement.scrollHeight)
  // long lists repeat the same styles; the first screens plus the end cover them
  const stops = []
  for (let y = 0; y < Math.min(height, viewport.height * 14); y += Math.round(viewport.height * .7)) stops.push(y)
  stops.push(height)
  for (const y of stops) {
    await page.evaluate(y => window.scrollTo(0, y), y)
    await page.waitForTimeout(800)
    const boxes = await page.evaluate(() => {
      const out = []
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
      for (let node; (node = walker.nextNode());) {
        const el = node.parentElement
        if (!node.textContent.trim() || el.closest('.skip-link, .narrator-speech, [aria-hidden="true"], option, noscript, :disabled')) continue
        if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue
        let alpha = 1
        for (let n = el; n; n = n.parentElement) alpha *= Number(getComputedStyle(n).opacity)
        const range = document.createRange()
        range.selectNodeContents(node)
        const clip = getComputedStyle(el).overflowX === 'visible' ? null : el.getBoundingClientRect()
        for (let r of range.getClientRects()) {
          if (clip) r = new DOMRect(r.x, r.y, Math.min(r.right, clip.right) - r.x, r.height)
          if (r.width < 4 || r.top < 0 || r.bottom > innerHeight || r.left < 0 || r.right > innerWidth) continue
          const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)
          if (!top || !(el === top || el.contains(top) || top.contains(el))) continue
          const name = (n) => n.tagName.toLowerCase() + [...n.classList].map(c => '.' + c).join('')
          const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
          c.fillStyle = getComputedStyle(el).color
          c.fillRect(0, 0, 1, 1)
          const [red, green, blue, a] = c.getImageData(0, 0, 1, 1).data
          out.push({ key: name(el.parentElement) + ' > ' + name(el), text: node.textContent.trim().slice(0, 40),
            rgb: [red, green, blue], alpha: alpha * a / 255, x: r.x, y: r.y, w: r.width, h: r.height })
        }
      }
      return out
    })
    const style = await page.addStyleTag({ content: '*,*::before,*::after,::placeholder{color:transparent!important;-webkit-text-fill-color:transparent!important;caret-color:transparent!important;text-decoration-color:transparent!important;transition:none!important}' })
    const shot = (await page.screenshot()).toString('base64')
    await style.evaluate(el => el.remove())
    const results = await page.evaluate(async ({ shot, boxes }) => {
      const image = new Image()
      image.src = 'data:image/png;base64,' + shot
      await image.decode()
      const canvas = document.createElement('canvas')
      canvas.width = image.width
      canvas.height = image.height
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      ctx.drawImage(image, 0, 0)
      const lum = (rgb) => rgb.map(v => v / 255).map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
        .reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0)
      return boxes.map((box) => {
        const data = ctx.getImageData(box.x, box.y, Math.ceil(box.w), Math.ceil(box.h)).data
        const ratios = []
        for (let i = 0; i < data.length; i += 4) {
          const bg = [data[i], data[i + 1], data[i + 2]]
          const fg = box.rgb.map((v, c) => v * box.alpha + bg[c] * (1 - box.alpha))
          const [a, b] = [lum(fg), lum(bg)].sort((m, n) => n - m)
          ratios.push((a + .05) / (b + .05))
        }
        ratios.sort((a, b) => a - b)
        return { key: box.key, text: box.text, ratio: ratios[Math.floor(ratios.length * .1)] }
      })
    }, { shot, boxes })
    for (const r of results) if (!worst.has(r.key) || r.ratio < worst.get(r.key).ratio) worst.set(r.key, r)
  }
  const low = [...worst.values()].filter(r => r.ratio < 4.5)
  failures += low.length
  console.log(path, 'measured', worst.size, 'selectors; under 4.5:', low.length)
  for (const r of low) console.log('  ', r.ratio.toFixed(2), r.key, JSON.stringify(r.text))
}
await browser.close()
console.log(failures ? `FAIL ${failures}` : 'PASS')
