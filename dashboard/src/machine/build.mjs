import { writeFileSync } from 'node:fs'
import * as iso from './kit/iso-kit.mjs'
import * as audit from './kit/audit.mjs'

const width = 990
const height = 450
const P = iso.fitProjection([[0, 0, -8], [0, 108, -8], [400, 0, -8], [400, 108, -8], [0, 0, 70], [400, 0, 80]], width, height, { pad: 28, azimuth: 62, elevation: 32 })
const recorder = audit.recorder(P)
const parts = new Map()
function part(name, station, x, y, z, w, d, h, tone = 'mid', bevel = 0) {
  const plan = { x, y, w, d, r: 0 }
  const shape = recorder.solid(audit.box([x, y, z], [x+w, y+d, z+h], { name, ground: station === -1 }))
  recorder.put({ name, at: [x+w/2, y+d/2, z+h/2], shapes: [shape] })
  parts.set(name, { name, station, tone, paths: iso.slabOf(plan, z, h, P, 1, bevel) })
}

part('Cast steel bed', -1, 0, 0, -8, 400, 108, 8, 'lo', 1)
for (const edge of [12, 78]) {
  part('Transfer rail ' + edge, -1, 8, edge, 0, 384, 4, 3, 'mid')
}
for (let station = 0; station < 4; station++) {
  const x = station * 98 + 12
  const add = (name, dx, ...dims) => part(station + ':' + name, station, x + dx, ...dims)
  add('Mounting shoe', 0, 22, 0, 82, 50, 5, 'mid', .7)
  for (const vx of [4, 74]) {
    for (const vy of [25, 64]) add('Anchor ' + vx + ',' + vy, vx, vy, 5, 4, 4, 2, 'hi')
  }
  add('Chassis', 12, 30, 5, 58, 33, 13, 'hi', 1)
  for (let slot = 0; slot < 7; slot++) {
    add('Cooling fin ' + slot, 15 + slot * 7, 27, 8, 3, 3, 8, 'lo')
  }
  const cap = (name, dx, y, z, w, d, h) => add(name, dx, y, z, w, d, h, 'hi', .7)
  if (station === 0) {
    cap('Hopper floor', 16, 33, 18, 50, 27, 4)
    cap('Hopper back', 16, 33, 22, 50, 4, 19)
    cap('Hopper lip', 16, 56, 22, 50, 4, 9)
    for (const dx of [16, 62]) cap('Hopper side '+dx, dx, 37, 22, 4, 19, 15)
    for (let tray = 0; tray < 5; tray++) cap('Package '+tray, 22 + tray * 8, 42, 22, 6, 10, 4 + tray)
  } else if (station === 1) {
    cap('Test cabinet', 20, 32, 18, 43, 28, 31)
    cap('Control panel', 23, 60, 25, 36, 2, 17)
    for (let jack = 0; jack < 6; jack++) cap('Test jack '+jack, 24 + jack * 6, 62, 33, 3, 2, 3)
    cap('Heat sink', 25, 35, 49, 32, 20, 3)
    for (let fin = 0; fin < 5; fin++) cap('Heatsink blade '+fin, 27 + fin * 6, 36, 52, 2, 18, 4)
  } else if (station === 2) {
    for (const dx of [15, 61]) cap('Press column '+dx, dx, 34, 18, 6, 20, 45)
    cap('Press head', 15, 34, 63, 52, 20, 8)
    cap('Hydraulic ram', 35, 38, 44, 13, 12, 19)
    cap('Punch', 32, 36, 40, 19, 16, 4)
    cap('Press tool bed', 28, 35, 18, 26, 22, 5)
    for (let guide = 0; guide < 4; guide++) cap('Die guide '+guide, 30 + guide * 6, 37, 23, 3, 18, 3)
  } else {
    cap('Verification cabinet', 15, 32, 18, 53, 27, 28)
    cap('Console frame', 21, 59, 25, 39, 3, 16)
    cap('Console glass', 25, 62, 28, 31, 1, 10)
    for (let lamp = 0; lamp < 5; lamp++) cap('Indicator '+lamp, 20 + lamp * 9, 39, 46, 4, 5, 3)
    cap('Beacon mount', 49, 46, 46, 12, 11, 4)
    cap('Beacon lens', 51, 48, 50, 8, 7, 9)
  }
}

audit.settle(recorder, P)
audit.auditOrExit(recorder, P)
const sorted = recorder.items.sort((a,b) => a.key - b.key).map((item) => parts.get(item.name))
writeFileSync(new URL('./art.ts', import.meta.url), 'export default ' + JSON.stringify({ width, height, parts: sorted }) + '\n')
console.log('Machine parts: ' + parts.size)
