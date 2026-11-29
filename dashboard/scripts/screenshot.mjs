import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4173
const base = `http://127.0.0.1:${port}`
const outDir = path.resolve('screenshots')
mkdirSync(outDir, { recursive: true })
const server = process.env.PREVIEW_URL ? null : await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
let browser
try {
  browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, reducedMotion: 'reduce' })
  const routes = [
    ['/', 'graveyard', '[data-group]'],
    ['/score', 'scoreboard', '.funnel-stage'],
    ['/pkg/Flask-Seeder', 'flask-seeder', '.test-columns'],
    ['/versioneer', 'versioneer', 'a[href*="r012-configparser"]'],
    ['/kiro', 'kiro', '.ledger-table'],
  ]
  const browserErrors = []
  page.on('pageerror', (error) => browserErrors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error') browserErrors.push(message.text())
  })
  for (const [route, name, selector] of routes) {
    await page.goto(`${process.env.PREVIEW_URL ?? base}${route}`)
    await page.locator(selector).first().waitFor()
    await page.evaluate(() => document.fonts.ready.then(() => undefined))
    if (route === '/score' && await page.locator('.funnel-stage').first().evaluate(
      (stage) => getComputedStyle(stage).animationName !== 'none',
    )) throw new Error('The reduced-motion scoreboard is animating')
    if (name === 'flask-seeder') {
      const columns = await page.locator('.test-column h2').allTextContents()
      const collected = page.locator('.test-column').last().locator('dd').last()
      await collected.filter({ hasText: /^85$/ }).waitFor()
      if (columns.join('|') !== '3.8 era run|3.13 before|3.13 after') throw new Error(columns.join(', '))
      const counts = await page.locator('.test-column dd').allTextContents()
      if (counts.join(',') !== '85,0,0,85,0,0,13,13,85,0,0,85') {
        throw new Error(`Unexpected Flask-Seeder counts: ${counts.join(', ')}`)
      }
      await page.locator('a.chip[href$="/r011-pkg-resources"]').waitFor()
      console.log(`Flask-Seeder columns: ${columns.join(', ')}`)
    }
    await page.screenshot({ path: path.join(outDir, `polish-${name}.png`) })
    if (route === '/') {
      const rendered = await page.locator('.catalog-stone').count()
      if (rendered === 0 || rendered > 100) throw new Error(`Expected a virtualized list, saw ${rendered} cards`)
      await page.getByRole('searchbox').fill('fLaSk-SeEdEr')
      await page.getByRole('heading', { name: /Prefix matches/ }).waitFor()
      const match = page.getByRole('link', { name: /Flask-Seeder/ }).first()
      await match.waitFor()
      if (await match.getAttribute('href') !== '/pkg/Flask-Seeder') throw new Error('Wrong package search target')
    }
    if (browserErrors.length) throw new Error(`${route}: ${browserErrors.join('\n')}`)
    console.log(`Captured ${route} with no browser errors`)
  }
} finally {
  await browser?.close()
  if (server?.httpServer) await new Promise((resolve, reject) => server.httpServer.close((error) => error ? reject(error) : resolve()))
}
