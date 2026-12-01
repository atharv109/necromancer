/**
 * Visitor-scroll check: scrolls the necropolis with real mouse-wheel input from
 * top to bottom, captures a 1920×1080 frame about every 3% of progress, then
 * jumps to 10 seeded random positions and captures each. The whole walk is
 * recorded as video (webm, then mp4 via ffmpeg). Each frame is logged with the
 * camera, the counter text and which chapter panels are on screen, so overlap
 * and a missing counter show up in the manifest, not just in the pictures.
 *
 * Output: screenshots/visitor/{frames,random,video}/ and visitor.json.
 * Run after: npm run build
 */
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import path from 'node:path'
import { chromium } from 'playwright'
import { preview } from 'vite'

const port = 4181
const base = `http://127.0.0.1:${port}`
const root = path.resolve('screenshots', 'visitor')
const framesDir = path.join(root, 'frames')
const randomDir = path.join(root, 'random')
const videoDir = path.join(root, 'video')
for (const dir of [framesDir, randomDir]) {
  rmSync(dir, { recursive: true, force: true })
  mkdirSync(dir, { recursive: true })
}
mkdirSync(videoDir, { recursive: true })

const STEP = 0.03
const RANDOM_COUNT = 10
const WHEEL_DELTA = 150

// seeded PRNG so the 10 random positions are the same on every run
function mulberry32(seed) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } })
const errors = []
let browser
let context
try {
  browser = await chromium.launch({ headless: false, args: ['--use-angle=d3d11'] })
  context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: videoDir, size: { width: 1920, height: 1080 } },
  })
  const page = await context.newPage()
  page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(`console: ${message.text()}`) })
  await page.addStyleTag({ content: '::-webkit-scrollbar { width: 0; height: 0 }' })

  await page.goto(`${base}/?measure=1`)
  await page.locator('.necro-gate').waitFor({ state: 'detached', timeout: 60000 })
  await page.waitForFunction(() => Boolean(window.__necro && window.__necroLenis), null, { timeout: 60000 })
  await page.waitForTimeout(1200)

  // What a visitor can see right now: which chapter panels fill most of the
  // viewport, and the counter's text and visibility.
  const readState = () => page.evaluate(() => {
    const vh = window.innerHeight
    const active = []
    document.querySelectorAll('.necro-section').forEach((section, index) => {
      const panel = section.querySelector('.necro-panel')
      if (!panel) return
      const r = panel.getBoundingClientRect()
      const overlap = Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0))
      if (overlap / vh > 0.5 && parseFloat(getComputedStyle(panel).opacity) >= 0.5) active.push(index)
    })
    const counter = document.querySelector('.necro-counter')
    const counterVisible = counter ? getComputedStyle(counter).visibility !== 'hidden' : false
    // every visible text run on screen, with its box, colour and size, for the contrast check
    const effectiveOpacity = (el) => {
      let o = 1
      for (let n = el; n && n !== document.body; n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity)
      return o
    }
    const texts = []
    // the chapter copy and the ezodf explainer's projected captions, so both are checked for contrast
    document.querySelectorAll('.necro-panel *, .necro-explain-label').forEach((el) => {
      const own = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).map((n) => n.textContent.trim()).join(' ')
      if (!own) return
      const cs = getComputedStyle(el)
      if (cs.visibility === 'hidden' || cs.display === 'none' || effectiveOpacity(el) < 0.5) return
      const r = el.getBoundingClientRect()
      const x0 = Math.max(0, r.left)
      const y0 = Math.max(0, r.top)
      const x1 = Math.min(window.innerWidth, r.right)
      const y1 = Math.min(vh, r.bottom)
      if (x1 - x0 < 4 || y1 - y0 < 4) return
      texts.push({
        section: [...document.querySelectorAll('.necro-section')].indexOf(el.closest('.necro-section')),
        text: own.slice(0, 60),
        box: [Math.round(x0), Math.round(y0), Math.round(x1), Math.round(y1)],
        color: cs.color,
        size: parseFloat(cs.fontSize),
        weight: parseInt(cs.fontWeight, 10),
      })
    })
    // the story lines in full, numbers included (a number is often its own element inside the line)
    const stories = [...document.querySelectorAll('.necro-story-line, .necro-story h3')].map((el) => el.textContent.trim())
    return {
      cam: window.__necroCam ?? null,
      active,
      counter: counter?.textContent ?? null,
      counterVisible,
      stories,
      texts,
    }
  })
  const progressOf = () => page.evaluate(() => window.__necroCam?.progress ?? 0)

  const frames = []
  // settle-wait before every capture: Lenis keeps gliding after the last wheel
  // delta, and a mid-inertia capture used to tear the canvas band into frames
  // and text boxes into the contrast probe. Sample the progress until it stops
  // moving (2 stable samples 120ms apart), with a hard fallback so a long
  // glide can't hang the walk.
  const settleScroll = async (timeout = 2500) => {
    const limit = await page.evaluate(() => window.__necroLenis?.limit ?? 0)
    if (!limit) return
    let last = -1
    let stable = 0
    const t0 = Date.now()
    while (Date.now() - t0 < timeout) {
      const scroll = await page.evaluate(() => (window.__necroLenis?.scroll ?? window.scrollY))
      if (Number.isFinite(scroll) && Math.abs(scroll - last) < 0.5) stable++
      else stable = 0
      if (stable >= 2) return
      last = scroll
      await page.waitForTimeout(120)
    }
  }
  const capture = async (dir, name, label) => {
    await settleScroll()
    const file = `${name}.png`
    await page.screenshot({ path: path.join(dir, file), timeout: 300000 })
    const state = await readState()
    const progress = state.cam?.progress ?? null
    frames.push({ file: path.relative(root, path.join(dir, file)).replaceAll('\\', '/'), label, progress, ...state })
    console.log(`${file} ${label} progress ${progress} active ${JSON.stringify(state.active)} counter ${state.counter}`)
  }

  // 1. continuous wheel walk, top to bottom
  await page.mouse.move(960, 540)
  await capture(framesDir, 'v-0000', 'walk start')
  let next = STEP
  for (let guard = 0; guard < 8000; guard++) {
    await page.mouse.wheel(0, WHEEL_DELTA)
    await page.waitForTimeout(30)
    const p = await progressOf()
    if (p >= next - 1e-9 || p >= 0.995) {
      await page.waitForTimeout(350)
      const settled = await progressOf()
      const name = `v-${String(Math.round(settled * 1000)).padStart(4, '0')}`
      await capture(framesDir, name, 'walk')
      while (next <= settled + 1e-9) next += STEP
      if (settled >= 0.995) break
    }
  }

  // 2. ten seeded random positions, jumped to with the same scroll target as the walk
  const rand = mulberry32(20261130)
  for (let i = 0; i < RANDOM_COUNT; i++) {
    const fraction = 0.02 + rand() * 0.96
    await page.evaluate(() => window.__necroResume?.())
    await page.evaluate((frac) => {
      const span = document.documentElement.scrollHeight - window.innerHeight
      window.__necroLenis?.scrollTo(Math.round(span * frac), { immediate: true, force: true })
    }, fraction)
    await page.waitForTimeout(1500)
    await capture(randomDir, `r-${String(i + 1).padStart(2, '0')}`, `random ${i + 1} target ${fraction.toFixed(3)}`)
  }

  if (errors.length) throw new Error(`console errors:\n${errors.join('\n')}`)
  const video = page.video()
  await context.close()
  context = null
  const webm = await video.path()
  const mp4 = path.join(videoDir, 'visitor-scroll.mp4')
  const ff = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', webm, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', '-preset', 'veryfast', mp4], { encoding: 'utf8' })
  if (ff.status !== 0) throw new Error(`ffmpeg failed: ${ff.stderr}`)
  writeFileSync(path.join(root, 'visitor.json'), JSON.stringify({ step: STEP, wheelDelta: WHEEL_DELTA, frames, video: path.relative(root, mp4).replaceAll('\\', '/') }, null, 2))
  console.log(`walk frames ${frames.filter((f) => f.label.startsWith('walk')).length}, random frames ${RANDOM_COUNT}, video ${mp4}`)
} finally {
  if (context) await context.close()
  await browser?.close()
  if (server.httpServer) await new Promise((resolve, reject) => server.httpServer.close((e) => (e ? reject(e) : resolve())))
}
