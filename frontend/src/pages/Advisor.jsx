import { useCallback, useEffect, useRef, useState } from 'react'
import Face from '../components/Face.jsx'
import Architecture from '../components/Architecture.jsx'
import TracePanel, { intentName, modeName } from '../components/Trace.jsx'
import AnswerCards from '../components/AnswerCards.jsx'
import { Markdown } from '../lib/md.jsx'
import { ArrowUp, Close, External, Plus, Square } from '../components/Icons.jsx'
import { postJSON, resetChat, streamChat } from '../lib/api.js'
import { fmtMs, fmtPct } from '../lib/stats.js'
import vignette from '../assets/etch-card.svg'

// The advisor as a field notebook: each question is set as a headline that the system visibly reads (every word
// underlined by language, named crops and pests labelled), a four-step thread shows where the answer is, and the
// sources sit in the margin like a book's sidenotes. The full trace slides in on request.

const LANGS = [
  [null, 'Auto'],
  ['hi-Latn', 'Hinglish'],
  ['hi', 'हिंदी'],
  ['en', 'English'],
]

const SUGGEST = [
  ['Hinglish', 'mere gehu me yellow rust aa gaya hai, kaunsa spray karu?'],
  ['Hinglish', 'mere dhaan me bhura dhabba aa raha hai Karnal me'],
  ['Hindi', 'कपास में गुलाबी सुंडी का इलाज बताइए'],
  ['English', 'What is the MSP of paddy this kharif?'],
  ['Weather', 'Ludhiana mein kal barish hogi kya?'],
  ['Scheme', 'PM-KISAN kya hai'],
]

const STEPS = [
  ['Read', ['normalize', 'lid', 'translit', 'translate', 'safety']],
  ['Understand', ['nlu', 'state', 'route']],
  ['Retrieve', ['retrieval', 'compress', 'service']],
  ['Answer', ['generate', 'verify']],
]
const ENT = { CROP: 'crop', DISEASE: 'disease', PEST: 'pest', SYMPTOM: 'symptom', CHEMICAL: 'chemical', FERTILIZER: 'fertiliser', LOCATION: 'place', SCHEME: 'scheme', VARIETY: 'variety' }
const tagClass = (t) => ({ HI: 'hi', EN: 'en', NE: 'ne' })[t] || 'x'

let seq = 0
const uid = () => `m${Date.now().toString(36)}${(seq++).toString(36)}`

// A question rendered word by word: language underline from the LID tags (one per token, punctuation included),
// entity labels from the NLU (indexed by word, punctuation excluded).
function ReadText({ text, tokens, tags, entities }) {
  if (!tokens?.length) return <>{text}</>
  const label = {}
  for (const e of entities || []) {
    if (e.start == null) continue
    label[e.start] = ENT[e.type] || e.type.toLowerCase()
    for (let i = e.start; i < e.end; i++) label[`in${i}`] = true
  }
  let w = -1
  const out = []
  tokens.forEach((t, i) => {
    const gap = i > 0 && t.start > tokens[i - 1].end
    if (gap) out.push(' ')
    if (t.kind === 'punct') {
      out.push(<span key={i}>{t.text}</span>)
      return
    }
    w += 1
    // offsets index the normalised (lower-cased) text: show the user's own casing wherever the two line up
    const own = text && text.toLowerCase().slice(t.start, t.end) === t.text ? text.slice(t.start, t.end) : t.text
    out.push(
      <span key={i} className={`rw rw--${tagClass(tags?.[i])} ${label[`in${w}`] ? 'rw--ent' : ''}`} data-ent={label[w] || undefined} style={{ '--i': w }}>
        {own}
      </span>,
    )
  })
  return <>{out}</>
}

function Thread({ stages, answered, streaming }) {
  const done = STEPS.map(([, ks], i) => (i === 3 ? answered : ks.some((k) => stages[k])))
  const reached = done.lastIndexOf(true) + 1
  return (
    <ol className="thread" aria-label="Progress">
      {STEPS.map(([name], i) => (
        <li key={name} className={done[i] ? 'is-done' : streaming && i === reached ? 'is-now' : ''}>
          <i aria-hidden="true" />
          {name}
        </li>
      ))}
    </ol>
  )
}

function Turn({ m, q, onAsk, onTrace, isTraced }) {
  const [open, setOpen] = useState(null)
  const st = m.stages || {}
  const toks = st.normalize?.data?.tokens
  const tags = st.lid?.data?.tags
  const ents = st.nlu?.data?.entities
  const cits = m.citations || []
  const thinking = m.streaming && !m.text
  return (
    <article className="turn">
      <h2 className="turn-q">
        <ReadText text={q} tokens={toks} tags={tags} entities={ents} />
      </h2>
      <div className="turn-meta">
        <Thread stages={st} answered={!!m.answer} streaming={m.streaming} />
        {(m.answer?.intent || st.nlu?.data) && <span className="turn-intent">{intentName(m.answer?.intent || st.nlu.data.intent)}</span>}
      </div>
      <div className="turn-grid">
        <div className="turn-main">
          <div className="turn-who">
            <Face size={26} state={thinking ? 'thinking' : m.streaming ? 'speaking' : 'idle'} />
            <span>Advisor</span>
          </div>
          {thinking && (
            <p className="turn-thinking">
              {m.last === 'retrieval' || m.last === 'compress'
                ? 'Reading what the experts said'
                : m.last === 'generate'
                  ? 'Writing the answer'
                  : m.last
                    ? 'Understanding the question'
                    : 'Reading your question'}
              <span className="dots" aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
            </p>
          )}
          {m.text && <Markdown text={m.text} className="turn-answer" onCite={(n) => setOpen(open === n ? null : n)} />}
          {m.error && <p className="msg-error">{m.error}</p>}
          {!m.streaming && <AnswerCards cards={m.cards} />}
          {!m.streaming && m.followups?.length > 0 && (
            <div className="turn-follow">
              {m.followups.map((f) => (
                <button key={f} type="button" onClick={() => onAsk(f)}>
                  {f}
                </button>
              ))}
            </div>
          )}
          {!m.streaming && m.mode && (
            <p className="turn-foot">
              {modeName(m.mode)}
              {m.verify ? `, ${fmtPct(m.verify.faithfulness, 0)} supported by the sources` : ''}, {fmtMs(m.total_ms)}.{' '}
              <button type="button" className="linkish" onClick={onTrace} aria-pressed={isTraced}>
                See how it was made
              </button>
            </p>
          )}
        </div>
        {!m.streaming && cits.length > 0 && (
          <aside className="turn-notes" aria-label="Sources">
            <ol>
              {cits.map((c) => (
                <li key={c.ref} className={open === c.ref ? 'is-open' : ''}>
                  <button type="button" onClick={() => setOpen(open === c.ref ? null : c.ref)} aria-expanded={open === c.ref}>
                    <span className="note-n">{c.ref}</span>
                    <span className="note-src">
                      {c.source}
                      {c.year ? `, ${c.year}` : ''}
                    </span>
                    <span className="note-title">{c.title}</span>
                  </button>
                  {open === c.ref && (
                    <div className="note-body">
                      <p>{c.text}</p>
                      {c.url && (
                        <a href={c.url} target="_blank" rel="noreferrer">
                          Open the source <External />
                        </a>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ol>
          </aside>
        )}
      </div>
    </article>
  )
}

// Live reading under the composer: what the language and intent models make of the words as they are typed.
function useReading(text, enabled) {
  const [r, setR] = useState(null)
  useEffect(() => {
    const t = text.trim()
    if (!enabled || t.length < 3) {
      setR(null)
      return
    }
    let off = false
    const h = setTimeout(() => {
      postJSON('/api/analyze', { text: t })
        .then((d) => !off && setR({ ...d, text: t }))
        .catch(() => !off && setR(null))
    }, 380)
    return () => {
      off = true
      clearTimeout(h)
    }
  }, [text, enabled])
  return r
}

function Reading({ r }) {
  if (!r) return null
  const ents = (r.nlu?.entities || []).filter((e, i, a) => a.findIndex((x) => x.canonical === e.canonical) === i).slice(0, 3)
  return (
    <div className="reading" aria-live="polite">
      <span className="reading-k">Reading</span>
      <span className="reading-words">
        <ReadText text={r.text} tokens={r.tokens} tags={r.lid?.tags} entities={r.nlu?.entities} />
      </span>
      <span className="reading-what">
        {intentName(r.nlu?.intent)} {fmtPct(r.nlu?.confidence, 0)}
        {ents.map((e) => (
          <span key={e.canonical + e.type}>
            , {ENT[e.type] || e.type.toLowerCase()} {e.canonical}
          </span>
        ))}
      </span>
    </div>
  )
}

export default function Advisor({ params = {} }) {
  const [msgs, setMsgs] = useState([])
  const [input, setInput] = useState('')
  const [lang, setLang] = useState(null)
  const [busy, setBusy] = useState(false)
  const [traceId, setTraceId] = useState(null)
  const sid = useRef(null)
  const ctrl = useRef(null)
  const asked = useRef(false)
  const ta = useRef(null)
  const end = useRef(null)
  const reading = useReading(input, !busy)

  const send = useCallback(
    async (text) => {
      const message = (text ?? '').trim()
      if (!message || busy) return
      const aid = uid()
      setMsgs((ms) => [...ms, { id: aid, q: message, text: '', streaming: true, stages: {}, last: '' }])
      setInput('')
      setBusy(true)
      const c = new AbortController()
      ctrl.current = c
      const patch = (fn) => setMsgs((ms) => ms.map((m) => (m.id === aid ? fn(m) : m)))
      try {
        await streamChat(
          { message, sid: sid.current, lang },
          (ev) => {
            if (ev.type === 'session') sid.current = ev.sid
            else if (ev.type === 'stage') patch((m) => ({ ...m, stages: { ...m.stages, [ev.id]: ev }, last: ev.id }))
            else if (ev.type === 'token') patch((m) => ({ ...m, text: m.text + ev.text }))
            else if (ev.type === 'answer')
              patch((m) => ({
                ...m,
                text: ev.text,
                mode: ev.mode,
                citations: ev.citations,
                cards: ev.cards,
                followups: ev.followups,
                verify: ev.verify,
                total_ms: ev.total_ms,
                answer: ev,
                last: 'answer',
                streaming: false,
              }))
            else if (ev.type === 'error') patch((m) => ({ ...m, error: 'Something went wrong while answering. Please try again.', streaming: false }))
          },
          c.signal,
        )
      } catch {
        patch((m) => ({
          ...m,
          streaming: false,
          error: c.signal.aborted ? 'Stopped.' : 'Could not reach the advisor service. Check that the backend is running, then try again.',
        }))
      } finally {
        patch((m) => (m.streaming ? { ...m, streaming: false } : m))
        setBusy(false)
        ctrl.current = null
        requestAnimationFrame(() => ta.current?.focus())
      }
    },
    [busy, lang],
  )

  useEffect(() => {
    if (params.q && !asked.current) {
      asked.current = true
      send(params.q)
    }
  }, [params.q, send])

  // keep the newest turn in view while it streams
  const lastLen = msgs.length ? msgs[msgs.length - 1].text.length : 0
  useEffect(() => {
    if (!msgs.length) return
    const el = document.scrollingElement
    if (el.scrollHeight - el.scrollTop - el.clientHeight < 260 || lastLen === 0) end.current?.scrollIntoView({ block: 'end', behavior: 'smooth' })
  }, [msgs.length, lastLen])

  useEffect(() => {
    const el = ta.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`
  }, [input])

  useEffect(() => {
    if (!traceId) return
    const k = (e) => e.key === 'Escape' && setTraceId(null)
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [traceId])

  const reset = () => {
    ctrl.current?.abort()
    resetChat(sid.current)
    sid.current = null
    setMsgs([])
    setTraceId(null)
  }

  const traced = msgs.find((m) => m.id === traceId)
  const empty = !msgs.length

  return (
    <div className={`notebook ${empty ? 'is-empty' : ''}`}>
      {empty ? (
        <section className="nb-hello">
          <img className="nb-art" src={vignette} alt="" />
          <h1>Ask about your field, in your own words.</h1>
          <p className="nb-hi" lang="hi">
            अपने खेत के बारे में, अपनी भाषा में पूछिए
          </p>
        </section>
      ) : (
        <div className="nb-turns">
          {msgs.map((m) => (
            <Turn key={m.id} m={m} q={m.q} onAsk={send} onTrace={() => setTraceId(m.id)} isTraced={traceId === m.id} />
          ))}
          <div ref={end} className="nb-end" />
        </div>
      )}

      <div className="nb-dock">
        <form
          className="nb-composer"
          onSubmit={(e) => {
            e.preventDefault()
            send(input)
          }}
        >
          <label htmlFor="ask" className="sr-only">
            Your question
          </label>
          <textarea
            id="ask"
            ref={ta}
            rows={1}
            value={input}
            maxLength={1000}
            autoFocus
            placeholder={empty ? 'Type in Hindi, English or Hinglish' : 'Ask a follow-up'}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                send(input)
              }
            }}
          />
          {busy ? (
            <button type="button" className="nb-send nb-send--stop" onClick={() => ctrl.current?.abort()} aria-label="Stop answering">
              <Square />
            </button>
          ) : (
            <button type="submit" className="nb-send" disabled={!input.trim()} aria-label="Send question">
              <ArrowUp size={18} />
            </button>
          )}
        </form>
        <Reading r={input.trim() ? reading : null} />
        <div className="nb-tools">
          <div className="nb-lang" role="group" aria-label="Reply language">
            <span>Reply in</span>
            {LANGS.map(([k, l]) => (
              <button key={l} type="button" className={lang === k ? 'is-on' : ''} aria-pressed={lang === k} onClick={() => setLang(k)}>
                {l}
              </button>
            ))}
          </div>
          {!empty && (
            <button type="button" className="nb-new" onClick={reset}>
              <Plus /> New conversation
            </button>
          )}
        </div>
      </div>

      {empty && (
        <section className="nb-try" aria-label="Example questions">
          <p className="nb-try-h">Or begin with one of these</p>
          <ul>
            {SUGGEST.map(([k, t]) => (
              <li key={t}>
                <button type="button" onClick={() => send(t)}>
                  <span className="nb-try-q">{t}</span>
                  <span className="nb-try-k">{k}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className={`nb-drawer ${traced ? 'is-open' : ''}`} aria-hidden={!traced}>
        <button type="button" className="nb-scrim" tabIndex={-1} aria-label="Close" onClick={() => setTraceId(null)} />
        <aside className="nb-panel" aria-label="How the answer was made">
          <div className="trace-head">
            <h2>How this answer was made</h2>
            <button type="button" className="icon-btn" onClick={() => setTraceId(null)} aria-label="Close">
              <Close />
            </button>
          </div>
          {traced && (
            <>
              <p className="nb-panel-q">“{traced.q}”</p>
              <Architecture compact stages={traced.stages} running={traced.streaming} answered={!!traced.answer} last={traced.last} />
              <TracePanel stages={traced.stages} answer={traced.answer} running={traced.streaming} />
            </>
          )}
        </aside>
      </div>
    </div>
  )
}
