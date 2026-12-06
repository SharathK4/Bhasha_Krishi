import { useEffect, useRef, useState } from 'react'
import Etching from '../components/Etching.jsx'
import Architecture from '../components/Architecture.jsx'
import Results from '../components/Results.jsx'
import Journey from '../components/Journey.jsx'
import { READOUT } from '../components/Trace.jsx'
import { Markdown } from '../lib/md.jsx'
import { Arrow, CrossedWheat } from '../components/Icons.jsx'
import { NODES } from '../lib/pipeline.js'
import { fmtInt, fmtPct, headline, lakh, useStats } from '../lib/stats.js'
import { sleep, streamChat } from '../lib/api.js'
import heroUrl from '../assets/etch-hero.svg?url'
import village from '../assets/etch-village.svg'
import field from '../assets/etch-field.svg'
import sheaf from '../assets/etch-sheaf.svg'
import ear from '../assets/etch-ear.svg'

const SOURCES = [
  ['Kisan Call Centre', 'serif'],
  ['data.gov.in', 'sans'],
  ['PlantVillage', 'bold'],
  ['Dakshina', 'serif'],
  ['HingLID', 'caps'],
  ['MASSIVE', 'bold'],
  ['Wikidata', 'sans'],
  ['myScheme', 'serif'],
  ['Open-Meteo', 'caps'],
  ['Agmarknet', 'bold'],
  ['AgML', 'sans'],
]

function Hero({ h }) {
  return (
    <section className="hero">
      <Etching
        src={heroUrl}
        ratio="1600 / 760"
        className="hero-art"
        label="Pen-and-ink etching of an Indian village meadow: a flock of sheep grazing between two large trees, hedges, and thatched huts on a rolling hill."
      />
      <div className="hero-copy">
        <p className="eyebrow">Multilingual farm advisory</p>
        <h1>
          Farm advice in the language of the <em>field</em>.
        </h1>
        <p className="hero-hindi" lang="hi">
          खेत की भाषा में खेती की सलाह
        </p>
        <p className="hero-sub">
          {lakh(h.calls)} Kisan Call Centre conversations. Ask in Hindi, English or Hinglish and get an answer with its sources.
        </p>
        <div className="hero-ctas">
          <a className="cta" href="#/advisor">
            Ask the advisor
            <span className="cta-ring">
              <Arrow />
            </span>
          </a>
          <a className="hero-alt" href="#/doctor">
            or check a leaf for disease
          </a>
        </div>
      </div>
    </section>
  )
}

function Band({ h }) {
  const row = SOURCES.map(([name, style]) => (
    <span key={name} className={`wm wm--${style}`}>
      {name}
    </span>
  ))
  return (
    <section className="band" aria-labelledby="band-h">
      <div className="band-head">
        <h2 id="band-h">Built only on public records</h2>
        <CrossedWheat className="crossed crossed--light" />
        <p>
          Every answer traces back to a real source: {fmtInt(h.calls)} Kisan Call Centre transcripts released by the Ministry of Agriculture, official scheme
          guidelines, and research datasets with published splits. Nothing here is synthetic.
        </p>
      </div>
      <div className="marquee" aria-label="Data sources">
        <div className="marquee-track">
          <div className="marquee-set">{row}</div>
          <div className="marquee-set" aria-hidden="true">
            {row}
          </div>
        </div>
      </div>
    </section>
  )
}

function How({ h }) {
  const steps = [
    {
      art: village,
      title: 'It reads the way farmers write',
      text: 'Questions arrive as Roman-script Hindi, Devanagari or English, often all in one sentence. Each word is tagged by language, cleaned and brought into one script before anything is interpreted.',
      facts: [
        [fmtPct(h.lid), 'language of each word, correct'],
        [fmtInt(h.aliases), 'names for crops, pests and inputs'],
      ],
    },
    {
      art: field,
      title: 'It searches what experts already said',
      text: `${fmtInt(h.kcc)} answers given by Kisan Call Centre experts across ${h.districts} districts, with scheme guidelines and a disease library, are searched by keyword and by meaning, then reranked for the farmer’s crop and state.`,
      facts: [
        [lakh(h.passages), 'passages searched for every question'],
        [h.searchMs ? `${Math.round(h.searchMs)} ms` : '–', 'median time for the whole search'],
      ],
    },
    {
      art: sheaf,
      title: 'It answers only from what it found',
      text: 'The reply is written from the retrieved sentences. The model cannot type a number that is not in its sources, and each sentence is checked against the passage it cites. If a draft cannot be supported, the advisor quotes the experts instead.',
      facts: [
        ['Sources only', 'where every number in an answer comes from'],
        ['Removed', 'what happens to an unsupported sentence'],
      ],
    },
  ]
  return (
    <section className="section how" id="how" aria-labelledby="how-h">
      <div className="section-head">
        <h2 id="how-h">From a question to a cited answer</h2>
        <CrossedWheat className="crossed" />
      </div>
      <ol className="steps">
        {steps.map((s, i) => (
          <li className="step" key={s.title}>
            <div className="step-art">
              <img src={s.art} alt="" loading="lazy" />
            </div>
            <h3>
              <span className="diamond" aria-hidden="true">
                <span>{i + 1}</span>
              </span>
              {s.title}
            </h3>
            <p>{s.text}</p>
            <dl className="step-facts">
              {s.facts.map(([v, l]) => (
                <div key={l}>
                  <dt>{l}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ol>
    </section>
  )
}

const TRY = [
  'mere gehu me yellow rust aa gaya hai, kaunsa spray karu?',
  'mere gehu me peela rog lag gaya hai, kya karu?',
  'कपास में गुलाबी सुंडी का इलाज बताइए',
  'What is the MSP of paddy this kharif?',
]
const STAGE_NODE = {
  normalize: 'normalize',
  lid: 'lid',
  translit: 'translit',
  translate: 'translate',
  safety: 'safety',
  nlu: 'intent',
  state: 'state',
  route: 'state',
  retrieval: 'rerank',
  compress: 'compress',
  service: 'live',
  generate: 'generate',
  verify: 'verify',
}
const asEvent = (e) => (e && e.type ? e : e?.data)

function Pipeline({ h }) {
  const [q, setQ] = useState('')
  const [stages, setStages] = useState({})
  const [last, setLast] = useState('')
  const [answer, setAnswer] = useState(null)
  const [draft, setDraft] = useState('')
  const [running, setRunning] = useState(false)
  const [src, setSrc] = useState('')
  const [sel, setSel] = useState('lid')
  const [more, setMore] = useState(false)
  const follow = useRef(true)
  const ctrlRef = useRef(null)
  const recRef = useRef(null)

  const apply = (ev) => {
    if (!ev) return
    if (ev.type === 'stage') {
      setStages((s) => ({ ...s, [ev.id]: ev }))
      setLast(ev.id)
      if (follow.current && STAGE_NODE[ev.id]) setSel(STAGE_NODE[ev.id])
    } else if (ev.type === 'token') setDraft((d) => d + ev.text)
    else if (ev.type === 'answer') {
      setAnswer(ev)
      setLast('answer')
    }
  }
  const clear = () => {
    setStages({})
    setAnswer(null)
    setDraft('')
    setLast('')
  }

  // open on a real recorded run, so the section explains itself before anyone types
  useEffect(() => {
    let off = false
    fetch('/sample-trace.json')
      .then((r) => r.json())
      .then((rec) => {
        if (off) return
        recRef.current = rec
        setQ(rec.message)
        for (const e of rec.events) {
          const ev = asEvent(e)
          if (ev?.type !== 'token') apply(ev)
        }
        setSrc('sample')
      })
      .catch(() => setQ(TRY[0]))
    return () => {
      off = true
    }
  }, [])

  async function run(text) {
    const message = (text ?? q).trim()
    if (!message) return
    ctrlRef.current?.abort()
    const ctrl = new AbortController()
    ctrlRef.current = ctrl
    clear()
    setRunning(true)
    follow.current = true
    let got = false
    try {
      await streamChat({ message }, (ev) => {
        got = true
        apply(ev)
      }, ctrl.signal)
      setSrc('live')
    } catch {
      if (ctrl.signal.aborted || got) return
      const rec = recRef.current
      if (!rec) {
        setSrc('offline')
        return
      }
      setQ(rec.message)
      for (const e of rec.events) {
        const ev = asEvent(e)
        if (ctrl.signal.aborted) return
        if (ev?.type === 'token') continue
        if (ev?.type === 'stage') await sleep(260)
        apply(ev)
      }
      setSrc('recorded')
    } finally {
      if (ctrlRef.current === ctrl) setRunning(false)
    }
  }

  const N = NODES[sel]
  const R = READOUT[sel]
  const ran = N.stage === 'answer' ? !!answer : !!stages[N.stage]
  return (
    <section className="section pipeline" id="pipeline" aria-labelledby="pipe-h">
      <div className="section-head">
        <h2 id="pipe-h">Inside the pipeline</h2>
        <CrossedWheat className="crossed" />
        <p className="section-lede">One question, four steps. Below is a real run of the system. Type your own question and watch it travel through.</p>
      </div>
      <form
        className="askline"
        onSubmit={(e) => {
          e.preventDefault()
          run()
        }}
      >
        <label htmlFor="try-q" className="sr-only">
          Question to trace
        </label>
        <input id="try-q" value={q} onChange={(e) => setQ(e.target.value)} maxLength={300} autoComplete="off" placeholder="Ask anything a farmer might ask" />
        <button type="submit" className="cta cta--small" disabled={running}>
          {running ? 'Tracing' : 'Trace it'}
          <span className="cta-ring">
            <Arrow />
          </span>
        </button>
      </form>
      <div className="try-chips">
        {TRY.filter((t) => t !== q).map((t) => (
          <button
            key={t}
            type="button"
            className="chip"
            onClick={() => {
              setQ(t)
              run(t)
            }}
            disabled={running}
          >
            {t}
          </button>
        ))}
      </div>
      <Journey stages={stages} answer={answer} draft={draft} running={running} passages={h.passages} />
      <div className="journey-under">
        <p className="journey-offline">
          Prepared offline: {lakh(h.labelled)} labelled call records trained the language, intent and entity models; {lakh(h.passages)} passages were indexed for
          keyword and meaning search.
        </p>
        <p className="pipe-src">
          {running
            ? 'Running on the server now.'
            : src === 'live'
              ? 'Run live on the server just now.'
              : src === 'recorded'
                ? 'The server is offline, so this replays a recorded run of the same system.'
                : src === 'sample'
                  ? 'A recorded run of the live system.'
                  : src === 'offline'
                    ? 'The server is offline and the recorded run could not be loaded.'
                    : ''}{' '}
          {(answer || src === 'sample') && !running && (
            <a href={`#/advisor?q=${encodeURIComponent(q)}`}>Continue this in the advisor</a>
          )}
        </p>
        <button type="button" className="btn-quiet journey-more" aria-expanded={more} onClick={() => setMore(!more)}>
          {more ? 'Hide the components' : 'See every component'}
        </button>
      </div>
      {more && (
        <div className="journey-detail">
          <Architecture
            stages={stages}
            running={running}
            answered={!!answer}
            last={last}
            selected={sel}
            onSelect={(id) => {
              follow.current = false
              setSel(id)
            }}
          />
          <div className="arch-detail" aria-live="polite">
            <div className="arch-detail-text">
              <h3>{N.label}</h3>
              <p>{N.how}</p>
              {N.model && <p className="arch-model">{N.model}</p>}
              {N.metric?.(h) && <p className="arch-metric">{N.metric(h)}</p>}
            </div>
            <div className="arch-detail-run">
              {R && ran ? (
                <R stages={stages} />
              ) : sel === 'cite' && (answer || draft) ? (
                <Markdown text={answer?.text || draft} className="md--small" />
              ) : (
                <p className="ro-quiet">{running ? 'Waiting for this step…' : ran ? 'This step produced no output.' : 'Trace a question to see what this step produces.'}</p>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

// Each example is the system's own answer to that question, copied from a run on 6 December 2026 (the first line of
// the reply). Weather and news are live data, so asking again gives today's figures.
const CARD_TABS = [
  {
    key: 'disease',
    pill: 'Pests and disease',
    title: 'Yellow rust, answered',
    q: 'mere gehu me peela rog lag gaya hai, kya karu?',
    a: 'kisan bhai ap gehu ki fasal me Propiconazole 25% EC 200 ml/acre 200 liter pani ke sath spray karein',
    refs: [1, 2],
  },
  {
    key: 'scheme',
    pill: 'Schemes',
    title: 'PM-KISAN, explained',
    q: 'PM-KISAN kya hai',
    a: 'PM-KISAN ek scheme hai jo landholding kisan ke liye 6000 rupee per year de sakta hai, jisme 3 instalments of 2000 rupees har saal paid karega',
    refs: [1],
  },
  {
    key: 'price',
    pill: 'MSP and mandi',
    title: 'This season’s MSP',
    q: 'What is the MSP of paddy this kharif?',
    a: 'Paddy (Common), Kharif 2026-27: ₹2,441 per quintal, up ₹72 from ₹2,369 in Kharif 2025-26. Source: Cabinet (CCEA) decision of 13 May 2026.',
    refs: [],
  },
  {
    key: 'weather',
    pill: 'Weather',
    title: 'Rain tomorrow?',
    q: 'Ludhiana mein kal barish hogi kya?',
    a: 'Ludhiana, Punjab: abhi 18.1°C, aanshik badal, nami 68%. Agle 2 din khaas baarish nahi: spray aur khet ke kaam ke liye theek.',
    refs: [],
    live: true,
  },
  {
    key: 'news',
    pill: 'News',
    title: 'Today’s farm news',
    q: 'dhan ki taaza khabar',
    a: 'Rice-Fallow Intensification Key to Enhancing Farmers’ Income and Agricultural Growth in Manipur (pib.gov.in), and five more headlines from the last two weeks.',
    refs: [],
    live: true,
  },
]

function Duo({ h }) {
  const [tab, setTab] = useState(CARD_TABS[0].key)
  const t = CARD_TABS.find((x) => x.key === tab)
  return (
    <section className="section duo-sec" id="demos" aria-labelledby="duo-h">
      <div className="section-head">
        <h2 id="duo-h">Two ways to ask</h2>
        <CrossedWheat className="crossed" />
      </div>
      <div className="duo">
        <article className="pcard pcard--advisor">
          <div className="pills" role="tablist" aria-label="Example topics">
            {CARD_TABS.map((x) => (
              <button key={x.key} type="button" role="tab" aria-selected={x.key === tab} className={`pill ${x.key === tab ? 'is-on' : ''}`} onClick={() => setTab(x.key)}>
                {x.pill}
              </button>
            ))}
          </div>
          <h3 key={t.key} className="pcard-title">
            {t.title}
          </h3>
          <div className="pcard-media">
            <a className="bubble bubble--q" href={`#/advisor?q=${encodeURIComponent(t.q)}`} title="Ask this in the advisor">
              {t.q}
            </a>
            <div className="bubble bubble--a">
              {t.a}
              {t.refs.map((r) => (
                <span key={r} className="cite cite--static">
                  {r}
                </span>
              ))}
            </div>
            <svg className="pcard-glyph" viewBox="0 0 60 56" aria-hidden="true">
              <path d="M30 3c15.5 0 27 9.8 27 22.4 0 12.6-11.5 22.4-27 22.4-3 0-5.9-.4-8.6-1.1L9 53l3.2-11.4C6.4 37.6 3 31.8 3 25.4 3 12.8 14.5 3 30 3z" />
              <circle cx="19" cy="25.5" r="3.6" />
              <circle cx="30" cy="25.5" r="3.6" />
              <circle cx="41" cy="25.5" r="3.6" />
            </svg>
          </div>
          <div className="pcard-foot">
            <p>
              {t.live
                ? 'Live data: asking again gives today’s figures.'
                : 'The system’s own reply, citing Kisan Call Centre records, scheme guidelines or official data.'}
            </p>
            <a className="cta cta--small" href={`#/advisor?q=${encodeURIComponent(t.q)}`}>
              Ask this question
              <span className="cta-ring">
                <Arrow />
              </span>
            </a>
          </div>
        </article>
        <article className="pcard pcard--doctor">
          <span className="blur-leaf" aria-hidden="true" />
          <div className="pcard-doctor-inner">
            <p className="pcard-kicker">Crop Doctor</p>
            <div className="rings" aria-hidden="true">
              <span>Photograph</span>
              <span>Diagnose</span>
              <span>Explain</span>
            </div>
            <p className="pcard-doctor-text">
              {h.classes} diseases and healthy leaves across 15 crops, {fmtPct(h.disease)} accurate on {fmtInt(h.testImages)} unseen images. A heat-map shows where
              the model looked, and photos that are not leaves are turned away.
            </p>
            <a className="cta cta--light cta--small" href="#/doctor">
              Open Crop Doctor
              <span className="cta-ring">
                <Arrow />
              </span>
            </a>
          </div>
        </article>
      </div>
    </section>
  )
}

function Numbers({ h }) {
  const cards = [
    {
      k: 'data',
      q: 'How much real farmer data is behind it?',
      items: [
        [fmtInt(h.calls), 'Kisan Call Centre calls analysed'],
        [fmtInt(h.labelled), 'carry an expert query label'],
        [`${h.districts} districts`, `${h.states} states and union territories`],
        [h.years?.length ? `${h.years[0]}–${h.years[1]}` : '–', 'years of calls'],
      ],
    },
    {
      k: 'lang',
      q: 'How well does it read mixed language?',
      items: [
        [fmtPct(h.lid), 'of words get the right language tag'],
        [fmtPct(h.translit), 'transliteration, top-1'],
        [fmtPct(h.intent), 'of questions routed to the right intent'],
      ],
    },
    {
      k: 'kb',
      q: 'Where do the answers come from?',
      items: [
        [fmtInt(h.passages), 'passages in the knowledge base'],
        [fmtInt(h.schemes), 'central and state schemes'],
        [`${h.concepts?.toLocaleString('en-IN')}`, `concepts with names in ${h.languages} Indian languages`],
      ],
    },
    {
      k: 'vision',
      q: 'How well does it see disease?',
      items: [
        [fmtPct(h.disease, 2), 'accuracy on held-out images'],
        [fmtInt(h.testImages), 'test images, none seen in training'],
        [String(h.classes), 'crop and disease classes'],
      ],
    },
  ]
  return (
    <section className="section numbers" id="numbers" aria-labelledby="num-h">
      <h2 id="num-h" className="numbers-title">
        The numbers
        <br />
        <b>behind Bhasha-Krishi</b>
      </h2>
      <div className="numbers-stage">
        <img className="numbers-ear" src={ear} alt="" />
        {cards.map((c) => (
          <div key={c.k} className={`frost frost--${c.k}`}>
            <h3>{c.q}</h3>
            <ul>
              {c.items.map(([v, l]) => (
                <li key={l}>
                  <span className="frost-v num">{v}</span> {l}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  )
}

export default function Landing() {
  const s = useStats()
  const h = headline(s)
  return (
    <>
      <Hero h={h} />
      <Band h={h} />
      <How h={h} />
      <Pipeline h={h} />
      <Duo h={h} />
      <Numbers h={h} />
      <section className="section results-sec" id="results" aria-labelledby="res-h">
        <div className="section-head">
          <h2 id="res-h">How each model compares</h2>
          <CrossedWheat className="crossed" />
          <p className="section-lede">Baselines against the models the live system uses, all measured on held-out data that no model saw in training.</p>
        </div>
        <Results s={s} />
      </section>
    </>
  )
}
