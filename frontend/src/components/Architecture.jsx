import { COLUMNS, NODES, OFFLINE, nodeStatus } from '../lib/pipeline.js'
import { fmtMs } from '../lib/stats.js'

// The system diagram. Nodes light up from real stage events: on the landing page while a sample question
// runs, and in the advisor beside every answer.
export default function Architecture({ stages = {}, running = false, answered = false, last = '', selected, onSelect, compact = false }) {
  return (
    <div className={`arch ${compact ? 'arch--compact' : ''} ${running ? 'is-running' : ''}`}>
      <div className="arch-cols">
        {COLUMNS.map((col, ci) => (
          <div className="arch-col" key={col.key}>
            {ci > 0 && (
              <svg className="arch-link" viewBox="0 0 40 12" aria-hidden="true">
                <path d="M1 6c10-5 22-5 34 0M30 2.5l5 3.5-5 3.5" />
              </svg>
            )}
            <div className="arch-col-head">
              <span className="arch-step" aria-hidden="true">
                <span>{ci + 1}</span>
              </span>
              <h3>{col.title}</h3>
              {!compact && <p>{col.blurb}</p>}
            </div>
            <ul className="arch-nodes">
              {col.nodes.map((id) => {
                const n = NODES[id]
                const st = nodeStatus(id, stages, { running, answered, last })
                const ms = stages[n.stage]?.ms
                return (
                  <li key={id}>
                    <button
                      type="button"
                      className={`arch-node is-${st} ${selected === id ? 'is-selected' : ''}`}
                      onClick={() => onSelect?.(id)}
                      aria-pressed={selected === id}
                      title={compact ? n.how : undefined}
                    >
                      <span className="seed" aria-hidden="true" />
                      <span className="arch-label">{n.label}</span>
                      {!compact && ms != null && st !== 'idle' && <span className="arch-ms">{fmtMs(ms)}</span>}
                    </button>
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </div>
      {!compact && (
        <div className="arch-offline" aria-label="Prepared offline">
          {OFFLINE.map((row) => (
            <div key={row.key} className={`off-row off-row--${row.key}`}>
              <svg className="off-up" viewBox="0 0 12 40" aria-hidden="true">
                <path d="M6 39V3M2.5 7 6 2.5 9.5 7" />
              </svg>
              <ol className="off-steps">
                {row.steps.map((s, i) => (
                  <li key={s}>
                    {i > 0 && (
                      <span className="off-arrow" aria-hidden="true">
                        →
                      </span>
                    )}
                    <span className="off-step">{s}</span>
                  </li>
                ))}
              </ol>
              <p className="off-note">{row.note}</p>
            </div>
          ))}
          <span className="off-label">Prepared offline</span>
        </div>
      )}
    </div>
  )
}
