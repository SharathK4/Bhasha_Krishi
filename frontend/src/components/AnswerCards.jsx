import { External, WeatherGlyph } from './Icons.jsx'
import { fmtInt } from '../lib/stats.js'

const day = (iso) => {
  const d = new Date(`${iso}T00:00:00`)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric' })
}
const rupee = (n) => (n == null ? '–' : `₹${fmtInt(n)}`)
const host = (u) => {
  try {
    return new URL(u).hostname.replace(/^www\./, '')
  } catch {
    return u
  }
}

function Source({ href, children }) {
  if (!href) return <p className="card-src">{children}</p>
  return (
    <p className="card-src">
      <a href={href} target="_blank" rel="noreferrer">
        {children} <External />
      </a>
    </p>
  )
}

function Weather({ w }) {
  const loc = w.location || {}
  const cur = w.current || {}
  return (
    <div className="acard acard--weather">
      <div className="wx-now">
        <WeatherGlyph summary={cur.summary} size={34} />
        <div>
          <p className="wx-place">
            {loc.name}
            {loc.state ? `, ${loc.state}` : ''}
          </p>
          <p className="wx-cur">
            <span className="wx-temp">{Math.round(cur.temp)}°</span> {cur.summary}, humidity {cur.humidity}%, wind {cur.wind} km/h
          </p>
        </div>
      </div>
      <ol className="wx-days">
        {(w.days || []).slice(0, 7).map((d) => (
          <li key={d.date}>
            <span className="wx-d">{day(d.date)}</span>
            <WeatherGlyph summary={d.summary} size={22} />
            <span className="wx-t">
              {Math.round(d.tmax)}° <span>{Math.round(d.tmin)}°</span>
            </span>
            <span className={`wx-r ${d.rain_prob >= 50 ? 'is-wet' : ''}`}>{d.rain_prob != null ? `${d.rain_prob}%` : ''}</span>
          </li>
        ))}
      </ol>
      <Source href={w.source_url}>{w.source || 'Open-Meteo'}</Source>
    </div>
  )
}

function Msp({ rows }) {
  return (
    <div className="acard">
      <table className="tbl">
        <thead>
          <tr>
            <th scope="col">Crop</th>
            <th scope="col">Season</th>
            <th scope="col" className="r">
              MSP / quintal
            </th>
            <th scope="col" className="r">
              Change
            </th>
            <th scope="col" className="r">
              Over cost
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={`${r.key}-${r.season}`}>
              <td>{r.crop}</td>
              <td>{r.season}</td>
              <td className="r num">{rupee(r.msp)}</td>
              <td className="r num">{r.increase != null ? `+${rupee(r.increase)}` : '–'}</td>
              <td className="r num">{r.margin_pct != null ? `${r.margin_pct}%` : '–'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <Source href={rows[0]?.sources?.[0]}>Cabinet (CCEA) decision {rows[0]?.decision_date}</Source>
    </div>
  )
}

function MspTable({ seasons }) {
  return (
    <div className="acard">
      {seasons.map((s) => (
        <div key={s.season} className="msp-season">
          <p className="acard-h">
            {s.season} <span>decided {s.decision_date}</span>
          </p>
          <ul className="msp-grid">
            {(s.crops || []).map((c) => (
              <li key={c.crop}>
                <span>{c.crop}</span>
                <span className="num">{rupee(c.msp)}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}

function Mandi({ m }) {
  if (!m) return null
  if (!m.ok)
    return (
      <div className="acard acard--quiet">
        <p>
          Mandi prices for {m.commodity}: {m.reason || 'not available right now'}.
        </p>
      </div>
    )
  return (
    <div className="acard">
      <table className="tbl">
        <thead>
          <tr>
            <th scope="col">Mandi</th>
            <th scope="col">Variety</th>
            <th scope="col" className="r">
              Modal
            </th>
            <th scope="col" className="r">
              Range
            </th>
          </tr>
        </thead>
        <tbody>
          {m.rows.slice(0, 8).map((r, i) => (
            <tr key={i}>
              <td>
                {r.market}
                <span className="sub">
                  {r.district}, {r.state}
                </span>
              </td>
              <td>{r.variety}</td>
              <td className="r num">{rupee(r.modal)}</td>
              <td className="r num">
                {rupee(r.min)}–{rupee(r.max)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <Source href={m.source_url}>
        {m.source}, fetched {m.fetched_at}
      </Source>
    </div>
  )
}

function Scheme({ s }) {
  const rows = [
    ['Benefit', s.benefit],
    ['Who can apply', s.eligibility],
    ['How to apply', s.how_to_apply],
    ['Latest', s.latest],
    ['Helpline', s.helpline],
  ].filter(([, v]) => v)
  return (
    <div className="acard acard--scheme">
      <p className="acard-h">
        {s.name} <span>{s.level}</span>
      </p>
      <dl className="scheme-dl">
        {rows.map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
      {s.portal && <Source href={s.portal}>{host(s.portal)}</Source>}
    </div>
  )
}

function News({ n }) {
  if (!n?.items?.length) return null
  return (
    <div className="acard">
      <ul className="news">
        {n.items.slice(0, 6).map((it, i) => (
          <li key={i}>
            <a href={it.link} target="_blank" rel="noreferrer">
              {it.title}
            </a>
            <span>
              {it.source}
              {it.published ? `, ${new Date(it.published).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}` : ''}
            </span>
          </li>
        ))}
      </ul>
      <p className="card-src">
        {n.source}, fetched {n.fetched_at}
      </p>
    </div>
  )
}

function Helplines({ list }) {
  return (
    <div className="acard acard--help">
      <ul className="help">
        {list.map((h) => (
          <li key={h.name}>
            <span>{h.name}</span>
            <a className="num" href={`tel:${h.number.split('/')[0].replace(/[^0-9]/g, '')}`}>
              {h.number}
            </a>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function AnswerCards({ cards }) {
  if (!cards) return null
  return (
    <>
      {cards.helplines && <Helplines list={cards.helplines} />}
      {cards.weather && <Weather w={cards.weather} />}
      {cards.msp?.length > 0 && <Msp rows={cards.msp} />}
      {cards.mandi && <Mandi m={cards.mandi} />}
      {cards.msp_table && <MspTable seasons={cards.msp_table} />}
      {cards.scheme && <Scheme s={cards.scheme} />}
      {cards.news && <News n={cards.news} />}
    </>
  )
}
