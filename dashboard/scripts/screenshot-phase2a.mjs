/**
 * Phase 2a verification: screenshots of the preloader, arrival, the rising
 * (mid and end) and the reduced-motion poster, plus a software-GL frame-time
 * measurement during the Rising. Software GL is NOT a real GPU number.
 * Run after: npm run build && node scripts/screenshot-phase2a.mjs
 */
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4177
const base = `http://127.0.0.1:${port}`
const outDir = path.resolve('screenshots')
mkdirSync(outDir, { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const errors = []
let browser
try {
  browser = await chromium.launch({ args: ['--use-angle=swiftshader'] })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(`console: ${message.text()}`) })

  const shot = (name) => page.screenshot({ path: path.join(outDir, `necro-phase2a-${name}.png`), timeout: 150000 })

  // 1. Preloader — catch it while the gate is still up.
  await page.goto(`${base}/?measure=1`)
  await page.getByText('Summoning…').waitFor({ timeout: 15000 })
  await shot('01-preloader')
  const gates = page.locator('.necro-gate')
  await gates.waitFor({ state: 'detached', timeout: 20000 })
  await page.locator('.necro-title').waitFor()

  // 2. Chapter 1: ARRIVAL.
  await page.evaluate(() => document.fonts.ready.then(() => undefined))
  await shot('02-arrival')

  // 3. Chapter 5 mid: the counter in flight.
  const track = page.locator('.necro-track')
  await track.waitFor()
  const height = await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight)
  const measure = async () => page.evaluate(() => window.__necro ?? null)
  await page.evaluate((y) => window.scrollTo(0, y), Math.round(height * 0.52))
  await page.waitForTimeout(2600)
  await shot('03-rising-mid')
  const midStats = await measure()

  // 4. Chapter 5 end: stories landed.
  await page.evaluate((y) => window.scrollTo(0, y), Math.round(height * 0.74))
  await page.waitForTimeout(1600)
  await shot('04-rising-end')

  // 5. Frame time during the Rising, software GL (~2.5s of rAF deltas).
  await page.evaluate((y) => window.scrollTo(0, y), Math.round(height * 0.5))
  await page.waitForTimeout(700)
  const frames = await page.evaluate(() => new Promise((resolve) => {
    const deltas = []
    let last = performance.now()
    const sample = (now) => {
      deltas.push(now - last)
      last = now
      if (deltas.length <= 40) requestAnimationFrame(sample)
      else resolve({ avg: deltas.reduce((s, d) => s + d, 0) / deltas.length,
        p95: [...deltas].sort((a, b) => a - b)[Math.min(deltas.length - 1, Math.floor(deltas.length * 0.92))],
        samples: deltas.length })
    }
    requestAnimationFrame(sample)
  }))
  await shot('05-measure-frame')

  // 6. Reduced-motion poster for chapter 1.
  const rmPage = await browser.newPage({ viewport: { width: 1920, height: 1080 }, reducedMotion: 'reduce' })
  rmPage.on('pageerror', (error) => errors.push(`rm pageerror: ${error.message}`))
  rmPage.on('console', (message) => { if (message.type() === 'error') errors.push(`rm console: ${message.text()}`) })
  await rmPage.goto(`${base}/`)
  await rmPage.locator('.necro-posters').waitFor({ timeout: 20000 })
  await rmPage.evaluate(() => document.fonts.ready.then(() => undefined))
  await rmPage.waitForTimeout(800)
  await rmPage.screenshot({ path: path.join(outDir, 'necro-phase2a-06-poster-reduced-motion.png') })

  const onScreen = await page.evaluate(() => ({
    counter: document.querySelector('.necro-counter')?.textContent ?? null,
    stories: [...document.querySelectorAll('.necro-story-line')].map((node) => node.textContent?.trim()),
    title: document.querySelector('.necro-title')?.textContent ?? null,
  }))
  console.log(JSON.stringify({ midStats, frames, onScreen, errors }, null, 2))
  if (errors.length) throw new Error(`console errors:\n${errors.join('\n')}`)
  console.log('Phase 2a screenshots + measurement captured with zero console errors')
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((resolve, reject) => server.httpServer.close((e) => (e ? reject(e) : resolve())))
}
