import { Link } from 'react-router-dom'
import { BloodGroup, ErrorBanner, PageHeader, Spinner, Stat, useApi } from '../components/ui'

export default function AdminOverview() {
  const dash = useApi('/dashboard')
  const stock = useApi('/stock')
  if (dash.loading || stock.loading) return <Spinner />
  if (dash.error) return <ErrorBanner message={dash.error} />
  const d = dash.data
  const max = Math.max(10, ...stock.data.map((s) => s.units))

  return (
    <>
      <PageHeader title="Overview" subtitle="Today at the blood bank."
        actions={<Link to="/admin/copilot" className="btn-primary">Run AI copilot</Link>} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Pending requests" value={d.requests.pending}
          hint={d.requests.emergencies ? `${d.requests.emergencies} emergency` : 'No emergencies'} tone={d.requests.emergencies ? 'red' : ''} />
        <Stat label="Pending donations" value={d.pending_donations} />
        <Stat label="Units in stock" value={d.units_in_stock} />
        <Stat label="Registered donors" value={d.donors} hint={`${d.patients} patients`} />
      </div>

      <section className="card mt-6">
        <h2 className="font-semibold">Stock by blood group</h2>
        <p className="text-sm text-stone-500">Red bars are below the low-stock threshold.</p>
        <ul className="mt-4 space-y-2.5">
          {stock.data.map((s) => (
            <li key={s.blood_group} className="flex items-center gap-3">
              <span className="w-12"><BloodGroup group={s.blood_group} /></span>
              <div className="h-3 flex-1 overflow-hidden rounded-full bg-stone-100" role="img"
                aria-label={`${s.blood_group}: ${s.units} units`}>
                <div className={`h-full rounded-full ${s.low ? 'bg-brand-600' : 'bg-stone-400'}`}
                  style={{ width: `${(s.units / max) * 100}%` }} />
              </div>
              <span className="w-16 text-right text-sm tabular-nums">{s.units} {s.units === 1 ? 'unit' : 'units'}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}
