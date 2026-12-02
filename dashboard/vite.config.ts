import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readdirSync, realpathSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// node_modules is a junction to the main checkout on this machine; without this
// allowance the dev server 403s @fontsource woff2 files served through it
const nodeModules = fileURLToPath(new URL('./node_modules/', import.meta.url))
let realNodeModules = nodeModules
try {
  realNodeModules = realpathSync(nodeModules)
} catch {
  /* junction missing: the dev server will surface it */
}

const projectRoot = fileURLToPath(new URL('./', import.meta.url))

export default defineConfig({
  server: {
    fs: {
      // project root: worktrees of this repo are not the implicit workspace
      // root, so without it the dev server 403s on the worktree's own files
      allow: [projectRoot, nodeModules, realNodeModules],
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
