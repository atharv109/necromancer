/* Phone narrator check: rail is hidden <=720px — verify the speech line still
   follows the chapter (activeChapter store) and the pose art changes. */
import { chromium } from 'playwright'
import { preview } from 'vite'
const port = 4193
const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const browser = await chromium.launch({ headless: true })
const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
try {
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForFunction(() => !!document.querySelector('.ch-kiro'), null, { timeout: 40000 })
  await page.waitForTimeout(2500)
  const read = () => page.evaluate(() => ({
    body: document.body.dataset.chapter || '(unset)',
    speech: document.querySelector('.narrator-speech')?.textContent?.slice(0, 60),
    pose: document.querySelector('.narrator-ghost img')?.getAttribute('src'),
  }))
  const jump = (y) => page.evaluate((yy) => {
    const lenis = document.querySelector('.home25d')?._lenis
    if (lenis) lenis.scrollTo(yy, { immediate: true })
    else window.scrollTo(0, yy)
  }, y)
  console.log('load:', JSON.stringify(await read()))
  for (const id of ['ch-how', 'ch-demo', 'ch-rising', 'ch-spellbook', 'ch-kiro', 'ch-explore']) {
    await jump(await page.evaluate((cid) => document.getElementById(cid).getBoundingClientRect().top + window.scrollY + 10, id))
    await page.waitForTimeout(1400)
    console.log(`${id}:`, JSON.stringify(await read()))
  }
} finally {
  await browser?.close()
  if (server.httpServer) await new Promise((r, j) => server.httpServer.close((e) => (e ? j(e) : r())))
}
