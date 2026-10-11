import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Badge, ErrorBanner, PageHeader } from '../components/ui'

const SUGGESTIONS = {
  donor: ['When can I donate again?', 'Who can I donate to?', 'What is the status of my donations?'],
  patient: ['Is blood available for me?', 'Which blood groups can I receive?', 'What is the status of my request?'],
}

export default function Assistant() {
  const { user } = useAuth()
  const [messages, setMessages] = useState([
    { from: 'bot', text: `Hi ${user.first_name || ''}! I can check your eligibility, blood compatibility, availability and the status of your requests.` },
  ])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const end = useRef(null)
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])

  const ask = async (text) => {
    const q = text.trim()
    if (!q || busy) return
    setMessages((m) => [...m, { from: 'me', text: q }])
    setInput('')
    setBusy(true)
    setError('')
    try {
      const r = await api('/assistant/chat', { method: 'POST', body: { message: q } })
      setMessages((m) => [...m, { from: 'bot', text: r.answer, tools: r.tools_used }])
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHeader title="AI Assistant" subtitle="Answers come from your live account data. It can't change anything and doesn't give medical advice." />
      <div className="card flex h-[60vh] flex-col p-0">
        <div className="flex-1 space-y-3 overflow-y-auto p-5" aria-live="polite">
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.from === 'me' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm ${m.from === 'me' ? 'bg-brand-700 text-white' : 'bg-stone-100 text-stone-800'}`}>
                <p className="whitespace-pre-line">{m.text}</p>
                {m.tools?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">{m.tools.map((t, j) => <Badge key={j} tone="violet">{t}</Badge>)}</div>
                )}
              </div>
            </div>
          ))}
          {busy && <p className="text-sm text-stone-500">Checking…</p>}
          <div ref={end} />
        </div>
        <div className="border-t border-stone-200 p-4">
          <ErrorBanner message={error} />
          <div className="mb-3 flex flex-wrap gap-2">
            {(SUGGESTIONS[user.role] || []).map((s) => (
              <button key={s} className="rounded-full border border-stone-300 px-3 py-1 text-xs text-stone-700 hover:bg-stone-100"
                onClick={() => ask(s)} disabled={busy}>{s}</button>
            ))}
          </div>
          <form onSubmit={(e) => { e.preventDefault(); ask(input) }} className="flex gap-2">
            <input className="input" value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask a question…"
              maxLength={500} aria-label="Your question" />
            <button className="btn-primary" disabled={busy || !input.trim()}>Send</button>
          </form>
        </div>
      </div>
    </>
  )
}
