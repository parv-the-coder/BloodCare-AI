import { useState } from 'react'
import { api } from '../api'
import {
  Badge, BloodGroup, Empty, ErrorBanner, Notice, PageHeader, Spinner, StatusBadge, UrgencyBadge, fmtDate, useApi,
} from '../components/ui'

function ProposalCard({ p, onDone }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const r = p.request

  const review = async (decision) => {
    setBusy(true)
    setError('')
    try {
      await api(`/agent/proposals/${p.id}/${decision}`, { method: 'POST' })
      onDone(decision === 'accept'
        ? `Request #${r.id} ${p.action === 'approve' ? 'approved' : 'rejected'} as proposed.`
        : `Proposal for request #${r.id} dismissed.`)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="card">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={p.priority <= 1 ? 'red' : p.priority <= 2 ? 'amber' : 'gray'}>Priority {p.priority}</Badge>
        <span className="font-medium">Request #{r.id} · {r.patient_name}</span>
        <BloodGroup group={r.blood_group} /> <span className="text-sm text-stone-600">× {r.units}</span>
        <UrgencyBadge urgency={r.urgency} />
        <span className="ml-auto"><StatusBadge status={p.state} /></span>
      </div>
      <p className="mt-3 text-sm">
        <span className={`font-semibold ${p.action === 'approve' ? 'text-emerald-700' : 'text-rose-700'}`}>
          Proposes: {p.action}{p.use_group && p.use_group !== r.blood_group ? ` using ${p.use_group}` : ''}
        </span>
      </p>
      <p className="mt-1 text-sm text-stone-700">{p.rationale}</p>
      {(error || p.review_error) && <div className="mt-3"><ErrorBanner message={error || p.review_error} /></div>}
      {p.state === 'open' && (
        <div className="mt-4 flex gap-2">
          <button className="btn-primary" disabled={busy} onClick={() => review('accept')}>Accept</button>
          <button className="btn-secondary" disabled={busy} onClick={() => review('dismiss')}>Dismiss</button>
        </div>
      )}
    </li>
  )
}

function OutreachCard({ d, onDone }) {
  const [message, setMessage] = useState(d.message)
  const [busy, setBusy] = useState(false)
  const review = async (decision) => {
    setBusy(true)
    try {
      await api(`/agent/outreach/${d.id}/${decision}`, { method: 'POST', body: { message } })
      onDone(decision === 'approve' ? `Outreach to ${d.recipients.length} ${d.blood_group} donor(s) approved.` : 'Draft discarded.')
    } finally {
      setBusy(false)
    }
  }
  return (
    <li className="card">
      <div className="flex items-center gap-2">
        <BloodGroup group={d.blood_group} />
        <span className="text-sm text-stone-600">To: {d.recipients.map((x) => `${x.name}${x.city ? ` (${x.city})` : ''}`).join(', ')}</span>
        <span className="ml-auto"><StatusBadge status={d.state} /></span>
      </div>
      <textarea className="input mt-3 min-h-24" value={message} onChange={(e) => setMessage(e.target.value)}
        disabled={d.state !== 'draft'} aria-label="Outreach message" />
      {d.state === 'draft' && (
        <div className="mt-3 flex gap-2">
          <button className="btn-primary" disabled={busy} onClick={() => review('approve')}>Approve message</button>
          <button className="btn-secondary" disabled={busy} onClick={() => review('discard')}>Discard</button>
        </div>
      )}
    </li>
  )
}

function Trace({ steps }) {
  return (
    <ol className="space-y-2">
      {steps.map((s) => (
        <li key={s.index} className="rounded-lg border border-stone-200 bg-white">
          <details>
            <summary className="flex cursor-pointer items-center gap-2 px-3 py-2 text-sm">
              <span className="w-6 text-right text-xs tabular-nums text-stone-400">{s.index}</span>
              <Badge tone={{ tool_call: 'violet', tool_result: 'blue', thought: 'gray', error: 'red' }[s.type]}>
                {s.type.replace('_', ' ')}
              </Badge>
              <code className="text-xs">{s.tool_name}</code>
              {s.type === 'tool_result' && s.content?.error && <Badge tone="red">error returned to model</Badge>}
            </summary>
            <pre className="max-h-72 overflow-auto border-t border-stone-100 bg-stone-50 px-3 py-2 text-xs">
              {JSON.stringify(s.content, null, 2)}
            </pre>
          </details>
        </li>
      ))}
    </ol>
  )
}

export default function Copilot() {
  const health = useApi('/health')
  const open = useApi('/agent/proposals?state=open')
  const drafts = useApi('/agent/outreach?state=draft')
  const [goal, setGoal] = useState('')
  const [run, setRun] = useState(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const start = async () => {
    setRunning(true)
    setError('')
    setNotice('')
    try {
      const r = await api('/agent/runs', { method: 'POST', body: { goal } })
      setRun(r)
      if (r.state === 'failed') setError(`Agent run failed: ${r.error}`)
      open.reload()
      drafts.reload()
    } catch (e) {
      setError(e.message)
    } finally {
      setRunning(false)
    }
  }

  const done = (msg) => { setNotice(msg); open.reload(); drafts.reload() }
  const provider = health.data?.ai_provider

  return (
    <>
      <PageHeader title="AI Copilot"
        subtitle="An agent that triages pending requests against live stock and drafts donor outreach. It only proposes; you decide."
        actions={provider && (
          <Badge tone={provider === 'gemini' ? 'violet' : 'gray'}>
            Model: {provider === 'gemini' ? 'Gemini (function calling)' : 'scripted policy (no API key set)'}
          </Badge>
        )} />

      <div className="card">
        <label className="label" htmlFor="goal">Instruction (optional)</label>
        <div className="flex flex-col gap-3 sm:flex-row">
          <input id="goal" className="input" value={goal} onChange={(e) => setGoal(e.target.value)}
            placeholder="Triage all pending requests and prepare outreach for low-stock groups" />
          <button className="btn-primary shrink-0" onClick={start} disabled={running}>
            {running ? 'Agent working…' : 'Run copilot'}
          </button>
        </div>
        {running && <Spinner label="The agent is calling tools: reading stock, checking compatibility, writing proposals…" />}
      </div>

      <div className="mt-4 space-y-3">
        <ErrorBanner message={error} />
        <Notice message={notice} onClose={() => setNotice('')} />
      </div>

      {run?.final_answer && (
        <section className="card mt-6 border-violet-200 bg-violet-50/40">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-semibold">Agent summary</span>
            <StatusBadge status={run.state} />
            <span className="text-stone-500">
              {run.steps.filter((s) => s.type === 'tool_call').length} tool calls
              {run.input_tokens ? ` · ${run.input_tokens + run.output_tokens} tokens` : ''} · {fmtDate(run.finished_at)}
            </span>
          </div>
          <p className="mt-2 whitespace-pre-line text-sm text-stone-800">{run.final_answer}</p>
        </section>
      )}

      <div className="mt-8 grid gap-8 lg:grid-cols-5">
        <section className="lg:col-span-3">
          <h2 className="mb-3 text-lg font-semibold">Proposals awaiting your decision</h2>
          {open.loading ? <Spinner /> : open.data?.length ? (
            <ul className="space-y-3">{open.data.map((p) => <ProposalCard key={p.id} p={p} onDone={done} />)}</ul>
          ) : <Empty>No open proposals. Run the copilot to triage the queue.</Empty>}
        </section>
        <section className="lg:col-span-2">
          <h2 className="mb-3 text-lg font-semibold">Donor outreach drafts</h2>
          {drafts.loading ? <Spinner /> : drafts.data?.length ? (
            <ul className="space-y-3">{drafts.data.map((d) => <OutreachCard key={d.id} d={d} onDone={done} />)}</ul>
          ) : <Empty>No drafts. The agent writes these when a blood group runs low.</Empty>}
        </section>
      </div>

      {run?.steps?.length > 0 && (
        <details className="mt-10">
          <summary className="cursor-pointer text-lg font-semibold">
            Agent trace <span className="text-sm font-normal text-stone-500">({run.steps.length} steps)</span>
          </summary>
          <p className="mb-3 mt-1 text-sm text-stone-600">Every tool the agent called and exactly what it saw. Stored for audit.</p>
          <Trace steps={run.steps} />
        </details>
      )}
    </>
  )
}
