// Upload the ghost knowledge base to Vectorize. Only after the secret scan has cleared.
// 1. npm run build
// 2. npx wrangler pages dev dist --port 4306 --ai AI --kv GHOST_KV --binding GHOST_LOCAL_KB=1
// 3. node scripts/upload-ghost-kb.mjs --scan-clear
// Upsert only adds and replaces: ids of chunks that have since changed stay in the index,
// where the Function ignores them (they take up result slots). Recreate the index to clear them.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

if (!process.argv.includes('--scan-clear')) {
  console.error('Refusing to upload: pass --scan-clear only after the secret scan is clear.')
  process.exit(1)
}
const base = process.env.GHOST_URL ?? 'http://127.0.0.1:4306'
const { version } = JSON.parse(readFileSync(new URL('../functions/api/kb/core.json', import.meta.url), 'utf8'))
const response = await fetch(`${base}/api/ask`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ export_vectors: true }),
})
if (!response.ok) throw new Error(`Local dev server answered ${response.status}`)
const exported = await response.json()
if (exported.version !== version) throw new Error('Dev server is serving a different knowledge base; rebuild and restart it.')

const file = join(mkdtempSync(join(tmpdir(), 'ghost-kb-')), 'vectors.ndjson')
writeFileSync(file, exported.vectors.map((vector) => JSON.stringify(vector)).join('\n') + '\n')
execFileSync('npx', ['wrangler', 'vectorize', 'upsert', 'necro-ghost', '--file', `"${file}"`], { stdio: 'inherit', shell: true })
console.log(`Uploaded ${exported.vectors.length} vectors (knowledge base ${version}).`)
