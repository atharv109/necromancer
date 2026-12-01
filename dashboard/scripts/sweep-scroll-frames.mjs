/**
 * Scroll sweep: one 1920×1080 frame every 5% of the necropolis scroll, so a
 * black or empty frame anywhere in the walk is caught. Frames land in
 * screenshots/sweep/ and sweep.json lists each progress with its camera.
 * check-scroll-frames.py measures every frame and fails on a dark or flat one.
 *
 * Run after: npm run build
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4179
const base = `http://127.0.0.1:${port}`
const outDir = path.resolve('screenshots', 'sweep')
mkdirSync(outDir, { recursive: true })
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const errors = []
let browser
try {
  browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11'] })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(`console: ${message.text()}`) })
  await page.addStyleTag({ content: '::-webkit-scrollbar { width: 0; height: 0 }' })

  const toProgress = async (fraction) => {
    await page.evaluate(() => window.__necroResume?.())
    await page.evaluate((frac) => {
      const span = document.documentElement.scrollHeight - window.innerHeight
      window.__necroLenis?.scrollTo(Math.round(span * frac), { immediate: true, force: true })
    }, fraction)
    await page.waitForTimeout(1200)
  }

  await page.goto(`${base}/?measure=1`)
  await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 60000 })
  await page.waitForFunction(() => Boolean(window.__necro && window.__necroLenis), null, { timeout: 60000 })
  await page.waitForTimeout(1200)

  // usage: node scripts/sweep-scroll-frames.mjs [stepFraction=0.05] [endFraction=1]
  const stepSize = Number(process.argv[2] ?? 0.05)
  const endFraction = Number(process.argv[3] ?? 1)
  const frames = []
  for (let step = 0; step * stepSize <= endFraction + 1e-9; step++) {
    const fraction = Math.min(1, +(step * stepSize).toFixed(4))
    await toProgress(fraction)
    await page.evaluate(() => window.__necroFreeze?.())
    await page.waitForTimeout(300)
    const name = `p-${String(Math.round(fraction * 1000)).padStart(4, '0')}.png`
    await page.screenshot({ path: path.join(outDir, name), timeout: 300000 })
    const cam = await page.evaluate(() => window.__necroCam ?? null)
    frames.push({ file: name, progress: fraction, cam })
    console.log(`${name} progress ${fraction} cam ${JSON.stringify(cam?.cam ?? null)}`)
  }
  if (errors.length) throw new Error(`console errors:\n${errors.join('\n')}`)
  writeFileSync(path.join(outDir, 'sweep.json'), JSON.stringify({ frames }, null, 2))
  console.log(`swept ${frames.length} frames with zero console errors`)
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((resolve, reject) => server.httpServer.close((e) => (e ? reject(e) : resolve())))
}
