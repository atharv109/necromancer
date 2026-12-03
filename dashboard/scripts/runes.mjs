/* Step 2: shoot EVERY rune selection, desktop + phone. */
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4194
const out = 'screenshots/review-71d204ae/runes'
mkdirSync(out, { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
const pass = async (name, viewport) => {
  const page = await browser.newPage({ viewport })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 40000 })
  await page.waitForTimeout(2500)
  await page.evaluate(() => {
    const lenis = document.querySelector('.home25d')?._lenis
    const el = document.querySelector('.ch-spellbook')
    const y = el.getBoundingClientRect().top + window.scrollY + 10
    if (lenis) lenis.scrollTo(y, { immediate: true })
    else window.scrollTo(0, y)
  })
  await page.waitForTimeout(1700)
  const count = await page.evaluate(() => document.querySelectorAll('.sb-rune').length)
  for (let i = 0; i < count; i += 1) {
    await page.evaluate((idx) => {
      const runes = document.querySelectorAll('.sb-rune')
      runes[idx].dispatchEvent(new MouseEvent('mouseenter', { bubbles: false }))
      runes[idx].click()
    }, i)
    await page.waitForTimeout(450)
    await page.screenshot({ path: `${out}/${name}-rune-${String(i + 1).padStart(2, '0')}.png` })
  }
  console.log(`${name}: ${count} runes shot`)
  await page.close()
}
try {
  await pass('desktop', { width: 1920, height: 1080 })
  await pass('phone', { width: 390, height: 844 })
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
