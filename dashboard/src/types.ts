export type PkgCategory = 'fixable' | 'env' | 'already_works' | 'no_tests'
export type PkgStatus = 'dead' | 'reviving' | 'revived' | 'failed' | 'blocked' | 'already_works'
export type VerdictStatus = 'revived' | 'partial' | 'failed' | 'blocked' | 'already_works'
export type ErrorKind = 'build' | 'import' | 'test'

export interface PackageInfo {
  name: string
  version: string
  category: PkgCategory
  status: PkgStatus
  latest_run_id: string | null
}

export interface Counts {
  passed: number
  failed: number
  errors: number
}

export type EventType =
  | 'run_started'
  | 'baseline'
  | 'error_found'
  | 'rule_applied'
  | 'tests_run'
  | 'verdict'
  | 'test_dependency'
  | 'behavior_call'

export interface RunStartedEvent extends RunEventEnvelope {
  type: 'run_started'
  version: string
  python: string
}

export interface BaselineEvent extends RunEventEnvelope {
  type: 'baseline'
  install_ok: boolean
  collected: number
  passed: number
  failed: number
  errors: number
  first_error: string
}

export interface ErrorFoundEvent extends RunEventEnvelope {
  type: 'error_found'
  kind: ErrorKind
  message: string
  file: string
  line: number
}

export interface RuleAppliedEvent extends RunEventEnvelope {
  type: 'rule_applied'
  rule_id: string
  title: string
  spec_path: string
  files: string[]
  diff: string
}

export interface TestsRunEvent extends RunEventEnvelope {
  type: 'tests_run'
  collected: number
  passed: number
  failed: number
  errors: number
  duration_s: number
  output_tail: string[]
}

export interface VerdictEvent extends RunEventEnvelope {
  type: 'verdict'
  status: VerdictStatus
  reason: string
  before: Counts
  after: Counts
  tests_modernized?: boolean
  modernize_transforms?: string[]
  /** c001: revived by behavioral equivalence (status stays 'revived') */
  behavior_matched?: boolean
  behavior_calls_kept?: number
  behavior_calls_matched?: number
  behavior_calls_dropped?: number
  behavior_first_mismatch?: { index: number; call: string; recorded: string; replayed: string }
  restored_to_era?: boolean
  /** engine/tiers.py report tier; absent on runs written before 2026-11-28 */
  tier?: string
}

/** c001: one kept public-API call, recorded on 3.8 and replayed on 3.13 */
export interface BehaviorCallEvent extends RunEventEnvelope {
  type: 'behavior_call'
  index: number
  call: string
  recorded: string
  replayed: string
  matched: boolean
}

/** r010: a distribution installed into the test environment only */
export interface TestDependencyEvent extends RunEventEnvelope {
  type: 'test_dependency'
  distribution: string
  module: string
  rule_id: string
  test_file?: string
}

/** r010: a distribution installed into the test environment only */
export interface TestDependencyEvent extends RunEventEnvelope {
  type: 'test_dependency'
  distribution: string
  module: string
  rule_id: string
  test_file?: string
}

export type RunEvent =
  | RunStartedEvent
  | BaselineEvent
  | ErrorFoundEvent
  | RuleAppliedEvent
  | TestsRunEvent
  | VerdictEvent
  | TestDependencyEvent
  | BehaviorCallEvent




export interface RunEventEnvelope {
  ts: string
  run_id: string
  seq: number
  pkg: string
  type: EventType
}


