import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readdirSync, realpathSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// node_modules is a junction to the main checkout on this machine; without this
// allowance the dev server 403s @fontsource woff2 files served through it.
// The project root stays first: fs.allow REPLACES vite's default allow list,
// and without the root the server 403s index.html in every worktree (also the
// implicit workspace root issue t7r saw in worktrees of this repo).
const projectRoot = fileURLToPath(new URL('./', import.meta.url))
const nodeModules = fileURLToPath(new URL('./node_modules/', import.meta.url))
const kiroDocuments = ['specs', 'hooks', 'steering'].map((folder) =>
  fileURLToPath(new URL('../.kiro/' + folder + '/', import.meta.url)),
)
let realNodeModules = nodeModules
try {
  realNodeModules = realpathSync(nodeModules)
} catch {
  /* junction missing: the dev server will surface it */
}

export default defineConfig({
  server: {
    fs: {
      allow: [projectRoot, nodeModules, realNodeModules, ...kiroDocuments],
    },
  },
  plugins: [
    react(),
    {
      name: 'dashboard-data-file-limit',
      apply: 'build',
      buildStart() {
        const data = fileURLToPath(new URL('./public/data/', import.meta.url))
        const files = readdirSync(data, { recursive: true, withFileTypes: true })
          .filter((entry) => entry.isFile()).length
        if (files > 15000) this.error(`Dashboard data contains ${files} files (limit 15000)`)
      },
    },
  ],
})
