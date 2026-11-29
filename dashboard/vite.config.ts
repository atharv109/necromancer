import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

export default defineConfig({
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
