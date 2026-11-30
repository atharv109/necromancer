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
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const browserErrors = []
  page.on('pageerror', (error) => browserErrors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error') browserErrors.push(message.text())
  })

  const routes = [
    ['/ledger', 'ledger', '.machine-art svg'],
    ['/score', 'score', '.register-stage'],
    ['/pkg/ezodf', 'pkg-ezodf', '.res-line'],
    ['/pkg/Flask-Seeder', 'pkg-flask-seeder', '.res-line',
      ['The pkg_resources Rite (r011)', '0 → 85', 'setuptools 82']],
    ['/versioneer', 'versioneer', '.versioneer-list'],
    ['/kiro', 'kiro', '.ledger-table'],
    ['/pkg/not-a-real-package', 'pkg-unknown', 'text=No package record found.'],
  ]
  for (const [route, name, selector, evidence] of routes) {
    await page.goto(`${process.env.PREVIEW_URL ?? base}${route}`)
    await page.locator(selector).first().waitFor()
    await page.evaluate(() => document.fonts.ready.then(() => undefined))
    await page.screenshot({ path: path.join(outDir, `necro-phase1-${name}.png`) })
    if (evidence) {
      const dd = (await page.locator('dd').allInnerTexts()).join('\n')
      for (const expected of evidence) {
        if (!dd.includes(expected)) throw new Error(`${route} missing "${expected}" (saw: ${dd.slice(0, 400)})`)
      }
      console.log(`${route}: evidence ${evidence.join(', ')}`)
    }
    if (browserErrors.length) throw new Error(`${route}: ${browserErrors.join('\n')}`)
    console.log(`Captured ${route} with no browser errors`)
  }

  // Versioneer summary line must agree with the rendered row count.
  await page.goto(`${process.env.PREVIEW_URL ?? base}/versioneer`)
  await page.locator('.versioneer-list li').first().waitFor()
  const rows = await page.locator('.versioneer-list li').count()
  const summary = await page.getByText('packages brought back').first().innerText()
  if (!summary.includes(String(rows))) throw new Error(`Summary "${summary.trim()}" disagrees with ${rows} rows`)
  console.log(`Versioneer: ${rows} rows, summary consistent`)

  // The machine still answers.
  await page.goto(`${process.env.PREVIEW_URL ?? base}/ledger`)
  const art = page.locator('.machine-art svg')
  await art.waitFor()
  await page.getByRole('button', { name: 'Prove', exact: true }).click()
  const readout = await page.locator('.machine-readout').innerText()
  if (!readout.includes('brought back')) throw new Error('Machine readout did not change')
  console.log('Machine readout responds')

  // 4× machine close-ups, dark and light.
  const details = await browser.newContext({ viewport: { width: 1920, height: 1080 }, reducedMotion: 'reduce', deviceScaleFactor: 4 })
  const detail = await details.newPage()
  detail.on('pageerror', (error) => browserErrors.push(error.message))
  detail.on('console', (message) => { if (message.type() === 'error') browserErrors.push(message.text()) })
  await detail.goto(`${process.env.PREVIEW_URL ?? base}/ledger`)
  await detail.locator('.machine-art svg').screenshot({ path: path.join(outDir, 'necro-phase1-machine-dark-4x.png') })
  await detail.getByRole('button', { name: 'Light drawing' }).click()
  await detail.locator('.machine-art svg').screenshot({ path: path.join(outDir, 'necro-phase1-machine-light-4x.png') })
  await details.close()

  // Mobile overflow check at 390px.
  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' })
  mobile.on('pageerror', (error) => browserErrors.push(error.message))
  mobile.on('console', (message) => { if (message.type() === 'error') browserErrors.push(message.text()) })
  for (const [route] of routes) {
    await mobile.goto(`${process.env.PREVIEW_URL ?? base}${route}`)
    const overflow = await mobile.evaluate(() => document.documentElement.scrollWidth > innerWidth)
    if (overflow) throw new Error(`Horizontal overflow at 390px on ${route}`)
  }
  await mobile.close()
  if (browserErrors.length) throw new Error(browserErrors.join('\n'))
  console.log('All pages captured; zero console errors end to end')
} finally {
  await browser?.close()
  if (server?.httpServer) await new Promise((resolve, reject) => server.httpServer.close((error) => error ? reject(error) : resolve()))
}
