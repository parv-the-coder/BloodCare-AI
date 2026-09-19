import { useState } from 'react'
import { api } from '../api'
import {
  BloodGroup, Empty, ErrorBanner, Notice, PageHeader, Spinner, StatusBadge, UrgencyBadge, fmtDate, useApi,
} from '../components/ui'

export default function AdminRequests() {
  const [tab, setTab] = useState('pending')
  const list = useApi(`/requests${tab === 'pending' ? '?status=pending' : ''}`)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(null)

  const decide = async (r, action) => {
    setBusy(r.id)
    setError('')
    try {
      await api(`/requests/${r.id}/${action}`, { method: 'POST', body: {} })
      setNotice(`Request #${r.id} ${action}d.`)
      list.reload()
    } catch (e) {
      setError(`Request #${r.id}: ${e.message}`)
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <PageHeader title="Blood requests" subtitle="Approving deducts stock in a single locked transaction."
        actions={
          <div className="flex gap-1">
            {['pending', 'all'].map((t) => (
              <button key={t} onClick={() => setTab(t)} className={tab === t ? 'btn-primary' : 'btn-secondary'}>
                {t === 'pending' ? 'Pending' : 'All'}
              </button>
            ))}
          </div>
        } />
      <div className="mb-4 space-y-3"><ErrorBanner message={error} /><Notice message={notice} onClose={() => setNotice('')} /></div>
      {list.loading ? <Spinner /> : !list.data?.length ? <Empty>No requests here.</Empty> : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full">
            <thead className="border-b border-stone-200 bg-stone-50">
              <tr><th className="th">#</th><th className="th">Patient</th><th className="th">Group</th><th className="th">Units</th>
                <th className="th">Urgency</th><th className="th">Reason</th><th className="th">Created</th><th className="th">Status</th><th className="th" /></tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {list.data.map((r) => (
                <tr key={r.id}>
                  <td className="td text-stone-500">{r.id}</td>
                  <td className="td">{r.patient_name} <span className="text-stone-500">({r.patient_age})</span></td>
                  <td className="td"><BloodGroup group={r.blood_group} /></td>
                  <td className="td tabular-nums">{r.units}</td>
                  <td className="td"><UrgencyBadge urgency={r.urgency} /></td>
                  <td className="td max-w-xs text-stone-600">{r.reason}</td>
                  <td className="td whitespace-nowrap text-stone-500">{fmtDate(r.created_at)}</td>
                  <td className="td"><StatusBadge status={r.status} />{r.fulfilled_with && r.fulfilled_with !== r.blood_group &&
                    <span className="ml-1 text-xs text-stone-500">via {r.fulfilled_with}</span>}</td>
                  <td className="td whitespace-nowrap">
                    {r.status === 'pending' && (
                      <div className="flex gap-1">
                        <button className="btn-primary px-2.5 py-1" disabled={busy === r.id} onClick={() => decide(r, 'approve')}>Approve</button>
                        <button className="btn-secondary px-2.5 py-1" disabled={busy === r.id} onClick={() => decide(r, 'reject')}>Reject</button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
