import { useState } from 'react'
import { Badge, BloodGroup, Empty, PageHeader, Spinner, fmtDay, useApi } from '../components/ui'

export default function AdminPeople() {
  const [kind, setKind] = useState('donors')
  const list = useApi(`/people/${kind}`)
  return (
    <>
      <PageHeader title="Donors & patients"
        actions={
          <div className="flex gap-1">
            {['donors', 'patients'].map((k) => (
              <button key={k} onClick={() => setKind(k)} className={kind === k ? 'btn-primary' : 'btn-secondary'}>
                {k[0].toUpperCase() + k.slice(1)}
              </button>
            ))}
          </div>
        } />
      {list.loading ? <Spinner /> : !list.data?.length ? <Empty>Nobody registered yet.</Empty> : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full">
            <thead className="border-b border-stone-200 bg-stone-50">
              <tr><th className="th">Name</th><th className="th">Group</th><th className="th">Age</th><th className="th">City</th>
                <th className="th">Mobile</th>
                <th className="th">{kind === 'donors' ? 'Last donation' : 'Condition'}</th>
                {kind === 'donors' && <th className="th">Can donate</th>}</tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {list.data.map((p) => (
                <tr key={p.id}>
                  <td className="td font-medium">{p.name}</td>
                  <td className="td"><BloodGroup group={p.blood_group} /></td>
                  <td className="td tabular-nums">{p.age}</td>
                  <td className="td">{p.city || '—'}</td>
                  <td className="td tabular-nums text-stone-600">{p.mobile}</td>
                  <td className="td">{kind === 'donors' ? fmtDay(p.last_donation_date) : p.condition || '—'}</td>
                  {kind === 'donors' && <td className="td"><Badge tone={p.eligible ? 'green' : 'gray'}>{p.eligible ? 'yes' : 'not yet'}</Badge></td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
