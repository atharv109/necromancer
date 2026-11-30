/**
 * What the necropolis world needs from the import, and a real-progress loader.
 * Every number the page shows comes through here; nothing is typed in.
 */
export type GraveTally = { alive: number; dead: number; risen: number }
export type NecroDistrict = GraveTally & { killer: string; label: string; saved: number }
export type DistrictsData = { total: number; districts: NecroDistrict[]; plain: GraveTally; tiers: Record<string, number> }
export type FeaturedRow = { name: string; tier: string; before?: number; after?: number }
export type VersioneerData = { rule: string; url?: string; rows: { name: string; before?: number; after?: number }[] }
export type NecroData = {
  total: number
  districts: NecroDistrict[]
  plain: GraveTally
  broughtBack: number
  versioneerCount: number
  ezodf: FeaturedRow | undefined
}

const FILES = ['index.json', 'districts.json', 'versioneer.json', 'featured.json'] as const

const fetchJson = async (path: string) => {
  const res = await fetch(`/data/${path}`)
  if (!res.ok) throw new Error(`/data/${path}: HTTP ${res.status}`)
  return res.json()
}

/**
 * Loads the four files the world is built from. onProgress runs per finished
 * file — the real fetch progress, no timer — and document.fonts.ready closes
 * the last step so the Fraktur district signs and titles are drawn loaded.
 */
export async function preloadNecro(onProgress: (fraction: number) => void): Promise<NecroData> {
  const results = await Promise.all(
    FILES.map(async (file, i) => {
      const value = await fetchJson(file)
      onProgress((i + 1) / FILES.length)
      return value
    }),
  )
  fontsClosed().then(onProgress, () => onProgress(1))
  const [indexData, districtsData, versioneerData, featuredData] = results as [
    { broughtBack?: Record<string, number> },
    DistrictsData,
    VersioneerData,
    FeaturedRow[],
  ]
  const broughtBack = Object.values(indexData.broughtBack ?? {}).reduce(
    (sum, count) => (typeof count === 'number' ? sum + count : sum),
    0,
  )
  const ezodf = featuredData.find((row) => row.name.toLowerCase().replace(/[^a-z0-9]+/g, '') === 'ezodf')
  return {
    total: districtsData.total,
    districts: districtsData.districts,
    plain: districtsData.plain,
    broughtBack,
    versioneerCount: versioneerData.rows.length,
    ezodf,
  }
}

async function fontsClosed(): Promise<number> {
  await document.fonts.ready
  return 1
}
