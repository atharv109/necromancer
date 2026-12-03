// Processes art-src PNGs (magenta-keyed) into public/art WebPs for the 2.5D site.
// Writes src/home25d/geometry.ts with the measured gate opening (doors must match it).
// Run from dashboard/: node scripts/process-art.mjs
import { spawnSync } from 'node:child_process'
import { mkdirSync, writeFileSync, rmSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'

const ROOT = dirname(fileURLToPath(import.meta.url))
const SRC = join(ROOT, '..', '..', 'art-src')
const OUT = join(ROOT, '..', 'public', 'art')
const WORK = join(ROOT, '..', '.tmp-art')
const FF = 'ffmpeg'

// Key only; magenta spill is neutralized in JS below. The old despill=type=blue
// was built for blue-screen spill: it crushed GREEN, which turned the grey stone
// purple everywhere instead of killing the magenta fringe.
const KEY = 'colorkey=0xFF00FF:0.30:0.12'

mkdirSync(OUT, { recursive: true })
mkdirSync(WORK, { recursive: true })

function ff(args, input) {
  const res = input
    ? spawnSync(FF, ['-hide_banner', '-loglevel', 'error', ...args], { maxBuffer: 1 << 28, input })
    : spawnSync(FF, ['-hide_banner', '-loglevel', 'error', ...args], { maxBuffer: 1 << 28 })
  if (res.status !== 0) throw new Error(`ffmpeg failed: ${args.join(' ')}\n${res.stderr?.toString()}`)
  return res.stdout
}

function probeDims(input) {
  const res = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v',
    '-show_entries', 'stream=width,height', '-of', 'csv=p=0', input], { encoding: 'utf8' })
  if (res.status !== 0) throw new Error(`ffprobe failed: ${input}\n${res.stderr}`)
  const [w, h] = res.stdout.trim().split(',').map(Number)
  return { w, h }
}

// Magenta spill goes NEUTRAL, not purple: where min(r,b) exceeds green (the
// signature of magenta contamination), r and b come down to green. Cool-grey
// stone, blue-grey iron, warm lantern highlights and green ivy are untouched.
function despillMag(buf) {
  for (let i = 0; i < buf.length; i += 4) {
    const g = buf[i + 1]
    const m = Math.min(buf[i], buf[i + 2]) - g
    if (m > 0) {
      buf[i] = buf[i] - m
      buf[i + 2] = buf[i + 2] - m
    }
  }
  return buf
}

function keySource(file, slot) {
  const { w, h } = probeDims(src(file))
  const keyed = despillMag(rawRGBA(src(file), KEY))
  ff(['-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', `${w}x${h}`, '-i', 'pipe:0',
    join(WORK, slot + '-keyed.png')], keyed)
}

function rawRGBA(input, filter = 'null') {
  return ff(['-y', '-i', input, '-vf', filter, '-f', 'rawvideo', '-pix_fmt', 'rgba', 'pipe:1'])
}

function encodeWebP(input, filter, out, { lossy = false, q = 90 } = {}) {
  ff(['-y', '-i', input, '-vf', filter, '-c:v', 'libwebp',
    '-quality', String(q), ...(lossy ? [] : ['-lossless', '1']),
    '-pix_fmt', 'bgra', out])
}

// Derive phone layers from the already keyed and despilled desktop art.
if (process.argv[2] === '--mobile') {
  const output = resolve(OUT, 'mobile')
  mkdirSync(output, { recursive: true })
  const widthCaps = {
    'ghost-wave': 220, 'ghost-point': 220, 'ghost-sit': 220,
    'gate-door-left': 320, 'gate-door-right': 320,
    'rune-ring': 540, 'wax-seal': 540, crack: 720,
  }
  for (const name of ['sky-hero', 'sky-dawn', 'silhouettes', 'gate-frame',
    'gate-door-left', 'gate-door-right', 'graves-dark-1', 'graves-risen',
    'stone-gothic', 'rune-ring', 'plaque-crypt', 'wax-seal', 'crack',
    'ghost-wave', 'ghost-point', 'ghost-sit']) {
    encodeWebP(join(OUT, `${name}.webp`), `scale='min(${widthCaps[name] ?? 1080},iw)':-1:flags=lanczos`,
      join(output, `${name}.webp`), { lossy: true, q: 72 })
  }
  // Portrait cover scales these strips by height. Bake the world ground's
  // 0% / 30% / 84% / 100% mask into their alpha before WebKit composites them.
  for (const name of ['graves-dark-1', 'graves-risen']) {
    const feather = "format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*min(1,min(Y/(0.30*(H-1)),(H-1-Y)/(0.16*(H-1))))'"
    encodeWebP(join(output, `${name}.webp`), feather, join(output, `${name}-feathered.webp`), { lossy: true, q: 72 })
  }
  // AVIF for the layers the phone hero waits on (about half the WebP bytes)
  for (const name of ['sky-hero', 'gate-frame', 'gate-door-left', 'gate-door-right']) {
    const alpha = name !== 'sky-hero'
    const scale = `scale='min(${widthCaps[name] ?? 1080},iw)':-2:flags=lanczos`
    ff(['-y', '-i', join(OUT, `${name}.webp`), ...(alpha
      ? ['-filter_complex', `[0]${scale},format=yuva444p,split[a][b];[a]format=yuv420p[c];[b]alphaextract[al]`, '-map', '[c]', '-map', '[al]']
      : ['-vf', `${scale},format=yuv420p`]),
      '-c:v', 'libaom-av1', '-still-picture', '1', '-crf', '40', '-cpu-used', '4', join(output, `${name}.avif`)])
  }
  process.exit(0)
}

const src = (name) => join(SRC, name + '.png')

// ---------- 1. key every magenta-bg source to a transparent RGBA png ----------
const keyMap = {
  'Closed Victorian Wrought-Iron Gates': 'gates',
  'Victorian Gothic Cemetery Entrance': 'entrance',
  'Six Headstones Above Dark Grass': 'graves-dark-1',
  'Five Victorian Headstones on Magenta': 'graves-dark-2',
  'Verdigris halos around six headstones': 'graves-risen',
  'Golden starburst cracks on magenta': 'crack',
  'Curious Ghost with Warm Lantern': 'ghost',
  'Cheerful ghost waving with lantern': 'ghost-wave',
  'Lantern-Lit Ghost Reading a Spellbook': 'ghost-sit',
  'Friendly Ghost with Warm Lantern': 'ghost-point',
  'Moss-crowned blank Victorian tombstone': 'card-tombstone',
  'Blank Victorian Gothic Memorial Tablet': 'stone-gothic',
  'Aged Victorian Gothic Crypt Plaque': 'plaque-crypt',
}
for (const [file, slot] of Object.entries(keyMap)) {
  if (!existsSync(src(file))) throw new Error('missing source: ' + file)
  keySource(file, slot)
}
// dawn sky is opaque: no key, scale to 2880x1800
encodeWebP(src('Ruined Chapel in Dawn Mist'),
  'scale=2880:1800:force_original_aspect_ratio=increase:flags=lanczos,crop=2880:1800',
  join(OUT, 'sky-dawn.webp'), { lossy: true, q: 84 })

// ---------- 2. measure the entrance's central opening via alpha scan ----------
const dim = { w: 1586, h: 992 }
{
  const buf = rawRGBA(join(WORK, 'entrance-keyed.png'))
  const { w, h } = dim
  const alphaAt = (x, y) => buf[(y * w + x) * 4 + 3]
  const cx = Math.round(w / 2)
  let apex = h - 1
  for (let y = h - 1; y >= 0; y--) {
    if (alphaAt(cx, y) > 40) { apex = y + 1; break } // first stone above the hole
  }
  const rowY = Math.round((apex + h - 1) * 0.6)
  let x0 = cx, x1 = cx
  while (x0 > 0 && alphaAt(x0 - 1, rowY) <= 40) x0--
  while (x1 < w - 1 && alphaAt(x1 + 1, rowY) <= 40) x1++
  // hole bottom on the center column (where stone/grass takes over again)
  let y = apex
  while (y < h - 1 && alphaAt(cx, y + 1) <= 40) y++
  globalThis.M = { w, h, apex, x0, x1, openingBottom: y }
  console.log('source hole: x0=%d x1=%d apex=%d bottom=%d (img %dx%d)', x0, x1, apex, y, w, h)
}
const m = globalThis.M

// ---------- 3. canvas placement ----------
// Aspect mismatch between the entrance's hole (38% x 76% of a 1.6:1 image) and the door
// pair art (1:2.004) is split EVENLY: doors stretched k, entrance squeezed 1/k (k = sqrt(r)).
const CANVAS = { w: 2880, h: 1800 }
const scaleH = CANVAS.h / m.h
const holeWc = (m.x1 - m.x0) * scaleH          // hole width at natural entrance scale
const doorMarginC = 110                        // door top hides this far above the apex (canvas px)
const doorHc = Math.round(m.openingBottom * scaleH - (m.apex * scaleH - doorMarginC))
const doorPairNc = doorHc * (887 / 1774)       // natural pair width at that height
const r = holeWc / doorPairNc
const k = Math.sqrt(r)
const doorW = Math.round((doorPairNc * k) / 2 + 24) // each leaf + tuck behind the pillar edge
const doorPlacement = { w: doorW, h: doorHc }
const sx = (doorPairNc * k) / holeWc           // entrance horizontal squeeze (= 1/k)
const entrW = Math.round(m.w * scaleH * sx)
const entrX = Math.round((CANVAS.w - entrW) / 2)
const OPEN = {
  x0: Math.round(entrX + (m.x0 / m.w) * entrW),
  x1: Math.round(entrX + (m.x1 / m.w) * entrW),
  apexY: Math.round(m.apex * scaleH),
  bottomY: Math.round(m.openingBottom * scaleH),
}
console.log('r=%s k=%s sx=%s', r.toFixed(3), k.toFixed(3), sx.toFixed(3))
console.log('canvas OPEN:', JSON.stringify(OPEN), 'doors:', doorW, 'x', doorHc)

encodeWebP(join(WORK, 'entrance-keyed.png'),
  `scale=${Math.round(entrW)}:${CANVAS.h},pad=${CANVAS.w}:${CANVAS.h}:${Math.round(entrX)}:0:color=0x00000000`,
  join(OUT, 'gate-frame.webp'), { lossy: true, q: 88 })

// ---------- 4. doors: split the gates image at its centre seam (min alpha column) ----------
let seamX
{
  const buf = rawRGBA(join(WORK, 'gates-keyed.png'))
  const gw = 887, gh = 1774
  let best = Infinity
  for (let x = Math.round(gw / 2) - 40; x < Math.round(gw / 2) + 40; x++) {
    let col = 0
    for (let y = 0; y < gh; y++) col += buf[((y * gw) + Math.round(x)) * 4 + 3]
    if (col < best) { best = col; seamX = Math.round(x) }
  }
}
console.log('seam at x=', seamX)
ff(['-y', '-i', join(WORK, 'gates-keyed.png'),
  '-vf', `crop=${seamX}:1774:0:0,scale=${doorPlacement.w}:${doorPlacement.h}:flags=lanczos`,
  join(WORK, 'gate-door-left.png')])
ff(['-y', '-i', join(WORK, 'gates-keyed.png'),
  '-vf', `crop=${887 - seamX}:1774:${seamX}:0,scale=${doorPlacement.w}:${doorPlacement.h}:flags=lanczos`,
  join(WORK, 'gate-door-right.png')])
encodeWebP(join(WORK, 'gate-door-left.png'), 'null', join(OUT, 'gate-door-left.webp'), { lossy: true, q: 92 })
encodeWebP(join(WORK, 'gate-door-right.png'), 'null', join(OUT, 'gate-door-right.webp'), { lossy: true, q: 92 })

// ---------- 5. everything else: fit to spec sizes ----------
const fits = [
  ['graves-dark-1', 2880, 840, 'cover-bottom'],
  ['graves-dark-2', 2880, 840, 'cover-bottom'],
  ['graves-risen', 2880, 840, 'cover-bottom'],
  ['crack', 1200, 600, 'contain'],
  ['ghost', 840, 960, 'contain-bottom'],
  ['ghost-point', 840, 960, 'contain-bottom'],
  ['ghost-sit', 840, 960, 'contain-bottom'],
  ['ghost-wave', 840, 960, 'contain-bottom'],
  ['card-tombstone', 1040, 1280, 'contain'],
  ['stone-gothic', 1800, 1200, 'contain'],
  ['plaque-crypt', 1800, 1120, 'contain'],
]
for (const [slot, W, H, mode] of fits) {
  const vf = mode.startsWith('cover')
    ? `scale=${W}:${H}:force_original_aspect_ratio=increase:flags=lanczos,crop=${W}:${H}`
    : `scale=${W}:${H}:force_original_aspect_ratio=decrease:flags=lanczos,pad=${W}:${H}:(ow-iw)/2:${mode.endsWith('bottom') ? 'oh-ih' : '(oh-ih)/2'}:color=0x00000000`
  encodeWebP(join(WORK, slot + '-keyed.png'), vf, join(OUT, slot + '.webp'), { lossy: true, q: 92 })
}

// ---------- 6. geometry.ts for the React side ----------
const pct = (v, of) => Math.round((v / of) * 10000) / 100
writeFileSync(join(ROOT, '..', 'src', 'home25d', 'geometry.ts'), `// GENERATED by scripts/process-art.mjs — measured gate opening on the 2880x1800 hero canvas.
export const GATE = {
  open: { left: ${pct(OPEN.x0, CANVAS.w)}, right: ${pct(OPEN.x1, CANVAS.w)}, apexY: ${pct(OPEN.apexY, CANVAS.h)}, bottomY: ${pct(OPEN.bottomY, CANVAS.h)} },
  door: {
    widthPct: ${pct(doorPlacement.w, CANVAS.w)},
    heightPct: ${pct(doorPlacement.h, CANVAS.h)},
    bottomPct: ${pct(CANVAS.h - OPEN.bottomY, CANVAS.h)},
  },
}
`)

rmSync(WORK, { recursive: true, force: true })
console.log('done: art processed, geometry.ts written')
