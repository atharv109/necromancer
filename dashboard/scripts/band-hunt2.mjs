/**
 * One-off band mechanism probe. Headed like the walk. Wheels fast (8×150/step),
 * and per step records the page's layout state (innerHeight, visualViewport
 * height/offsetTop, canvas element rect, drawing-buffer size, dpr) + screenshot
 * for offline correlation. Run: node scripts/band-hunt2.mjs
 * Output: runs/band-hunt2/steps.json + PNGs.
 */
import { chromium } from 'playwright'
import { writeFileSync, mkdirSync } from 'node:fs'

const out = 'C:/Users/athar/OneDrive/Desktop/necromancer-models/runs/band-hunt2'
mkdirSync(out, { recursive: true })

const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11'] })
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: out, size: { width: 1920, height: 1080 } } })
await page.goto('http://localhost:4179/?measure=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })

await page.evaluate(() =>
  window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * 0.4), { immediate: true, force: true }),
)
await page.waitForTimeout(2000)
console.log('arrived at 0.40')

const steps = []
for (let step = 0; step < 45; step++) {
  for (let k = 0; k < 8; k++) await page.mouse.wheel(0, 150)
  await page.waitForTimeout(30)
  const shot = await page.screenshot({ timeout: 60000 }).catch((e) => {
    console.log('shot fail', step, String(e).slice(0, 80))
    return null
  })
  if (shot) writeFileSync(`${out}/s${String(step).padStart(2, '0')}.png`, shot)
  const state = await page
    .evaluate(() => {
      const canvas = document.querySelector('.necro-canvas canvas') || document.querySelector('canvas')
      const rect = canvas.getBoundingClientRect()
      const gl = canvas.getContext('webgl2') || canvas.getContext('webgl')
      return {
        innerH: window.innerHeight,
        innerW: window.innerWidth,
        vvH: window.visualViewport?.height ?? null,
        vvTop: window.visualViewport?.offsetTop ?? null,
        scale: window.visualViewport?.scale ?? null,
        rectTop: +rect.top.toFixed(1),
        rectH: +rect.height.toFixed(1),
        buf: [gl.drawingBufferWidth, gl.drawingBufferHeight],
        scroll: Math.round(window.__necroLenis?.scroll ?? -1),
      }
    })
    .catch(() => null)
  steps.push({ step, time: Date.now(), ...state })
  console.log(JSON.stringify({ step, ...state }))
  if (!state) break
}

writeFileSync(`${out}/steps.json`, JSON.stringify(steps, null, 2))
await page.waitForTimeout(1200)
await browser.close().catch(() => {})
console.log('band-hunt2 done')
