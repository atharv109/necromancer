/* Review round 3 frames: rising pin 25/50/75/100, spellbook runes, narrator
   open, demo pre/raised + why-beats — desktop + phone. */
import { mkdirSync } from 'node:fs'
import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4189
const out = 'screenshots/review-71d204ae/review3'
mkdirSync(out, { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
const pass = async (name, viewport) => {
  const page = await browser.newPage({ viewport })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 40000 })
  await page.waitForTimeout(2500)
  const shot = async (id) => {
    await page.waitForTimeout(1700)
    await page.screenshot({ path: `${out}/${name}-${id}.png`, fullPage: false })
    console.log(`${name}: ${id} done`)
  }
  const jump = async (y) => {
    await page.evaluate((yy) => {
      const root = document.querySelector('.home25d')
      const lenis = root?._lenis
      if (lenis) lenis.scrollTo(yy, { immediate: true })
      else window.scrollTo(0, yy)
    }, y)
  }
  // demo: pre-raise frame
  const demoTop = await page.evaluate(() => document.querySelector('.ch-demo').getBoundingClientRect().top + window.scrollY)
  const vh = viewport.height
  await jump(demoTop - vh * 0.45)
  await shot('demo-pre')
  // raise it (mouse.move per the stale-locator rule) and catch the raised state
  await page.mouse.move(viewport.width * 0.5, vh * 0.55)
  await page.evaluate(() => {
    document.querySelectorAll('.demo-why-beat').forEach((b) => { if (!b.classList.contains('shown')) return })
  })
  const btn = page.locator('.raise-btn')
  await page.evaluate(() => document.querySelector('.raise-btn').click())
  await page.waitForTimeout(2600)
  await shot('demo-raised')
  // beats 2..4: section top at 53% / 44% / 35% of the viewport
  for (const [i, pct] of [[2, 0.53], [3, 0.44], [4, 0.35]]) {
    await jump(demoTop - vh * pct)
    await shot(`demo-beat-${i}`)
  }
  // rising pin at 25/50/75/100
  const st = await page.evaluate(() => {
    const pin = window.__ST.getAll().find((t) => t.vars.pin && t.trigger && t.trigger.id === 'ch-rising')
    if (!pin) return null
    const el = document.getElementById('ch-rising')
    return { start: pin.start, end: pin.end, el: el ? el.id : null, match: !!pin }
  })
  if (st) {
    for (const q of [25, 50, 75, 100]) {
      await jump(Math.round(st.start + ((st.end - st.start) * q) / 100))
      await shot(`rising-${q}`)
    }
  } else console.log(`${name}: NO rising pin trigger found`)
  // spellbook runes: settle at the section's centre
  const sb = await page.evaluate(() => {
    const el = document.querySelector('.ch-spellbook')
    return el.offsetTop + el.offsetHeight / 2 - viewport.height / 2
  })
  await jump(sb)
  await shot('spellbook-runes')
  // narrator open
  await page.locator('.narrator-ghost').click()
  await page.waitForTimeout(600)
  await shot('narrator-open')
  await page.close()
}
try {
  await pass('desktop', { width: 1920, height: 1080 })
  await pass('phone', { width: 390, height: 844 })
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
