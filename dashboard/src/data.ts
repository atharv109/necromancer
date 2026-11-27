/**
 * The single data switch. This module is the only place that knows where
 * run data lives. Real engine output: the runs/ dir at the worktree root
 * (runs/packages.json + runs/<run_id>/events.jsonl). The vite runs-plugin
 * serves ../runs at /runs/** in dev and copies the small event files into
 * dist/runs/ on build, so these paths work under `npm run dev` and
 * `npm run build`+preview. (The fetches do NOT repeat the runs/ segment —
 * DATA_DIR already points inside it.)
 */
export const DATA_DIR = '../runs'

import type { PackageInfo, RunEvent, VerdictEvent } from './types'

export async function loadPackages(): Promise<PackageInfo[]> {
  const res = await fetch(`${DATA_DIR}/packages.json`)
  if (!res.ok) throw new Error(`packages.json ${res.status}`)
  return res.json()
}

export async function loadRunEvents(runId: string): Promise<RunEvent[]> {
  const res = await fetch(`${DATA_DIR}/${runId}/events.jsonl`)
  if (!res.ok) throw new Error(
    res.status === 404
      ? `no events recorded for run ${runId}`
      : `events.jsonl for ${runId}: HTTP ${res.status}`,
  )
  const text = await res.text()
  return text
    .split(/\r?\n/)
    .filter((line) => line.trim().length > 0)
    .map((line) => JSON.parse(line) as RunEvent)
}

/** The test-modernizer diff the engine never persisted; null = not recorded. */
export async function loadModernizeDiff(runId: string): Promise<string | null> {
  const res = await fetch(`${DATA_DIR}/${runId}/modernize.diff`)
  if (!res.ok) return null
  return res.text()
}

/**
 * Join packages with the last `verdict` event of each package's latest run.
 * A missing events.jsonl degrades to null (the caller falls back to the
 * package's packages.json status) instead of failing the whole page.
 */
export async function loadVerdicts(pkgs: PackageInfo[]): Promise<(VerdictEvent | null)[]> {
  return Promise.all(
    pkgs.map((p) =>
      p.latest_run_id
        ? loadRunEvents(p.latest_run_id)
            .then((ev) => ev.filter((e): e is VerdictEvent => e.type === 'verdict').at(-1) ?? null)
            .catch(() => null)
        : Promise.resolve(null),
    ),
  )
}
