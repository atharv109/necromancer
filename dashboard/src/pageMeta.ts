// One table of per-page titles and descriptions, read by the app (tab title)
// and by functions/_middleware.ts (share previews: crawlers run no JS).
export type PageMeta = { title: string; description: string }

const SITE = 'Necromancer'
const TAGLINE = 'Brings abandoned Python packages back to life.'

const PAGES: Record<string, PageMeta> = {
  '/': { title: `${SITE} — the Python necropolis`, description: TAGLINE },
  '/ledger': {
    title: `The Register — ${SITE}`,
    description: 'Every package checked on Python 3.13: what broke, what killed it, and what was brought back.',
  },
  '/versioneer': {
    title: `The Crypt — ${SITE}`,
    description: 'One stale versioneer.py file broke a crypt full of packages. One rule raised them.',
  },
  '/kiro': {
    title: `The Grimoire — ${SITE}`,
    description: 'The Kiro specs, steering and hooks behind every rule that brings a package back.',
  },
}

// null: no such page (served with HTTP 404)
export function pageMeta(path: string): PageMeta | null {
  const p = path.length > 1 ? path.replace(/\/+$/, '') : path
  if (PAGES[p]) return PAGES[p]
  const pkg = p.match(/^\/pkg\/([^/]+)$/)
  if (pkg) {
    let name = pkg[1]
    try { name = decodeURIComponent(name) } catch { /* keep raw */ }
    return { title: `${name} — ${SITE}`, description: `The resurrection record for ${name} on Python 3.13.` }
  }
  return null
}

export const NOT_FOUND: PageMeta = { title: `Nothing is buried here — ${SITE}`, description: TAGLINE }
