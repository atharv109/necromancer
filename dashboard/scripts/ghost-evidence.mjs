/**
 * Ghost mascot evidence: ghostcheck.html at three camera angles.
 * Run from dashboard/: node scripts/ghost-evidence.mjs
 * PNGs land in ../runs/meshy-evidence/ghost/
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'
import { chromium } from 'playwright'

const dashboardRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const worktreeRoot = path.resolve(dashboardRoot, '..')
const outDir = path.join(worktreeRoot, 'runs', 'meshy-evidence', 'ghost')
mkdirSync(outDir, { recursive: true })

const server = await createServer({
  root: dashboardRoot,
  server: { host: '127.0.0.1', port: 5186, strictPort: true },
  logLevel: 'error',
})
await server.listen()
const base = 'http://127.0.0.1:5186'

for (let i = 0; i < 240; i++) {
  try {
    const res = await fetch(base)
    if (res.ok) break
  } catch {}
  await new Promise((resolve) => setTimeout(resolve, 500))
}

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 720, height: 760 } })
page.on('pageerror', (error) => console.error('pageerror:', error.message))
page.on('console', (m) => { if (m.type() === 'error') console.error('console.error:', m.text()) })
try {
  for (const angle of ['a', 'b', 'c']) {
    await page.goto(`${base}/ghostcheck.html?angle=${angle}`, { timeout: 90000 })
    await page.locator('#note').getByText('ready').waitFor({ timeout: 90000 })
    // let the wobble/lantern light settle for a readable frame
    await page.waitForTimeout(1200)
    await page.screenshot({ path: path.join(outDir, `ghost-${angle}.png`) })
  }
} finally {
  await browser.close()
  await server.close()
}
writeFileSync(path.join(outDir, 'captured.txt'), 'ghost-a,b,c captured\n')
console.log(`evidence: ${outDir}`)
