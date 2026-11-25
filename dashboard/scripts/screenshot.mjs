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

  // 1) graveyard
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(2500)
  await page.screenshot({ path: path.join(outDir, 'graveyard.png') })
  console.log('shot: graveyard.png')

  // 2) pathtools replay - wait until the whole 40s run has played at 2x
  await page.goto(`${BASE}/pkg/pathtools?replay=2026-11-25-pathtools&speed=2`, {
    waitUntil: 'networkidle',
  })
  await page.waitForSelector('[data-replay-state="complete"]', {
    timeout: 45_000,
  })
  await page.waitForTimeout(1200)
  await page.screenshot({ path: path.join(outDir, 'pathtools-replay.png') })
  console.log('shot: pathtools-replay.png')

  // 3) flask-cache, final blocked state
  await page.goto(`${BASE}/pkg/Flask-Cache`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(1500)
  await page.screenshot({ path: path.join(outDir, 'flask-cache.png') })
  console.log('shot: flask-cache.png')

  console.log('done')
} finally {
  await browser?.close()
  server.httpServer?.close()
  await new Promise((r) => setTimeout(r, 200))
}
process.exit(0)
