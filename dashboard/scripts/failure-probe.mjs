/**
 * Failure-path proof (perf brief 6 + t76 review items): (A) force
 * WEBGL_lose_context, reload, and confirm the page recovers (gate opens, scene
 * ready — no "Summoning... 100%" hang). (B) launch Chrome with --disable-webgl
 * and confirm the poster path renders instead.
 * Usage: node scripts/failure-probe.mjs
 */
import { chromium } from 'playwright'

// A: context loss then reload
const browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11'] })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
await page.goto('http://localhost:4179/?measure=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!document.querySelector('canvas'), null, { timeout: 30000 });
await page.evaluate(() => {
  const canvas = document.querySelector('canvas')
  const gl = canvas.getContext('webgl2') || canvas.getContext('webgl')
  gl.getExtension('WEBGL_lose_context').loseContext()
  return true
})
await page.waitForTimeout(1500)
await page.reload({ waitUntil: 'load', timeout: 120000 })
const reloadT0 = Date.now()
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 60000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })
const hasCanvasAfterReload = await page.evaluate(() => !!document.querySelector('canvas'))
console.log(JSON.stringify({ test: 'reload-after-context-loss', msToGateOpen: Date.now() - reloadT0, hasCanvasAfterReload }))
await browser.close().catch(() => {})

// B: WebGL blocked entirely
const browser2 = await chromium.launch({ headless: false, args: ['--use-angle=d3d11', '--disable-webgl', '--disable-webgl2', '--ignore-gpu-blocklist'] })
const page2 = await browser2.newPage({ viewport: { width: 1280, height: 800 } })
await page2.goto('http://localhost:4179/?measure=1', { waitUntil: 'load', timeout: 120000 })
await page2.waitForTimeout(6000)
const state = await page2.evaluate(() => ({
  poster: !!document.querySelector('.necro-poster, [class*="poster"]'),
  gate: !!document.querySelector('.necro-gate'),
  canvases: document.querySelectorAll('canvas').length,
  textLen: document.body.innerText.length,
}))
const shots = []
for (let i = 0; i < 4; i++) { shots.push((await page2.screenshot()).length); await page2.waitForTimeout(150) }
console.log(JSON.stringify({ test: 'webgl-blocked', state, shots }, null, 1))
await browser2.close().catch(() => {})
console.log('failure-probe done')
