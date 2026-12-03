/* Beat frames: fresh load per beat, one straight jump — beats 1..i fire in
   order, beat i is the one visible. */
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4191
const out = 'screenshots/review-71d204ae/review3'
mkdirSync(out, { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
const pass = async (name, viewport) => {
  for (let i = 0; i < 4; i += 1) {
    const page = await browser.newPage({ viewport })
    await page.goto(`http://127.0.0.1:${port}/`)
    await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 40000 })
    await page.waitForTimeout(2500)
    const y = await page.evaluate((idx) => {
      const beats = Array.from(document.querySelectorAll('.demo-why-beat'))
      const r = beats[idx].getBoundingClientRect()
      return  (r.top + window.scrollY)  - window.innerHeight * (0.92 - idx * 0.18)
    }, i)
    await page.evaluate((yy) => {
      const lenis = document.querySelector('.home25d')?._lenis
      if (lenis) lenis.scrollTo(yy, { immediate: true })
      else window.scrollTo(0, yy)
    }, y)
    await page.waitForTimeout(1700)
    await page.screenshot({ path: `${out}/${name}-beat-${i + 1}.png` })
    console.log(`${name}: beat-${i + 1} done`)
    await page.close()
  }
}
try {
  await pass('desktop', { width: 1920, height: 1080 })
  await pass('phone', { width: 390, height: 844 })
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
