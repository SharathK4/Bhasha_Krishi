// Line icons drawn to match the etching: round caps, 1.5px strokes, currentColor.
const base = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.5, strokeLinecap: 'round', strokeLinejoin: 'round' }

export const Arrow = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 16 16" aria-hidden="true" {...base}>
    <path d="M3 8h10M9 4l4 4-4 4" />
  </svg>
)

export const ArrowUp = ({ size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 16 16" aria-hidden="true" {...base} strokeWidth="1.7">
    <path d="M8 13V3M4 7l4-4 4 4" />
  </svg>
)

export const Square = ({ size = 12 }) => (
  <svg width={size} height={size} viewBox="0 0 12 12" aria-hidden="true">
    <rect x="1.5" y="1.5" width="9" height="9" rx="2" fill="currentColor" />
  </svg>
)

export const Plus = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 16 16" aria-hidden="true" {...base}>
    <path d="M8 3v10M3 8h10" />
  </svg>
)

export const External = ({ size = 11 }) => (
  <svg width={size} height={size} viewBox="0 0 12 12" aria-hidden="true" {...base} strokeWidth="1.3">
    <path d="M5 2.5H2.5v7h7V7M7 2.5h2.5V5M9.5 2.5 5.5 6.5" />
  </svg>
)

export const Upload = ({ size = 22 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" {...base}>
    <path d="M12 15V4M7.5 8.5 12 4l4.5 4.5M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15" />
  </svg>
)

export const Close = ({ size = 12 }) => (
  <svg width={size} height={size} viewBox="0 0 12 12" aria-hidden="true" {...base}>
    <path d="M3 3l6 6M9 3l-6 6" />
  </svg>
)

/** Two wheat ears crossed, in the place of The Club's crossed flags. */
export const CrossedWheat = ({ size = 46, className = '' }) => (
  <svg className={className} width={size} height={size * 0.62} viewBox="0 0 74 46" aria-hidden="true">
    <g fill="currentColor">
      {[-1, 1].map((s) => (
        <g key={s} transform={`translate(37 23) scale(${s} 1) rotate(-38)`}>
          <rect x="-0.8" y="-4" width="1.6" height="30" rx="0.8" />
          {[0, 1, 2, 3].map((k) => (
            <g key={k}>
              <ellipse cx="-3.1" cy={-6 - k * 4.6} rx="2.1" ry="3.4" transform={`rotate(-24 -3.1 ${-6 - k * 4.6})`} />
              <ellipse cx="3.1" cy={-6 - k * 4.6} rx="2.1" ry="3.4" transform={`rotate(24 3.1 ${-6 - k * 4.6})`} />
            </g>
          ))}
          <ellipse cx="0" cy="-25" rx="1.9" ry="3.3" />
        </g>
      ))}
    </g>
  </svg>
)

const W = { ...base, strokeWidth: 1.4 }
export function WeatherGlyph({ summary = '', size = 26 }) {
  const s = summary.toLowerCase()
  const sun = (
    <g>
      <circle cx="12" cy="12" r="4" />
      {[0, 45, 90, 135, 180, 225, 270, 315].map((a) => (
        <path key={a} d="M12 3.2v2" transform={`rotate(${a} 12 12)`} />
      ))}
    </g>
  )
  const cloud = <path d="M7.5 18.5h9a3.5 3.5 0 0 0 .3-7 5 5 0 0 0-9.6 1.2A3 3 0 0 0 7.5 18.5z" />
  let body
  if (/thunder/.test(s)) body = (<g>{cloud}<path d="M12 19.5l-1.5 2.5h2.5l-1.5 2.5" /></g>)
  else if (/rain|drizzle|shower/.test(s)) body = (<g>{cloud}<path d="M9 20.5l-.8 1.6M12.5 20.5l-.8 1.6M16 20.5l-.8 1.6" /></g>)
  else if (/snow/.test(s)) body = (<g>{cloud}<path d="M10 21.5h.01M13 21.5h.01M16 21.5h.01" /></g>)
  else if (/fog/.test(s)) body = <path d="M5 10h14M3.5 13.5h17M6 17h12" />
  else if (/overcast|cloudy/.test(s) && !/partly|mainly/.test(s)) body = cloud
  else if (/partly|mainly/.test(s)) body = (<g transform="translate(-2.5 -3) scale(.8)">{sun}</g>)
  else body = sun
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" {...W}>
      {/partly|mainly/.test(s) ? (<g><g transform="translate(-3 -3.5) scale(.75)">{sun}</g>{cloud}</g>) : body}
    </svg>
  )
}
