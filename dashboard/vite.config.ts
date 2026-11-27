import { defineConfig, type Plugin, type ViteDevServer } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import fs from 'node:fs'
import { computeModernizeDiff } from './scripts/modernize-diff.mjs'

const projectRoot = path.dirname(fileURLToPath(import.meta.url))
/** src/data.ts: DATA_DIR = '../runs' → the browser fetches /runs/**. */
const runsDir = path.join(projectRoot, '..', 'runs')
const modernizeCacheDir = path.join(projectRoot, 'data', 'modernize')

const MIME: Record<string, string> = {
  '.json': 'application/json',
  '.jsonl': 'text/plain; charset=utf-8',
  '.diff': 'text/plain; charset=utf-8',
}

/**
 * Serves the engine's real output at /runs/** in dev, and on build copies
 * packages.json + every run's events.jsonl + any reconstructable
 * modernize.diff into dist/runs/, so `DATA_DIR = '../runs'` (src/data.ts)
 * resolves the same way under `npm run dev` and `npm run preview`.
 *
 * (Previously a sibling plugin served dashboard/fixtures/** for the fixture
 * era; fixtures remain contract data validated by tests/test_contract.py and
 * are no longer fetched by the app.)
 *
 * Why this shape: the Vite dev server cannot serve files outside the project
 * root by default (server.fs.allow), and a static build has no filesystem at
 * all — copying the small runs/ event files into dist/ is the simplest way
 * to keep both modes working against real data without touching publicDir
 * or base. work/ trees (if present) are deliberately NOT copied.
 */
function runsPlugin(): Plugin {
  return {
    name: 'necromancer-runs',
    configureServer(server: ViteDevServer) {
      server.middlewares.use('/runs', (req, res, next) => {
        const rel = decodeURIComponent((req.url ?? '/').split('?')[0])
        // /runs/<run_id>/modernize.diff is reconstructed on demand
        const m = /^\/([^/]+)\/modernize\.diff$/.exec(rel)
        if (m) {
          const diff = computeModernizeDiff(runsDir, m[1], modernizeCacheDir)
          if (diff !== null) {
            res.setHeader('Content-Type', MIME['.diff'])
            res.end(diff)
            return
          }
        }
        const full = path.resolve(runsDir, '.' + path.posix.normalize(rel))
        if (!full.startsWith(runsDir + path.sep) && full !== runsDir) {
          next()
          return
        }
        fs.readFile(full, (err, data) => {
          if (err) {
            next()
            return
          }
          res.setHeader('Content-Type', MIME[path.extname(full)] ?? 'application/octet-stream')
          res.end(data)
        })
      })
    },
    closeBundle() {
      const out = path.join(projectRoot, 'dist', 'runs')
      fs.mkdirSync(out, { recursive: true })
      fs.copyFileSync(path.join(runsDir, 'packages.json'), path.join(out, 'packages.json'))
      for (const runId of fs.readdirSync(runsDir)) {
        const events = path.join(runsDir, runId, 'events.jsonl')
        try {
          fs.mkdirSync(path.join(out, runId), { recursive: true })
          fs.copyFileSync(events, path.join(out, runId, 'events.jsonl'))
        } catch {
          continue // not a run directory (packages.json copied above)
        }
        const diff = computeModernizeDiff(runsDir, runId, modernizeCacheDir)
        if (diff !== null) {
          fs.writeFileSync(path.join(out, runId, 'modernize.diff'), diff)
        }
      }
    },
  }
}

export default defineConfig({
  plugins: [react(), runsPlugin()],
})
