export const SEVERITY_STYLES = {
  LOW: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  MEDIUM: 'bg-amber-50 text-amber-700 border-amber-200',
  HIGH: 'bg-orange-50 text-orange-700 border-orange-200',
  CRITICAL: 'bg-red-50 text-red-700 border-red-200',
}

export const STATUS_STYLES = {
  SUBMITTED: 'bg-slate-100 text-slate-700 border-slate-200',
  AI_ANALYZED: 'bg-sky-50 text-sky-700 border-sky-200',
  UNDER_REVIEW: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  VERIFIED: 'bg-teal-50 text-teal-700 border-teal-200',
  ASSIGNED: 'bg-cyan-50 text-cyan-800 border-cyan-200',
  IN_PROGRESS: 'bg-amber-50 text-amber-800 border-amber-200',
  RESOLVED: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  CLOSED: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  REJECTED: 'bg-rose-50 text-rose-700 border-rose-200',
  REOPENED: 'bg-purple-50 text-purple-700 border-purple-200',
}

export function SeverityBadge({ severity }) {
  const cls = SEVERITY_STYLES[severity] || SEVERITY_STYLES.MEDIUM
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
      {severity}
    </span>
  )
}

export function StatusBadge({ status }) {
  const cls = STATUS_STYLES[status] || STATUS_STYLES.SUBMITTED
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
      {status?.replaceAll('_', ' ')}
    </span>
  )
}

export function formatCategory(slug) {
  return (slug || '').replaceAll('_', ' ').replace(/\b\w/g, (l) => l.toUpperCase())
}
