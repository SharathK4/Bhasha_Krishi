import { useEffect, useState } from 'react'
import { getJSON } from './api.js'
import SNAPSHOT from '../data/summary.json'

// /api/stats returns data/eval/results/summary.json plus live status. The bundled snapshot (same file,
// copied at build time) keeps every number on the page real even when the backend is offline.
let cache = null
let inflight = null

export function useStats() {
  const [s, set] = useState(cache)
  useEffect(() => {
    if (cache) return
    inflight =
      inflight ||
      getJSON('/api/stats')
        .then((j) => (cache = { ...j, _live: true }))
        .catch(() => (cache = { ...SNAPSHOT, _live: false }))
    let on = true
    inflight.then((v) => on && set(v))
    return () => {
      on = false
    }
  }, [])
  return s || { ...SNAPSHOT, _live: false }
}

export const dig = (o, path, dflt = null) => path.split('.').reduce((a, k) => (a == null ? a : a[k]), o) ?? dflt

export const fmtInt = (n) => (n == null ? '–' : Math.round(n).toLocaleString('en-IN'))
export const fmtPct = (x, d = 1) => (x == null ? '–' : `${(x * 100).toFixed(d)}%`)
export const fmtMs = (ms) => (ms == null ? '–' : ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`)

/** Indian-English magnitude: 11,09,500 -> "11 lakh", 1,61,490 -> "1.6 lakh". */
export function lakh(n) {
  if (n == null) return '–'
  if (n >= 1e7) return `${(n / 1e7).toFixed(n >= 1e8 ? 0 : 1).replace(/\.0$/, '')} crore`
  if (n >= 1e5) return `${(n / 1e5).toFixed(n >= 1e6 ? 0 : 1).replace(/\.0$/, '')} lakh`
  return fmtInt(n)
}

/** Headline numbers used across the landing page, read from the summary. */
export function headline(s) {
  const lidRows = dig(s, 'models.lid.rows', [])
  const intentRows = dig(s, 'models.intent.rows', [])
  const deployedIntent = intentRows.find((r) => /deployed/i.test(r.model)) || intentRows[intentRows.length - 1] || {}
  const tl = dig(s, 'models.translit.rows', []).find((r) => /Transformer/.test(r.model) && /Roman$/.test(r.direction || '')) || {}
  const ret = dig(s, 'models.retrieval', {})
  return {
    calls: dig(s, 'corpus.raw_records'),
    labelled: dig(s, 'corpus.labelled_records'),
    districts: dig(s, 'corpus.districts_covered'),
    states: dig(s, 'corpus.states_covered'),
    years: dig(s, 'corpus.year_range', []),
    crops: dig(s, 'corpus.crops_covered'),
    passages: dig(s, 'kb.total'),
    kcc: dig(s, 'kb.KCC'),
    schemes: dig(s, 'schemes.myscheme'),
    schemeCards: dig(s, 'schemes.cards'),
    aliases: dig(s, 'ontology.aliases'),
    concepts: dig(s, 'ontology.concepts'),
    languages: (dig(s, 'ontology.languages_with_labels', []) || []).length,
    lid: (lidRows.find((r) => /deployed/i.test(r.model)) || {}).accuracy,
    intent: deployedIntent.accuracy,
    translit: tl.top1,
    searchMs: dig(ret, 'online_latency_ms.total_ms.p50'),
    evalQueries: dig(ret, 'n_queries'),
    disease: dig(s, 'models.disease.test_accuracy'),
    diseaseF1: dig(s, 'models.disease.test_macro_f1'),
    testImages: dig(s, 'models.disease.test_images'),
    trainImages: dig(s, 'models.disease.train_images'),
    classes: dig(s, 'models.disease.num_classes'),
    nerSentences: dig(s, 'corpus.ner_sentences'),
  }
}
