import { randomBytes } from 'node:crypto'
import { isIP } from 'node:net'
import { appendResponseHeader, defineEventHandler, getRequestHeader, readRawBody, sendStream, setResponseHeader, setResponseStatus } from 'h3'

type Rule = [RegExp, string[]]

const ALLOW: Rule[] = [
  [/^\/api\/health$/, ['GET']],
  [/^\/api\/auth\/(register|login|logout|logout-all|refresh|forgot|reset)$/, ['POST']],
  [/^\/api\/me$/, ['GET', 'DELETE']],
  [/^\/api\/me\/passport$/, ['GET']],
  [/^\/api\/me\/(password|username|unlocks|purchases|model)$/, ['POST']],
  [/^\/api\/models$/, ['GET']],
  [/^\/api\/leaderboard\/(mystery|kitchen|quiz)$/, ['GET']],
  [/^\/api\/games\/(mystery|kitchen|quiz)\/[A-Za-z0-9_-]+(\/[A-Za-z0-9_-]+){0,2}$/, ['GET', 'POST']],
]
const PASS_HEADERS = ['content-type', 'retry-after', 'cache-control', 'x-request-id']
const MAX_BODY = 16 * 1024

function ipInList(ip: string, list: string[]) {
  const clean = ip.replace(/^::ffff:/, '')
  return list.some((entry) => {
    if (!entry.includes('/')) return entry === clean
    const [base, bitsText] = entry.split('/')
    if (isIP(clean) !== 4 || isIP(base) !== 4) return false
    const bits = Number(bitsText)
    const toInt = (v: string) => v.split('.').reduce((acc, part) => (acc << 8) + Number(part), 0) >>> 0
    const mask = bits === 0 ? 0 : (~0 << (32 - bits)) >>> 0
    return (toInt(clean) & mask) === (toInt(base) & mask)
  })
}

function clientAddress(event: any, trusted: string[]) {
  const peer = String(event.node.req.socket?.remoteAddress || '').replace(/^::ffff:/, '')
  const forwarded = String(getRequestHeader(event, 'x-forwarded-for') || '')
  if (peer && ipInList(peer, trusted) && forwarded) {
    const hops = forwarded.split(',').map((h) => h.trim()).filter(Boolean)
    for (let i = hops.length - 1; i >= 0; i--) if (!ipInList(hops[i], trusted)) return hops[i]
  }
  return peer || 'unknown'
}

function error(event: any, status: number, code: string, message: string) {
  setResponseStatus(event, status)
  setResponseHeader(event, 'content-type', 'application/json')
  setResponseHeader(event, 'cache-control', 'no-store')
  return { error: { code, message } }
}

export default defineEventHandler(async (event) => {
  const config = useRuntimeConfig(event)
  const path = (event.path || '').split('?')[0]
  const method = (event.method || 'GET').toUpperCase()
  if ((event.path || '').includes('?')) return error(event, 400, 'no_query', 'Send data in the body, not the address.')
  const rule = ALLOW.find(([pattern]) => pattern.test(path))
  if (!rule) return error(event, 404, 'not_found', "That page doesn't exist.")
  if (!rule[1].includes(method)) return error(event, 405, 'not_allowed', 'That action is not allowed here.')

  const trusted = String(config.trustedProxies || '').split(',').map((s) => s.trim()).filter(Boolean)
  const peer = String(event.node.req.socket?.remoteAddress || '').replace(/^::ffff:/, '')
  const incomingProto = String(getRequestHeader(event, 'x-forwarded-proto') || '')
  const proto = ipInList(peer, trusted) && incomingProto ? incomingProto : ((event.node.req.socket as any)?.encrypted ? 'https' : 'http')
  const headers: Record<string, string> = {
    'x-request-id': 'req_' + randomBytes(6).toString('hex'),
    'x-forwarded-for': clientAddress(event, trusted),
    'x-forwarded-proto': proto,
  }
  const cookie = getRequestHeader(event, 'cookie')
  if (cookie) headers.cookie = cookie
  let body: Buffer | undefined
  if (method === 'POST' || method === 'DELETE') {
    const raw = await readRawBody(event, false)
    if (raw && raw.length > MAX_BODY) return error(event, 413, 'too_large', 'That request is too big.')
    body = raw ? Buffer.from(raw) : undefined
    headers['content-type'] = 'application/json'
  }

  let upstream: Response
  try {
    upstream = await fetch(String(config.gatewayUrl) + path, { method, headers, body, redirect: 'manual' })
  } catch {
    return error(event, 503, 'unavailable', 'Gigsy City is waking up. Please try again in a moment.')
  }
  setResponseStatus(event, upstream.status)
  for (const name of PASS_HEADERS) {
    const value = upstream.headers.get(name)
    if (value) setResponseHeader(event, name, value)
  }
  for (const value of upstream.headers.getSetCookie?.() || []) appendResponseHeader(event, 'set-cookie', value)
  if ((upstream.headers.get('content-type') || '').includes('ndjson') && upstream.body) {
    setResponseHeader(event, 'x-accel-buffering', 'no')
    return sendStream(event, upstream.body as any)
  }
  return Buffer.from(await upstream.arrayBuffer())
})
