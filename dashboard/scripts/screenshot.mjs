import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const PORT = 4173
const BASE = `http://localhost:${PORT}`
const outDir = path.resolve('screenshots')
mkdirSync(outDir, { recursive: true })

async function waitReady(url, tries = 60) {
  for (let i = 0; i < tries; i++) {
    try {
      const res = await fetch(url)
      if (res.ok) return
    } catch {
      /* not up yet */
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  throw new Error(`preview server did not come up at ${url}`)
}

const server = await preview({ preview: { port: PORT, strictPort: true } })
let browser = null
try {
  await waitReady(`${BASE}/`)
  browser = await chromium.launch()
  const page = await browser.newPage({
    viewport: { width: 1920, height: 1080 },
    deviceScaleFactor: 1,
  })

  // 1) graveyard over real data — wait until the grouped stones render
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForSelector('[data-group]', { timeout: 30_000 })
  await page.waitForTimeout(2000)
  await page.screenshot({ path: path.join(outDir, 'graveyard-real.png') })
  console.log('shot: graveyard-real.png')

  // 2) scoreboard
  await page.goto(`${BASE}/score`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.sc-bar-row', { timeout: 30_000 })
  await page.waitForTimeout(1500)
  await page.screenshot({ path: path.join(outDir, 'scoreboard-real.png') })
  console.log('shot: scoreboard-real.png')

  // 3) metaphone final state (failed run — the honest majority)
  await page.goto(`${BASE}/pkg/metaphone`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(1500)
  await page.screenshot({ path: path.join(outDir, 'detail-real.png') })
  console.log('shot: detail-real.png')

  // 4) phonetics — the one revived (tests modernized) run: fifth pane with
  //    the reconstructed modernize diff
  await page.goto(`${BASE}/pkg/phonetics`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.pane-modernize', { timeout: 30_000 })
  await page.waitForTimeout(1500)
  await page.screenshot({ path: path.join(outDir, 'detail-real-modernize.png') })
  console.log('shot: detail-real-modernize.png')

  console.log('done')
} finally {
  await browser?.close()
  server.httpServer?.close()
  await new Promise((r) => setTimeout(r, 200))
}
process.exit(0)
