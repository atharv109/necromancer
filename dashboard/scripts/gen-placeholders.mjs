// Generates placeholder WebP art for the 2.5D site (matches the spec sent to the painter).
// SVG -> playwright screenshot (alpha) -> ffmpeg webp. Run: node scripts/gen-placeholders.mjs [only-slot]
const ONLY = process.argv[2]
import { spawnSync } from 'node:child_process'
import { mkdirSync, writeFileSync, existsSync, readdirSync, rmSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = dirname(fileURLToPath(import.meta.url))
const WORK = join(ROOT, '..', '.tmp-placeholders')
const OUT = join(ROOT, '..', 'public', 'art')
const FF = 'ffmpeg'

mkdirSync(WORK, { recursive: true })
mkdirSync(OUT, { recursive: true })

// ---------- helpers ----------
const svgDoc = (w, h, body) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${body}</svg>`

function mulberry(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// deterministic stone layout shared by graves strips
function graveLayout(seedShift = 0) {
  const stones = []
  const rand = mulberry(77000 + seedShift)
  const W = 2880
  let x = 60
  while (x < W - 120) {
    const w = 90 + rand() * 120
    stones.push({ x, w, h: 190 + rand() * 160, tilt: (rand() - 0.5) * 8, kind: rand() > 0.6 ? 'cross' : (rand() > 0.5 ? 'round' : 'slab') })
    x += w + 120 + rand() * 220
  }
  return stones
}

function gravesSVG(stones, risen) {
  const H = 840
  let body = ''
  const ground = risen ? '#2a2438' : '#1c1728'
  // ground strip, bottom 30% (252px), tile-safe on horizontal axis (full-width rects)
  body += `<rect x="0" y="${H - 252}" width="2880" height="252" fill="${ground}"/>`
  body += `<rect x="0" y="${H - 252}" width="2880" height="18" fill="${risen ? '#4f4468' : '#2c2540'}" opacity="0.9"/>`
  for (const s of stones) {
    const baseY = H - 220
    const fill = risen ? '#7d6f95' : '#8d8ca6'
    const dark = risen ? '#55486e' : '#4c4863'
    let g = ''
    if (s.kind === 'cross') {
      g = `<rect x="${s.x + s.w * 0.42}" y="${baseY - s.h}" width="${s.w * 0.16}" height="${s.h}" fill="${fill}"/>
           <rect x="${s.x + s.w * 0.18}" y="${baseY - s.h * 0.72}" width="${s.w * 0.64}" height="${s.h * 0.16}" fill="${fill}"/>`
    } else if (s.kind === 'round') {
      g = `<rect x="${s.x}" y="${baseY - s.h}" width="${s.w}" height="${s.h}" rx="${s.w / 2}" fill="${fill}"/>`
    } else {
      g = `<path d="M${s.x} ${baseY} V${baseY - s.h + s.w / 2} L${s.x + s.w / 2} ${baseY - s.h} L${s.x + s.w} ${baseY - s.h + s.w / 2} V${baseY} Z" fill="${fill}"/>`
    }
    g += `<rect x="${s.x}" y="${baseY - 26}" width="${s.w}" height="26" fill="${dark}" transform="rotate(${s.tilt} ${s.x + s.w / 2} ${baseY - 13})"/>`
    if (risen) {
      g += `<ellipse cx="${s.x + s.w / 2}" cy="${baseY - s.h / 2}" rx="${s.w * 0.9}" ry="${s.h * 0.75}" fill="#e8a95c" opacity="0.18"/>
            <ellipse cx="${s.x + s.w / 2}" cy="${baseY + 30}" rx="${s.w * 0.7}" ry="26" fill="#f4c27a" opacity="0.25"/>`
    }
    body += g
  }
  return svgDoc(2880, H, body)
}

// gate frame 2880x1800 (hero layer). Opening clear rect: x1080 y180 w720 h1440
function gateFrameSVG() {
  const stone = '#6b6580', edge = '#3a3550', hi = '#8d8ca6'
  let body = ''
  const pillar = (x) => `
    <rect x="${x}" y="60" width="560" height="1740" fill="${stone}"/>
    <rect x="${x + 40}" y="60" width="90" height="1740" fill="${hi}" opacity="0.35"/>
    <rect x="${x + 470}" y="60" width="90" height="1740" fill="${edge}" opacity="0.6"/>
    <rect x="${x - 40}" y="60" width="640" height="120" fill="${hi}" opacity="0.5"/>`
  body += pillar(520)          // left pillar 520..1080
  body += pillar(1800)         // right pillar 1800..2360
  body += `<path d="M1080 180 L1080 520 Q1440 60 1800 520 L1800 180 Z" fill="${stone}"/>` // arch
  body += `<path d="M1130 340 Q1440 30 1750 340 L1750 240 Q1440 80 1130 240 Z" fill="${hi}" opacity="0.3"/>`
  body += `<rect x="520" y="0" width="1840" height="70" fill="${stone}"/>` // lintel bridge
  return svgDoc(2880, 1800, body)
}

// doors 360x1440 each
function doorSVG(hingeLeft) {
  let body = `<rect width="360" height="1440" fill="#312c44"/>`
  for (let i = 0; i < 5; i++)
    body += `<rect x="${20 + i * 70}" y="40" width="26" height="1360" fill="#181426"/>`
  for (let i = 0; i < 6; i++)
    body += `<rect x="12" y="${90 + i * 230}" width="336" height="22" rx="11" fill="#4c4863"/>`
  const cx = hingeLeft ? 330 : 30
  body += `<circle cx="${cx}" cy="720" r="34" fill="#181426"/><circle cx="${cx}" cy="720" r="20" fill="#6b6580"/>`
  return svgDoc(360, 1440, body)
}

// ghost 840x960, lantern centre (280,700); pose variants
function ghostSVG(pose) {
  const skin = '#d8e4e4', line = '#9db3b3'
  let body = ''
  const cx = 460
  if (pose === 'sit') {
    body = `<ellipse cx="${cx}" cy="620" rx="250" ry="230" fill="${skin}"/>
      <path d="M230 700 q-30 90 40 120 q40 14 60 -30" fill="${skin}"/>
      <path d="M690 700 q30 90 -40 120 q-40 14 -60 -30" fill="${skin}"/>
      <ellipse cx="${cx}" cy="870" rx="230" ry="55" fill="${skin}"/>
      <rect x="${cx - 110}" y="780" width="220" height="120" rx="14" fill="#6b6580"/>
      <rect x="${cx - 110}" y="780" width="220" height="16" fill="#e8a95c"/>`
  } else {
    body = `<path d="M${cx - 210} 900 V640 q0 -320 210 -320 q210 0 210 320 v260 q-45 20 -85 0 q-45 -22 -85 0 q-45 22 -85 0 q-45 -22 -85 0 q-42 20 -80 0 Z" fill="${skin}"/>`
  }
  if (pose === 'wave' || pose === 'point')
    body += `<circle cx="${cx - 70}" cy="520" r="17" fill="#1c1728"/><circle cx="${cx + 90}" cy="520" r="17" fill="#1c1728"/>`
  else
    body += `<path d="M${cx - 95} 530 q22 -26 48 0" stroke="#1c1728" stroke-width="10" fill="none"/><path d="M${cx + 55} 530 q22 -26 48 0" stroke="#1c1728" stroke-width="10" fill="none"/>`
  body += `<path d="M${cx - 30} 600 q30 26 60 0" stroke="${line}" stroke-width="9" fill="none"/>`
  if (pose === 'point') {
    // arm extended to the VIEWER'S left (towards x=0)
    body += `<path d="M${cx - 180} 640 Q${cx - 420} 560 ${cx - 560} 520" stroke="${skin}" stroke-width="74" stroke-linecap="round" fill="none"/>`
    body += `<rect x="660" y="640" width="90" height="130" rx="16" fill="#3a3550"/><circle cx="705" cy="705" r="36" fill="#e8a95c"/>`
  } else if (pose === 'wave') {
    body += `<path d="M${cx + 190} 620 Q${cx + 400} 480 ${cx + 430} 340" stroke="${skin}" stroke-width="74" stroke-linecap="round" fill="none"/>
      <circle cx="${cx + 440}" cy="320" r="52" fill="${skin}"/>
      <rect x="${cx - 330}" y="600" width="90" height="130" rx="16" fill="#3a3550"/><circle cx="${cx - 285}" cy="665" r="36" fill="#e8a95c"/>`
  } else {
    // ghost holding lantern: lantern centre fixed at (280,700)
    body += `<path d="M${cx - 190} 660 Q60 690 240 706" stroke="${skin}" stroke-width="74" stroke-linecap="round" fill="none"/>
      <rect x="230" y="635" width="100" height="130" rx="16" fill="#3a3550"/><circle cx="280" cy="700" r="36" fill="#e8a95c"/>`
  }
  return svgDoc(840, 960, body)
}

// crack 1200x600
function crackSVG() {
  let body = `<path d="M600 60 L560 180 L610 260 L540 380 L600 470 L560 560" stroke="#e8a95c" stroke-width="26" fill="none" stroke-linecap="round"/>
    <path d="M600 60 L640 200 L600 300 L700 420 L620 560" stroke="#f4c27a" stroke-width="14" fill="none"/>
    <path d="M610 260 L460 300 M560 180 L760 140 M600 470 L430 500 M700 420 L820 380" stroke="#e8a95c" stroke-width="10"/>
    <ellipse cx="600" cy="300" rx="340" ry="180" fill="#e8a95c" opacity="0.12"/>`
  return svgDoc(1200, 600, body)
}

// stone-gothic 1800x1200, clear x150 y120 w1500 h960
function stoneGothicSVG() {
  let body = `<rect x="0" y="0" width="1800" height="1200" rx="70" fill="#5a5570"/>
    <rect x="24" y="24" width="1752" height="1152" rx="56" fill="none" stroke="#8d8ca6" stroke-width="18" opacity="0.4"/>
    <path d="M60 60 h120 M60 60 v120 M1740 60 h-120 M1740 60 v120 M60 1140 h120 M60 1140 v-120 M1740 1140 h-120 M1740 1140 v-120" stroke="#8d8ca6" stroke-width="22" opacity="0.5"/>
    <ellipse cx="900" cy="600" rx="760" ry="470" fill="#221c33" opacity="0.18"/>`
  return svgDoc(1800, 1200, body)
}

// sky-dawn 2880x1800; bottom 600 low contrast
function skyDawnSVG() {
  let body = `<rect width="2880" height="1800" fill="#2c4560"/>
    <defs><linearGradient id="dawng" x1="0" y1="1800" x2="0" y2="0">
      <stop offset="0" stop-color="#d9a45c"/><stop offset="0.55" stop-color="#6d7f96"/><stop offset="1" stop-color="#3a3550"/>
    </linearGradient></defs>
    <rect width="2880" height="1800" fill="url(#dawng)"/>
    <circle cx="1500" cy="1350" r="210" fill="#f2b96a"/>
    <circle cx="1500" cy="1350" r="330" fill="#f2b96a" opacity="0.18"/>
    <path d="M0 1600 h2880 V1800 H0 Z" fill="#17132a" opacity="0.75"/>
    <path d="M0 1560 q300 -90 640 -40 t660 30 t780 -50 t800 40 V1800 H0 Z" fill="#12101f" opacity="0.8"/>`
  return svgDoc(2880, 1800, body)
}

// card-tombstone 1040x1280, clear x96 y320 w848 h880
function cardTombstoneSVG() {
  let body = `<path d="M60 1260 V420 q0 -360 460 -360 q460 0 460 360 V1260 Z" fill="#5a5570"/>
    <rect x="26" y="1250" width="988" height="30" fill="#2c2540"/>
    <path d="M40 470 q-20 -180 90 -280 q120 -110 330 -110 q210 0 330 110 q110 100 90 280 z" fill="#3f5a3a"/>
    <path d="M60 380 q80 -60 150 -10 q70 50 160 -10 q90 -55 180 0 q80 45 160 -5 q60 -35 90 20 l 0 60 q-180 50 -400 30 q-260 -20 -270 -30 Z" fill="#54744b"/>
    <ellipse cx="300" cy="240" rx="60" ry="24" fill="#6b8a5d" opacity="0.8"/>
    <ellipse cx="760" cy="200" rx="70" ry="26" fill="#6b8a5d" opacity="0.8"/>`
  return svgDoc(1040, 1280, body)
}

// plaque-crypt 1800x1120, clear x120 y140 w1560 h840
function plaqueSVG() {
  let body = `<rect x="0" y="0" width="1800" height="1120" rx="40" fill="#4a4560"/>
    <rect x="24" y="24" width="1752" height="1072" rx="30" fill="none" stroke="#8d8ca6" stroke-width="22" opacity="0.45"/>
    <rect x="60" y="60" width="1680" height="1000" rx="22" fill="none" stroke="#8d8ca6" stroke-width="10" opacity="0.3"/>
    ${[[130, 130], [1670, 130], [130, 990], [1670, 990]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="34" fill="#8d8ca6" opacity="0.55"/>`).join('')}`
  return svgDoc(1800, 1120, body)
}

// foreground branches 2880x1800 (corner frame)
function branchesSVG() {
  let body = `<path d="M0 0 q220 60 300 220 q60 120 -40 180 q-140 60 -260 -60 z" fill="#101018"/>
    <path d="M2880 0 q-260 40 -360 200 q-70 130 60 200 q150 70 300 -40 z" fill="#101018"/>
    <path d="M0 60 q160 40 240 160 M2880 40 q-170 30 -250 150" stroke="#101018" stroke-width="70" fill="none"/>
    <path d="M0 0 q400 -30 700 60 M2880 0 q-400 -30 -700 60" stroke="#101018" stroke-width="60" fill="none"/>`
  return svgDoc(2880, 1800, body)
}

const jobs = [
  { file: 'gate-frame.svg', body: () => gateFrameSVG(), w: 2880, h: 1800, out: 'gate-frame.webp' },
  { file: 'gate-door-left.svg', body: () => doorSVG(true), w: 360, h: 1440, out: 'gate-door-left.webp' },
  { file: 'gate-door-right.svg', body: () => doorSVG(false), w: 360, h: 1440, out: 'gate-door-right.webp' },
  { file: 'branches.svg', body: () => branchesSVG(), w: 2880, h: 1800, out: 'branches.webp' },
  { file: 'graves-dark-1.svg', body: () => gravesSVG(graveLayout(0), false), w: 2880, h: 840, out: 'graves-dark-1.webp' },
  { file: 'graves-dark-2.svg', body: () => gravesSVG(graveLayout(111), false), w: 2880, h: 840, out: 'graves-dark-2.webp' },
  { file: 'graves-risen.svg', body: () => gravesSVG(graveLayout(0), true), w: 2880, h: 840, out: 'graves-risen.webp' },
  { file: 'ghost.svg', body: () => ghostSVG('hold'), w: 840, h: 960, out: 'ghost.webp' },
  { file: 'ghost-point.svg', body: () => ghostSVG('point'), w: 840, h: 960, out: 'ghost-point.webp' },
  { file: 'ghost-sit.svg', body: () => ghostSVG('sit'), w: 840, h: 960, out: 'ghost-sit.webp' },
  { file: 'ghost-wave.svg', body: () => ghostSVG('wave'), w: 840, h: 960, out: 'ghost-wave.webp' },
  { file: 'crack.svg', body: () => crackSVG(), w: 1200, h: 600, out: 'crack.webp' },
  { file: 'stone-gothic.svg', body: () => stoneGothicSVG(), w: 1800, h: 1200, out: 'stone-gothic.webp' },
  { file: 'sky-dawn.svg', body: () => skyDawnSVG(), w: 2880, h: 1800, out: 'sky-dawn.webp' },
  { file: 'card-tombstone.svg', body: () => cardTombstoneSVG(), w: 1040, h: 1280, out: 'card-tombstone.webp' },
  { file: 'plaque-crypt.svg', body: () => plaqueSVG(), w: 1800, h: 1120, out: 'plaque-crypt.webp' },
]

const run = ONLY ? jobs.filter((j) => j.out === (ONLY.endsWith('.webp') ? ONLY : ONLY + '.webp')) : jobs
for (const j of run) writeFileSync(join(WORK, j.file), j.body())

// ---------- render ----------
function findChromium() {
  const base = join(process.env.LOCALAPPDATA ?? '', 'ms-playwright')
  if (!base || !existsSync(base)) return null
  for (const dir of readdirSync(base)) {
    if (!dir.startsWith('chromium-')) continue
    const exe = join(base, dir, 'chrome-win', 'chrome.exe')
    if (existsSync(exe)) return exe
  }
  return null
}

async function renderAll() {
  const { chromium } = await import('playwright')
  let browser
  try {
    browser = await chromium.launch()
  } catch {
    const exe = findChromium()
    if (!exe) throw new Error('no chromium found')
    browser = await chromium.launch({ executablePath: exe })
  }
  const page = await browser.newPage()
  for (const j of jobs) {
    const url = 'file:///' + join(WORK, j.file).replace(/\\/g, '/')
    await page.setViewportSize({ width: j.w, height: j.h })
    await page.goto(url)
    const png = join(WORK, j.file.replace('.svg', '.png'))
    await page.screenshot({ path: png, omitBackground: true })
    console.log('shot', j.out)
  }
  await browser.close()
}

await renderAll()

// ---------- convert ----------
for (const j of jobs) {
  const png = join(WORK, j.file.replace('.svg', '.png'))
  const webp = join(OUT, j.out)
  const res = spawnSync(FF, ['-y', '-i', png,
    '-c:v', 'libwebp', '-quality', '90', '-lossless', '1', webp], { stdio: 'pipe' })
  if (res.status !== 0) { console.error('ffmpeg failed for', j.out, res.stderr?.toString()); process.exit(1) }
  console.log('wrote', j.out)
}
rmSync(WORK, { recursive: true, force: true })
console.log('done')
