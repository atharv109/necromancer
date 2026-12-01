/**
 * One-off band hunt: reproduce the ink band at the v-0452 region while
 * instrumenting live. Jumps to progress 0.40, wheels fast like the walk, and
 * per step records the canvas readback (top 300 rows) + a screenshot to
 * runs/band-hunt/ for offline pixel comparison. Run: node scripts/band-hunt.mjs
 * (vite preview on :4179 must be up)
 */
import { chromium } from 'playwright'
import { writeFileSync, mkdirSync } from 'node:fs'

const out = 'C:/Users/athar/OneDrive/Desktop/necromancer-models/runs/band-hunt'
mkdirSync(out, { recursive: true })

const browser = await chromium.launch({ args: ['--use-angle=d3d11'] })
const page = await browser.newPage({
  viewport: { width: 1920, height: 1080 },
  recordVideo: { dir: out, size: { width: 1920, height: 1080 } },
})

await page.goto('http://localhost:4179/?measure=1', { waitUntil: 'load', timeout: 120000 })
await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 90000 })
await page.waitForFunction(() => !!window.__necroLenis, null, { timeout: 30000 })

// jump to 0.40 of the scroll span
await page.evaluate(() =>
  window.__necroLenis.scrollTo(Math.round(window.__necroLenis.limit * 0.4), { immediate: true, force: true }),
)
await page.waitForTimeout(2500)
await page.screenshot({ path: `${out}/arrive.png`, timeout: 120000 })
console.log('jumped to 0.40')

for (let step = 0; step < 60; step++) {
  for (let k = 0; k < 8; k++) await page.mouse.wheel(0, 120)
  await page.waitForTimeout(30)
  const shot = await page.screenshot({ timeout: 120000 })
  writeFileSync(`${out}/step${String(step).padStart(2, '0')}.png`, shot)
  const read = await page.evaluate(() => {
    const canvas = document.querySelector('.necro-canvas canvas') || document.querySelector('canvas')
    const gl = canvas.getContext('webgl2') || canvas.getContext('webgl')
    const w = gl.drawingBufferWidth
    const h = gl.drawingBufferHeight
    const rows = 300
    const buf = new Uint8Array(w * rows * 4)
    gl.readPixels(0, h - rows, w, rows, gl.RGBA, gl.UNSIGNED_BYTE, buf)
    let r = 0, g = 0, b = 0, n = 0, ink = 0
    for (let i = 0; i < buf.length; i += 16) {
      const R = buf[i]
      const G = buf[i + 1]
      const B = buf[i + 2]
      r += R
      g += G
      b += B
      n++
      if (R >= 6 && R <= 26 && G >= 4 && G <= 22 && B >= 3 && B <= 20 && R >= G && G >= B) ink++
    }
    return {
      w,
      h,
      mean: [Math.round(r / n), Math.round(g / n), Math.round(b / n)],
      inkFrac: +(ink / n).toFixed(3),
    }
  })
  console.log(`step ${step} readback mean=${JSON.stringify(read.mean)} inkFrac=${read.inkFrac} buffer=${read.w}x${read.h}`)
}

await page.waitForTimeout(1500)
await browser.close().catch(() => {})
console.log('band-hunt done')
