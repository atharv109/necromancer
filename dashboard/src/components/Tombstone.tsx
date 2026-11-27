import { Link } from 'react-router-dom'
import type { PackageInfo, PkgStatus } from '../types'
import { Padlock } from './Glyphs'

const STATUS_PLATE: Record<PkgStatus, string> = {
  dead: 'NO RITUAL YET',
  reviving: 'RITUAL IN PROGRESS',
  revived: 'REVIVED',
  failed: 'REVIVAL FAILED',
  blocked: 'RITUAL BLOCKED',
  already_works: 'NEVER DIED',
}

function Crack() {
  return (
    <svg className="stone-crack" viewBox="0 0 60 170" preserveAspectRatio="none" aria-hidden="true">
      <path
        d="M46 0 L38 26 L48 52 L36 84 L46 116 L38 148 L42 170"
        fill="none"
        stroke="var(--lost)"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export function Tombstone({ pkg }: { pkg: PackageInfo }) {
  const link = pkg.latest_run_id
    ? `/pkg/${pkg.name}?replay=${pkg.latest_run_id}&speed=2`
    : `/pkg/${pkg.name}`
  return (
    <Link
      className={`stone-wrap st-${pkg.status}`}
      to={link}
      aria-label={`${pkg.name} ${pkg.version}, status ${pkg.status}`}
    >
      <div className="stone">
        {pkg.status === 'blocked' ? <Padlock className="stone-lock" /> : null}
        {pkg.status === 'failed' ? <Crack /> : null}
        <div className="stone-name">{pkg.name}</div>
        <div className="stone-version">v{pkg.version}</div>
        <div className="stone-plate">{STATUS_PLATE[pkg.status]}</div>
      </div>
      <div className="mound" />
    </Link>
  )
}



