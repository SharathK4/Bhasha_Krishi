import { useEffect, useState } from 'react'

// Inlines one of the generated etchings (frontend/tools/etch.py) so its layers can be revealed in order.
// The SVG files are our own output, never user content.
export default function Etching({ src, label, className = '', ratio }) {
  const [svg, setSvg] = useState('')
  const [drawn, setDrawn] = useState(false)

  useEffect(() => {
    let live = true
    fetch(src)
      .then((r) => r.text())
      .then((t) => live && setSvg(t))
      .catch(() => {})
    return () => {
      live = false
    }
  }, [src])

  useEffect(() => {
    if (!svg) return
    let id = requestAnimationFrame(() => {
      id = requestAnimationFrame(() => setDrawn(true))
    })
    return () => cancelAnimationFrame(id)
  }, [svg])

  return (
    <div
      className={`etching ${drawn ? 'is-drawn' : ''} ${className}`}
      style={ratio ? { aspectRatio: ratio } : undefined}
      role="img"
      aria-label={label}
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  )
}
