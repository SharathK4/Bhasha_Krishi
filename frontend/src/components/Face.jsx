// The advisor's face: an ink-drawn character with a wheat sprig. It blinks when idle, looks up with
// thought dots while the pipeline runs, and its mouth moves while the answer streams in.
export default function Face({ state = 'idle', size = 40, title }) {
  return (
    <svg
      className={`face face--${state}`}
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role={title ? 'img' : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      <g className="face-sprig">
        <path className="face-stalk" d="M45.5 20.5C49 14 52.5 9.5 57.5 5" />
        {[
          [49.2, 14.6, -28],
          [52, 11.2, -36],
          [54.7, 8.3, -44],
          [51.7, 16.4, 52],
          [54.6, 13, 44],
          [57.2, 10.2, 36],
          [58.6, 4.6, -40],
        ].map(([x, y, r], i) => (
          <ellipse key={i} cx={x} cy={y} rx="1.5" ry="2.7" transform={`rotate(${r} ${x} ${y})`} />
        ))}
      </g>
      <path
        className="face-head"
        d="M31.6 9.6c11.7-.3 21 8.6 21.4 20.6.4 12.5-8.2 23.1-20.7 23.6C19.8 54.3 10.7 45 10.4 32.7 10.1 20.3 19.5 9.9 31.6 9.6z"
      />
      <path
        className="face-hair"
        d="M11.2 30.2C10.4 17.8 19.4 9.4 31.8 9.5c9.4.1 17 5.6 20.4 13.7-5.9-4.4-13.6-5.5-20.6-3.3-6.4 2-11.5 6.3-14.6 11.6-1.9.6-4.7.4-5.8-1.3z"
      />
      <g className="face-brows">
        <path d="M20.8 29.4c1.7-1 3.7-1.2 5.5-.5" />
        <path d="M37.4 28.9c1.8-.7 3.9-.5 5.4.6" />
      </g>
      <g className="face-eyes">
        <ellipse cx="24.4" cy="34.6" rx="2.1" ry="2.7" />
        <ellipse cx="39.6" cy="34.6" rx="2.1" ry="2.7" />
      </g>
      <path className="face-nose" d="M32.6 36.2c-.7 2.2-1.3 3.7-.3 4.4.7.4 1.7.3 2.4-.1" />
      <path className="face-mouth" d="M26.8 45c3 2.3 7.3 2.4 10.6.2" />
      <circle className="face-cheek" cx="19.6" cy="41.4" r="2.9" />
      <circle className="face-cheek" cx="44.6" cy="41.4" r="2.9" />
      <g className="face-think">
        <circle cx="55.5" cy="27" r="1.7" />
        <circle cx="59" cy="22" r="1.3" />
        <circle cx="61.6" cy="17.4" r="1" />
      </g>
    </svg>
  )
}
