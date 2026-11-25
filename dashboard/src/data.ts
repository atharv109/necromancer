/**
 * The single data switch. This module is the only place that knows where
 * run data lives. Point it at the real engine output later:
 *   DATA_DIR = '../runs'
 */
export const DATA_DIR = './fixtures'

import type { PackageInfo, RunEvent } from './types'

export async function loadPackages(): Promise<PackageInfo[]> {
  const res = await fetch(`${DATA_DIR}/packages.json`)
  if (!res.ok) throw new Error(`packages.json ${res.status}`)
  return res.json()
}

export async function loadRunEvents(runId: string): Promise<RunEvent[]> {
  const res = await fetch(`${DATA_DIR}/runs/${runId}/events.jsonl`)
  if (!res.ok) throw new Error(`events.jsonl for ${runId}: HTTP ${res.status}`)
  const text = await res.text()
  return text
    .split(/\r?\n/)
    .filter((line) => line.trim().length > 0)
    .map((line) => JSON.parse(line) as RunEvent)
}
