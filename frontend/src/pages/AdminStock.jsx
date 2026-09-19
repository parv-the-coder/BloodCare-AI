import { useState } from 'react'
import { api } from '../api'
import { BloodGroup, ErrorBanner, Notice, PageHeader, Spinner, useApi } from '../components/ui'

function Row({ s, onSaved, onError }) {
  const [units, setUnits] = useState(s.units)
  const [busy, setBusy] = useState(false)
  const save = async () => {
    setBusy(true)
    try {
      await api(`/stock/${encodeURIComponent(s.blood_group)}`, { method: 'PUT', body: { units: Number(units) } })
      onSaved(`${s.blood_group} set to ${units} units.`)
    } catch (e) {
      onError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <tr>
      <td className="td"><BloodGroup group={s.blood_group} /></td>
      <td className="td tabular-nums">{s.units}{s.low && <span className="ml-2 text-xs font-medium text-brand-700">low</span>}</td>
      <td className="td">
        <div className="flex max-w-56 gap-2">
          <input type="number" min="0" className="input py-1" value={units} onChange={(e) => setUnits(e.target.value)}
            aria-label={`New units for ${s.blood_group}`} />
          <button className="btn-secondary py-1" disabled={busy || Number(units) === s.units} onClick={save}>Save</button>
        </div>
      </td>
    </tr>
  )
}

export default function AdminStock() {
  const stock = useApi('/stock')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  return (
    <>
      <PageHeader title="Stock" subtitle="Manual corrections after a physical count or expiry. Approvals update stock automatically." />
      <div className="mb-4 space-y-3"><ErrorBanner message={error} /><Notice message={notice} onClose={() => setNotice('')} /></div>
      {stock.loading ? <Spinner /> : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full">
            <thead className="border-b border-stone-200 bg-stone-50">
              <tr><th className="th">Group</th><th className="th">Units</th><th className="th">Adjust</th></tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {stock.data.map((s) => (
                <Row key={`${s.blood_group}-${s.units}`} s={s} onError={setError}
                  onSaved={(m) => { setNotice(m); setError(''); stock.reload() }} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
