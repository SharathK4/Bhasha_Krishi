// Builds deck.html: 12 slides of 1920x1080, every number taken from the project's own evaluation files and live runs.
const fs = require('fs')

const A = (f) => 'assets/' + f
const IN = (n) => {
  // Indian digit grouping: 1109500 -> 11,09,500
  const s = String(n), last3 = s.slice(-3), rest = s.slice(0, -3)
  return rest ? rest.replace(/\B(?=(\d{2})+(?!\d))/g, ',') + ',' + last3 : last3
}
function etch(name, { color = '#33291f', dropSky = false, cls = '', style = '' } = {}) {
  let s = fs.readFileSync(A(`etch-${name}.svg`), 'utf8').replace(/^<\?xml[^>]*>\s*/, '')
  if (dropSky) s = s.replace(/<g id="sky"[\s\S]*?<\/g>/, '')
  s = s.replace('stroke="#33291f"', `stroke="${color}"`)
  return s.replace('<svg ', `<svg class="etch ${cls}" style="${style}" preserveAspectRatio="xMidYMid meet" `)
}

// ---- the code-switch wave: a sine that turns from saffron (Hindi) into indigo (English) ----
let gid = 0
function wavePath(w, h, cycles, pad = 4, n = 260) {
  const mid = h / 2, amp = h / 2 - pad
  let d = ''
  for (let i = 0; i <= n; i++) {
    const x = pad + (i / n) * (w - 2 * pad)
    const y = mid - amp * Math.sin((i / n) * cycles * 2 * Math.PI)
    d += (i ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1)
  }
  return d
}
function wave({ w, h = 40, cycles = 2.5, sw = 4, from = '#C76A12', to = '#2F6FBF', cls = '', style = '' }) {
  const id = 'wg' + ++gid
  return `<svg class="wave ${cls}" style="${style}" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" x2="${w}" y1="0" y2="0" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="${from}"/><stop offset=".44" stop-color="${from}"/><stop offset=".56" stop-color="${to}"/><stop offset="1" stop-color="${to}"/></linearGradient></defs><path d="${wavePath(w, h, cycles, sw)}" fill="none" stroke="url(#${id})" stroke-width="${sw}" stroke-linecap="round"/></svg>`
}
const folio = (n) => `<div class="folio sans">${n}</div>`

// ---------------------------------------------------------------- slide 3: what farmers ask (kcc_stats.json)
const TOPICS = [
  ['Pests and diseases', 103837], ['Weather', 47890], ['Fertiliser', 33193], ['Growing practice', 32504],
  ['Government schemes', 27040], ['Seeds and varieties', 17214], ['Market prices', 11737], ['Weeds', 6250],
  ['Animal care', 3159], ['Machinery', 2985], ['Soil testing', 1373],
]
const topicRows = TOPICS.map(([k, v], i) => `
  <div class="trow${i === 0 ? ' top' : ''}"><span class="tk">${k}</span><span class="tb"><i style="width:${((v / 103837) * 100).toFixed(2)}%"></i></span><span class="tv">${IN(v)}</span></div>`).join('')

// ---------------------------------------------------------------- slide 6: a ploughed field drawn in perspective
function field() {
  const VP = { x: 1330, y: 318 }, H = 332, W = 1920, B = 1080
  let lines = ''
  for (let k = -17; k <= 13; k++) {
    const xb = VP.x + k * 142
    const t = (H - VP.y) / (B - VP.y)
    const xt = VP.x + (xb - VP.x) * t
    lines += `M${xb.toFixed(1)} ${B}L${xt.toFixed(1)} ${H}`
  }
  // sprouts along the furrows, bigger as they come closer
  let sprouts = ''
  const rowsY = []
  for (let y = H + 16, step = 9; y < B + 20; y += step, step *= 1.2) rowsY.push(y)
  let seed = 7
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647)
  const f = (v) => v.toFixed(1)
  for (let k = -17; k <= 13; k++) {
    const xb = VP.x + (k + 0.5) * 142
    for (const y0 of rowsY) {
      if (rnd() < 0.18) continue
      const y = y0 + (rnd() - 0.5) * 6
      const t = (y - VP.y) / (B - VP.y)
      const x = VP.x + (xb - VP.x) * t + (rnd() - 0.5) * 60 * t
      if (x < -20 || x > W + 20) continue
      const s = (2 + 24 * t) * (0.7 + rnd() * 0.6)
      const blades = 3 + Math.floor(rnd() * 3)
      for (let i = 0; i < blades; i++) {
        const ang = (i / (blades - 1) - 0.5) * 1.5 + (rnd() - 0.5) * 0.3
        const len = s * (0.65 + rnd() * 0.45) * (1 - Math.abs(ang) * 0.25)
        const ex = x + Math.sin(ang) * len, ey = y - Math.cos(ang) * len
        const cx = x + Math.sin(ang) * len * 0.2, cy = y - len * 0.75
        sprouts += `M${f(x)} ${f(y)}Q${f(cx)} ${f(cy)} ${f(ex)} ${f(ey)}`
      }
    }
  }
  // a low, slightly uneven horizon
  let hz = `M0 ${H}`
  for (let x = 0; x <= W; x += 24) hz += `L${x} ${(H - 1.6 * Math.sin(x / 61) - 1.1 * Math.sin(x / 17)).toFixed(1)}`
  return `<svg class="field" width="${W}" height="${B}" viewBox="0 0 ${W} ${B}" aria-hidden="true">
    <path d="${lines}" stroke="#33291f" stroke-opacity=".34" stroke-width="1.3" fill="none"/>
    <path d="${sprouts}" stroke="#5D583D" stroke-opacity=".55" stroke-width="1.1" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="${hz}" stroke="#33291f" stroke-opacity=".55" stroke-width="1.3" fill="none"/>
  </svg>`
}
const DEPTH = [
  { y: 948, n: '1,61,490', s: 150, c: 'answers in the library, from the Kisan Call Centre, myScheme and PlantVillage' },
  { y: 720, n: '192', s: 112, c: 'found by keyword search and by meaning, 100 each, then merged' },
  { y: 556, n: '30', s: 84, c: 're-read closely by a cross-encoder' },
  { y: 434, n: '5', s: 62, c: 'handed to the writer, each one numbered for citation' },
]
const depthRows = DEPTH.map((d) => `
  <div class="drow" style="top:${d.y}px"><b class="serif" style="font-size:${d.s}px">${d.n}</b><span class="sans">${d.c}</span></div>`).join('')

// ---------------------------------------------------------------- slide 9: dot plots against baselines (summary.json)
function dotRow({ y, title, cap, lo, hi, ticks, pts }) {
  const X0 = 760, X1 = 1700
  const sx = (v) => X0 + ((v - lo) / (hi - lo)) * (X1 - X0)
  const tk = `<line x1="${X0}" x2="${X0}" y1="-9" y2="9" stroke="#B9AE98" stroke-width="1.6"/><line x1="${X1}" x2="${X1}" y1="-9" y2="9" stroke="#B9AE98" stroke-width="1.6"/>`
    + `<text x="${X0 - 18}" y="7" text-anchor="end" class="tick">${lo}%</text><text x="${X1 + 18}" y="7" text-anchor="start" class="tick">${hi}%</text>`
  const dots = pts.map((p) => {
    const x = sx(p.v), up = p.up
    const lab = `<text x="${x}" y="${up ? -34 : 58}" text-anchor="${p.anchor || 'middle'}" class="${p.ours ? 'dl ours' : 'dl'}">${p.name}<tspan class="dv" dx="10">${p.v.toFixed(p.dp ?? 1)}%</tspan></text>`
    return p.ours
      ? `<circle cx="${x}" cy="0" r="17" fill="#C76A12" stroke="#F7F2E6" stroke-width="4"/>${lab}`
      : `<circle cx="${x}" cy="0" r="11" fill="#F7F2E6" stroke="#8C8170" stroke-width="2.4"/>${lab}`
  }).join('')
  return `
  <div class="mrow" style="top:${y}px"><div class="mt serif">${title}</div><div class="mc sans">${cap}</div></div>
  <svg class="mplot" style="top:${y + 30}px" width="1920" height="140" viewBox="0 -70 1920 140" aria-hidden="true">
    <line x1="${X0}" x2="${X1}" y1="0" y2="0" stroke="#CFC4AC" stroke-width="2"/>${tk}${dots}
  </svg>`
}
const measured = [
  dotRow({ y: 290, title: 'Language of each word', cap: 'accuracy, 1,93,547 test words', lo: 96.5, hi: 98.5, ticks: [96.5, 97.5, 98.5],
    pts: [{ name: 'character n-grams', v: 96.99, dp: 1, up: false }, { name: 'MuRIL', v: 97.56, up: false }, { name: 'CRF, ours', v: 98.18, ours: true, up: true }] }),
  dotRow({ y: 505, title: 'Topic of the question', cap: 'accuracy, 13,110 test questions, 14 topics', lo: 79, hi: 82.5, ticks: [79, 80.5, 82],
    pts: [{ name: 'naive Bayes', v: 79.27, up: false }, { name: 'MuRIL', v: 80.69, up: false }, { name: 'linear SVM', v: 81.77, up: false, anchor: 'end' }, { name: 'ensemble, ours', v: 81.98, ours: true, up: true, anchor: 'start' }] }),
  dotRow({ y: 720, title: 'Devanagari to Roman', cap: 'exact words, Dakshina test set', lo: 60, hi: 82.5, ticks: [60, 70, 80],
    pts: [{ name: 'hand-written rules', v: 62.95, up: false }, { name: 'Transformer, ours', v: 80.1, ours: true, up: true }] }),
].join('')

// ---------------------------------------------------------------- slide 11: ten languages on a ring
const LANGS = [['हिन्दी', 'Hindi'], ['मराठी', 'Marathi'], ['ગુજરાતી', 'Gujarati'], ['ਪੰਜਾਬੀ', 'Punjabi'], ['বাংলা', 'Bengali'],
  ['ଓଡ଼ିଆ', 'Odia'], ['తెలుగు', 'Telugu'], ['ಕನ್ನಡ', 'Kannada'], ['தமிழ்', 'Tamil'], ['മലയാളം', 'Malayalam']]
const RING = { x: 1310, y: 585, r: 340 }
const ringLabels = LANGS.map(([n, e], i) => {
  const a = -Math.PI / 2 + (i / LANGS.length) * 2 * Math.PI
  const x = RING.x + RING.r * Math.cos(a), y = RING.y + RING.r * Math.sin(a)
  return `<div class="lang" style="left:${x.toFixed(0)}px;top:${y.toFixed(0)}px"><span class="ln">${n}</span><span class="le sans">${e}</span></div>`
}).join('')

// ---------------------------------------------------------------- small tile glyphs (slide 4)
const glyph = {
  read: `<svg width="76" height="40" viewBox="0 0 76 40"><path d="${wavePath(76, 40, 1.5, 3)}" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/></svg>`,
  understand: `<svg width="64" height="44" viewBox="0 0 64 44" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H4v38h10M50 3h10v38H50"/><circle cx="32" cy="22" r="6"/></svg>`,
  retrieve: `<svg width="64" height="44" viewBox="0 0 64 44" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M2 42L32 4M18 42L32 4M32 42V4M46 42L32 4M62 42L32 4"/></svg>`,
  answer: `<svg width="52" height="44" viewBox="0 0 52 44" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><path d="M3 24l14 14L49 6"/></svg>`,
}

const CSS = `
@page { size: 1920px 1080px; margin: 0; }
body { width: 1920px; }
.slide { position: relative; width: 1920px; height: 1080px; overflow: hidden; background: var(--paper); break-after: page; page-break-after: always; }
.slide:last-child { break-after: auto; page-break-after: auto; }
h1, h2 { font-weight: 400; }
.folio { position: absolute; right: 64px; bottom: 50px; font-size: 18px; color: var(--ink-3); letter-spacing: .02em; z-index: 60; }
.dark .folio { color: rgba(242,235,218,.45); }
.etch { display: block; width: 100%; height: auto; }
.h { position: absolute; left: 116px; top: 104px; font-size: 104px; line-height: .98; letter-spacing: -.02em; }
.cap { font-family: var(--sans); font-size: 25px; line-height: 1.5; color: var(--ink-2); }

/* 1 cover */
.s1-etch { position: absolute; left: -60px; right: -60px; bottom: -330px; -webkit-mask-image: linear-gradient(180deg, transparent 0%, transparent 10%, rgba(0,0,0,.35) 18%, #000 34%); mask-image: linear-gradient(180deg, transparent 0%, transparent 10%, rgba(0,0,0,.35) 18%, #000 34%); }
.s1-title { position: absolute; left: 108px; top: 118px; font-size: 268px; line-height: 1; letter-spacing: -.03em; }
.s1-wave { position: absolute; left: 122px; top: 408px; }
.s1-sub { position: absolute; left: 120px; top: 470px; font-size: 58px; color: var(--ink-2); letter-spacing: -.01em; }
.s1-top { position: absolute; left: 122px; top: 70px; font-size: 21px; color: var(--ink-3); letter-spacing: .01em; }

/* 2 the question */
.s2 .h { font-size: 92px; }
.q { position: absolute; left: 116px; top: 360px; font-size: 158px; line-height: 1.34; letter-spacing: -.02em; }
.ql { white-space: nowrap; }
.w { position: relative; display: inline-block; }
.w::after { content: ''; position: absolute; left: 3px; right: 3px; bottom: 6px; height: 9px; border-radius: 5px; }
.w.hi::after { background: var(--saffron); }
.w.en::after { background: var(--indigo); }
.ent { position: relative; display: inline-block; }
.ent::before { content: ''; position: absolute; left: 6px; right: 6px; top: 14px; height: 16px; border: 2px solid var(--ink-3); border-bottom: 0; border-radius: 8px 8px 0 0; }
.ent .lab { position: absolute; left: 6px; bottom: calc(100% - 4px); font-family: var(--sans); font-size: 25px; line-height: 1; letter-spacing: 0; color: var(--ink-2); white-space: nowrap; font-style: normal; }
.ent .lab em { font-family: var(--serif); font-size: 29px; }
.s2-stats { position: absolute; left: 116px; bottom: 104px; display: flex; gap: 88px; align-items: flex-end; }
.s2-stats div { display: flex; flex-direction: column; gap: 8px; }
.s2-stats b { font-family: var(--serif); font-weight: 400; font-size: 96px; line-height: .9; }
.s2-stats span { font-family: var(--sans); font-size: 23px; color: var(--ink-2); display: flex; align-items: center; gap: 10px; }
.dot { width: 14px; height: 14px; border-radius: 50%; display: inline-block; }
.dot.hi { background: var(--saffron); } .dot.en { background: var(--indigo); }
.s2-cap { position: absolute; right: 116px; bottom: 112px; width: 560px; }

/* 3 dark: who asks what */
.s3 { background: #2B241B; color: #F2EBDA; }
.s3 .h { font-size: 74px; color: rgba(242,235,218,.78); }
.s3-num { position: absolute; left: 104px; top: 372px; font-size: 262px; line-height: 1; letter-spacing: -.03em; }
.s3-cap { position: absolute; left: 118px; top: 690px; width: 760px; color: rgba(242,235,218,.66); }
.s3-src { position: absolute; left: 118px; bottom: 104px; font-family: var(--sans); font-size: 19px; color: rgba(242,235,218,.42); }
.s3-chart { position: absolute; left: 1120px; top: 300px; width: 690px; }
.s3-ct { font-size: 22px; color: rgba(242,235,218,.6); margin-bottom: 26px; }
.trow { display: grid; grid-template-columns: 236px 1fr 104px; align-items: center; height: 47px; font-family: var(--sans); font-size: 22px; color: rgba(242,235,218,.8); }
.trow .tb { height: 12px; position: relative; }
.trow .tb i { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 6px; background: rgba(242,235,218,.34); min-width: 12px; }
.trow.top { color: #F2EBDA; }
.trow.top .tb i { background: #E08A3A; }
.trow .tv { text-align: right; font-variant-numeric: tabular-nums; }

/* 4 tiles */
.s4 .h { font-size: 96px; }
.tiles { position: absolute; left: 116px; right: 116px; top: 318px; bottom: 116px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 22px; }
.tile { border-radius: 30px; padding: 40px 40px 42px; display: flex; flex-direction: column; position: relative; }
.tile .g { display: block; height: 44px; margin-bottom: 34px; opacity: .78; }
.tile .tn { font-family: var(--serif); font-size: 66px; line-height: 1; }
.tile .td { font-family: var(--sans); font-size: 23px; line-height: 1.45; margin-top: 18px; max-width: 300px; opacity: .85; }
.tile .tv { font-family: var(--serif); font-size: 168px; line-height: .86; letter-spacing: -.03em; margin-top: auto; }
.tile .tv small { font-size: .42em; letter-spacing: 0; margin-left: 8px; }
.tile .tc { font-family: var(--sans); font-size: 20px; line-height: 1.45; margin-top: 18px; opacity: .78; max-width: 320px; min-height: 87px; }
.t1 { background: #C76A12; color: #FBF3E4; }
.t2 { background: #E2DFC7; color: var(--ink); }
.t3 { background: #5D583D; color: #F4EEDD; }
.t4 { background: #24497F; color: #EEF1F6; }

/* 5 two scripts */
.s5-pair { position: absolute; left: 0; right: 0; top: 330px; display: flex; justify-content: center; align-items: baseline; gap: 80px; }
.s5-w { position: relative; }
.s5-w .big { font-size: 300px; line-height: 1; display: block; }
.s5-w .deva.big { font-size: 250px; }
.s5-sc { position: absolute; top: 700px; transform: translateX(-50%); font-family: var(--sans); font-size: 23px; color: var(--ink-3); }
.s5-arrow { align-self: center; margin-top: 30px; }
.s5-cap { position: absolute; right: 116px; top: 122px; width: 520px; }
.s5-bar { position: absolute; left: 116px; right: 116px; top: 830px; height: 18px; display: flex; gap: 4px; }
.s5-bar i { display: block; height: 100%; border-radius: 9px; }
.s5-leg { position: absolute; left: 116px; right: 116px; top: 874px; display: flex; justify-content: space-between; font-family: var(--sans); font-size: 24px; color: var(--ink-2); }
.s5-leg b { font-family: var(--serif); font-weight: 400; font-size: 52px; color: var(--ink); margin-right: 12px; vertical-align: -6px; }

/* 6 field */
.field { position: absolute; left: 0; top: 0; -webkit-mask-image: linear-gradient(90deg, transparent 0, transparent 40%, #000 66%); mask-image: linear-gradient(90deg, transparent 0, transparent 40%, #000 66%); }
.drow { position: absolute; left: 116px; transform: translateY(-78%); display: flex; align-items: baseline; gap: 26px; }
.drow b { font-weight: 400; line-height: 1; letter-spacing: -.02em; }
.drow span { font-size: 24px; color: var(--ink-2); max-width: 470px; line-height: 1.4; }
.s6-cap { position: absolute; right: 116px; top: 130px; width: 470px; text-align: right; }

/* 7 every line, checked */
.vrows { position: absolute; left: 116px; top: 380px; width: 1688px; }
.arcs { position: absolute; left: 0; top: 0; pointer-events: none; }
.vrow { display: grid; grid-template-columns: 74px 1fr auto; align-items: center; height: 104px; border-top: 1.5px solid var(--rule); }
.vrow:last-child { border-bottom: 1.5px solid var(--rule); }
.vrow .vt { font-family: var(--sans); font-size: 36px; color: var(--ink); white-space: nowrap; }
.vrow .vt .c { display: inline-flex; width: 38px; height: 38px; border-radius: 50%; background: var(--sand); border: 1.5px solid #D8CBAA; font-size: 20px; align-items: center; justify-content: center; margin-left: 8px; vertical-align: 6px; font-weight: 500; }
.vrow .vs { font-family: var(--sans); font-size: 22px; color: var(--ink-3); text-align: right; width: 300px; }
.vrow.kept .vs { color: var(--green); font-weight: 500; }
.vrow.merged .vt { color: rgba(47,38,29,.32); text-decoration: line-through; text-decoration-thickness: 2px; text-decoration-color: rgba(47,38,29,.38); }
.vrow.merged .vt .c { opacity: .55; }
.vi { width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }
.kept .vi { background: var(--green); }
.merged .vi { border: 2px dashed #BCB09A; }
.s7-cap { position: absolute; left: 116px; bottom: 104px; width: 820px; }
.s7-note { position: absolute; right: 116px; bottom: 110px; font-family: var(--sans); font-size: 20px; color: var(--ink-3); text-align: right; }

/* 8 olive: the leaf */
.s8 { background: #5D583D; color: #F4EEDD; }
.lens { position: absolute; left: 190px; top: 200px; width: 660px; height: 660px; }
.lens .disc { position: absolute; inset: 0; border-radius: 50%; overflow: hidden; box-shadow: 0 40px 90px rgba(20,18,10,.35); }
.lens img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.lens img.heat { opacity: .9; }
.lens .ring { position: absolute; inset: -30px; border-radius: 50%; border: 1.5px solid rgba(244,238,221,.42); }
.lens .tick { position: absolute; left: 50%; top: -46px; width: 1.5px; height: 30px; background: rgba(244,238,221,.42); }
.s8-tag { position: absolute; left: 196px; top: 930px; display: flex; align-items: baseline; gap: 22px; font-family: var(--sans); font-size: 23px; color: rgba(244,238,221,.72); }
.s8-tag .deva { font-size: 38px; color: #F4EEDD; }
.s8-h { position: absolute; left: 1080px; top: 190px; font-size: 136px; line-height: 1; letter-spacing: -.02em; }
.s8-num { position: absolute; left: 1068px; top: 392px; font-size: 300px; line-height: 1; letter-spacing: -.04em; color: #E9DB9E; }
.s8-cap { position: absolute; left: 1084px; top: 724px; width: 640px; color: rgba(244,238,221,.74); }

/* 9 measured */
.s9 .h { font-size: 96px; }
.mrow { position: absolute; left: 116px; width: 540px; }
.mrow .mt { font-size: 50px; line-height: 1.05; }
.mrow .mc { font-size: 22px; color: var(--ink-3); margin-top: 10px; }
.mplot { position: absolute; left: 0; }
.mplot .tick { font-family: var(--sans); font-size: 18px; fill: #A39782; }
.mplot .dl { font-family: var(--sans); font-size: 21px; fill: #8C8170; }
.mplot .dl.ours { fill: var(--ink); font-weight: 600; font-size: 23px; }
.mplot .dv { font-weight: 400; }
.s9-foot { position: absolute; left: 116px; bottom: 104px; width: 1200px; font-family: var(--sans); font-size: 20px; color: var(--ink-3); line-height: 1.5; }

/* 10 product */
.s10 .h { font-size: 96px; top: 200px; }
.shot { position: absolute; left: 700px; top: 200px; width: 1110px; border-radius: 22px; overflow: hidden; box-shadow: 0 2px 0 rgba(47,38,29,.04), 0 40px 90px rgba(60,46,25,.16); border: 1.5px solid #E2D8C2; }
.shot img { display: block; width: 100%; }
.s10-cap { position: absolute; left: 116px; top: 470px; width: 500px; }
.s10-note { position: absolute; left: 116px; bottom: 110px; width: 500px; font-family: var(--sans); font-size: 20px; color: var(--ink-3); line-height: 1.5; }

/* 11 languages */
.s11 .h { font-size: 96px; }
.orbit { position: absolute; border-radius: 50%; border: 1.5px dashed #D2C7AF; }
.lang { position: absolute; transform: translate(-50%, -50%); display: flex; flex-direction: column; align-items: center; gap: 2px; background: var(--paper); padding: 6px 14px; }
.lang .ln { font-family: var(--indic); font-size: 50px; line-height: 1.3; color: var(--ink); }
.lang .le { font-size: 18px; color: var(--ink-3); }
.s11-core { position: absolute; left: ${RING.x - 110}px; top: ${RING.y - 110}px; width: 220px; height: 220px; border-radius: 50%; background: var(--sand); display: flex; align-items: center; justify-content: center; }
.s11-core svg { width: 150px; }
.s11-cap { position: absolute; left: 116px; top: 420px; width: 520px; }

/* 12 closing */
.s12-hi { position: absolute; left: 104px; top: 150px; font-family: var(--deva); font-size: 300px; line-height: 1.25; }
.s12-en { position: absolute; left: 120px; top: 530px; font-size: 84px; color: var(--ink-2); }
.s12-wave { position: absolute; left: 122px; top: 660px; }
.s12-etch { position: absolute; right: 40px; bottom: 30px; width: 1000px; }
.s12-foot { position: absolute; left: 120px; bottom: 104px; width: 760px; }
`

const slides = []

// 1 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s1 grain">
  <div class="s1-etch">${etch('hero', { dropSky: true })}</div>
  <div class="s1-top sans">Team 13, BML Munjal University, CSE2707 Natural Language Processing and Text Analytics</div>
  <h1 class="serif s1-title">Bhasha-Krishi</h1>
  ${wave({ w: 700, h: 42, cycles: 3, sw: 5, cls: 's1-wave' })}
  <p class="serif s1-sub">Farm advice in the language of the field.</p>
</section>`)

// 2 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s2 grain">
  <h2 class="serif h">Ask the way you speak.</h2>
  <div class="q serif">
    <div class="ql"><span class="w hi">mere</span> <span class="ent"><span class="w hi">gehu</span><i class="lab">crop, wheat</i></span> <span class="w hi">me</span> <span class="ent"><span class="w en">yellow</span> <span class="w en">rust</span><i class="lab">disease, <em>Puccinia striiformis</em></i></span></div>
    <div class="ql"><span class="w hi">aa</span> <span class="w hi">gaya</span> <span class="w hi">hai</span>, <span class="w hi">kaunsa</span> <span class="w en">spray</span> <span class="w hi">karu</span>?</div>
  </div>
  <div class="s2-stats">
    <div><b>8</b><span><i class="dot hi"></i>Hindi words</span></div>
    <div><b>3</b><span><i class="dot en"></i>English words</span></div>
    <div><b>27.3</b><span>code-mixing index</span></div>
  </div>
  <p class="cap s2-cap">Hindi typed in Roman letters, with English farm words mixed in. Before anything else, a model tags every word with its language.</p>
  ${folio(2)}
</section>`)

// 3 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s3 dark grain">
  <h2 class="serif h">Real farmers.<br>Real questions.</h2>
  <div class="s3-num serif">11,09,500</div>
  <p class="cap s3-cap">calls to the Kisan Call Centre between 2009 and 2025, from 692 districts in 37 states and union territories, answered by agriculture experts.</p>
  <div class="s3-src">Kisan Call Centre transcripts, data.gov.in, Open Government Data licence</div>
  <div class="s3-chart">
    <div class="s3-ct sans">What they asked about, 2,87,182 unique questions</div>${topicRows}
  </div>
  ${folio(3)}
</section>`)

// 4 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s4 grain">
  <h2 class="serif h">Four steps, each one measured.</h2>
  <div class="tiles">
    <div class="tile t1"><span class="g">${glyph.read}</span><div class="tn">Read</div><p class="td">Tags every word as Hindi or English</p><div class="tv">98.2<small>%</small></div><p class="tc">of words tagged correctly, on 1,93,547 test words</p></div>
    <div class="tile t2"><span class="g">${glyph.understand}</span><div class="tn">Understand</div><p class="td">Finds the topic, the crop and the disease</p><div class="tv">82<small>%</small></div><p class="tc">of questions put in the right one of 14 topics</p></div>
    <div class="tile t3"><span class="g">${glyph.retrieve}</span><div class="tn">Retrieve</div><p class="td">Searches 1,61,490 expert answers</p><div class="tv">52<small>ms</small></div><p class="tc">median time for the whole search, keyword and meaning together</p></div>
    <div class="tile t4"><span class="g">${glyph.answer}</span><div class="tn">Answer</div><p class="td">Writes only from what it found</p><div class="tv">0</div><p class="tc">numbers that are not in the sources: the writer can only copy digits it was given</p></div>
  </div>
  ${folio(4)}
</section>`)

// 5 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s5 grain">
  <h2 class="serif h">Two scripts,<br>one language.</h2>
  <p class="cap s5-cap">Half the expert answers are written in Devanagari, half in Roman letters. A character-level Transformer writes each word in the other script, and gets 80.1% of words exactly right.</p>
  <div class="s5-pair">
    <div class="s5-w"><span class="deva big" data-cap="Devanagari">कपास</span></div>
    <svg class="s5-arrow" width="240" height="60" viewBox="0 0 240 60" fill="none" stroke="#8C8170" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${wavePath(240, 60, 1.5, 22).replace(/^M[\d.]+ [\d.]+/, 'M22 30')}"/><path d="M34 18L20 30L34 42M206 18L220 30L206 42"/></svg>
    <div class="s5-w"><span class="serif big" data-cap="Roman letters">kapas</span></div>
  </div>
  <div class="s5-bar"><i style="width:${((81130 / 160000) * 100).toFixed(2)}%;background:#5D583D"></i><i style="flex:1;background:#B3A05A"></i></div>
  <div class="s5-leg"><div><b>81,130</b>answers in Devanagari</div><div><b>78,870</b>in Roman letters</div></div>
  ${folio(5)}
</section>`)

// 6 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s6 grain">
  ${field()}
  <h2 class="serif h">Narrowing the field.</h2>
  <p class="cap s6-cap">For every question, the search goes from the whole library to five answers in a median of 52 milliseconds.</p>
  ${depthRows}
  ${folio(6)}
</section>`)

// 7 ---------------------------------------------------------------------------------------------
const tick = `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>`
const line = 'Propiconazole 25% EC 200 ml/acre 200 litre pani ke sath spray karein'
const chips = (a) => a.map((n) => `<span class="c">${n}</span>`).join('')
slides.push(`<section class="slide s7 grain">
  <h2 class="serif h">Every line, checked.</h2>
  <div class="vrows">
    <div class="vrow kept"><span class="vi">${tick}</span><span class="vt">${line}${chips([1, 2, 4])}</span><span class="vs">kept, 0.97 match</span></div>
    <div class="vrow merged"><span class="vi"></span><span class="vt">${line}<span class="c" style="margin-left:54px">2</span></span><span class="vs">same advice, merged</span></div>
    <div class="vrow merged"><span class="vi"></span><span class="vt">${line}<span class="c" style="margin-left:100px">4</span></span><span class="vs">same advice, merged</span></div>
    <div class="vrow merged"><span class="vi"></span><span class="vt">${line}<span class="c">1</span></span><span class="vs">same advice, merged</span></div>
  </div>
  <p class="cap s7-cap">The model wrote the same advice four times. Each line was compared with its sources, one was kept, and the three citations were joined. A line that no source supports is removed before the farmer sees it.</p>
  <div class="s7-note">Live run of the question on slide 2</div>
  <svg class="arcs" width="1920" height="1080" viewBox="0 0 1920 1080" aria-hidden="true"></svg>
  ${folio(7)}
</section>`)

// 8 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s8 dark grain">
  <div class="lens"><div class="ring"></div><div class="disc"><img src="${A('leaf_big.jpg')}" alt=""><img class="heat" src="${A('heat_big.png')}" alt=""></div></div>
  <div class="s8-tag"><span class="deva">धान का भूरा धब्बा</span><span>rice brown spot, 92% sure</span></div>
  <h2 class="serif s8-h">A leaf, read.</h2>
  <div class="s8-num serif">99.7%</div>
  <p class="cap s8-cap">accuracy on 11,599 leaf photos the model never saw in training, across 42 classes, diseased and healthy, in 15 crops. The warm patch shows where it looked.</p>
  ${folio(8)}
</section>`)

// 9 ---------------------------------------------------------------------------------------------
slides.push(`<section class="slide s9 grain">
  <h2 class="serif h">Measured against simpler models.</h2>
  ${measured}
  <p class="s9-foot">Each row has its own scale. Held-out test sets: HingLID for word language, Kisan Call Centre questions for topics, Dakshina for scripts. On macro-F1 the plain linear model leads on topics, 0.768 to 0.740.</p>
  ${folio(9)}
</section>`)

// 10 --------------------------------------------------------------------------------------------
slides.push(`<section class="slide s10 grain">
  <h2 class="serif h">Every claim,<br>a footnote.</h2>
  <p class="cap s10-cap">Each piece of advice carries the numbers of its sources. Open one to read the original Kisan Call Centre record and its year.</p>
  <p class="s10-note">The answer in Hinglish, 16.9 seconds, every line backed by a source.</p>
  <div class="shot"><img src="${A('ui_advisor_crop.png')}" alt="The advisor answering the wheat question with three cited sources"></div>
  ${folio(10)}
</section>`)

// 11 --------------------------------------------------------------------------------------------
slides.push(`<section class="slide s11 grain">
  <h2 class="serif h">Ten languages,<br>one answer.</h2>
  <p class="cap s11-cap">Names for crops, pests, diseases, chemicals and places in ten Indian languages: 1,011 concepts and 3,159 names, linked through Wikidata. Ask in Bengali or Marathi and the answer comes back in that language, translated by NLLB-200.</p>
  <div class="orbit" style="left:${RING.x - RING.r}px;top:${RING.y - RING.r}px;width:${RING.r * 2}px;height:${RING.r * 2}px"></div>
  <div class="orbit" style="left:${RING.x - 190}px;top:${RING.y - 190}px;width:380px;height:380px;border-style:solid;border-color:#E3DAC6"></div>
  <div class="s11-core">${etch('emblem')}</div>
  ${ringLabels}
  ${folio(11)}
</section>`)

// 12 --------------------------------------------------------------------------------------------
slides.push(`<section class="slide s12 grain">
  <div class="s12-hi">धन्यवाद</div>
  <div class="serif s12-en">Thank you.</div>
  ${wave({ w: 520, h: 36, cycles: 2.5, sw: 5, cls: 's12-wave' })}
  <div class="s12-etch">${etch('card')}</div>
  <p class="cap s12-foot">Team 13, BML Munjal University. Built on open data: Kisan Call Centre transcripts, PlantVillage, myScheme, Wikidata, Dakshina and HingLID.</p>
</section>`)

const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Bhasha-Krishi deck</title>
<link rel="stylesheet" href="brand.css"><style>${CSS}</style></head>
<body>
${slides.join('\n')}
<script>
document.fonts.ready.then(() => {
document.querySelectorAll('.s5 [data-cap]').forEach((w) => {
  const sl = w.closest('.slide'), R = sl.getBoundingClientRect(), b = w.getBoundingClientRect()
  const c = document.createElement('div'); c.className = 's5-sc'; c.textContent = w.dataset.cap
  c.style.left = (b.left + b.width / 2 - R.left) + 'px'; sl.appendChild(c)
})
document.querySelectorAll('.s7').forEach((sl) => {
  const R = sl.getBoundingClientRect(), svg = sl.querySelector('.arcs'), rows = [...sl.querySelectorAll('.vrow')]
  const top = [...rows[0].querySelectorAll('.c')]
  let d = '', heads = ''
  rows.slice(1).forEach((r) => {
    const c = r.querySelector('.c'), t = top.find((x) => x.textContent === c.textContent)
    const a = c.getBoundingClientRect(), b = t.getBoundingClientRect()
    const x = b.left + b.width / 2 - R.left, y1 = a.top - R.top - 6, y2 = b.bottom - R.top + 8
    d += 'M' + x + ' ' + y1 + 'V' + (y2 + 4)
    heads += 'M' + (x - 6) + ' ' + (y2 + 9) + 'L' + x + ' ' + y2 + 'L' + (x + 6) + ' ' + (y2 + 9)
  })
  svg.innerHTML = '<path d="' + d + '" stroke="#A89C86" stroke-width="1.6" stroke-dasharray="4 5" fill="none"/><path d="' + heads + '" stroke="#A89C86" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
})
document.body.dataset.ready = '1'
})
</script>
</body></html>`
fs.writeFileSync('deck.html', html)
console.log('deck.html', (html.length / 1024).toFixed(0) + ' KB', slides.length, 'slides')
