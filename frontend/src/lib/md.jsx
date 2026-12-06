import { Fragment } from 'react'

// A deliberately small Markdown subset for advisor answers: paragraphs, "- " lists, "> " notes,
// **bold**, *italic*, [n] citation markers and bare links. Text is rendered as React text (never HTML).
const INLINE = /(\*\*[^*\n]+\*\*|\*[^*\s][^*\n]*?\*|\[\d{1,2}\]|https?:\/\/[^\s)]+)/g

function inline(s, onCite, keyBase) {
  const out = []
  let last = 0
  let k = 0
  let m
  INLINE.lastIndex = 0
  while ((m = INLINE.exec(s))) {
    if (m.index > last) out.push(s.slice(last, m.index))
    const tok = m[0]
    const key = `${keyBase}-${k++}`
    if (tok.startsWith('**')) out.push(<strong key={key}>{tok.slice(2, -2)}</strong>)
    else if (tok.startsWith('[')) {
      const n = Number(tok.slice(1, -1))
      out.push(
        <button key={key} type="button" className="cite" onClick={() => onCite?.(n)} aria-label={`Show source ${n}`}>
          {n}
        </button>,
      )
    } else if (tok.startsWith('http')) {
      out.push(
        <a key={key} href={tok} target="_blank" rel="noreferrer">
          {tok.replace(/^https?:\/\/(www\.)?/, '').slice(0, 42)}
        </a>,
      )
    } else out.push(<em key={key}>{tok.slice(1, -1)}</em>)
    last = m.index + tok.length
  }
  if (last < s.length) out.push(s.slice(last))
  return out
}

export function Markdown({ text = '', onCite, className = '' }) {
  const blocks = []
  let list = null
  let para = []
  const flushPara = () => {
    if (para.length) blocks.push({ t: 'p', lines: para })
    para = []
  }
  const flushList = () => {
    if (list) blocks.push({ t: 'ul', items: list })
    list = null
  }
  for (const raw of text.split('\n')) {
    const line = raw.trimEnd()
    if (/^\s*[-*•]\s+/.test(line)) {
      flushPara()
      ;(list ||= []).push(line.replace(/^\s*[-*•]\s+/, ''))
    } else if (/^\s*>\s?/.test(line)) {
      flushPara()
      flushList()
      blocks.push({ t: 'note', text: line.replace(/^\s*>\s?/, '') })
    } else if (!line.trim()) {
      flushPara()
      flushList()
    } else {
      flushList()
      para.push(line)
    }
  }
  flushPara()
  flushList()
  return (
    <div className={`md ${className}`}>
      {blocks.map((b, i) =>
        b.t === 'ul' ? (
          <ul key={i}>
            {b.items.map((it, j) => (
              <li key={j}>{inline(it, onCite, `${i}-${j}`)}</li>
            ))}
          </ul>
        ) : b.t === 'note' ? (
          <p key={i} className="md-note">
            {inline(b.text, onCite, `${i}`)}
          </p>
        ) : (
          <p key={i}>
            {b.lines.map((l, j) => (
              <Fragment key={j}>
                {j > 0 && <br />}
                {inline(l, onCite, `${i}-${j}`)}
              </Fragment>
            ))}
          </p>
        ),
      )}
    </div>
  )
}
