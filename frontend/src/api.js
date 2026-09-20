// Small fetch wrapper: attaches the JWT, refreshes it once on 401, and turns
// DRF error bodies into readable messages.

const ACCESS = 'bc_access'
const REFRESH = 'bc_refresh'

export const tokens = {
  get access() { return localStorage.getItem(ACCESS) },
  get refresh() { return localStorage.getItem(REFRESH) },
  set({ access, refresh }) {
    if (access) localStorage.setItem(ACCESS, access)
    if (refresh) localStorage.setItem(REFRESH, refresh)
  },
  clear() { localStorage.removeItem(ACCESS); localStorage.removeItem(REFRESH) },
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message)
    this.status = status
    this.data = data
  }
}

function messageFrom(data, status) {
  if (!data) return `Request failed (${status})`
  if (typeof data === 'string') return data
  if (data.detail) return data.detail
  return Object.entries(data)
    .map(([field, errs]) => `${field === 'non_field_errors' ? '' : field + ': '}${[].concat(errs).join(' ')}`)
    .join(' · ')
}

let refreshing = null
async function refreshAccess() {
  if (!tokens.refresh) return false
  refreshing ??= fetch('/api/auth/token/refresh', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: tokens.refresh }),
  })
    .then(async (r) => (r.ok ? (tokens.set(await r.json()), true) : (tokens.clear(), false)))
    .finally(() => { refreshing = null })
  return refreshing
}

export async function api(path, { method = 'GET', body, auth = true, retry = true } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`
  const res = await fetch(`/api${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined })

  if (res.status === 401 && auth && retry && (await refreshAccess())) {
    return api(path, { method, body, auth, retry: false })
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(messageFrom(data, res.status), res.status, data)
  return data
}
