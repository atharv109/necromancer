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

/** The engine-written runs/<run_id>/modernize.diff; null = not recorded. */
export async function loadModernizeDiff(runId: string): Promise<string | null> {
  const res = await fetch(`${DATA_DIR}/${runId}/modernize.diff`)
  if (!res.ok) return null
  return res.text()
}

/** runs/tiers.json: audited tiers by run id (probe/funnel/report.py via
 * engine/tiers.py), for runs written before the engine stamped verdict.tier. */
export async function loadAuditedTiers(): Promise<Record<string, string>> {
  try {
    const res = await fetch(`${DATA_DIR}/tiers.json`)
    return res.ok ? await res.json() : {}
  } catch {
    return {}
  }
}

/**
 * engine/tiers.py without its era check (the dashboard has no era rows; the
 * audited runs/tiers.json carries that). A brought-back tier needs at least
 * one applied rule (rule_applied, or r010's test_dependency) or test transform.
 */
export function tierOf(v: VerdictEvent, events: RunEvent[]): string {
  const applied =
    events.filter((e) => e.type === 'rule_applied' ||
      (e.type === 'test_dependency' && Boolean((e as { rule_id?: string }).rule_id))).length +
    (v.modernize_transforms?.length ?? 0)
  if (v.behavior_matched) return applied ? 'revived (behavior-matched)' : 'alive (behavior-verified)'
  const brought = v.status === 'revived' ||
    ((v.status === 'failed' || v.status === 'partial') && Boolean(v.restored_to_era))
  if (!brought) return v.status
  if (!applied) return 'alive (no rule applied)'
  if (v.status === 'revived') return v.tests_modernized ? 'revived (tests modernized)' : 'revived'
  return 'restored to era'
}

/**
 * Join packages with the last `verdict` event of each package's latest run,
 * with its `tier` filled in (engine-written, else audited, else tierOf).
 * A missing events.jsonl degrades to null (the caller falls back to the
 * package's packages.json status) instead of failing the whole page.
 */
export async function loadVerdicts(pkgs: PackageInfo[]): Promise<(VerdictEvent | null)[]> {
  const audited = await loadAuditedTiers()
  return Promise.all(
    pkgs.map((p) =>
      p.latest_run_id
        ? loadRunEvents(p.latest_run_id)
            .then((ev) => {
              const v = ev.filter((e): e is VerdictEvent => e.type === 'verdict').at(-1)
              if (!v) return null
              return { ...v, tier: v.tier ?? audited[p.latest_run_id as string] ?? tierOf(v, ev) }
            })
            .catch(() => null)
        : Promise.resolve(null),
    ),
  )
}
