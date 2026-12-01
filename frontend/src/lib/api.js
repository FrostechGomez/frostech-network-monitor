import { reactive } from 'vue'

export const session = reactive({ user: null, csrf: null, checked: false, setupRequired: false })

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : JSON.stringify(detail))
    this.status = status
    this.detail = detail
  }
}

let onUnauthorized = () => {}
export function setUnauthorizedHandler(fn) { onUnauthorized = fn }

export async function api(path, { method = 'GET', body, query, raw = false } = {}) {
  let url = '/api' + path
  if (query) {
    const qs = new URLSearchParams()
    for (const [k, v] of Object.entries(query)) if (v !== undefined && v !== null && v !== '') qs.set(k, v)
    const s = qs.toString()
    if (s) url += '?' + s
  }
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (method !== 'GET' && session.csrf) headers['X-CSRF-Token'] = session.csrf
  let res
  try {
    res = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined, credentials: 'same-origin' })
  } catch (e) {
    throw new ApiError(0, 'network_error')
  }
  if (raw && res.ok) return res
  let data = null
  try { data = await res.json() } catch { /* empty */ }
  if (!res.ok) {
    if (res.status === 401 && path !== '/auth/login' && path !== '/auth/me') {
      session.user = null
      onUnauthorized()
    }
    throw new ApiError(res.status, data?.detail ?? res.statusText)
  }
  return data
}

export async function bootstrap() {
  const h = await api('/health')
  session.setupRequired = h.setup_required
  if (!h.setup_required) {
    try {
      const me = await api('/auth/me')
      session.user = me.username
      session.csrf = me.csrf_token
    } catch { session.user = null }
  }
  session.checked = true
}
