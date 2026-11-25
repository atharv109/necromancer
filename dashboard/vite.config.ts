import { defineConfig, type Plugin, type ViteDevServer } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import fs from 'node:fs'

const projectRoot = path.dirname(fileURLToPath(import.meta.url))
const fixturesDir = path.join(projectRoot, 'fixtures')

const MIME: Record<string, string> = {
  '.json': 'application/json',
  '.jsonl': 'text/plain; charset=utf-8',
}

/**
 * Serves dashboard/fixtures/ at /fixtures/** in dev and copies it to
 * dist/fixtures/ on build, so `DATA_DIR = './fixtures'` (src/data.ts) works
 * unchanged in both. Switching to real runs later = edit data.ts only.
 */
function fixturesPlugin(): Plugin {
  return {
    name: 'necromancer-fixtures',
    configureServer(server: ViteDevServer) {
      server.middlewares.use('/fixtures', (req, res, next) => {
        const rel = decodeURIComponent((req.url ?? '/').split('?')[0])
        const full = path.resolve(fixturesDir, '.' + path.posix.normalize(rel))
        if (!full.startsWith(fixturesDir + path.sep) && full !== fixturesDir) {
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
      fs.cpSync(fixturesDir, path.join(projectRoot, 'dist', 'fixtures'), { recursive: true })
    },
  }
}

export default defineConfig({
  plugins: [react(), fixturesPlugin()],
})
