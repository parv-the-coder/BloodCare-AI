import { useState } from 'react'
import { api } from '../api'
import { BloodGroup, Empty, ErrorBanner, Notice, PageHeader, Spinner, StatusBadge, fmtDate, useApi } from '../components/ui'

export default function AdminDonations() {
  const list = useApi('/donations')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const decide = async (d, action) => {
    setError('')
    try {
      await api(`/donations/${d.id}/${action}`, { method: 'POST', body: {} })
      setNotice(`Donation #${d.id} ${action}d${action === 'approve' ? `; ${d.units} unit(s) of ${d.blood_group} added to stock` : ''}.`)
      list.reload()
    } catch (e) {
      setError(`Donation #${d.id}: ${e.message}`)
    }
  }

  return (
    <>
      <PageHeader title="Donations" subtitle="Eligibility is re-checked at approval time." />
      <div className="mb-4 space-y-3"><ErrorBanner message={error} /><Notice message={notice} onClose={() => setNotice('')} /></div>
      {list.loading ? <Spinner /> : !list.data?.length ? <Empty>No donations yet.</Empty> : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full">
            <thead className="border-b border-stone-200 bg-stone-50">
              <tr><th className="th">#</th><th className="th">Donor</th><th className="th">Group</th><th className="th">Units</th>
                <th className="th">Health notes</th><th className="th">Submitted</th><th className="th">Status</th><th className="th" /></tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {list.data.map((d) => (
                <tr key={d.id}>
                  <td className="td text-stone-500">{d.id}</td>
                  <td className="td">{d.donor_name} <span className="text-stone-500">({d.donor_age})</span></td>
                  <td className="td"><BloodGroup group={d.blood_group} /></td>
                  <td className="td tabular-nums">{d.units}</td>
                  <td className="td text-stone-600">{d.health_notes || '—'}</td>
                  <td className="td whitespace-nowrap text-stone-500">{fmtDate(d.created_at)}</td>
                  <td className="td"><StatusBadge status={d.status} /></td>
                  <td className="td whitespace-nowrap">
                    {d.status === 'pending' && (
                      <div className="flex gap-1">
                        <button className="btn-primary px-2.5 py-1" onClick={() => decide(d, 'approve')}>Approve</button>
                        <button className="btn-secondary px-2.5 py-1" onClick={() => decide(d, 'reject')}>Reject</button>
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
