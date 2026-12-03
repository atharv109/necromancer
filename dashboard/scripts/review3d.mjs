/* Beat frames, measured AFTER landing near the section (pin spacers settle):
   coarse jump -> settle -> per-beat measure + jump + settle + shot. */
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4192
const out = 'screenshots/review-71d204ae/review3'
mkdirSync(out, { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
const jump = (page) => (y) => page.evaluate((yy) => {
  const lenis = document.querySelector('.home25d')?._lenis
  if (lenis) lenis.scrollTo(yy, { immediate: true })
  else window.scrollTo(0, yy)
}, y)
const pass = async (name, viewport) => {
  for (let i = 0; i < 4; i += 1) {
    const page = await browser.newPage({ viewport })
    await page.goto(`http://127.0.0.1:${port}/`)
    await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 40000 })
    await page.waitForTimeout(2500)
    const go = jump(page)
    // coarse: land just before the demo section, let the deferred refresh settle
    const demoTop = await page.evaluate(() => document.querySelector('.ch-demo').getBoundingClientRect().top + window.scrollY)
    await go(demoTop - viewport.height * 0.5)
    await page.waitForTimeout(1800)
    // now the layout is settled: measure the box and jump precisely
    await go(await page.evaluate((idx) => {
      const beat = document.querySelectorAll('.demo-why-beat')[idx]
      const r = beat.getBoundingClientRect()
      return r.top + window.scrollY - window.innerHeight * (1.10 - (idx * 0.175 + 0.0875))
    }, i))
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
