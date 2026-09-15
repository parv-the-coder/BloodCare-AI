import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { ErrorBanner } from '../components/ui'

const DEMO = [
  ['admin_demo', 'Admin', 'AI copilot, approvals, stock'],
  ['diya', 'Donor', 'A− donor with a pending donation'],
  ['ananya', 'Patient', 'A+ patient with an open request'],
]

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const me = await login(form.username, form.password)
      navigate(me?.role === 'admin' ? '/admin' : '/me')
    } catch (err) {
      setError(err.status === 401 ? 'Wrong username or password.' : err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <section className="hidden flex-col justify-between bg-brand-800 p-12 text-white lg:flex">
        <div className="flex items-center gap-2 text-lg font-semibold">
          <img src="/favicon.svg" alt="" className="size-7 rounded bg-white p-0.5" /> BloodCare AI
        </div>
        <div>
          <h1 className="text-4xl font-semibold leading-tight">Blood bank operations, with an AI copilot that proposes and a human who decides.</h1>
          <p className="mt-4 max-w-md text-rose-100">
            The agent triages requests against live stock and compatibility rules, and drafts donor outreach.
            Nothing changes until an admin accepts it.
          </p>
        </div>
        <p className="text-sm text-rose-200">Django · React · PostgreSQL · Gemini function calling</p>
      </section>

      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <h2 className="text-2xl font-semibold">Sign in</h2>
          <p className="mt-1 text-sm text-stone-600">
            New donor or patient? <Link to="/register" className="font-medium text-brand-700 hover:underline">Create an account</Link>
          </p>
          <form onSubmit={submit} className="mt-6 space-y-4">
            <ErrorBanner message={error} />
            <div>
              <label className="label" htmlFor="username">Username</label>
              <input id="username" className="input" autoComplete="username" required value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </div>
            <div>
              <label className="label" htmlFor="password">Password</label>
              <input id="password" type="password" className="input" autoComplete="current-password" required
                value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <button className="btn-primary w-full" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
          </form>

          <div className="mt-8 rounded-lg border border-stone-200 bg-white p-4">
            <p className="text-sm font-medium">Demo accounts</p>
            <p className="mt-0.5 text-xs text-stone-500">Click to fill in; the password is the demo password.</p>
            <ul className="mt-3 space-y-1.5">
              {DEMO.map(([u, role, what]) => (
                <li key={u}>
                  <button type="button" onClick={() => setForm({ ...form, username: u })}
                    className="w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-stone-100">
                    <span className="font-medium">{u}</span> <span className="text-stone-500">· {role} · {what}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </div>
  )
}
