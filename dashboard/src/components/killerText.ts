/** Killer category → plain-English cause of death, shared by the landing and package pages. */
export const KILLER_TEXT: Record<string, string> = {
  'pkg_resources': 'it imported pkg_resources, which setuptools 82 removed',
  'distutils': 'it built on distutils, which Python 3.12 deleted',
  'imp': 'it called the imp module, which Python 3.12 removed',
  'configparser / versioneer.py': 'it relied on configparser spellings removed in Python 3.12, or carried a stale versioneer.py',
  'PEP 594 module': 'it imported a stdlib module struck by PEP 594, removed in Python 3.13',
  'undeclared dependency': 'a hard dependency it never declared was missing at runtime',
  'third-party change': 'a dependency changed its interface under it',
  'test-expectation drift': 'its tests hold onto Python 3.8 behaviours, and we never rewrite tests',
  'toolchain': 'our rig could not build or stage a run of it',
  'unknown': 'no record names its cause of death',
}

/** The first error line, trimmed for a certificate. */
export function firstErrorLine(error?: string): string | undefined {
  const line = (error ?? '').replace(/^\s*E\s+/, '').trim()
  if (!line) return undefined
  return line.length > 200 ? `${line.slice(0, 197)}…` : line
}

/** The plain-English cause of death for a killer id, or the raw id. */
export function killerText(killer?: string): string | undefined {
  if (!killer) return undefined
  return KILLER_TEXT[killer] ?? killer
}
