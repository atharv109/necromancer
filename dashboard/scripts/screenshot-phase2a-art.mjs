/**
 * Phase 2a ART verification: the five composed frames at 1920×1080 —
 * (a) hero/gate, (b) curse chapter ground level, (c) rising graves glowing,
 * (d) versioneer crypt, (e) free explore eye-level in the rows. Scroll is
 * driven through the page's Lenis handle (window.scrollTo is not adopted by
 * Lenis's smooth-wheel loop). Reads window.__necro / __necroCam. Software GL
 * is NOT a real GPU number. Run after: npm run build
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4178
const base = `http://127.0.0.1:${port}`
const outDir = path.resolve('screenshots')
mkdirSync(outDir, { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const errors = []
let browser
try {
  // headed: in headless+GPU the composited frame does not reach
  // page.screenshot (measured flat/white PNGs); a real window does
  browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11'] })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(`console: ${message.text()}`) })
  // capture-only: the OS scrollbar otherwise shows on the right edge of the frames
  await page.addStyleTag({ content: '::-webkit-scrollbar { width: 0; height: 0 }' })

  const shot = async (name) => {
    // freeze the ticker so the composited surface is the settled frame —
    // under software GL a continuously repainting page can starve the
    // screenshot for the full timeout
    await page.evaluate(() => window.__necroFreeze?.())
    await page.waitForTimeout(300)
    const pic = path.join(outDir, `necro-phase2a-art-${name}.png`)
    await page.screenshot({ path: pic, timeout: 300000 })
    const state = await page.evaluate(() => ({
      cam: window.__necroCam ?? null,
      visible: window.__necroVisible ?? null,
      rise: window.__necroRise ?? null,
      // on-screen copy, read from the DOM so the report can check it against the import
      counter: document.querySelector('.necro-counter')?.textContent ?? null,
      storyNumbers: [...document.querySelectorAll('.necro-story-line strong')].map((el) => el.textContent),
    }))
    frames.push({ name, ...state })
    console.log(`frame ${name}: ${JSON.stringify(state)}`)
  }
  const frames = []
  /** scroll so scrollState.progress === fraction, through Lenis (immediate). */
  const toProgress = async (fraction) => {
    await page.evaluate(() => window.__necroResume?.())
    await page.evaluate((frac) => {
      const span = document.documentElement.scrollHeight - window.innerHeight
      window.__necroLenis?.scrollTo(Math.round(span * frac), { immediate: true, force: true })
    }, fraction)
    await page.waitForTimeout(1500)
  }

  await page.goto(`${base}/?measure=1`)
  await page.getByText('Summoning…').waitFor({ timeout: 15000 })
  const gates = page.locator('.necro-gate')
  await gates.waitFor({ state: 'detached', timeout: 20000 })
  // let the CC0 models land before composing anything
  await page.locator('.necro-title').waitFor()
  await page.waitForFunction(() => Boolean(window.__necro && window.__necroLenis), null, { timeout: 60000 })
  await page.waitForTimeout(1200)

  // (a) hero — straight Necromancer title over the gate shot
  await toProgress(0)
  await page.waitForTimeout(1400)
  await shot('hero')

  // (b) curse chapter — composed ground-level shot (capture only, no build)
  await toProgress(0.2157)
  await page.waitForTimeout(1800)
  await shot('curse')

  // (d) versioneer crypt close-up (captured just below the anchor — the
  // measured ScrollTrigger progress runs ≈0.016 deep-progress high)
  await toProgress(0.72)
  await page.waitForTimeout(1800)
  await shot('crypt')

  // (c) THE RISING, landed: chapter 5 starts at 470/1020 of the track, and its
  // sticky panel holds the counter centred. Wait for the rise to finish
  // (stagger 3.2 s + duration 1.15 s) and for the count-up to land.
  await toProgress(0.4608 + 0.004)
  await page.waitForFunction(() => (window.__necroRise?.t ?? 0) > 5.5, null, { timeout: 60000 })
  await page.waitForTimeout(3000)
  await shot('rising')

  // (e) explore — free eye-level camera in the rows (capture only)
  await page.goto(`${base}/?view=explore&measure=1`)
  await page.getByText('Summoning…').waitFor({ timeout: 30000 })
  await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 60000 })
  await page.waitForFunction(() => Boolean(document.querySelector('.necro-canvas') && window.__necroLenis), null, { timeout: 60000 })
  await page.waitForTimeout(3500)
  // scroll into the empty chapter-2 band so the pinned HTML leaves the frame
  await toProgress(0.2157)
  await page.waitForTimeout(1500)
  await shot('explore')

  const stats = await page.evaluate(() => ({
    stats: window.__necro ?? null,
    cam: window.__necroCam ?? null,
    onScreen: {
      instances: window.__necro?.instances ?? null,
      pools: window.__necro?.pools ?? null,
      title: document.querySelector('.necro-title')?.textContent ?? null,
    },
    signs: window.__necroSigns ?? null,
  }))
  console.log(JSON.stringify(stats, null, 2))
  if (errors.length) throw new Error(`console errors:\n${errors.join('\n')}`)
  writeFileSync(path.join(outDir, 'necro-phase2a-art-manifest.json'), JSON.stringify({ frames, stats }, null, 2))
  console.log('Phase 2a art frames captured with zero console errors')
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((resolve, reject) => server.httpServer.close((e) => (e ? reject(e) : resolve())))
}
