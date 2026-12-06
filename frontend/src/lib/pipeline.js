// The architecture as the website draws it. Each node lists the backend stage event that lights it
// (bhasha/pipeline.py yields {type:"stage", id, label, ms, data} as each step finishes).
import { fmtPct } from './stats.js'

export const COLUMNS = [
  {
    key: 'read',
    title: 'Read',
    blurb: 'Clean the text, tell the languages apart word by word, bring both scripts together.',
    nodes: ['normalize', 'lid', 'translit', 'translate', 'safety'],
  },
  {
    key: 'understand',
    title: 'Understand',
    blurb: 'Find what is being asked, about which crop, pest or place, and what was said before.',
    nodes: ['intent', 'entities', 'ontology', 'state'],
  },
  {
    key: 'retrieve',
    title: 'Retrieve',
    blurb: 'Search expert answers two ways, rerank them, keep only the sentences that answer.',
    nodes: ['sparse', 'dense', 'rerank', 'compress', 'live'],
  },
  {
    key: 'answer',
    title: 'Answer',
    blurb: 'Write only from those sentences, check every claim against its source, cite it.',
    nodes: ['generate', 'verify', 'cite'],
  },
]

export const NODES = {
  normalize: {
    label: 'Normalise and tokenise',
    stage: 'normalize',
    how: 'Unicode clean-up, Devanagari nukta and matra folding, and a tokeniser that keeps doses such as 12:32:16, 2,4-D and ₹2,610 in one piece.',
    model: 'Rules',
  },
  lid: {
    label: 'Language of every word',
    stage: 'lid',
    how: 'Each token is tagged Hindi, English or neither, and the Code-Mixing Index measures how mixed the sentence is. The reply follows the farmer’s own style.',
    model: 'CRF over character n-grams',
    metric: (h) => h.lid != null && `${fmtPct(h.lid)} token accuracy on the HingLID test set`,
  },
  translit: {
    label: 'Transliteration',
    stage: 'translit',
    how: 'Devanagari words are romanised so “गेहूं” and “gehun” reach the same index and the same ontology entry.',
    model: 'Character-level Transformer trained on Dakshina',
    metric: (h) => h.translit != null && `${fmtPct(h.translit)} top-1 accuracy, Devanagari to Roman`,
  },
  translate: {
    label: 'Other Indian languages',
    stage: 'translate',
    how: 'Tamil, Telugu, Bengali, Marathi, Gujarati, Punjabi and others are translated to English for retrieval, with numbers and chemical names locked in place, and the answer is translated back.',
    model: 'NLLB-200 (600M)',
  },
  safety: {
    label: 'Safety gate',
    stage: 'safety',
    how: 'Distress goes straight to Tele-MANAS 14416, poisoning to the AIIMS poison centre; harmful requests and prompt injection are refused before anything else runs.',
    model: 'Pattern rules',
  },
  intent: {
    label: 'Intent',
    stage: 'nlu',
    how: 'What kind of question is it: pest or disease, fertiliser, weather, price, scheme, seeds? Keyword rules may override the model, and the trace says when they do.',
    model: 'MuRIL joint model blended with TF-IDF logistic regression',
    metric: (h) => h.intent != null && `${fmtPct(h.intent)} accuracy on held-out KCC and MASSIVE questions`,
  },
  entities: {
    label: 'Entities',
    stage: 'nlu',
    how: 'Crops, pests, diseases, symptoms, chemicals, fertilisers, places and schemes, found by a gazetteer and a neural tagger together.',
    model: 'Gazetteer + MuRIL token classifier',
  },
  ontology: {
    label: 'Ontology mapping',
    stage: 'nlu',
    how: '“gehun”, “gehu”, “गेहूं” and “wheat” resolve to one concept id. Crop names carry Wikidata labels in ten Indian languages.',
    model: 'Exact, phonetic and fuzzy matching',
    metric: (h) => h.aliases != null && `${h.aliases.toLocaleString('en-IN')} aliases for ${h.concepts?.toLocaleString('en-IN')} concepts`,
  },
  state: {
    label: 'Dialogue memory',
    stage: 'state',
    how: 'Keeps the crop and place across turns, understands “aur chana ka?” and “iske liye”, and asks when a needed detail is missing.',
    model: 'Slot tracking with ellipsis and pronoun resolution',
  },
  sparse: {
    label: 'Keyword search',
    stage: 'retrieval',
    how: 'BM25 over Devanagari and romanised text finds answers that share the farmer’s words.',
    model: 'BM25',
  },
  dense: {
    label: 'Meaning search',
    stage: 'retrieval',
    how: 'Multilingual sentence embeddings find answers that mean the same thing in other words or another script.',
    model: 'multilingual-e5-small + FAISS',
  },
  rerank: {
    label: 'Neural rerank',
    stage: 'retrieval',
    how: 'Reciprocal-rank fusion, a cross-encoder and crop and state boosts, with weights tuned on held-out questions.',
    model: 'mMiniLM cross-encoder + learned fusion',
    metric: (h) => h.searchMs != null && `${Math.round(h.searchMs)} ms median for the whole search`,
  },
  compress: {
    label: 'Compression',
    stage: 'compress',
    how: 'Only the sentences that answer the question are kept. Passages recommending banned pesticides are dropped.',
    model: 'Sentence scoring with e5',
  },
  live: {
    label: 'Live data',
    stage: 'service',
    how: 'Weather questions go to Open-Meteo with agromet advice, prices to notified MSP and Agmarknet, news to Google News.',
    model: 'Open-Meteo, MSP tables, Agmarknet, RSS',
  },
  generate: {
    label: 'Constrained writing',
    stage: 'generate',
    how: 'The language model may only write numbers that appear in its sources, only in the reply’s script, and never a banned pesticide name.',
    model: 'Qwen3-4B-Instruct, 4-bit',
  },
  verify: {
    label: 'Faithfulness check',
    stage: 'verify',
    how: 'Every sentence is compared with the passage it cites. Unsupported sentences are dropped; a draft that fails falls back to quoting the sources.',
    model: 'Embedding + lexical support, number check',
  },
  cite: {
    label: 'Cited answer',
    stage: 'answer',
    how: 'Numbered citations to KCC records, scheme guidelines or live data, with follow-up questions in the farmer’s language.',
    model: '',
  },
}

export const OFFLINE = [
  {
    key: 'models',
    steps: ['KCC call records', 'Weak labels, cleaned', 'Trained models'],
    feeds: 'read understand',
    note: 'Query types and crop fields become intent and entity labels; confident learning removes likely label errors before training language ID, intent, NER and transliteration models.',
  },
  {
    key: 'index',
    steps: ['Expert answers, schemes, disease library', 'Embeddings', 'BM25 and FAISS indices'],
    feeds: 'retrieve',
    note: 'Answers are indexed in both scripts. Questions used for evaluation are never part of the index text.',
  },
]

/** Node status from the stage events seen so far. */
export function nodeStatus(id, stages, { running, answered, last }) {
  const st = NODES[id].stage
  const seen = st === 'answer' ? answered : !!stages[st]
  if (seen) return last === st ? 'current' : 'done'
  if (!running && (answered || Object.keys(stages).length)) return 'skipped'
  return 'idle'
}

export const STAGE_ORDER = ['normalize', 'lid', 'translate', 'safety', 'translit', 'nlu', 'state', 'route', 'retrieval', 'compress', 'service', 'generate', 'verify', 'answer']
