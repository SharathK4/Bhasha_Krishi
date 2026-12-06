// Builds poster.html: an A0 portrait research poster (841 x 1189 mm). Every number comes from the project's evaluation files.
const fs = require('fs')
const A = (f) => 'assets/' + f
const W = 3179, H = 4494 // A0 in CSS px at 96 dpi

function etch(name, { color = '#33291f', dropSky = false, cls = '', style = '', par = 'xMidYMid meet' } = {}) {
  let s = fs.readFileSync(A(`etch-${name}.svg`), 'utf8').replace(/^<\?xml[^>]*>\s*/, '')
  if (dropSky) s = s.replace(/<g id="sky"[\s\S]*?<\/g>/, '')
  s = s.replace('stroke="#33291f"', `stroke="${color}"`)
  return s.replace('<svg ', `<svg class="etch ${cls}" style="${style}" preserveAspectRatio="${par}" `)
}
const f1 = (v) => v.toFixed(1)
function sinePath(x0, x1, yf, n = 300) {
  let d = ''
  for (let i = 0; i <= n; i++) {
    const x = x0 + ((x1 - x0) * i) / n
    d += (i ? 'L' : 'M') + f1(x) + ' ' + f1(yf(x))
  }
  return d
}
let gid = 0
function squiggle(w = 150, h = 30, sw = 5) {
  const id = 'sq' + ++gid
  const d = sinePath(sw, w - sw, (x) => h / 2 - (h / 2 - sw) * Math.sin(((x - sw) / (w - 2 * sw)) * 2.5 * 2 * Math.PI), 120)
  return `<svg class="squig" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" x2="${w}" gradientUnits="userSpaceOnUse"><stop offset=".42" stop-color="#C76A12"/><stop offset=".58" stop-color="#2F6FBF"/></linearGradient></defs><path d="${d}" fill="none" stroke="url(#${id})" stroke-width="${sw}" stroke-linecap="round"/></svg>`
}
const sh = (t, aside = '') => `<h3 class="sh"><span>${t}</span>${squiggle()}${aside ? `<em class="aside">${aside}</em>` : ''}</h3>`

// ---------------------------------------------------------------- the wave band
const edge = (x) => 620 + 60 * Math.sin((2 * Math.PI * x) / 2100 + 0.9) + 18 * Math.sin((2 * Math.PI * x) / 700)
const titleLine = (x) => 400 + 44 * Math.sin((2 * Math.PI * x) / 2100 + 0.9)
const band = `<svg class="band" width="${W}" height="860" viewBox="0 0 ${W} 860" aria-hidden="true">
  <defs>
    <linearGradient id="bandg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#1F3D6E"/><stop offset="1" stop-color="#2A5592"/></linearGradient>
    <linearGradient id="thread" x1="0" x2="${W}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#C76A12"/><stop offset=".45" stop-color="#C76A12"/><stop offset=".62" stop-color="#2F6FBF"/><stop offset="1" stop-color="#2F6FBF"/></linearGradient>
  </defs>
  <path d="M0 0H${W}V${f1(edge(W) + 70)}${sinePath(W, 0, (x) => edge(x) + 70).replace(/^M/, 'L')}Z" fill="#2F6FBF" fill-opacity=".18"/>
  <path d="M0 0H${W}V${f1(edge(W))}${sinePath(W, 0, edge).replace(/^M/, 'L')}Z" fill="url(#bandg)"/>
  ${[120, 230, 330].map((o, i) => `<path d="${sinePath(0, W, (x) => edge(x) - o)}" fill="none" stroke="#F6EFDF" stroke-opacity="${[0.13, 0.09, 0.06][i]}" stroke-width="3"/>`).join('')}
  <path d="${sinePath(0, W, (x) => edge(x) + 36)}" fill="none" stroke="url(#thread)" stroke-width="9" stroke-linecap="round"/>
  <path id="tl" d="${sinePath(130, 2300, titleLine)}" fill="none"/>
  <text class="ttl"><textPath href="#tl">Bhasha-Krishi</textPath></text>
</svg>`

// ---------------------------------------------------------------- small charts
function dots({ w = 800, lo, hi, pts, title, cap }) {
  const X0 = 110, X1 = w - 110
  const sx = (v) => X0 + ((v - lo) / (hi - lo)) * (X1 - X0)
  const marks = pts.map((p) => {
    const x = sx(p.v)
    const lab = `<text x="${x}" y="${p.up ? -30 : 52}" text-anchor="${p.anchor || 'middle'}" class="${p.ours ? 'dl ours' : 'dl'}">${p.name} ${p.v.toFixed(1)}%</text>`
    return (p.ours ? `<circle cx="${x}" cy="0" r="14" fill="#C76A12" stroke="#fff" stroke-opacity=".7" stroke-width="3"/>` : `<circle cx="${x}" cy="0" r="9.5" fill="none" stroke="#8C8170" stroke-width="2.6"/>`) + lab
  }).join('')
  return `<div class="dp"><div class="dpt">${title}<span>${cap}</span></div>
  <svg width="${w}" height="120" viewBox="0 -62 ${w} 120"><line x1="${X0}" x2="${X1}" y1="0" y2="0" stroke="#BFB49C" stroke-width="2"/>
  <line x1="${X0}" x2="${X0}" y1="-9" y2="9" stroke="#BFB49C" stroke-width="2"/><line x1="${X1}" x2="${X1}" y1="-9" y2="9" stroke="#BFB49C" stroke-width="2"/>
  <text x="${X0 - 14}" y="8" text-anchor="end" class="tk">${lo}%</text><text x="${X1 + 14}" y="8" class="tk">${hi}%</text>${marks}</svg></div>`
}
function bars(rows, { max = 1, fmt = (v) => v.toFixed(3).replace(/^0/, '') } = {}) {
  return `<div class="bars">${rows.map(([k, v, ours]) => `<div class="br${ours ? ' ours' : ''}"><span class="bk">${k}</span><span class="bt"><i style="width:${((v / max) * 100).toFixed(1)}%"></i></span><span class="bv">${fmt(v)}</span></div>`).join('')}</div>`
}

// ---------------------------------------------------------------- method: eight steps along the wave
const STEPS = [
  ['Normalise', 'Unicode, digits, tokens', ''],
  ['Language ID', 'CRF on character n-grams and context', '98.2%'],
  ['Transliterate', 'character Transformer, 5.6M parameters', '80.1%'],
  ['Understand', 'MuRIL + TF-IDF ensemble, CRF entities', '82.0%'],
  ['Retrieve', 'BM25 + multilingual E5, fusion, cross-encoder', '52 ms'],
  ['Write', 'Qwen3-4B, 4-bit, numbers limited to the sources', ''],
  ['Verify', 'each sentence matched to its cited passage', ''],
  ['Translate', 'NLLB-200, 600M, for ten Indian languages', ''],
]
const MW = 2739, mY = 70
const mWave = (x) => mY + 34 * Math.sin((2 * Math.PI * x) / 1370 + 0.4)
const stepX = STEPS.map((_, i) => 120 + (i * (MW - 240)) / (STEPS.length - 1))
const method = `<svg class="mwave" width="${MW}" height="140" viewBox="0 0 ${MW} 140" aria-hidden="true">
  <defs><linearGradient id="mw" x1="0" x2="${MW}" gradientUnits="userSpaceOnUse"><stop offset=".40" stop-color="#C76A12"/><stop offset=".60" stop-color="#2F6FBF"/></linearGradient></defs>
  <path d="${sinePath(20, MW - 20, mWave)}" fill="none" stroke="url(#mw)" stroke-width="7" stroke-linecap="round"/>
  ${stepX.map((x, i) => `<circle cx="${f1(x)}" cy="${f1(mWave(x))}" r="22" fill="#F6F1E6" stroke="${i < 4 ? '#C76A12' : '#2F6FBF'}" stroke-width="6"/>`).join('')}
</svg>
<div class="steps">${STEPS.map(([n, m, v], i) => `<div class="step" style="left:${f1(stepX[i])}px"><div class="sn serif">${n}</div><div class="sm">${m}</div>${v ? `<div class="sv serif">${v}</div>` : ''}</div>`).join('')}</div>`

// ---------------------------------------------------------------- verifier mini rows
const vline = 'Propiconazole 25% EC 200 ml/acre 200 litre pani ke sath spray karein'
const verify = `<div class="vmini">
  <div class="vr k"><i>✓</i><span>${vline}</span><b>1 2 4</b></div>
  <div class="vr m"><i></i><span>${vline}</span><b>2</b></div>
  <div class="vr m"><i></i><span>${vline}</span><b>4</b></div>
  <div class="vr m"><i></i><span>${vline}</span><b>1</b></div>
</div>`

const TOPICS = [['Pests and diseases', 103837], ['Weather', 47890], ['Fertiliser', 33193], ['Growing practice', 32504], ['Government schemes', 27040], ['Seeds and varieties', 17214]]

const CSS = `
@page { size: 841mm 1189mm; margin: 0; }
html, body { width: ${W}px; height: ${H}px; }
.poster { position: relative; width: ${W}px; height: ${H}px; overflow: hidden; background: #F5EEDF; color: var(--ink); }
.etch { display: block; width: 100%; height: auto; }
.mono { font-family: var(--mono); }
p, li { font-family: var(--mono); font-size: 28px; line-height: 1.55; color: var(--ink-2); }
b, strong { font-weight: 600; color: var(--ink); }

/* header */
.band { position: absolute; left: 0; top: 0; }
.ttl { font-family: var(--serif); font-size: 372px; fill: #F6EFDF; letter-spacing: -6px; }
.course { position: absolute; right: 150px; top: 84px; width: 900px; text-align: right; font-family: var(--mono); font-size: 27px; line-height: 1.5; color: rgba(246,239,223,.72); }
.lens { position: absolute; left: 2200px; top: 222px; width: 800px; height: 800px; }
.lens .disc { position: absolute; inset: 0; border-radius: 50%; overflow: hidden; background: #F5EEDF; box-shadow: 0 0 0 16px #F5EEDF, 0 50px 120px rgba(31,61,110,.28); }
.lens .disc svg { position: absolute; width: 1600px; height: auto; left: -400px; top: 28px; }
.lens .ring { position: absolute; inset: -44px; border-radius: 50%; border: 2.5px solid rgba(47,38,29,.28); }
.lens .cap { position: absolute; right: 30px; bottom: -118px; font-family: var(--mono); font-size: 24px; color: var(--ink-3); text-align: right; }
.rtitle { position: absolute; left: 150px; top: 772px; width: 1960px; font-family: var(--serif); font-weight: 400; font-size: 108px; line-height: 1.02; letter-spacing: -2px; }
.authors { position: absolute; left: 154px; top: 1028px; font-family: var(--mono); font-size: 34px; color: var(--ink-2); }
.authors span { color: var(--ink-3); }

/* body */
main { position: absolute; left: 150px; right: 150px; top: 1100px; bottom: 112px; display: flex; flex-direction: column; gap: 27px; }
.sh { display: flex; align-items: center; gap: 28px; font-family: var(--serif); font-weight: 400; font-size: 84px; line-height: 1; letter-spacing: -1px; margin-bottom: 18px; }
.sh .squig { margin-top: 18px; }
.sh .aside { margin-left: auto; font-family: var(--mono); font-style: normal; font-size: 27px; color: var(--ink-3); letter-spacing: 0; align-self: flex-end; }
.panel { border-radius: 48px; padding: 48px 56px 50px; position: relative; }
.panel h4 { font-family: var(--serif); font-weight: 400; font-size: 60px; line-height: 1.05; margin-bottom: 22px; letter-spacing: -.5px; }
.sand { background: #ECE2CA; } .sage { background: #E1DFC6; } .blue { background: #DCE3ED; } .saff { background: #F1DEC4; }
.olive { background: #5D583D; color: #F4EEDD; } .olive p, .olive h4 { color: #F4EEDD; } .olive p { color: rgba(244,238,221,.8); }

.row1 { display: grid; grid-template-columns: 1fr 1fr; gap: 80px; }
.q { font-family: var(--serif); font-size: 92px; line-height: 1.42; margin-top: 40px; letter-spacing: -1px; }
.w { position: relative; display: inline-block; }
.w::after { content: ''; position: absolute; left: 2px; right: 2px; bottom: 8px; height: 7px; border-radius: 4px; }
.w.h::after { background: var(--saffron); } .w.e::after { background: var(--indigo); }
.ent { position: relative; display: inline-block; }
.ent i { position: absolute; left: 4px; bottom: calc(100% - 22px); font-family: var(--mono); font-style: normal; font-size: 24px; color: var(--ink-3); white-space: nowrap; letter-spacing: 0; }
.legend { display: flex; gap: 46px; margin-top: 18px; font-family: var(--mono); font-size: 26px; color: var(--ink-2); }
.legend span { display: flex; align-items: center; gap: 12px; }
.legend i { width: 16px; height: 16px; border-radius: 50%; display: inline-block; }

.stats { display: grid; grid-template-columns: 1fr 1fr; gap: 18px 50px; margin: 0 0 26px; }
.stat b { display: block; font-family: var(--serif); font-weight: 400; font-size: 100px; line-height: .95; letter-spacing: -3px; }
.stat span { font-family: var(--mono); font-size: 25px; color: var(--ink-2); line-height: 1.45; display: block; margin-top: 8px; }
.bars { display: flex; flex-direction: column; gap: 10px; }
.br { display: grid; grid-template-columns: 330px 1fr 150px; align-items: center; font-family: var(--mono); font-size: 25px; color: var(--ink-2); }
.br .bt { height: 14px; position: relative; }
.br .bt i { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 7px; background: #B9AD92; }
.br.ours { color: var(--ink); font-weight: 600; } .br.ours .bt i { background: var(--saffron); }
.br .bv { text-align: right; }
.minor { font-family: var(--mono); font-size: 23px; color: var(--ink-3); line-height: 1.45; margin-top: 16px; }

.method { padding-bottom: 40px; }
.method .lede { max-width: 1900px; }
.mwave { display: block; margin-top: 4px; }
.steps { position: relative; height: 198px; }
.step { position: absolute; top: 0; width: 320px; transform: translateX(-50%); text-align: center; }
.step .sn { font-size: 48px; line-height: 1.05; }
.step .sm { font-family: var(--mono); font-size: 23px; line-height: 1.45; color: var(--ink-2); margin-top: 12px; }
.step .sv { font-size: 46px; color: var(--saffron); margin-top: 8px; }
.step:nth-child(n+5) .sv { color: var(--indigo); }
.branch { display: flex; align-items: center; gap: 26px; margin-top: 0; font-family: var(--mono); font-size: 26px; color: var(--ink-2); border-top: 2px dashed rgba(47,38,29,.18); padding-top: 20px; }
.branch b { font-family: var(--serif); font-weight: 400; font-size: 46px; color: var(--ink); margin-right: 10px; }
.branch .arr { color: var(--ink-3); }

.results { display: grid; grid-template-columns: repeat(3, 1fr); gap: 38px; }
.results .panel { min-height: 0; }
.dp { margin-top: 10px; }
.dpt { font-family: var(--serif); font-size: 40px; line-height: 1.1; }
.dpt span { font-family: var(--mono); font-size: 22px; color: var(--ink-3); margin-left: 16px; }
.dp svg { display: block; margin-top: 4px; }
.dp .tk { font-family: var(--mono); font-size: 20px; fill: #9B8F78; }
.dp .dl { font-family: var(--mono); font-size: 21px; fill: #7D725F; }
.dp .dl.ours { fill: var(--ink); font-weight: 600; font-size: 22px; }
.big { font-family: var(--serif); font-size: 136px; line-height: .9; letter-spacing: -4px; }
.vmini { margin: 16px 0 20px; border-top: 2px solid rgba(47,38,29,.12); }
.vr { display: grid; grid-template-columns: 46px 1fr auto; align-items: center; gap: 14px; height: 48px; border-bottom: 2px solid rgba(47,38,29,.12); font-family: var(--sans); font-size: 21px; }
.vr span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.vr i { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-style: normal; font-size: 19px; color: #fff; }
.vr.k i { background: var(--green); }
.vr.m i { border: 2px dashed #B9AC93; }
.vr.m span { color: rgba(47,38,29,.35); text-decoration: line-through; }
.vr b { font-family: var(--mono); font-weight: 500; font-size: 20px; color: var(--ink-2); background: rgba(255,255,255,.55); border-radius: 20px; padding: 4px 14px; }
.vr.m b { opacity: .5; }
.chips { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 0; }
.chips span { font-family: var(--mono); font-size: 21px; padding: 8px 18px; border-radius: 30px; border: 2px solid rgba(47,38,29,.2); color: var(--ink-2); }
.leafrow { display: flex; gap: 46px; align-items: center; margin: 8px 0 16px; }
.leaf { position: relative; width: 262px; height: 262px; flex: none; }
.leaf .disc { position: absolute; inset: 0; border-radius: 50%; overflow: hidden; }
.leaf img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.leaf .ring { position: absolute; inset: -18px; border-radius: 50%; border: 2px solid rgba(244,238,221,.4); }
.olive .big { color: #E9DB9E; }
.olive .minor { color: rgba(244,238,221,.62); }
.deva { font-family: var(--deva); }
.safe { display: flex; flex-direction: column; gap: 16px; margin-top: 4px; }
.safe div { display: grid; grid-template-columns: 170px 1fr; gap: 26px; align-items: start; }
.safe b { font-family: var(--serif); font-weight: 400; font-size: 70px; line-height: .95; color: var(--madder); letter-spacing: -2px; }
.safe p { font-size: 26px; line-height: 1.5; }

.closing { display: grid; grid-template-columns: 1fr 1fr; gap: 80px; }
.ch { display: flex; align-items: center; gap: 22px; font-family: var(--serif); font-weight: 400; font-size: 64px; line-height: 1; margin-bottom: 20px; }
.closing ul { list-style: none; display: flex; flex-direction: column; gap: 8px; }
.closing li { position: relative; padding-left: 52px; }
.closing li::before { content: ''; position: absolute; left: 0; top: 22px; width: 30px; height: 4px; border-radius: 2px; background: var(--saffron); }
.closing .lim li::before { background: var(--indigo); }
.refs { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 2px 50px; margin-top: -4px; padding-top: 18px; border-top: 2px solid rgba(47,38,29,.12); }
.refs div { font-family: var(--mono); font-size: 19px; line-height: 1.5; color: var(--ink-3); }
.foot { position: absolute; left: 150px; right: 150px; bottom: 56px; display: flex; align-items: center; gap: 30px; font-family: var(--mono); font-size: 24px; color: var(--ink-3); }
.foot svg { width: 84px; height: auto; }
.foot .sp { flex: 1; }
`

const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Bhasha-Krishi poster</title>
<link rel="stylesheet" href="brand.css"><style>${CSS}</style></head>
<body><div class="poster grain">
${band}
<div class="course">CSE2707 Natural Language Processing and Text Analytics<br>BML Munjal University, 2026</div>
<div class="lens"><div class="ring"></div><div class="disc">${etch('hero', { dropSky: true })}</div></div>
<h2 class="rtitle">Answering code-mixed farmer questions from Kisan Call Centre records, with every line checked</h2>
<p class="authors">Team 13<span>, BML Munjal University</span></p>

<main>
  <section class="row1">
    <div class="intro">
      ${sh('Introduction')}
      <p>Indian farmers ask about their crops the way they speak. Online, that is often Hindi typed in Roman letters with English farm words mixed in. Tools built for one language and one script miss these questions, and general chat models can invent doses.</p>
      <div class="q">
        <span class="w h">mere</span> <span class="ent"><span class="w h">gehu</span><i>crop, wheat</i></span> <span class="w h">me</span> <span class="ent"><span class="w e">yellow</span> <span class="w e">rust</span><i>disease, Puccinia striiformis</i></span><br>
        <span class="w h">aa</span> <span class="w h">gaya</span> <span class="w h">hai</span>, <span class="w h">kaunsa</span> <span class="w e">spray</span> <span class="w h">karu</span>?
      </div>
      <div class="legend"><span><i style="background:#C76A12"></i>Hindi, 8 words</span><span><i style="background:#2F6FBF"></i>English, 3 words</span><span>code-mixing index 27.3</span></div>
      <p style="margin-top:40px">Bhasha-Krishi reads such questions word by word, finds expert answers from the Kisan Call Centre, and writes a reply in which every line cites its source.</p>
    </div>
    <div class="panel sand">
      <h4>Real questions, real answers</h4>
      <div class="stats">
        <div class="stat"><b>11,09,500</b><span>Kisan Call Centre calls, 2009 to 2025, 692 districts</span></div>
        <div class="stat"><b>2,87,182</b><span>unique questions labelled with 14 topics</span></div>
        <div class="stat"><b>1,61,490</b><span>passages to search: KCC, myScheme, PlantVillage</span></div>
        <div class="stat"><b>3,159</b><span>names for 1,011 concepts in 10 Indian languages</span></div>
      </div>
      ${bars(TOPICS.slice(0, 4).map(([k, v], i) => [k, v, i === 0]), { max: 103837, fmt: (v) => v.toLocaleString('en-IN') })}
    </div>
  </section>

  <section class="panel blue method">
    ${sh('Method', 'Eight steps take a typed question to a cited answer.')}
        ${method}
    <div class="branch"><b>Crop Doctor</b>photo <span class="arr">⟶</span> leaf check with CLIP <span class="arr">⟶</span> ConvNeXt-Tiny classifier <span class="arr">⟶</span> Grad-CAM heat map <span class="arr">⟶</span> advice from the library</div>
  </section>

  <section>
    ${sh('Results', 'Held-out test data; each deployed model against simpler baselines.')}
    <div class="results">
      <div class="panel sage">
        <h4>Reading mixed scripts</h4>
        ${dots({ w: 790, lo: 96.5, hi: 98.5, title: 'Language of each word', cap: '1,93,547 test words', pts: [{ name: 'n-grams', v: 96.99 }, { name: 'MuRIL', v: 97.56 }, { name: 'CRF', v: 98.18, ours: true, up: true }] })}
        ${dots({ w: 790, lo: 60, hi: 82.5, title: 'Devanagari to Roman', cap: 'exact words, Dakshina', pts: [{ name: 'rules', v: 62.95 }, { name: 'Transformer', v: 80.1, ours: true, up: true }] })}
        <div class="minor">Roman to Devanagari: 42.2% exact, 69.6% within the top 4.</div>
      </div>
      <div class="panel sand">
        <h4>Understanding the question</h4>
        ${dots({ w: 790, lo: 79, hi: 82.5, title: 'Topic, 14 classes', cap: '13,110 test questions', pts: [{ name: 'NB', v: 79.27 }, { name: 'MuRIL', v: 80.69 }, { name: 'SVM', v: 81.77 }, { name: 'ensemble', v: 81.98, ours: true, up: true, anchor: 'end' }] })}
        <div class="dpt" style="margin:14px 0 12px">Entities<span>F1 on silver labels</span></div>
        ${bars([['CRF tagger', 0.9914, true], ['MuRIL tokens', 0.8382]], { max: 1 })}
        <div class="minor">Macro-F1: logistic model 0.768, ensemble 0.740. About 10.4% of labels flagged noisy.</div>
      </div>
      <div class="panel blue">
        <h4>Finding the answer</h4>
        <div class="dpt" style="margin-bottom:18px">Success at 5<span>2,000 held-out questions, lenient match</span></div>
        ${bars([['TF-IDF', 0.307], ['BM25', 0.34], ['Dense, mE5', 0.2805], ['Hybrid, RRF', 0.3355], ['Full, tuned', 0.3385, true]], { max: 0.4 })}
        <div class="stats" style="margin:34px 0 0;gap:20px 40px">
          <div class="stat"><b style="font-size:96px">0.386</b><span>success at 10, full system (BM25 0.379)</span></div>
          <div class="stat"><b style="font-size:96px">52 ms</b><span>median search time, 78 ms at p95</span></div>
        </div>
      </div>
      <div class="panel saff">
        <h4>Checking every line</h4>
        <p>A live run: the same advice written four times. One line kept (0.97 match), citations 1, 2 and 4 joined.</p>
        ${verify}
        <div class="chips"><span>numbers only from sources</span><span>script guard</span><span>banned-pesticide block</span></div>
      </div>
      <div class="panel olive">
        <h4>Reading a leaf</h4>
        <div class="leafrow">
          <div class="leaf"><div class="ring"></div><div class="disc"><img src="${A('leaf_big.jpg')}" alt=""><img src="${A('heat_big.png')}" alt="" style="opacity:.9"></div></div>
          <div><div class="big">99.7%</div><p style="margin-top:14px">accuracy, 11,599 test photos, 42 classes, 15 crops</p></div>
        </div>
        <p><span class="deva" style="font-size:36px;color:#F4EEDD">धान का भूरा धब्बा</span>, rice brown spot at 91.8%, next class 0.3%. Macro-F1 99.67. Field photos still need testing.</p>
        
      </div>
      <div class="panel sand">
        <h4>Safe by default</h4>
        <div class="safe">
          <div><b>7</b><p>pesticides banned or restricted in India are never quoted; a question about one gets a warning and safer options.</p></div>
          <div><b>14416</b><p>Messages about distress get Tele-MANAS and 112 first, in the farmer's own language.</p></div>
          <div><b>0</b><p>numbers the writer can make up: every dose is copied from a source, and each answer ends with a safety note.</p></div>
        </div>
      </div>
    </div>
  </section>

  <section class="closing">
    <div>
      <h4 class="ch">Conclusion ${squiggle(120, 26, 4)}</h4>
      <ul>
        <li>Code-mixed questions can be answered from real expert records, with 98% of words tagged right.</li>
        <li>Limiting numbers to the sources keeps every dose tied to a citation.</li>
        <li>Open data and open models, end to end.</li>
      </ul>
    </div>
    <div class="lim">
      <h4 class="ch">Limits and next steps ${squiggle(120, 26, 4)}</h4>
      <ul>
        <li>Retrieval is the weakest step: success at 10 is 0.386.</li>
        <li>Topic labels are noisy; leaf photos are mostly lab images.</li>
        <li>Next: a field study with farmers and their phone photos.</li>
      </ul>
    </div>
  </section>

  <section class="refs">
    <div>1. Kisan Call Centre transcripts, data.gov.in, OGD licence.</div>
    <div>2. Hughes and Salathé, PlantVillage, arXiv 2015.</div>
    <div>3. Sethy et al., Comput. Electron. Agric. 175, 2020.</div>
    <div>4. Das and Gambäck, Code-mixing index, ICON 2014.</div>
    <div>5. HingLID, Hinglish word-level language ID corpus.</div>
    <div>6. Roark et al., The Dakshina dataset, LREC 2020.</div>
    <div>7. Khanuja et al., MuRIL, 2021; Wang et al., mE5, 2024.</div>
    <div>8. Cormack et al., Reciprocal rank fusion, SIGIR 2009.</div>
    <div>9. Qwen Team, Qwen3, 2025; NLLB Team, NLLB-200, 2022.</div>
    <div>10. Liu et al., ConvNeXt, 2022; Selvaraju et al., Grad-CAM, 2017.</div>
    <div>11. Northcutt et al., Confident learning, JAIR 2021.</div>
    <div>12. myScheme (Govt. of India), Wikidata, CCEA MSP.</div>
  </section>
</main>
<div class="foot">${etch('emblem')}<span>Bhasha-Krishi, Team 13, BML Munjal University</span><span class="sp"></span><span>All data public, all models open</span></div>
</div><script>document.fonts.ready.then(()=>{const m=document.querySelector('main');document.title='fit:'+(m.scrollHeight-m.clientHeight)})</script></body></html>`
fs.writeFileSync('poster.html', html)
console.log('poster.html', (html.length / 1024).toFixed(0) + ' KB')
