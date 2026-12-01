/**
 * Forced context loss (perf brief 6): WEBGL_lose_context().loseContext() on the
 * live canvas. Verifies the poster path swaps in, the page never goes white,
 * and the preloader gate detaches. Usage: node scripts/context-loss-probe.mjs [port]
 */
import { chromium } from 'playwright'
const port = process.argv[2] || '4179'
const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11', '--disable-renderer-backgrounding', '--disable-features=CalculateNativeWinOcclusion'] })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
const lost = []
page.on('console', (m) => { if (/context lost|webglcontextlost/i.test(m.text())) lost.push(m.text()) })
await page.goto(`http://localhost:${port}/?measure=1`, { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForTimeout(2000)
const results = await page.evaluate(
  () =>
    new Promise((resolve) => {
      const canvas = document.querySelector('canvas')
      const gl = canvas.getContext('webgl2') || canvas.getContext('webgl')
      const ext = gl.getExtension('WEBGL_lose_context')
      if (!ext) return resolve({ error: 'no lose_context ext' })
      ext.loseContext()
      setTimeout(() => {
        const bodyBg = getComputedStyle(document.body).backgroundColor
        const poster = !!document.querySelector('.necro-poster, [class*="poster"]')
        const gate = !!document.querySelector('.necro-gate')
        const canvases = document.querySelectorAll('canvas').length
        const text = document.body.innerText.length
        resolve({ bodyBg, poster, gate, canvases, textLen: text })
      }, 3000)
    }),
  )
const shot = []
// sample 8 frames over 1s to prove the page never goes white
for (let i = 0; i < 8; i++) {
  const buf = await page.screenshot()
  shot.push(buf.length)
  await page.waitForTimeout(125)
}
console.log(JSON.stringify({ results, shotBytes: shot, lost }, null, 1))
await page.screenshot({ path: '../runs/context-loss-after.png' })
await browser.close().catch(() => {})
console.log('context-loss-probe done')
