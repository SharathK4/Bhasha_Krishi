// Thin client for the FastAPI backend (backend/server.py).
const BASE = import.meta.env.VITE_API_BASE || ''

export async function getJSON(path, opts = {}) {
  const r = await fetch(BASE + path, opts)
  if (!r.ok) throw new Error(`${path} returned HTTP ${r.status}`)
  return r.json()
}

export function postJSON(path, body) {
  return getJSON(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
}

/**
 * POST /api/chat and call onEvent(event) for every server-sent event until the stream ends.
 * Events: session, stage (id, label, ms, data), token (text), answer (final text, cards, citations...), error.
 */
export async function streamChat(body, onEvent, signal) {
  const r = await fetch(BASE + '/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(body),
    signal,
  })
  if (!r.ok || !r.body) throw new Error(`The advisor service did not respond (HTTP ${r.status}).`)
  const reader = r.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    let cut
    while ((cut = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, cut)
      buf = buf.slice(cut + 2)
      let type = 'message'
      const data = []
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) type = line.slice(6).trim()
        else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''))
      }
      if (type === 'done') return
      if (!data.length) continue
      try {
        onEvent(JSON.parse(data.join('\n')))
      } catch (e) {
        console.warn('Skipped a malformed event', e)
      }
    }
  }
}

export function resetChat(sid) {
  return sid ? postJSON('/api/reset', { sid }).catch(() => null) : Promise.resolve(null)
}

export const sampleUrl = (file) => `${BASE}/samples/${file}`

export async function diagnoseImage(file) {
  const fd = new FormData()
  fd.append('file', file)
  const r = await fetch(BASE + '/api/diagnose', { method: 'POST', body: fd })
  let j = null
  try {
    j = await r.json()
  } catch {
    /* not JSON */
  }
  if (!r.ok) throw new Error(j?.detail || `Diagnosis failed (HTTP ${r.status}).`)
  return j
}

export const sleep = (ms) => new Promise((res) => setTimeout(res, ms))
