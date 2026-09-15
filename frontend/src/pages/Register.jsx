import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorBanner } from '../components/ui'

const GROUPS = ['O-', 'O+', 'A-', 'A+', 'B-', 'B+', 'AB-', 'AB+']

export default function Register() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    role: 'donor', username: '', password: '', first_name: '', last_name: '', email: '',
    blood_group: 'O+', date_of_birth: '', mobile: '', city: '', condition: '', doctor_name: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/auth/register', { method: 'POST', body: form, auth: false })
      await login(form.username, form.password)
      navigate('/me')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const field = (k, label, props = {}) => (
    <div>
      <label className="label" htmlFor={k}>{label}</label>
      <input id={k} className="input" value={form[k]} onChange={set(k)} {...props} />
    </div>
  )

  return (
    <div className="mx-auto max-w-2xl px-4 py-10">
      <Link to="/login" className="text-sm text-stone-600 hover:underline">← Back to sign in</Link>
      <h1 className="mt-3 text-2xl font-semibold">Create an account</h1>
      <form onSubmit={submit} className="card mt-6 space-y-5">
        <ErrorBanner message={error} />
        <fieldset>
          <legend className="label">I am a</legend>
          <div className="flex gap-2">
            {['donor', 'patient'].map((r) => (
              <button type="button" key={r} onClick={() => setForm({ ...form, role: r })}
                className={form.role === r ? 'btn-primary' : 'btn-secondary'}>{r === 'donor' ? 'Donor' : 'Patient'}</button>
            ))}
          </div>
        </fieldset>
        <div className="grid gap-4 sm:grid-cols-2">
          {field('first_name', 'First name', { required: true })}
          {field('last_name', 'Last name')}
          {field('username', 'Username', { required: true, autoComplete: 'username' })}
          {field('password', 'Password (8+ characters)', { type: 'password', required: true, minLength: 8, autoComplete: 'new-password' })}
          <div>
            <label className="label" htmlFor="blood_group">Blood group</label>
            <select id="blood_group" className="input" value={form.blood_group} onChange={set('blood_group')}>
              {GROUPS.map((g) => <option key={g}>{g}</option>)}
            </select>
          </div>
          {field('date_of_birth', 'Date of birth', { type: 'date', required: true })}
          {field('mobile', 'Mobile', { required: true, inputMode: 'tel', placeholder: '10-14 digits' })}
          {field('city', 'City')}
          {field('email', 'Email', { type: 'email' })}
          {form.role === 'patient' && field('condition', 'Condition')}
          {form.role === 'patient' && field('doctor_name', "Doctor's name")}
        </div>
        <button className="btn-primary" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
      </form>
    </div>
  )
}
