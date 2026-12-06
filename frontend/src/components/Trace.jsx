import { fmtMs, fmtPct } from '../lib/stats.js'

// Readouts for each pipeline stage. Used by the advisor's trace panel and by the landing-page diagram.

export const LANG = {
  hi: 'Hindi',
  'hi-Latn': 'Hinglish',
  en: 'English',
  mr: 'Marathi',
  ta: 'Tamil',
  te: 'Telugu',
  bn: 'Bengali',
  gu: 'Gujarati',
  pa: 'Punjabi',
  kn: 'Kannada',
  ml: 'Malayalam',
  or: 'Odia',
}

const INTENT = {
  pest_disease: 'Pest or disease',
  nutrient_fertilizer: 'Fertiliser and nutrients',
  weather: 'Weather',
  market_price: 'Prices and MSP',
  govt_scheme: 'Government scheme',
  varieties_seeds: 'Seeds and varieties',
  cultural_practice: 'Crop practice',
  mechanization: 'Machinery',
  animal_husbandry: 'Livestock',
  weed_management: 'Weeds',
  water_management: 'Irrigation',
  news: 'Farm news',
  greeting: 'Greeting',
  thanks: 'Thanks',
  out_of_scope: 'Outside farming',
}
export const intentName = (k) => INTENT[k] || (k || '').replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())

const ROUTE = {
  rag: 'Search expert answers',
  weather: 'Live weather',
  price: 'MSP and mandi prices',
  news: 'Farm news',
  scheme: 'Scheme card',
  greeting: 'Small talk',
  thanks: 'Small talk',
  clarify: 'Ask a clarifying question',
  oos: 'Politely decline',
}

const tagClass = (t) => ({ HI: 'hi', EN: 'en', NE: 'ne' })[t] || 'x'
const tagName = (t) => ({ HI: 'Hindi', EN: 'English', NE: 'name' })[t] || 'other'

function Meter({ value, max = 1, label }) {
  const w = Math.max(0, Math.min(1, (value || 0) / max)) * 100
  return (
    <span className="meter" role="img" aria-label={label}>
      <i style={{ width: `${w}%` }} />
    </span>
  )
}

export function Tokens({ stages }) {
  // LID tags cover every token, punctuation included: pair them up before dropping punctuation
  const allTags = stages.lid?.data?.tags || []
  const pairs = (stages.normalize?.data?.tokens || []).map((t, i) => [t, allTags[i]]).filter(([t]) => t.kind !== 'punct')
  const toks = pairs.map(([t]) => t)
  const tags = pairs.map(([, g]) => g)
  if (!toks.length) return null
  return (
    <div className="toks">
      {toks.map((t, i) => (
        <span key={i} className={`tok tok--${tagClass(tags[i])}`} title={tags[i] ? tagName(tags[i]) : ''}>
          <b>{t.text}</b>
          <i>{tags[i] ? tags[i].toLowerCase() : ''}</i>
        </span>
      ))}
    </div>
  )
}

export function LidReadout({ stages }) {
  const d = stages.lid?.data
  if (!d) return null
  const counts = d.counts || {}
  return (
    <div className="ro">
      <Tokens stages={stages} />
      <dl className="kv">
        <div>
          <dt>Code-mixing index</dt>
          <dd>
            <Meter value={d.cmi} max={100} label={`${d.cmi} of 100`} /> {d.cmi}
          </dd>
        </div>
        <div>
          <dt>Words</dt>
          <dd>
            {Object.entries(counts)
              .map(([k, v]) => `${v} ${tagName(k)}`)
              .join(', ')}
          </dd>
        </div>
        <div>
          <dt>Written as</dt>
          <dd>
            {LANG[d.lang] || d.lang}
            {d.style === 'hinglish' ? ' in Roman script' : ''}
          </dd>
        </div>
        <div>
          <dt>Reply in</dt>
          <dd>
            {LANG[d.reply_lang] || d.reply_lang}
            {d.sticky ? ' (kept from the last turn)' : ''}
          </dd>
        </div>
      </dl>
    </div>
  )
}

export function TranslitReadout({ stages }) {
  const d = stages.translit?.data
  if (!d) return null
  const pairs = d.pairs || []
  return (
    <div className="ro">
      {pairs.length ? (
        <ul className="pairs">
          {pairs.slice(0, 12).map(([a, b], i) => (
            <li key={i}>
              <span lang="hi">{a}</span>
              <span className="pairs-arrow" aria-hidden="true">
                →
              </span>
              <span>{b}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="ro-quiet">Already in Roman script, nothing to transliterate.</p>
      )}
      {d.unified && <p className="ro-line">Unified: {d.unified}</p>}
    </div>
  )
}

export function TranslateReadout({ stages }) {
  const d = stages.translate?.data
  if (!d) return null
  return (
    <div className="ro">
      <p className="ro-line">
        {d.from} to {d.to}: “{d.text}”
      </p>
    </div>
  )
}

export function SafetyReadout({ stages }) {
  const d = stages.safety?.data
  if (!d) return null
  return (
    <div className="ro">
      <p className={`ro-line ${d.blocked ? 'is-alert' : ''}`}>
        {d.blocked ? `Stopped: ${d.category}` : 'Nothing unsafe found.'}
        {d.matched ? ` (matched “${d.matched}”)` : ''}
      </p>
    </div>
  )
}

export function NluReadout({ stages, only }) {
  const d = stages.nlu?.data
  if (!d) return null
  const ents = d.entities || []
  return (
    <div className="ro">
      {only !== 'entities' && only !== 'ontology' && (
        <>
          <p className="ro-big">
            {intentName(d.intent)} <span className="ro-quiet">{fmtPct(d.confidence, 0)}</span>
          </p>
          {d.override && <p className="ro-note">Rule override: {d.override}</p>}
          <ul className="bars-mini">
            {(d.top_intents || []).map((t) => (
              <li key={t.intent}>
                <span>{intentName(t.intent)}</span>
                <Meter value={t.p} label={fmtPct(t.p)} />
                <span className="num">{fmtPct(t.p, 0)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {only !== 'intent' && (
        <ul className="ents">
          {ents.length === 0 && <li className="ro-quiet">No crop, pest, place or scheme named.</li>}
          {ents.map((e, i) => (
            <li key={i}>
              <span className="ent-type">{e.type.toLowerCase()}</span>
              <span className="ent-text">{e.text}</span>
              {e.canonical && e.canonical.toLowerCase() !== e.text.toLowerCase() && (
                <span className="ent-canon">
                  <span aria-hidden="true">= </span>
                  {e.canonical}
                </span>
              )}
              {only === 'ontology' && e.id && <code className="ent-id">{e.id}</code>}
              <span className="ent-how">{e.method}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function StateReadout({ stages }) {
  const d = stages.state?.data
  if (!d) return null
  const slots = Object.entries(d.slots || {})
  return (
    <div className="ro">
      {slots.length ? (
        <dl className="kv">
          {slots.map(([k, v]) => (
            <div key={k}>
              <dt>{k.replace(/_/g, ' ')}</dt>
              <dd>
                {String(v)}
                {(d.carried || []).includes(k) && <span className="tag-soft">remembered</span>}
              </dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="ro-quiet">Nothing to remember yet.</p>
      )}
      {d.intent_from && d.intent_from !== 'classifier' && <p className="ro-note">Intent from {d.intent_from}</p>}
      {d.resolved && <p className="ro-note">Resolved {d.resolved}</p>}
      {d.clarify && <p className="ro-note">Needs: {d.clarify.replace(/_/g, ' ')}</p>}
      {stages.route?.data?.route && <p className="ro-line">Route: {ROUTE[stages.route.data.route] || stages.route.data.route}</p>}
    </div>
  )
}

export function RetrievalReadout({ stages, compact = false }) {
  const d = stages.retrieval?.data
  if (!d) return null
  const kept = stages.compress?.data?.contexts?.length
  const steps = [
    ['Keyword', d.n_bm25],
    ['Meaning', d.n_dense],
    ['Fused', d.n_fused],
    ['Reranked', d.n_reranked],
    ['Used', kept],
  ].filter(([, v]) => v != null)
  const max = Math.max(...steps.map(([, v]) => v || 0), 1)
  const hits = (d.hits || []).slice(0, compact ? 3 : 5)
  return (
    <div className="ro">
      <ol className="funnel" aria-label="Candidates at each step">
        {steps.map(([k, v]) => (
          <li key={k}>
            <span className="funnel-n">{v}</span>
            <span className="funnel-bar">
              <i style={{ width: `${Math.max(6, (v / max) * 100)}%` }} />
            </span>
            <span className="funnel-k">{k}</span>
          </li>
        ))}
      </ol>
      {d.rewrite && <p className="ro-note">Follow-up rewritten as “{d.rewrite}”</p>}
      <ol className="hits">
        {hits.map((h, i) => (
          <li key={h.id || i}>
            <div className="hit-head">
              <span className="hit-src">{h.source}</span>
              <span className="hit-title">{h.title}</span>
              <span className="num">{h.final?.toFixed?.(2)}</span>
            </div>
            {!compact && (
              <div className="hit-meta">
                {h.bm25_rank != null && <span>keyword #{h.bm25_rank}</span>}
                {h.dense_rank != null && <span>meaning #{h.dense_rank}</span>}
                {h.rerank != null && <span>rerank {h.rerank.toFixed(2)}</span>}
                {h.year && <span>{h.year}</span>}
                {h.state && <span>{h.state}</span>}
                {Array.isArray(h.reasons) && h.reasons.length > 0 && <span>{h.reasons.join(', ')}</span>}
              </div>
            )}
          </li>
        ))}
      </ol>
      {d.timings && (
        <p className="ro-quiet">
          Keyword {fmtMs(d.timings.bm25_ms)}, meaning {fmtMs(d.timings.dense_ms)}, rerank {fmtMs(d.timings.rerank_ms)}
        </p>
      )}
    </div>
  )
}

export function CompressReadout({ stages }) {
  const d = stages.compress?.data
  if (!d) return null
  return (
    <div className="ro">
      <p className="ro-line">
        {d.contexts?.length || 0} passages, {d.kept_chars} of {d.orig_chars} characters kept
      </p>
      {d.dropped_banned_pesticide_passages > 0 && (
        <p className="ro-note is-alert">{d.dropped_banned_pesticide_passages} passages dropped for recommending a banned pesticide</p>
      )}
    </div>
  )
}

export function ServiceReadout({ stages }) {
  const s = stages.service
  if (!s) return null
  const d = s.data || {}
  const bits = Object.entries(d)
    .filter(([, v]) => v !== '' && v != null && typeof v !== 'object')
    .slice(0, 5)
  return (
    <div className="ro">
      <p className="ro-big">{s.label}</p>
      <dl className="kv">
        {bits.map(([k, v]) => (
          <div key={k}>
            <dt>{k.replace(/_/g, ' ')}</dt>
            <dd>{String(v)}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

export function GenerateReadout({ stages }) {
  const d = stages.generate?.data
  if (!d) return null
  return (
    <div className="ro">
      <p className="ro-line">
        {d.model}, writing in {LANG[d.reply_lang] || d.reply_lang} from {d.sources} sources
      </p>
      <ul className="ticks">
        {(d.constraints || []).map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ul>
    </div>
  )
}

export function VerifyReadout({ stages }) {
  const d = stages.verify?.data
  if (!d) return null
  const dec = d.decoding || {}
  return (
    <div className="ro">
      <p className="ro-big">
        {fmtPct(d.faithfulness, 0)} supported{' '}
        <span className="ro-quiet">
          {d.dropped ? `${d.dropped} dropped` : 'nothing dropped'}
          {d.duplicates ? `, ${d.duplicates} repeated ${d.duplicates > 1 ? 'sentences' : 'sentence'} merged` : ''}
          {d.referrals ? ', helpline filler removed' : ''}
        </span>
      </p>
      <ul className="units">
        {(d.units || []).map((u, i) => (
          <li key={i} className={u.kept ? '' : 'is-dropped'}>
            <Meter value={u.support} label={`support ${fmtPct(u.support, 0)}`} />
            <span className="unit-text">{u.text}</span>
            <span className="unit-why">
              {u.kept
                ? u.refs?.length
                  ? `[${u.refs.join(', ')}]`
                  : ''
                : u.duplicate_of != null
                  ? `same advice as line ${u.duplicate_of + 1}, merged`
                  : u.referral
                    ? 'helpline referral, not from a source'
                    : u.incomplete
                    ? 'unfinished sentence'
                    : u.bad_numbers?.length
                    ? `invented number ${u.bad_numbers.join(', ')}`
                    : 'unsupported'}
              {u.citation ? `, citation ${u.citation}` : ''}
            </span>
          </li>
        ))}
      </ul>
      <p className="ro-quiet">
        {d.decision}
        {dec.tokens_per_s ? `, ${dec.tokens_per_s} tokens/s` : ''}
        {dec.number_interventions ? `, ${dec.number_interventions} number corrections` : ''}
        {dec.script_banned_tokens ? `, script guard active` : ''}
      </p>
    </div>
  )
}

export const MODE = {
  llm: 'written by the language model, then verified',
  extractive: 'quoted from the sources',
  service: 'live data',
  template: 'standard reply',
  clarify: 'clarifying question',
}
export const modeName = (m = '') => MODE[m] || (m.startsWith('safety') ? 'safety response' : m.startsWith('extractive') ? 'quoted from the sources (the draft failed verification)' : m)

export const READOUT = {
  normalize: ({ stages }) =>
    stages.normalize?.data ? (
      <div className="ro">
        <Tokens stages={stages} />
        {stages.normalize.data.raw !== stages.normalize.data.normalized && <p className="ro-line">Cleaned: {stages.normalize.data.normalized}</p>}
      </div>
    ) : null,
  lid: LidReadout,
  translit: TranslitReadout,
  translate: TranslateReadout,
  safety: SafetyReadout,
  intent: (p) => <NluReadout {...p} only="intent" />,
  entities: (p) => <NluReadout {...p} only="entities" />,
  ontology: (p) => <NluReadout {...p} only="ontology" />,
  state: StateReadout,
  sparse: (p) => <RetrievalReadout {...p} compact />,
  dense: (p) => <RetrievalReadout {...p} compact />,
  rerank: RetrievalReadout,
  compress: CompressReadout,
  live: ServiceReadout,
  generate: GenerateReadout,
  verify: VerifyReadout,
  cite: () => null,
}

/** The advisor's right-hand panel: every stage of the latest answer, in pipeline order. */
export default function TracePanel({ stages, answer, running }) {
  const has = (id) => !!stages[id]
  const sec = (title, ids, body) => {
    const ms = ids.reduce((a, id) => a + (stages[id]?.ms || 0), 0)
    return (
      <section className="trace-sec" key={title}>
        <h4>
          {title}
          <span className="num">{fmtMs(ms)}</span>
        </h4>
        {body}
      </section>
    )
  }
  const empty = !Object.keys(stages).length
  return (
    <div className="trace-body">
      {empty && !running && (
        <p className="trace-empty">
          Send a question and each step appears here as it runs: the language of every word, what was understood, which expert answers were found,
          and how the reply was checked.
        </p>
      )}
      {has('lid') && sec('What it heard', ['normalize', 'lid'], <LidReadout stages={stages} />)}
      {has('translate') && sec('Translation', ['translate'], <TranslateReadout stages={stages} />)}
      {has('translit') && stages.translit.data?.pairs?.length > 0 && sec('Transliteration', ['translit'], <TranslitReadout stages={stages} />)}
      {stages.safety?.data?.blocked && sec('Safety', ['safety'], <SafetyReadout stages={stages} />)}
      {has('nlu') && sec('What it understood', ['nlu'], <NluReadout stages={stages} />)}
      {has('state') && sec('Memory and routing', ['state', 'route'], <StateReadout stages={stages} />)}
      {has('retrieval') && sec('Evidence found', ['retrieval', 'compress'], (
        <>
          <RetrievalReadout stages={stages} />
          <CompressReadout stages={stages} />
        </>
      ))}
      {has('service') && sec('Live data', ['service'], <ServiceReadout stages={stages} />)}
      {has('generate') && sec('Writing', ['generate'], <GenerateReadout stages={stages} />)}
      {has('verify') && sec('Checking', ['verify'], <VerifyReadout stages={stages} />)}
      {running && <p className="trace-wait">Working…</p>}
      {answer && !running && (
        <p className="trace-total">
          Answered in {fmtMs(answer.total_ms)}, {modeName(answer.mode)}
        </p>
      )}
    </div>
  )
}
