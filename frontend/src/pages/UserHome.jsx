import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import {
  BloodGroup, Empty, ErrorBanner, Notice, PageHeader, Spinner, StatusBadge, UrgencyBadge, fmtDay, useApi,
} from '../components/ui'

const GROUPS = ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+']

function EligibilityCard({ profile, onDonated }) {
  const e = profile.eligibility
  const [notes, setNotes] = useState('')
  const [units, setUnits] = useState(1)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const donate = async (ev) => {
    ev.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/donations', { method: 'POST', body: { units: Number(units), health_notes: notes } })
      setNotes('')
      onDonated('Donation submitted. The blood bank will review it.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2 className="font-semibold">Donate blood</h2>
      {e.eligible ? (
        <form onSubmit={donate} className="mt-3 space-y-3">
          <p className="text-sm text-emerald-700">You're eligible to donate today.</p>
          <ErrorBanner message={error} />
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="label" htmlFor="units">Units</label>
              <select id="units" className="input" value={units} onChange={(ev) => setUnits(ev.target.value)}>
                <option value="1">1</option><option value="2">2</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="label" htmlFor="notes">Recent illness or medication</label>
              <input id="notes" className="input" value={notes} onChange={(ev) => setNotes(ev.target.value)} placeholder="None" />
            </div>
          </div>
          <button className="btn-primary" disabled={busy}>Submit donation</button>
        </form>
      ) : (
        <div className="mt-3 space-y-1 text-sm">
          <p className="font-medium text-stone-800">Not eligible right now</p>
          {e.reasons.map((r) => <p key={r} className="text-stone-600">{r}</p>)}
          {e.next_eligible_date && <p className="text-stone-800">You can donate again from <b>{fmtDay(e.next_eligible_date)}</b>.</p>}
        </div>
      )}
    </section>
  )
}

function RequestForm({ profile, onCreated }) {
  const [f, setF] = useState({ patient_name: '', patient_age: '', blood_group: profile.blood_group, units: 1, urgency: 'routine', reason: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/requests', { method: 'POST', body: { ...f, units: Number(f.units), patient_age: Number(f.patient_age) } })
      setF({ ...f, patient_name: '', patient_age: '', reason: '' })
      onCreated('Blood request submitted.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="card space-y-3">
      <h2 className="font-semibold">Request blood</h2>
      <ErrorBanner message={error} />
      <div className="grid gap-3 sm:grid-cols-2">
        <div><label className="label" htmlFor="pn">Patient name</label><input id="pn" className="input" required value={f.patient_name} onChange={set('patient_name')} /></div>
        <div><label className="label" htmlFor="pa">Patient age</label><input id="pa" type="number" min="0" max="120" className="input" required value={f.patient_age} onChange={set('patient_age')} /></div>
        <div><label className="label" htmlFor="bg">Blood group</label>
          <select id="bg" className="input" value={f.blood_group} onChange={set('blood_group')}>{GROUPS.map((g) => <option key={g}>{g}</option>)}</select></div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label" htmlFor="u">Units</label><input id="u" type="number" min="1" max="10" className="input" value={f.units} onChange={set('units')} /></div>
          <div><label className="label" htmlFor="ur">Urgency</label>
            <select id="ur" className="input" value={f.urgency} onChange={set('urgency')}>
              <option value="routine">Routine</option><option value="urgent">Urgent</option><option value="emergency">Emergency</option>
            </select></div>
        </div>
      </div>
      <div><label className="label" htmlFor="rs">Reason</label><textarea id="rs" className="input min-h-20" required maxLength={500} value={f.reason} onChange={set('reason')} /></div>
      <button className="btn-primary" disabled={busy}>Submit request</button>
    </form>
  )
}

export default function UserHome() {
  const { user, reload } = useAuth()
  const requests = useApi('/requests')
  const donations = useApi(user.role === 'donor' ? '/donations' : '/health')
  const [notice, setNotice] = useState('')
  const p = user.profile
  if (!p) return <ErrorBanner message="Your account has no donor or patient profile." />

  const refresh = (msg) => { setNotice(msg); reload(); requests.reload(); donations.reload() }

  return (
    <>
      <PageHeader title={`Hello, ${user.first_name || user.username}`}
        subtitle={<span className="inline-flex items-center gap-2">{user.role === 'donor' ? 'Donor' : 'Patient'} · <BloodGroup group={p.blood_group} /> · age {p.age}</span>}
        actions={<Link to="/me/assistant" className="btn-secondary">Ask the AI assistant</Link>} />
      <div className="mb-4"><Notice message={notice} onClose={() => setNotice('')} /></div>

      <div className="grid gap-6 lg:grid-cols-2">
        {user.role === 'donor' && <EligibilityCard profile={p} onDonated={refresh} />}
        <RequestForm profile={p} onCreated={refresh} />
      </div>

      <section className="mt-8">
        <h2 className="mb-3 text-lg font-semibold">My blood requests</h2>
        {requests.loading ? <Spinner /> : !requests.data?.length ? <Empty>No requests yet.</Empty> : (
          <ul className="space-y-2">
            {requests.data.map((r) => (
              <li key={r.id} className="card flex flex-wrap items-center gap-3 py-3">
                <span className="text-sm text-stone-500">#{r.id}</span>
                <span className="font-medium">{r.patient_name}</span>
                <BloodGroup group={r.blood_group} /><span className="text-sm">× {r.units}</span>
                <UrgencyBadge urgency={r.urgency} />
                <span className="text-sm text-stone-500">{fmtDay(r.created_at)}</span>
                <span className="ml-auto"><StatusBadge status={r.status} /></span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {user.role === 'donor' && (
        <section className="mt-8">
          <h2 className="mb-3 text-lg font-semibold">My donations</h2>
          {donations.loading ? <Spinner /> : !donations.data?.length ? <Empty>No donations yet.</Empty> : (
            <ul className="space-y-2">
              {donations.data.map((d) => (
                <li key={d.id} className="card flex items-center gap-3 py-3">
                  <span className="text-sm text-stone-500">#{d.id}</span>
                  <span className="text-sm">{d.units} unit(s)</span>
                  <span className="text-sm text-stone-500">{fmtDay(d.created_at)}</span>
                  <span className="ml-auto"><StatusBadge status={d.status} /></span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </>
  )
}
