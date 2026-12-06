import { useState } from 'react'
import { dig, fmtInt, fmtPct } from '../lib/stats.js'

// Model comparisons from data/eval/results/summary.json. One metric at a time, baselines in stone,
// the model the live system uses in olive; every bar carries its value, and a table view holds the rest.
const TASKS = [
  {
    key: 'lid',
    label: 'Language ID',
    metrics: [
      ['accuracy', 'Token accuracy'],
      ['macro_f1', 'Macro-F1'],
    ],
    rows: (s) => dig(s, 'models.lid.rows', []).map((r) => ({ ...r, model: r.model.replace(/\s*-\s*deployed/i, ''), deployed: /deployed/i.test(r.model) })),
    data: (s) => `HingLID code-mixed corpus, official split, ${fmtInt(dig(s, 'models.lid.test_tokens'))} test tokens.`,
    note: () =>
      'The CRF is the most accurate and needs no GPU, so it runs in the live system. Fine-tuned MuRIL comes close after one epoch but takes about 40 ms a query.',
  },
  {
    key: 'translit',
    label: 'Transliteration',
    metrics: [
      ['top1', 'Top-1 accuracy'],
      ['cer', 'Character error rate'],
    ],
    lower: { cer: true },
    rows: (s) =>
      dig(s, 'models.translit.rows', []).map((r) => ({
        ...r,
        model: `${r.model}, ${(r.direction || '').replace('->', 'to')}`,
        deployed: /Transformer/.test(r.model),
      })),
    data: (s) => `Dakshina v1.0 Hindi, ${fmtInt(dig(s, 'models.translit.params'))} parameters. A prediction counts if it matches any attested spelling.`,
    note: () =>
      'The neural model beats the rule-based romaniser by 17 points. Roman to Devanagari is harder because romanised Hindi has many valid spellings; the right word is in the top four 69.6% of the time.',
  },
  {
    key: 'intent',
    label: 'Intent',
    metrics: [
      ['accuracy', 'Accuracy'],
      ['macro_f1', 'Macro-F1'],
      ['weighted_f1', 'Weighted F1'],
    ],
    rows: (s) => dig(s, 'models.intent.rows', []).map((r) => ({ ...r, model: r.model.replace(/\s*-\s*deployed/i, ''), deployed: /deployed/i.test(r.model) })),
    data: (s) =>
      `${fmtInt(dig(s, 'models.intent.train_size'))} training and ${fmtInt(dig(s, 'models.intent.test_size'))} test questions from KCC query types plus MASSIVE for greetings, weather and news.`,
    note: (s) => {
      const fr = dig(s, 'models.intent.label_noise.flagged_rate')
      return `KCC query types are noisy labels${fr ? `: confident learning flags ${fmtPct(fr, 0)} of training examples as likely mislabelled` : ''}. The deployed blend is best on accuracy; plain TF-IDF logistic regression keeps the best macro-F1, because cleaning removes rare-class examples.`
    },
  },
  {
    key: 'ner',
    label: 'Entities',
    metrics: [
      ['silver_f1', 'Micro-F1'],
      ['silver_macro_f1', 'Macro-F1'],
    ],
    rows: (s) => dig(s, 'models.ner.rows', []).map((r) => ({ ...r, deployed: /MuRIL/.test(r.model) })),
    data: (s) => `${fmtInt(dig(s, 'corpus.ner_sentences'))} KCC sentences with silver labels from the gazetteer.`,
    note: () =>
      'Silver labels come from the same gazetteer the CRF uses as a feature, so its score is optimistic. The live system combines the gazetteer with MuRIL, which catches spellings the gazetteer has never seen. A hand-checked gold set is the next step.',
  },
  {
    key: 'retrieval',
    label: 'Retrieval',
    metrics: [
      ['success@1', 'Success@1'],
      ['success@5', 'Success@5'],
      ['success@10', 'Success@10'],
      ['mrr@10', 'MRR@10'],
    ],
    rows: (s) =>
      Object.entries(dig(s, 'models.retrieval.methods', {})).map(([model, v]) => ({
        model,
        ...v.strict,
        deployed: /tuned/.test(model),
      })),
    data: (s) =>
      `${fmtInt(dig(s, 'models.retrieval.n_queries'))} held-out farmer questions, each with exactly one correct KCC answer among ${fmtInt(dig(s, 'models.retrieval.n_docs'))} passages. Question text is never indexed.`,
    note: () =>
      'A strict test: one right answer, while KCC holds many near-duplicates. BM25 is hard to beat when the wording matches; the tuned fusion of keyword, meaning and reranker scores gives the best success@5.',
  },
  { key: 'disease', label: 'Leaf disease', tiles: true },
]

function Bars({ rows, metric, lower }) {
  const vals = rows.map((r) => r[metric]).filter((v) => v != null)
  const best = lower ? Math.min(...vals) : Math.max(...vals)
  return (
    <ul className="rbars">
      {rows.map((r) => {
        const v = r[metric]
        return (
          <li key={r.model} className={`rbar ${r.deployed ? 'is-ours' : ''}`} tabIndex={0}>
            <span className="rbar-name">
              {r.model}
              {r.deployed && <span className="rbar-live">in the live system</span>}
            </span>
            <span className="rbar-track" aria-hidden="true">
              <i style={{ width: `${v == null ? 0 : Math.max(0.5, v * 100)}%` }} />
            </span>
            <span className={`rbar-val num ${v === best ? 'is-best' : ''}`}>{v == null ? 'n/a' : fmtPct(v)}</span>
          </li>
        )
      })}
    </ul>
  )
}

function Table({ rows, metrics }) {
  return (
    <div className="rtable-wrap">
      <table className="tbl rtable">
        <thead>
          <tr>
            <th scope="col">Model</th>
            {metrics.map(([k, l]) => (
              <th scope="col" key={k} className="r">
                {l}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.model}>
              <th scope="row">{r.model}</th>
              {metrics.map(([k]) => (
                <td key={k} className="r num">
                  {r[k] == null ? 'n/a' : fmtPct(r[k])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function DiseaseTiles({ s }) {
  const d = dig(s, 'models.disease', {})
  const tiles = [
    [fmtPct(d.test_accuracy, 2), 'accuracy on held-out test images'],
    [fmtPct(d.test_macro_f1, 2), 'macro-F1 across all classes'],
    [fmtInt(d.test_images), 'test images, never seen in training'],
    [fmtInt(d.num_classes), 'crop and disease classes'],
  ]
  return (
    <div className="rtiles">
      {tiles.map(([v, l]) => (
        <div className="rtile" key={l}>
          <span className="rtile-v">{v}</span>
          <span className="rtile-l">{l}</span>
        </div>
      ))}
      <p className="rnote">
        ConvNeXt-Tiny fine-tuned for {d.epochs} epochs on {fmtInt(d.train_images)} PlantVillage and Indian rice-leaf images. Lab photographs are easier than field
        photographs, so every upload first passes image-quality checks and a CLIP test that it is a leaf of a supported crop.
      </p>
    </div>
  )
}

export default function Results({ s }) {
  const [task, setTask] = useState('retrieval')
  const [metricBy, setMetricBy] = useState({})
  const [table, setTable] = useState(false)
  const T = TASKS.find((t) => t.key === task)
  const rows = T.tiles ? [] : T.rows(s)
  const metric = metricBy[task] || T.metrics?.[0][0]
  const metricLabel = T.metrics?.find(([k]) => k === metric)?.[1]
  return (
    <div className="results">
      <div className="rtabs" role="tablist" aria-label="Task">
        {TASKS.map((t) => (
          <button key={t.key} role="tab" type="button" aria-selected={task === t.key} className={`rtab ${task === t.key ? 'is-on' : ''}`} onClick={() => setTask(t.key)}>
            {t.label}
          </button>
        ))}
      </div>
      <div className="rpanel" role="tabpanel">
        {T.tiles ? (
          <DiseaseTiles s={s} />
        ) : (
          <>
            <div className="rcontrols">
              <div className="seg" role="group" aria-label="Metric">
                {T.metrics.map(([k, l]) => (
                  <button key={k} type="button" className={metric === k ? 'is-on' : ''} aria-pressed={metric === k} onClick={() => setMetricBy({ ...metricBy, [task]: k })}>
                    {l}
                  </button>
                ))}
              </div>
              <button type="button" className="linkish" onClick={() => setTable(!table)}>
                {table ? 'Show chart' : 'Show table'}
              </button>
            </div>
            <h3 className="rtitle">
              {metricLabel}
              {T.lower?.[metric] ? ', lower is better' : ''}
            </h3>
            {table ? <Table rows={rows} metrics={T.metrics} /> : <Bars rows={rows} metric={metric} lower={T.lower?.[metric]} />}
            <p className="rnote">{T.note(s)}</p>
            <p className="rdata">{T.data(s)}</p>
          </>
        )}
      </div>
    </div>
  )
}
