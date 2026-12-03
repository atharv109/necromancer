/*
 * Rest-and-snap acceptance. Build first, then: node scripts/snap-check.mjs [desktop|pixel7|iphone13|reduced|walk] [seed]
 * 30 seeded random stops per device; 1.2 s after the last input every
 * scroll-linked animation must be at rest.
 */
import { chromium, webkit, devices } from 'playwright'
import { preview } from 'vite'

const which = process.argv[2] ?? 'desktop'
let seed = Number(process.argv[3] ?? 7)
const rand = () => ((seed = (seed * 48271) % 2147483647) / 2147483647)
const port = 4197

// everything that is "in motion" right now (empty = at rest)
const probe = () => {
  const bad = []
  const walk = (tl, offset, t, name) => {
    for (const c of tl.getChildren(false, true, true)) {
      const a = offset + c.startTime()
      const b = a + c.totalDuration() / (c.timeScale() || 1)
      if (c.duration() && t > a + 0.02 && t < b - 0.02) {
        if (c.getChildren) walk(c, a, t, name)
        else bad.push(`${name} mid-tween t=${t.toFixed(2)} in ${a.toFixed(2)}-${b.toFixed(2)} ${c.targets()[0]?.className}`)
      }
    }
  }
  const scrubbed = new Set()
  for (const st of window.__ST.getAll()) {
    const anim = st.animation
    if (!anim || st.vars.once || !st.vars.scrub) continue
    scrubbed.add(anim)
    const name = st.trigger?.id || st.trigger?.className
    if (anim.getChildren) walk(anim, 0, anim.time(), name)
    else if (anim.progress() > 0.01 && anim.progress() < 0.99) bad.push(`${name} scrub at ${anim.progress().toFixed(2)}`)
  }
  for (const st of window.__ST.getAll()) {
    if (st.vars.once && st.animation?.isActive()) bad.push(`reveal running ${st.trigger?.className}`)
  }
  for (const sel of ['.world-dawn', '.world-ground-risen', '.world-graves']) {
    const o = Number(document.querySelector(sel).style.opacity || 1)
    if (o > 0.01 && o < 0.99) bad.push(`${sel} opacity ${o}`)
  }
  // the ezodf raise is a one-shot: its tally and seal must be at either end
  const seal = Number(getComputedStyle(document.querySelector('.demo-seal')).opacity)
  if (seal > 0.01 && seal < 0.99) bad.push(`seal ${seal}`)
  const tally = document.querySelector('.demo-tally-num').textContent
  if (document.querySelector('.ch-demo.raised') && (tally === '0' || Number(tally) < 730)) bad.push(`tally ${tally}`)
  // CSS animations and transitions; the narrator's speech bubble is time-based chrome
  for (const a of document.getAnimations()) {
    const el = a.effect?.target
    if (a.playState === 'running' && !el?.closest?.('.narrator, [class*="narrator"]')) bad.push(`css ${a.animationName ?? a.transitionProperty} on ${el?.className}`)
  }
  const y = window.scrollY
  const holds = window.__holds().filter(([, h]) => h)
  const max = document.documentElement.scrollHeight - innerHeight
  const inside = holds.filter(([, [a, b]]) => y >= Math.min(a, max) - 3 && y <= Math.min(b, max) + 3).map(([id]) => id)
  if (!inside.length) bad.push(`outside every hold y=${Math.round(y)}`)
  return { y, max, bad, at: inside[0] ?? null }
}

const server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true }, logLevel: 'silent' })
let browser
const errors = []
try {
  const touch = which === 'pixel7' || which === 'iphone13'
  browser = await (which === 'iphone13' ? webkit : chromium).launch({
    headless: true,
    args: which === 'iphone13' ? [] : ['--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows'],
  })
  const context = await browser.newContext(
    which === 'pixel7' ? devices['Pixel 7'] : which === 'iphone13' ? devices['iPhone 13']
      : { viewport: { width: 1440, height: 900 }, reducedMotion: which === 'reduced' ? 'reduce' : 'no-preference' },
  )
  const page = await context.newPage()
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  await page.goto(`http://127.0.0.1:${port}/`)
  await page.waitForSelector('.ch-explore')
  await page.waitForTimeout(3500)
  const vh = await page.evaluate(() => innerHeight)
  const vw = await page.evaluate(() => innerWidth)
  const cdp = which === 'pixel7' ? await context.newCDPSession(page) : null
  const jump = (y) => page.evaluate((y) => {
    const lenis = document.querySelector('.home25d')._lenis
    if (lenis) lenis.scrollTo(y, { immediate: true, force: true })
    else window.scrollTo(0, y)
  }, y)
  const info = await page.evaluate(() => ({ triggers: window.__ST.getAll().length, max: document.documentElement.scrollHeight - innerHeight }))

  if (which === 'reduced') {
    const moved = []
    for (let i = 0; i < 10; i++) {
      const y = Math.round(rand() * info.max)
      await page.evaluate((y) => window.scrollTo(0, y), y)
      await page.waitForTimeout(1500)
      const now = await page.evaluate(() => scrollY)
      if (Math.abs(now - y) > 2) moved.push([y, now])
    }
    console.log(JSON.stringify({ which, ...info, moved, errors }))
  } else if (which === 'ticks') {
    // from rest in each hold, ONE wheel tick each way must end in the same or the adjacent hold
    const order = ['hero', 'how-0', 'how-1', 'how-2', 'demo', 'rising', 'spellbook', 'kiro', 'explore']
    const wrong = []
    let longest = { vh: 0 }
    await page.mouse.move(vw / 2, vh / 2)
    for (const [i, id] of order.entries()) {
      for (const dir of [1, -1]) {
        // start at the hold's exit edge, so a single tick really leaves it
        const from = await page.evaluate(([id, dir]) => {
          const [a, b] = window.__holds().find(([n]) => n === id)[1]
          return Math.round(dir > 0 ? Math.min(b, document.documentElement.scrollHeight - innerHeight) - 2 : a + 2)
        }, [id, dir])
        await jump(from)
        await page.waitForTimeout(1500)
        await page.mouse.wheel(0, dir * 120)
        await page.waitForTimeout(1800)
        const r = await page.evaluate(probe)
        const expected = order[Math.min(order.length - 1, Math.max(0, i + dir))]
        if (r.at !== expected || r.bad.length) wrong.push({ from: id, dir, landed: r.at, expected, bad: r.bad.slice(0, 2) })
        const moved = +(Math.abs(r.y - from) / vh).toFixed(2)
        if (moved > longest.vh) longest = { vh: moved, from: id, dir }
      }
    }
    console.log(JSON.stringify({ which, pass: `${order.length * 2 - wrong.length}/${order.length * 2}`, longest, wrong, errors }))
  } else if (which === 'walk') {
    // one mouse-wheel tick at a time from the top: holds must be visited in order
    await page.mouse.move(vw / 2, vh / 2)
    const seen = ['hero']
    let ticks = 0
    for (; ticks < 220; ticks++) {
      await page.mouse.wheel(0, 120)
      await page.waitForTimeout(450)
      const { at, y, max } = await page.evaluate(probe)
      if (at && at !== seen.at(-1)) seen.push(at)
      if (y >= max - 3) break
    }
    console.log(JSON.stringify({ which, ticks, seen, errors }))
  } else {
    let pass = 0
    const fails = []
    const settle = []
    await page.mouse.move(vw / 2, vh / 2).catch(() => {})
    for (let i = 0; i < 30; i++) {
      const start = Math.round(rand() * info.max)
      const dir = rand() < 0.7 ? 1 : -1
      const kind = i % 4
      const size = Math.round(vh * (0.1 + rand() * 0.7))
      await jump(start)
      await page.waitForTimeout(150)
      let gesture
      if (which === 'control') {
        gesture = 'jump only, no input'
        await jump(start)
      } else if (which === 'iphone13') {
        // no CDP in WebKit and mobile WebKit has no wheel: stepped programmatic scroll
        gesture = 'programmatic'
        for (let s = 1; s <= 6; s++) { await jump(start + (dir * size * s) / 6); await page.waitForTimeout(30) }
      } else if (cdp) {
        gesture = kind % 2 ? 'fast swipe' : 'slow swipe'
        await cdp.send('Input.synthesizeScrollGesture', {
          x: Math.round(vw / 2), y: Math.round(vh / 2), yDistance: -dir * Math.min(size, vh * 0.45),
          speed: kind % 2 ? 1800 : 400, gestureSourceType: 'touch', preventFling: kind % 2 === 0,
        })
      } else {
        gesture = ['wheel', 'fast scroll', 'trackpad flick', 'slow scroll'][kind]
        if (kind === 0) await page.mouse.wheel(0, dir * 120)
        else if (kind === 1) for (let s = 0; s < 8; s++) { await page.mouse.wheel(0, (dir * size) / 4); await page.waitForTimeout(16) }
        else if (kind === 2) for (let d = 90; d > 2; d *= 0.85) { await page.mouse.wheel(0, dir * d); await page.waitForTimeout(16) }
        else for (let s = 0; s < 6; s++) { await page.mouse.wheel(0, dir * 40); await page.waitForTimeout(140) }
      }
      await page.waitForTimeout(1200)
      let r = await page.evaluate(probe)
      await page.waitForTimeout(100)
      if (Math.abs((await page.evaluate(() => scrollY)) - r.y) > 1) r.bad.push('page still moving')
      if (!r.bad.length) { pass++; continue }
      // how late does it come to rest?
      let extra = 0
      let late = r
      while (late.bad.length && extra < 3000) { await page.waitForTimeout(200); extra += 200; late = await page.evaluate(probe) }
      fails.push({ i, gesture, start, dir, at1200: r.bad.slice(0, 3), restsAfterMs: late.bad.length ? 'never' : 1200 + extra })
    }
    console.log(JSON.stringify({ which, ...info, pass: `${pass}/30`, fails, errors }, null, 1))
  }
} finally {
  await browser?.close()
  await new Promise((r) => server.httpServer.close(r))
}
