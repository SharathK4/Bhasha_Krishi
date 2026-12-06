import { intentName, LANG } from './Trace.jsx'
import { fmtInt, fmtMs, fmtPct } from '../lib/stats.js'

// The pipeline at a glance: one question passing through four stations, each showing what it did to that question.
// Everything shown comes from the stage events of a real run (live, or the recorded one).

const STATIONS = [
  { key: 'read', title: 'Read', what: 'Every word is tagged Hindi or English, then brought into one script.', stages: ['normalize', 'lid', 'translit', 'translate', 'safety'] },
  { key: 'understand', title: 'Understand', what: 'What is being asked, and about which crop, pest or place.', stages: ['nlu', 'state', 'route'] },
  { key: 'retrieve', title: 'Retrieve', what: 'Expert answers are searched by keyword and by meaning, then reranked.', stages: ['retrieval', 'compress', 'service'] },
  { key: 'answer', title: 'Answer', what: 'Written only from those passages, every sentence checked and cited.', stages: ['generate', 'verify'] },
]

const tagClass = (t) => ({ HI: 'hi', EN: 'en', NE: 'ne' })[t] || 'x'
const ENT = { CROP: 'crop', DISEASE: 'disease', PEST: 'pest', SYMPTOM: 'symptom', CHEMICAL: 'chemical', FERTILIZER: 'fertiliser', LOCATION: 'place', SCHEME: 'scheme', VARIETY: 'variety' }

function stationMs(st, stages) {
  return st.stages.reduce((a, k) => a + (stages[k]?.ms || 0), 0)
}

function Read({ stages }) {
  // LID tags cover every token, punctuation included: pair them up before dropping punctuation
  const allTags = stages.lid?.data?.tags || []
  const pairs0 = (stages.normalize?.data?.tokens || []).map((t, i) => [t, allTags[i]]).filter(([t]) => t.kind !== 'punct')
  const toks = pairs0.map(([t]) => t)
  const tags = pairs0.map(([, g]) => g)
  const lid = stages.lid?.data
  const pairs = stages.translit?.data?.pairs || []
  const tr = stages.translate?.data
  return (
    <>
      <p className="words">
        {toks.slice(0, 16).map((t, i) => (
          <span key={i} className={`w w--${tagClass(tags[i])}`}>
            {t.text}
          </span>
        ))}
      </p>
      <p className="legend">
        <span className="legend-i legend-i--hi">Hindi</span>
        <span className="legend-i legend-i--en">English</span>
        <span className="legend-i legend-i--x">other</span>
      </p>
      {pairs.length > 0 && (
        <p className="spec-note">
          <span lang="hi">{pairs[0][0]}</span> becomes <i>{pairs[0][1]}</i>
        </p>
      )}
      {tr?.ok && (
        <p className="spec-note">
          Translated from {LANG[tr.from] || tr.from}: “{tr.text}”
        </p>
      )}
      {lid && (
        <p className="spec-foot">
          Code-mixing index {Math.round(lid.cmi)} of 100
          {lid.style === 'hinglish' ? ', Hinglish' : lid.lang ? `, ${LANG[lid.lang] || lid.lang}` : ''}
        </p>
      )}
    </>
  )
}

function Understand({ stages }) {
  const d = stages.nlu?.data
  if (!d) return null
  const ents = (d.entities || []).filter((e, i, a) => a.findIndex((x) => x.canonical === e.canonical && x.type === e.type) === i).slice(0, 4)
  const carried = stages.state?.data?.carried || []
  return (
    <>
      <p className="intent">
        {intentName(d.intent)}
        <span className="intent-p">{fmtPct(d.confidence, 0)}</span>
      </p>
      <span className="intent-bar" aria-hidden="true">
        <i style={{ width: `${Math.round((d.confidence || 0) * 100)}%` }} />
      </span>
      <dl className="ents2">
        {ents.map((e, i) => (
          <div key={i}>
            <dt>{ENT[e.type] || e.type.toLowerCase()}</dt>
            <dd>
              {e.canonical || e.text}
              {e.canonical && e.canonical.toLowerCase() !== e.text.toLowerCase() && <span className="ents2-said">said “{e.text}”</span>}
            </dd>
          </div>
        ))}
        {!ents.length && <p className="spec-note">No crop, pest or place named.</p>}
      </dl>
      {carried.length > 0 && <p className="spec-foot">Remembered from earlier: {carried.join(', ')}</p>}
    </>
  )
}

function Retrieve({ stages, passages }) {
  const s = stages.service
  if (s && !stages.retrieval)
    return (
      <>
        <p className="intent">{s.label}</p>
        <p className="spec-note">Answered from live, official data rather than the call archive.</p>
      </>
    )
  const d = stages.retrieval?.data
  if (!d) return null
  const kept = stages.compress?.data?.contexts?.length
  const rows = [
    [passages, 'passages in the library'],
    [d.n_bm25 + d.n_dense, 'found by keyword or meaning'],
    [d.n_reranked, 'reranked by a cross-encoder'],
    [kept, 'kept as evidence'],
  ].filter(([v]) => v != null && !Number.isNaN(v))
  const top = Math.log10((rows[0]?.[0] || 10) + 1)
  const hit = (stages.compress?.data?.contexts || [])[0] || (d.hits || [])[0]
  return (
    <>
      <ol className="funnel2">
        {rows.map(([v, l]) => (
          <li key={l}>
            <span className="funnel2-bar" style={{ '--w': `${Math.max(4, (Math.log10(v + 1) / top) * 100)}%` }} />
            <span className="funnel2-n num">{fmtInt(v)}</span>
            <span className="funnel2-l">{l}</span>
          </li>
        ))}
      </ol>
      {hit && (
        <p className="spec-foot">
          Best match: “{(hit.title || '').slice(0, 64)}
          {(hit.title || '').length > 64 ? '…' : ''}”, {hit.source}
          {hit.year ? ` ${hit.year}` : ''}
        </p>
      )}
    </>
  )
}

function Answer({ stages, answer, draft }) {
  const text = answer?.text || draft
  if (!text) return null
  const lines = text
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.startsWith('- '))
    .slice(0, 2)
  const show = lines.length ? lines : [text.split('\n').find((l) => l.trim()) || '']
  const v = stages.verify?.data
  return (
    <>
      <ul className="answer-lines">
        {show.map((l, i) => {
          const refs = [...l.matchAll(/\[(\d+)\]/g)].map((m) => m[1])
          return (
            <li key={i}>
              {l.replace(/^- /, '').replace(/\s*\[\d+\]/g, '')}
              {refs.map((r) => (
                <span key={r} className="cite cite--static">
                  {r}
                </span>
              ))}
            </li>
          )
        })}
      </ul>
      {v && (
        <p className="spec-foot spec-foot--ok">
          {fmtPct(v.faithfulness, 0)} supported by the sources
          {v.duplicates ? `, ${v.duplicates} ${v.duplicates > 1 ? 'repeats' : 'repeat'} merged` : ''}
          {v.dropped ? `, ${v.dropped} unsupported ${v.dropped > 1 ? 'lines' : 'line'} removed` : ''}
        </p>
      )}
      {!v && answer && <p className="spec-foot">{answer.mode === 'service' ? 'Composed from the live data' : 'Quoted from the sources'}</p>}
    </>
  )
}

export default function Journey({ stages = {}, answer = null, draft = '', running = false, passages }) {
  const done = STATIONS.map((st, i) => (i === 3 ? !!answer : st.stages.some((k) => stages[k])))
  const reached = done.lastIndexOf(true) + 1
  const progress = running ? Math.min(4, reached + 0.5) : reached
  const body = { read: Read, understand: Understand, retrieve: Retrieve, answer: Answer }
  return (
    <div className={`journey ${running ? 'is-running' : ''}`} style={{ '--p': progress / 4 }}>
      <div className="journey-rail" aria-hidden="true">
        <i />
      </div>
      <ol className="stations">
        {STATIONS.map((st, i) => {
          const B = body[st.key]
          const state = done[i] ? 'done' : running && i === reached ? 'current' : 'idle'
          const ms = st.key === 'answer' ? (answer ? stages.generate?.ms || 0 : 0) : stationMs(st, stages)
          return (
            <li key={st.key} className={`station is-${state}`}>
              <span className="station-num" aria-hidden="true">
                {i + 1}
              </span>
              <h3>{st.title}</h3>
              <p className="station-what">{st.what}</p>
              <div className="specimen">
                {done[i] || (i === 3 && draft) ? (
                  <B stages={stages} answer={answer} draft={draft} passages={passages} />
                ) : (
                  <p className="spec-wait">{state === 'current' ? 'Working…' : ''}</p>
                )}
              </div>
              {done[i] && st.key !== 'answer' && ms > 0 && <p className="station-ms num">{fmtMs(ms)}</p>}
              {done[i] && st.key === 'answer' && answer?.total_ms && <p className="station-ms num">{fmtMs(answer.total_ms)} in all</p>}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
