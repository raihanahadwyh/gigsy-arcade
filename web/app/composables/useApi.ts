export class ApiError extends Error {
  status: number
  code: string
  retryAfter: number | null
  constructor(status: number, code: string, message: string, retryAfter: number | null) {
    super(message)
    this.status = status
    this.code = code
    this.retryAfter = retryAfter
  }
}

let refreshing: Promise<boolean> | null = null

async function refreshSession(): Promise<boolean> {
  if (!refreshing) {
    refreshing = fetch('/api/auth/refresh', { method: 'POST', credentials: 'same-origin' })
      .then((r) => r.ok)
      .catch(() => false)
      .finally(() => setTimeout(() => { refreshing = null }, 0))
  }
  return refreshing
}

async function toError(res: Response): Promise<ApiError> {
  let data: any = null
  try { data = await res.json() } catch { /* not json */ }
  const retry = res.headers.get('retry-after')
  const message = data?.error?.message || (res.status >= 500 ? 'Something went wrong. Please try again.' : 'That did not work.')
  return new ApiError(res.status, data?.error?.code || 'error', message, retry ? Number(retry) : null)
}

async function send(path: string, method: string, body?: unknown, retry = true): Promise<Response> {
  const res = await fetch(path, {
    method,
    credentials: 'same-origin',
    headers: body !== undefined ? { 'content-type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (res.status === 401 && retry && !path.startsWith('/api/auth/')) {
    if (await refreshSession()) return send(path, method, body, false)
    const auth = useAuth()
    auth.user.value = null
    if (import.meta.client && !['/login', '/reset'].includes(useRoute().path)) navigateTo('/login')
  }
  return res
}

export async function api<T = any>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const res = await send(path, options.method || (options.body !== undefined ? 'POST' : 'GET'), options.body)
  if (!res.ok) throw await toError(res)
  return res.json() as Promise<T>
}

export async function apiStream(path: string, body: unknown, onEvent: (event: any) => void): Promise<void> {
  const res = await send(path, 'POST', body)
  if (!res.ok) throw await toError(res)
  if (!(res.headers.get('content-type') || '').includes('ndjson') || !res.body) {
    onEvent({ type: 'done', game: await res.json() })
    return
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let index
    while ((index = buffer.indexOf('\n')) >= 0) {
      const line = buffer.slice(0, index).trim()
      buffer = buffer.slice(index + 1)
      if (line) onEvent(JSON.parse(line))
    }
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer))
}

export function friendlyError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 429 && error.retryAfter) return `${error.message} Try again in ${error.retryAfter} seconds.`
    return error.message
  }
  return 'Gigsy City lost connection for a moment. Please try again.'
}
