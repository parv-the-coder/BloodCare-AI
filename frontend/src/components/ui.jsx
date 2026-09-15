import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'

/** Load data from the API; returns { data, error, loading, reload }. */
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const reload = useCallback(async () => {
    setState((s) => ({ ...s, loading: true }))
    try {
      setState({ data: await api(path), error: null, loading: false })
    } catch (e) {
      setState({ data: null, error: e.message, loading: false })
    }
  }, [path])
  useEffect(() => { reload() }, [reload])
  return { ...state, reload }
}

const tones = {
  gray: 'bg-stone-100 text-stone-700 ring-stone-200',
  red: 'bg-rose-50 text-rose-700 ring-rose-200',
  amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  green: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  blue: 'bg-sky-50 text-sky-700 ring-sky-200',
  violet: 'bg-violet-50 text-violet-700 ring-violet-200',
}

export function Badge({ tone = 'gray', children }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${tones[tone]}`}>
      {children}
    </span>
  )
}

export function StatusBadge({ status }) {
  const tone = { pending: 'amber', approved: 'green', rejected: 'red', open: 'blue', accepted: 'green',
    dismissed: 'gray', stale: 'gray', draft: 'blue', discarded: 'gray', completed: 'green', failed: 'red',
    stopped: 'amber', running: 'blue' }[status] ?? 'gray'
  return <Badge tone={tone}>{status}</Badge>
}

export function UrgencyBadge({ urgency }) {
  return <Badge tone={{ emergency: 'red', urgent: 'amber', routine: 'gray' }[urgency]}>{urgency}</Badge>
}

export function BloodGroup({ group }) {
  return (
    <span className="inline-flex min-w-9 justify-center rounded-md bg-brand-50 px-1.5 py-0.5 text-xs font-bold text-brand-700 ring-1 ring-inset ring-brand-100">
      {group}
    </span>
  )
}

export function ErrorBanner({ message }) {
  if (!message) return null
  return <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{message}</div>
}

export function Notice({ message, onClose }) {
  if (!message) return null
  return (
    <div role="status" className="flex items-start justify-between gap-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
      <span>{message}</span>
      {onClose && <button onClick={onClose} className="text-emerald-700 hover:underline">Dismiss</button>}
    </div>
  )
}

export function Spinner({ label = 'Loading…' }) {
  return (
    <div className="flex items-center gap-2 py-6 text-sm text-stone-500">
      <span className="size-4 animate-spin rounded-full border-2 border-stone-300 border-t-brand-600" />
      {label}
    </div>
  )
}

export function Empty({ children }) {
  return <p className="rounded-lg border border-dashed border-stone-300 px-4 py-8 text-center text-sm text-stone-500">{children}</p>
}

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-stone-600">{subtitle}</p>}
      </div>
      {actions}
    </div>
  )
}

export function Stat({ label, value, hint, tone }) {
  return (
    <div className="card">
      <p className="text-sm text-stone-500">{label}</p>
      <p className={`mt-1 text-3xl font-semibold tabular-nums ${tone === 'red' ? 'text-brand-700' : ''}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-stone-500">{hint}</p>}
    </div>
  )
}

export const fmtDate = (v) => (v ? new Date(v).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '—')
export const fmtDay = (v) => (v ? new Date(v).toLocaleDateString(undefined, { dateStyle: 'medium' }) : '—')
