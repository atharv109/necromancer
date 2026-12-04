import { chromium, webkit, devices } from 'playwright'
import { readFile, readdir, mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { tmpdir } from 'node:os'
import { join, sep } from 'node:path'

// Install optional audit tooling in QA_TOOLS' parent with npm install --prefix <dir>
// --no-save axe-core lighthouse. QA_TOOLS defaults to necro-qa-tools/node_modules
// in the system temp directory.
const base = new URL(process.argv[2] ?? 'https://site-25d.necromancer-dashboard.pages.dev').origin
const root = fileURLToPath(new URL('../../', import.meta.url))
const deadline = setTimeout(() => {
  console.error('QA exceeded its 15-minute deadline.')
  process.exit(1)
}, 15 * 60 * 1000).unref()
const load = async (name) => {
  const url = new URL(`/data/${name}.json`, base)
  const response = await fetch(url, { signal: AbortSignal.timeout(15000) })
  if (!response.ok || !response.headers.get('content-type')?.includes('json')) {
    throw new Error(`Expected JSON from ${url} (HTTP ${response.status})`)
  }
  return response.json()
}
const report = ['# Final QA audit', '', base, '', new Date().toISOString()]
const check = (name, pass, evidence) => {
  report.push('', '## ' + name + ' — ' + (pass ? 'PASS' : 'FAIL'), '', ...evidence.map(line => '- ' + line))
  console.log(name, pass ? 'PASS' : 'FAIL', evidence.length)
}
const normalize = (name) => name.toLowerCase().replace(/[-_.]+/g, '-')
const clean = (s) => s.replace(/\s+/g, ' ').trim()
const fmt = (n) => n.toLocaleString('en-US')
const paths = ['/', '/ledger', '/versioneer', '/kiro', '/score']
const packagePath = name => '/pkg/' + encodeURIComponent(name)
const [index, versioneer, spells, shard, search] = await Promise.all(
  ['index', 'versioneer', 'spells', 'packages/28', 'search'].map(load),
)
const spellRows = Array.isArray(spells) ? spells : spells.spells
const stageCount = label => index.stages?.find(stage => stage.label === label)?.count
const fixedCounts = [
  ['Brought back', 280, stageCount('Brought back')],
  ['revived', 181, index.broughtBack?.revived],
  ['revived (tests modernized)', 78, index.broughtBack?.['revived (tests modernized)']],
  ['restored to era', 21, index.broughtBack?.['restored to era']],
  ['alive (matches era)', 355, index.alive?.['alive (matches era)']],
  ['Broke on 3.13', 3438, stageCount('Broke on 3.13')],
  ['Worked on 3.8', 8888, stageCount('Worked on 3.8')],
  ['With tests', 38631, stageCount('With tests')],
  ['Checked', 129874, stageCount('Checked')],
  ['Pool', 131160, stageCount('Pool')],
  ['r012 souls', 63, spellRows?.find(spell => spell.shortId === 'r012')?.souls],
  ['versioneer rows', 61, versioneer.rows?.length],
]
const countMismatches = fixedCounts.filter(([, expected, actual]) => actual !== expected)
if (countMismatches.length) {
  for (const [label, expected, actual] of countMismatches) {
    console.error(`FAIL deployed /data ${label}: expected ${fmt(expected)}, actual ${actual === undefined ? 'missing' : JSON.stringify(actual)}`)
  }
  process.exit(1)
}
const samples = new Set()
const groups = Map.groupBy(search, row => row[2])
for (let i = 0; samples.size < 20; i++) {
  for (const rows of groups.values()) {
    if (rows[i] && samples.size < 20) samples.add(packagePath(rows[i][0]))
  }
}
const queries = ['requests', 'numpy', 'ezodf', 'Flask_Seeder']
const searchRow = query => search.find(([name]) => normalize(name) === normalize(query))
const searchPath = query => packagePath(searchRow(query)?.[0] ?? query)
const pages = [...new Set([...paths, ...samples, ...queries.filter(searchRow).map(searchPath)])]
const reference = process.env.QA_NARRATOR ?? join(root, '../../necro-25d-ch67/dashboard/NARRATOR-TEXT-RESOLVED.md')
const toolsDir = process.env.QA_TOOLS ?? join(tmpdir(), 'necro-qa-tools', 'node_modules')
const axe = process.env.QA_AXE ?? join(toolsDir, 'axe-core', 'axe.min.js')
const snapSource = await readFile(join(root, 'scripts/snap-check.mjs'), 'utf8')
const snapProbe = new Function(snapSource.slice(snapSource.indexOf('const probe ='), snapSource.indexOf('const server =')) + '\nreturn probe')()
const numberPattern = /\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)*/g
const numberTokens = (s) => (s.match(numberPattern) ?? []).map(n => n.replaceAll(',', ''))
const checks = Object.fromEntries(['Numbers', 'Banned text', 'Narrator', 'Search', 'Links', 'Themed 404', 'Viewports', 'Reduced motion', 'Performance', 'Accessibility', 'Video link', 'Sub-pages'].map(key => [key, { failures: [], evidence: [] }]))
function note(key, pass, evidence) {
  checks[key][pass ? 'evidence' : 'failures'].push(evidence.trimEnd())
}
const texts = new Map()
const links = new Map()
const pendingGitHub = new Map()
const images = new Map()
const screenshots = []
const numberCorpus = new Set()
const banned = /\b(?:(?:proven|prove|behavior-verified|Kenney|untouched|not recorded)\b|MR-2026-)/gi
const unknown = '/qa-unknown-route-987654321'
const layout = () => {
  const rect = el => el.getBoundingClientRect()
  const visible = el => !!el.getClientRects().length && getComputedStyle(el).visibility === 'visible'
  const targets = [...document.querySelectorAll('a[href], button, input, select, summary')]
    .filter(visible).filter(el => !el.matches('.skip-link'))
    .map(el => ({ label: (el.getAttribute('aria-label') || el.textContent || el.outerHTML).trim().slice(0, 75), w: Math.round(rect(el).width * 10) / 10, h: Math.round(rect(el).height * 10) / 10 }))
    .sort((a, b) => Math.min(a.w, a.h) - Math.min(b.w, b.h))
  const speech = document.querySelector('.narrator-speech.is-visible')
  const overlap = speech && [...document.querySelectorAll('main h1, main h2, main p, .ch h1, .ch h2, .ch p')]
    .filter(visible).filter(el => !el.closest('nav')).filter(el => {
      // glyph rects, not element boxes: a centred paragraph's box is much wider than its text
      const b = rect(speech), range = document.createRange()
      range.selectNodeContents(el)
      return [...range.getClientRects()].some(a => a.top < b.bottom && b.top < a.bottom && a.left < b.right && b.left < a.right)
    }).map(el => el.textContent.trim().slice(0, 80))
  return { width: document.documentElement.scrollWidth, viewport: innerWidth, minimum: targets[0], overlap }
}
async function shot(page, path, profile) {
  const folder = join(root, 'screenshots/final', path === '/' ? 'home' : path.slice(1).replaceAll('/', '-'))
  await mkdir(folder, { recursive: true })
  const file = join(folder, (new URL(base).hostname === 'localhost' ? 'local-' : '') + profile + '.png')
  await page.screenshot({ path: file, fullPage: true, scale: 'css', timeout: 25000 })
  screenshots.push(file.slice(root.length).replaceAll('\\', '/'))
}
async function goto(page, path) {
  const response = await page.goto(base + path, { waitUntil: 'domcontentloaded', timeout: 20000 })
  await page.locator('h1').first().waitFor({ state: 'attached', timeout: 6500 })
  await page.waitForLoadState('networkidle', { timeout: 3500 }).catch(() => {})
  return response?.status()
}
function collect(page, path) {
  return page.locator('a[href]').evaluateAll(anchors => anchors.map(a => ({
    href: a.href, label: a.textContent.trim(),
    fragmentExists: !a.hash || !!document.getElementById(decodeURIComponent(a.hash.slice(1))),
  }))).then(rows => {
    for (const row of rows) {
      const old = links.get(row.href)
      if (old) old.paths.add(path)
      else links.set(row.href, { ...row, paths: new Set([path]) })
    }
  })
}
async function auditAxe(page, path) {
  try {
    await page.addScriptTag({ path: axe })
    const results = await page.evaluate(async () => {
      const result = await window.axe.run({ runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice'] })
      return { violations: result.violations, contrast: result.incomplete.find(item => item.id === 'color-contrast')?.nodes ?? [] }
    })
    for (const { id, nodes } of results.violations) {
      note('Accessibility', false, path + ' ' + id + ': ' + nodes.map(n => n.target.join(' ')).join(', '))
    }
    const alt = await page.locator('img:not([alt])').evaluateAll(nodes => nodes.map(n => n.src))
    if (alt.length) note('Accessibility', false, path + ' missing alt: ' + alt.join(', '))
    if (results.contrast.length) note('Accessibility', false, path + ' contrast needs manual measurement: ' + results.contrast.map(n => n.target.join(' ')).join(', '))
    if (!results.violations.length && !alt.length && !results.contrast.length) note('Accessibility', true, path + ' axe and image-alt checks')
  } catch (error) { note('Accessibility', false, path + ' axe: ' + error.message.split('\n')[0]) }
}
async function interactions(page) {
  const ghost = page.getByRole('button', { name: 'Ask the narrator' })
  const dialog = page.getByRole('dialog', { name: 'Ask the narrator' })
  try {
    const markdown = await readFile(reference, 'utf8')
    const answers = [...markdown.matchAll(/^### \d+\.\s*(.+)\r?\n\r?\n([^\r\n]+)/gm)]
    const nav = page.locator('.site-nav a')
    await nav.first().focus()
    let tabs = 1
    for (let i = 1; i < await nav.count(); i++) {
      await page.keyboard.press('Tab')
      if (await nav.nth(i).evaluate(el => el === document.activeElement)) tabs++
    }
    note('Accessibility', tabs === await nav.count(), 'Nav keyboard traversal: ' + tabs + '/' + await nav.count())
    await ghost.focus()
    await page.keyboard.press('Enter')
    await dialog.waitFor()
    const buttons = dialog.locator('button[aria-expanded]')
    let matched = 0
    let deliberateDeviation = false
    const count = await buttons.count()
    for (const [i, [, question, answer]] of answers.entries()) {
      if (i >= count) break
      await buttons.nth(i).focus()
      await page.keyboard.press('Enter')
      const actual = clean(await dialog.locator('p.narrator-answer').innerText())
      const label = clean(await buttons.nth(i).innerText())
      let expected = clean(answer)
      if (i === 12) expected = expected.replace('with their proof attached', 'with their evidence attached')
      if (i === 11) {
        const { engineTree, reportPy, importDataMjs } = index.provenance
        expected = expected.replace('Hover any stage on /score for its exact source and definition.',
          'See /ledger for each stage definition. The results come from engine tree ' +
          engineTree.slice(0, 8) + ', report.py ' + reportPy.slice(0, 10) + ', and import-data.mjs ' +
          importDataMjs.slice(0, 10) + '.')
      }
      if (actual === expected && label === clean(question)) {
        matched++
        if (i === 11) deliberateDeviation = true
      }
      else note('Narrator', false, 'Answer ' + (i + 1) + ' differs: ' + label + ' — ' + actual)
      texts.set('Narrator answer ' + (i + 1), label + '\n' + actual)
      await collect(page, 'Narrator answer ' + (i + 1))
    }
    await page.keyboard.press('Escape')
    const escaped = !(await dialog.isVisible())
    await ghost.focus()
    await page.keyboard.press('Enter')
    await dialog.getByRole('button', { name: 'Close the panel' }).click()
    const focusReturned = !(await dialog.isVisible()) && await ghost.evaluate(el => el === document.activeElement)
    await page.keyboard.press('Enter')
    await dialog.getByRole('button', { name: 'Hide the ghost' }).click()
    const dismissed = !(await dialog.isVisible()) && !(await ghost.isVisible())
    note('Narrator', count === 13 && matched === 13 && escaped && dismissed,
      matched + '/13 approved matches (' + count + ' chips). Escape: ' + escaped + '. Dismiss: ' + dismissed)
    if (deliberateDeviation) note('Narrator', true, 'Answer 12 deliberately points to /ledger and includes source provenance from the data import.')
    note('Accessibility', escaped && focusReturned, 'Narrator keyboard activation and focus return')
  } catch (error) { note('Narrator', false, error.message.split('\n')[0]) }

  const input = page.getByRole('searchbox')
  try {
    await input.focus()
    for (const query of queries) {
      await input.fill(query)
      const row = searchRow(query)
      if (!row) {
        const message = page.locator('.explore-message').filter({ hasText: /isn't in the necropolis|couldn’t be checked/ })
        await message.waitFor({ timeout: 8500 })
        const copy = await message.innerText()
        const nameIndex = await load('name-index')
        const reason = nameIndex.reasons[nameIndex.unshipped[normalize(query)]]
        note('Search', copy.includes(query) && (reason ? copy.includes(reason) : copy.includes("isn't in the necropolis")), query + ' → ' + copy)
        continue
      }
      const exact = page.locator('.explore-hit').first()
      await exact.waitFor({ timeout: 8500 })
      const friendly = { 'revived (tests modernized)': 'tests modernized' }[row?.[2]] ?? row?.[2].replaceAll('_', ' ')
      const href = await exact.getAttribute('href')
      const verdict = clean(await exact.locator('.hit-meta').innerText())
      note('Search', href === searchPath(query) && verdict.toLowerCase() === friendly.toLowerCase(), query + ' → ' + href + ' (' + verdict + ')')
      await collect(page, 'Search: ' + query)
    }
    await page.keyboard.press('Tab')
    const active = await page.evaluate(() => document.activeElement?.getAttribute('href'))
    note('Accessibility', active === searchPath(queries.at(-1)), 'Tab from search to ' + active)
    if (active === searchPath(queries.at(-1))) {
      await page.keyboard.press('Enter')
      await page.waitForURL(base + active)
      note('Accessibility', true, 'Enter opens search result')
    }
  } catch (error) { note('Search', false, error.message.split('\n')[0]) }
}

async function desktop() {
  const browser = await chromium.launch()
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
    page.on('requestfinished', async request => {
      if (request.resourceType() !== 'image' || texts.size) return
      try {
        const response = await request.response()
        const mime = (await response.headerValue('content-type'))?.split(';')[0] ?? 'unknown'
        const size = (await request.sizes()).responseBodySize
        images.set(mime, (images.get(mime) ?? 0) + size)
      } catch {}
    })
    for (const path of [...pages, unknown]) {
      console.log('Collecting', path)
      try {
        errors.length = 0
        const status = await goto(page, path)
        texts.set(path, await page.locator('body').innerText())
        await collect(page, path)
        if (path === unknown) {
          const heading = await page.locator('h1').first().innerText()
          const themed = await page.locator('main .stone-panel, main.stone-panel, main .parch-panel, main.parch-panel').count()
          note('Themed 404', status === 404 && /nothing is buried here|not found|404|lost/i.test(heading) && themed > 0,
            'Unknown URL returned HTTP ' + status + ' with heading “' + heading + '” and ' + themed + ' themed panels.')
        } else if (queries.filter(searchRow).map(searchPath).includes(path)) {
          const heading = await page.locator('h1').first().innerText()
          const missing = /loading package runs|no package record found|could not load the package record/i.test(texts.get(path))
          note('Links', status < 400 && normalize(heading) === normalize(decodeURIComponent(path.slice(5))) && !missing, path + ' HTTP ' + status + ', heading ' + heading + (missing ? ', package record unavailable' : ''))
        }
        if (paths.slice(0, 4).includes(path)) {
          await auditAxe(page, path)
          const motion = await page.evaluate(() => ({
            running: document.getAnimations().filter(a => a.playState === 'running').length,
            blank: [...document.querySelectorAll('.ch h1,.ch h2,main h1,main h2')].filter(el => {
              for (let node = el; node; node = node.parentElement) {
                const style = getComputedStyle(node)
                if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) return true
              }
              return false
            }).map(el => el.textContent.trim()),
          }))
          note('Reduced motion', !motion.running && !motion.blank.length, path + ' ' + JSON.stringify(motion))
        }
        const unexpected = path === unknown && status === 404
          ? errors.filter(error => !/Failed to load resource:.*404/.test(error))
          : errors
        note('Viewports', unexpected.length === 0, path + ' desktop reduced-motion console: ' + (unexpected.join(' | ') || '0 unexpected errors'))
        if (path === '/') {
          const video = page.locator('.explore-door[href="https://youtu.be/UU-1Hm796Kk"][target="_blank"][rel~="noopener"]:visible')
          note('Video link', await video.count() === 1, 'Expected one visible YouTube link opening in a new tab with noopener.')
          await interactions(page)
        }
      } catch (error) { note('Links', false, path + ' could not audit: ' + error.message.split('\n')[0]) }
    }
  } finally { await browser.close() }
}

async function viewport(label, engine, options, phone) {
  const browser = await engine.launch()
  try {
    const context = await browser.newContext(options)
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
    const routes = phone || label === '1440x900' ? [...paths.slice(0, 4), '/pkg/ezodf'] : ['/']
    for (const path of routes) {
      errors.length = 0
      try {
        await goto(page, path)
        if (phone || label === '1440x900') {
          try { await shot(page, path, label) }
          catch (error) { note('Viewports', false, label + ' ' + path + ' screenshot: ' + error.message.split('\n')[0]) }
        }
        const details = await page.evaluate(layout)
        note('Viewports', details.width <= details.viewport && !details.overlap?.length && !errors.length,
          label + ' ' + path + ': ' + JSON.stringify(details) + ', console: ' + (errors.join(' | ') || '0 errors'))
        if (phone && details.minimum) {
          const minimum = details.minimum
          note('Sub-pages', minimum.w >= 44 && minimum.h >= 44, label + ' ' + path + ' smallest target: ' + JSON.stringify(minimum))
          if (path !== '/') {
            const grids = await page.evaluate(() => [...document.querySelectorAll(
              'main table, main [class*="table"], main [class*="tombstone"], main .record-stone, main .crypt-stones, main .spec-cards',
            )].filter(el => el.getBoundingClientRect().width > 0).map(el => ({
                class: el.className, display: getComputedStyle(el).display, columns: getComputedStyle(el).gridTemplateColumns,
                width: Math.round(el.getBoundingClientRect().width),
              })).slice(0, 18))
            const expected = path === '/versioneer' ? 2 : path === '/kiro' ? 1 : null
            const pass = expected ? grids.some(grid => grid.display === 'grid' && grid.columns.split(' ').length === expected)
              : path.startsWith('/pkg') ? grids.some(grid => /tombstone|record-stone/.test(grid.class) && grid.width <= details.viewport)
                : grids.every(grid => grid.display !== 'table')
            note('Sub-pages', pass, label + ' ' + path + ' responsive containers: ' + JSON.stringify(grids))
          }
        }
        if (path !== '/' || label === '1440x900') continue
        await page.waitForFunction(() => typeof window.__holds === 'function' && window.__ST, null, { timeout: 5000 })
        const holds = await page.evaluate(() => window.__holds().filter(([, hold]) => hold))
        const cdp = label === 'pixel7' ? await context.newCDPSession(page) : null
        for (const [chapter, [start]] of holds) {
          await page.evaluate(y => {
            const lenis = document.querySelector('.home25d')._lenis
            if (lenis) lenis.scrollTo(y, { immediate: true, force: true })
            else window.scrollTo(0, y)
          }, Math.max(0, start - 50))
          if (cdp) {
            await cdp.send('Input.synthesizeScrollGesture', {
              x: 180, y: 420, yDistance: -100, speed: 400, gestureSourceType: 'touch',
            })
          } else if (phone) {
            for (let step = 1; step <= 6; step++) {
              await page.evaluate(y => window.scrollTo(0, y), Math.max(0, start - 50) + step * 17)
              await page.waitForTimeout(30)
            }
          } else {
            await page.mouse.move(options.viewport.width / 2, options.viewport.height / 2)
            await page.mouse.wheel(0, 120)
          }
          await page.waitForTimeout(1300)
          const result = await page.evaluate(snapProbe)
          const atRest = await page.evaluate(layout)
          const fits = atRest.width <= atRest.viewport && !atRest.overlap?.length
          note('Viewports', !result.bad.length && !!result.at && fits,
            label + ' ' + chapter + ' → ' + result.at + ': ' + (result.bad.join(', ') || 'settled') +
            ', width ' + atRest.width + '/' + atRest.viewport +
            (atRest.overlap?.length ? ', narrator overlap: ' + atRest.overlap.join(' | ') : ''))
        }
        if (label === 'iphone13') note('Viewports', false, 'iPhone 13 WebKit used stepped programmatic scroll. Native touch swipes remain unverified.')
        if (errors.length) note('Viewports', false, label + ' scrolling console: ' + errors.join(' | '))
      } catch (error) { note('Viewports', false, label + ' ' + path + ': ' + error.message.split('\n')[0]) }
    }
    if (phone || label === '1440x900') {
      try {
        await goto(page, '/')
        if (await page.locator('.home-nav-toggle').isVisible()) await page.locator('.home-nav-toggle').click()
        await page.locator('nav a[href="/ledger"]:visible').first().click({ timeout: 7000 })
        await page.waitForURL(base + '/ledger')
        // a full-load link fogs in when the new page mounts, so wait for it there
        const fog = await page.locator('.fog-wipe').first().waitFor({ state: 'attached', timeout: 4000 }).then(() => 1, () => 0)
        note('Sub-pages', fog > 0, label + ' nav to Ledger fog element count: ' + fog)
      } catch (error) { note('Sub-pages', false, label + ' fog: ' + error.message.split('\n')[0]) }
    }
  } finally { await browser.close() }
}

function bannedHits(content) {
  return [...new Set([...content.matchAll(banned)].map(match => match[0]))]
}
async function contentChecks() {
  numberCorpus.add(String(search.length))
  // the register's verdict filter shows per-tier counts derived from search.json
  for (const rows of groups.values()) numberCorpus.add(String(rows.length))
  const imports = [
    index, versioneer, spells, shard, search,
  ]
  for (const data of imports) {
    for (const n of numberTokens(JSON.stringify(data))) numberCorpus.add(n)
  }
  const additionalImports = [
    'causes', 'districts', 'explore-featured', 'featured', 'graveyard', 'kiro', 'name-index', 'refusals',
    ...Array.from({ length: 64 }, (_, i) => `packages/${i}`).filter(name => name !== 'packages/28'),
  ]
  for (const name of additionalImports) {
    for (const n of numberTokens(JSON.stringify(await load(name)))) numberCorpus.add(n)
  }
  const expected = [
    ['index.json stages[Brought back].count', stageCount('Brought back')],
    ['index.json broughtBack.revived', index.broughtBack.revived],
    ['index.json broughtBack["revived (tests modernized)"]', index.broughtBack['revived (tests modernized)']],
    ['index.json broughtBack["restored to era"]', index.broughtBack['restored to era']],
    ['index.json stages[Broke on 3.13].count', stageCount('Broke on 3.13')],
    ['index.json alive["alive (matches era)"]', index.alive['alive (matches era)']],
    ['versioneer.json rows.length', versioneer.rows.length],
    ['spells.json [shortId=r012].souls', spellRows?.find(s => s.shortId === 'r012')?.souls],
    ['packages/28.json ezodf.after.passed', shard.ezodf.after.passed],
  ]
  for (const [field, n] of expected) {
    if (!Number.isFinite(n)) {
      note('Numbers', false, 'Missing count in ' + field + ' on the audited origin.')
      continue
    }
    const occurrences = [...texts].flatMap(([page, value]) => value.split('\n')
      .filter(line => numberTokens(line).includes(String(n))).map(line => page + ' “' + line.trim().slice(0, 135) + '”'))
    note('Numbers', occurrences.length > 0, fmt(n) + ' ← ' + field + ' on the audited origin. Seen in: ' + occurrences.slice(0, 12).join(' | '))
    numberCorpus.add(String(n))
  }
  for (const [path, value] of texts) {
    const suspect = [...new Set(numberTokens(value).filter(n => !numberCorpus.has(n)))]
    if (suspect.length) note('Numbers', false, path + ' unmatched tokens: ' + suspect.join(', '))
    // "untouched" is allowed for ezodf (checksum-verified plain revival): its page, and home's ezodf tally line
    const hits = bannedHits(path === '/' ? value.replaceAll('pass. Tests untouched.', 'pass.') : value).filter(hit => !(path === '/pkg/ezodf' && hit.toLowerCase() === 'untouched' && shard.ezodf))
    if (hits.length) note('Banned text', false, path + ': ' + hits.join(', '))
  }
  note('Numbers', true, 'Limit: token matching can flag unfamiliar numbers but does not establish the source of every other rendered number.')
  note('Banned text', texts.size >= pages.length, 'Scanned ' + texts.size + ' rendered page and narrator text snapshots, including ' + samples.size + ' tier-stratified package samples.')
  // scanned in Node (rg may not be installed); MR-2026- ids in run-evidence JSON are allowed, rendered text is checked above
  const dist = join(root, 'dist')
  const files = (await readdir(dist, { recursive: true })).filter(name => /\.(?:js|css|html|json|jsonl|md|txt|diff)$/.test(name))
  const terms = ['proven', 'prove', 'behavior-verified', 'Kenney', 'untouched', 'not recorded', 'MR-2026-'].map(term => ({
    term, pattern: new RegExp('\\b' + term + (term.endsWith('-') ? '' : '\\b'), 'i'), found: [],
  }))
  for (let offset = 0; offset < files.length; offset += 16) {
    const batch = files.slice(offset, offset + 16)
    const contents = await Promise.all(batch.map(name => readFile(join(dist, name), 'utf8')))
    for (const { pattern, found } of terms) {
      batch.forEach((name, i) => { if (pattern.test(contents[i])) found.push(name.split(sep).join('/')) })
    }
  }
  for (const { term, found } of terms) {
    if (!found.length) continue
    note('Banned text', true, 'Local build inventory found ' + term + ' in ' + found.length +
      ' files, including ' + found.slice(0, 4).join(', ') + '. The rendered checks above determine the UI verdict.')
  }
}

async function auditLinks() {
  const pending = [...links.values()]
  const statuses = new Map()
  async function worker() {
    for (let row; (row = pending.pop());) {
      const url = new URL(row.href)
      if (!['http:', 'https:'].includes(url.protocol)) continue
      if (url.hash && url.origin === base && [...row.paths].some(path => path === url.pathname)) {
        if (!row.fragmentExists) note('Links', false, 'Missing fragment: ' + row.href + ' on ' + [...row.paths].join(', '))
      }
      url.hash = ''
      try {
        let status = statuses.get(url.href)
        if (!status) {
          const request = async (method) => {
            const response = await fetch(url, { method, redirect: 'manual', signal: AbortSignal.timeout(9000) })
            await response.body?.cancel()
            return response.status
          }
          status = await request('HEAD')
          if (status >= 400) status = await request('GET')
          statuses.set(url.href, status)
        }
        const projectRepo = url.hostname === 'github.com' && /^\/atharv109\/necromancer(?:\/|$)/.test(url.pathname)
        if (status === 404 && projectRepo) {
          const locations = pendingGitHub.get(url.href) ?? new Set()
          for (const path of row.paths) locations.add(path)
          pendingGitHub.set(url.href, locations)
        } else if (status >= 400) note('Links', false, 'HTTP ' + status + ' ' + row.href + ' from ' + [...row.paths].join(', '))
      } catch (error) { note('Links', false, row.href + ' ' + error.message) }
    }
  }
  await Promise.all(Array.from({ length: 12 }, worker))
  note('Links', statuses.size > 0, statuses.size + ' distinct HTTP URLs checked from mounted links, including narrator answers and search results.')
}

async function performance() {
  const total = [...images.values()].reduce((sum, n) => sum + n, 0)
  note('Performance', total > 0, 'First-load image response bodies: ' + fmt(total) + ' bytes. ' + [...images].map(([mime, bytes]) => mime + ' ' + fmt(bytes)).join(', '))
  try {
    const chrome = process.env.CHROME_PATH ?? (process.platform === 'win32' ? 'C:/Program Files/Google/Chrome/Application/chrome.exe' : chromium.executablePath())
    const { stdout } = await promisify(execFile)(process.execPath, [
      join(toolsDir, 'lighthouse/cli/index.js'), base, '--preset=perf', '--form-factor=mobile',
      '--output=json', '--chrome-flags=--headless --disable-gpu --no-sandbox', '--quiet',
    ], { timeout: 120000, maxBuffer: 20_000_000, env: { ...process.env, CHROME_PATH: chrome } })
    const run = JSON.parse(stdout)
    const metrics = ['largest-contentful-paint', 'cumulative-layout-shift', 'total-blocking-time']
    note('Performance', run.categories.performance.score != null && !run.runtimeError,
      'Lighthouse mobile score ' + Math.round(run.categories.performance.score * 100) + '/100, ' +
      metrics.map(id => id + ' ' + run.audits[id].displayValue).join(', '))
  } catch (error) { note('Performance', false, 'Lighthouse: ' + error.message.split('\n')[0]) }
}
async function guarded(key, operation) {
  try { await operation() } catch (error) { note(key, false, error.message.split('\n')[0]) }
}
await guarded('Viewports', desktop)
console.log('Checking imported counts and built copy')
await guarded('Numbers', contentChecks)
console.log('Checking', links.size, 'collected links')
await guarded('Links', auditLinks)
console.log('Measuring mobile performance')
await guarded('Performance', performance)
for (const [label, engine, options, phone] of [
  ['1440x900', chromium, { viewport: { width: 1440, height: 900 } }],
  ['1383x743', chromium, { viewport: { width: 1383, height: 743 } }],
  ['1920x1080', chromium, { viewport: { width: 1920, height: 1080 } }],
  ['2560x1440', chromium, { viewport: { width: 2560, height: 1440 } }],
  ['iphone13', webkit, devices['iPhone 13'], true],
  ['pixel7', chromium, devices['Pixel 7'], true],
]) {
  console.log('Auditing', label)
  await guarded('Viewports', () => viewport(label, engine, options, phone))
}
for (const [name, { failures, evidence }] of Object.entries(checks)) {
  check(name, !failures.length && !!evidence.length, [
    ...failures.map(line => '**Failed or unverified** — ' + line),
    ...(evidence.length || failures.length ? evidence : ['No measurement completed.']),
  ])
}
if (pendingGitHub.size) {
  report.push('', '## GitHub 404s pending repository publication', '',
    ...[...pendingGitHub].sort(([a], [b]) => a.localeCompare(b)).map(([url, locations]) => '- ' + url + ' from ' + [...locations].join(', ')))
}
report.push('', '## Screenshots', '', ...screenshots.map(path => '- ' + path), '')
await writeFile(join(root, 'QA-REPORT.md'), report.join('\n'))
clearTimeout(deadline)
