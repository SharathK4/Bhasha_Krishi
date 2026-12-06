import { useEffect, useRef, useState } from 'react'
import { diagnoseImage, getJSON, sampleUrl } from '../lib/api.js'
import { fmtMs, fmtPct } from '../lib/stats.js'
import { External, Upload } from '../components/Icons.jsx'

const STATUS = {
  not_a_plant: 'This does not look like a crop leaf',
  unsupported_crop: 'This crop is outside what the model knows',
  crop_mismatch: 'The crop and the disease model disagree',
  uncertain: 'The model is not sure',
  bad_image: 'This file could not be read as a photo',
}

const pretty = (cls = '') =>
  cls
    .replace(/___/g, ': ')
    .replace(/_/g, ' ')
    .replace(/\s+/g, ' ')
    .replace(/\(maize\)/i, '(maize)')
    .trim()

function Ring({ value }) {
  const r = 26
  const c = 2 * Math.PI * r
  return (
    <svg className="ring" viewBox="0 0 64 64" role="img" aria-label={`Confidence ${fmtPct(value, 0)}`}>
      <circle cx="32" cy="32" r={r} className="ring-track" />
      <circle cx="32" cy="32" r={r} className="ring-val" strokeDasharray={`${c * value} ${c}`} transform="rotate(-90 32 32)" />
      <text x="32" y="36" textAnchor="middle">
        {Math.round(value * 100)}%
      </text>
    </svg>
  )
}

function Result({ res, truth, onAsk }) {
  const [heat, setHeat] = useState(0.75)
  if (res.status === 'bad_image') return <p className="doc-msg">{res.message}</p>
  const p = res.prediction
  const g = res.gate
  const q = res.quality || {}
  const lib = res.library
  const correct = truth && p ? truth === p.class : null
  return (
    <div className="doc-result">
      {res.status !== 'ok' && (
        <div className={`doc-banner doc-banner--${res.status}`} role="status">
          <p className="doc-banner-h">{STATUS[res.status] || 'Check this result'}</p>
          <p>{res.message}</p>
        </div>
      )}
      <div className="doc-top">
        {res.image && (
          <figure className="doc-figure">
            <div className="doc-img">
              <img src={res.image} alt="The uploaded leaf, cropped to what the model saw" />
              {res.heatmap && <img className="doc-heat" src={res.heatmap} alt="" style={{ opacity: heat }} />}
            </div>
            {res.heatmap && (
              <figcaption>
                <label htmlFor="heat">Where the model looked</label>
                <input id="heat" type="range" min="0" max="1" step="0.01" value={heat} onChange={(e) => setHeat(Number(e.target.value))} />
              </figcaption>
            )}
          </figure>
        )}
        {p && (
          <div className="doc-pred">
            <p className="doc-crop">
              {p.crop}
              <span lang="hi"> {p.crop_hi}</span>
            </p>
            <h2>{p.healthy ? 'Healthy leaf' : p.disease}</h2>
            {!p.healthy && p.disease_hi && (
              <p className="doc-hi" lang="hi">
                {p.disease_hi}
              </p>
            )}
            <p className="doc-kind">{p.kind_label}</p>
            <div className="doc-conf">
              <Ring value={p.confidence} />
              <p>
                confidence, averaged over the photo and its mirror image
                {correct != null && (
                  <span className={`doc-truth ${correct ? 'is-ok' : 'is-off'}`}>
                    {correct ? 'Matches the dataset label' : `Dataset label: ${pretty(truth)}`}
                  </span>
                )}
              </p>
            </div>
            <button type="button" className="cta cta--small" onClick={() => onAsk(p)}>
              Ask the advisor what to do
            </button>
          </div>
        )}
      </div>
      {res.top?.length > 0 && (
        <section className="doc-sec">
          <h3>Top five possibilities</h3>
          <ul className="rbars rbars--tight">
            {res.top.map((t, i) => (
              <li key={t.class} className={`rbar ${i === 0 ? 'is-ours' : ''}`}>
                <span className="rbar-name">
                  {t.crop}: {t.healthy ? 'healthy' : t.disease}
                </span>
                <span className="rbar-track" aria-hidden="true">
                  <i style={{ width: `${Math.max(0.5, t.p * 100)}%` }} />
                </span>
                <span className="rbar-val num">{fmtPct(t.p)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section className="doc-sec doc-checks">
        <div>
          <h3>Photo quality</h3>
          <dl className="kv">
            <div>
              <dt>Sharpness</dt>
              <dd>{q.sharpness}</dd>
            </div>
            <div>
              <dt>Brightness</dt>
              <dd>{q.brightness} of 255</dd>
            </div>
          </dl>
          <p className={q.ok ? 'ro-quiet' : 'ro-note is-alert'}>{q.ok ? 'Sharp and well lit.' : q.issues?.join('; ')}</p>
        </div>
        {g && (
          <div>
            <h3>Is it a leaf?</h3>
            <dl className="kv">
              <div>
                <dt>Plant photo</dt>
                <dd>{fmtPct(g.plant_prob, 0)}</dd>
              </div>
              <div>
                <dt>Looks like</dt>
                <dd>{(g.crop_guess || []).map((c) => `${c.crop} ${fmtPct(c.p, 0)}`).join(', ')}</dd>
              </div>
            </dl>
            <p className="ro-quiet">Zero-shot check with CLIP, before the disease model runs.</p>
          </div>
        )}
      </section>
      {lib && (
        <section className="doc-sec doc-lib">
          <h3>About {lib.name.toLowerCase()}</h3>
          <dl className="scheme-dl">
            {lib.pathogen && (
              <div>
                <dt>Cause</dt>
                <dd>
                  <i>{lib.pathogen}</i>
                  {lib.category ? `, ${lib.category.toLowerCase()}` : ''}
                </dd>
              </div>
            )}
            {lib.symptoms && (
              <div>
                <dt>Symptoms</dt>
                <dd>{lib.symptoms}</dd>
              </div>
            )}
            {lib.management && (
              <div>
                <dt>Management</dt>
                <dd>{lib.management}</dd>
              </div>
            )}
            {lib.comments && (
              <div>
                <dt>Note</dt>
                <dd>{lib.comments}</dd>
              </div>
            )}
          </dl>
          {lib.source_url && (
            <p className="card-src">
              <a href={lib.source_url} target="_blank" rel="noreferrer">
                PlantVillage disease library <External />
              </a>
            </p>
          )}
        </section>
      )}
      {res.timings && (
        <p className="doc-time">
          Leaf check {fmtMs(res.timings.clip_ms)}, diagnosis {fmtMs(res.timings.classifier_ms)}, heat-map {fmtMs(res.timings.gradcam_ms)}.
          {res.model ? ` ConvNeXt-Tiny, ${fmtPct(res.model.test_accuracy, 2)} on ${res.model.test_images.toLocaleString('en-IN')} test images.` : ''}
        </p>
      )}
    </div>
  )
}

export default function Doctor() {
  const [samples, setSamples] = useState([])
  const [preview, setPreview] = useState('')
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [truth, setTruth] = useState(null)
  const [drag, setDrag] = useState(false)
  const input = useRef(null)
  const urlRef = useRef('')

  useEffect(() => {
    getJSON('/api/samples')
      .then(setSamples)
      .catch(() => setSamples([]))
    const onPaste = (e) => {
      const f = [...(e.clipboardData?.files || [])].find((x) => x.type.startsWith('image/'))
      if (f) run(f, null)
    }
    window.addEventListener('paste', onPaste)
    return () => {
      window.removeEventListener('paste', onPaste)
      if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    }
  }, [])

  async function run(file, label) {
    if (!file) return
    if (!file.type.startsWith('image/')) {
      setErr('Please choose a photo (JPG, PNG or WebP).')
      return
    }
    if (file.size > 12 * 1024 * 1024) {
      setErr('This photo is larger than 12 MB. Please choose a smaller one.')
      return
    }
    if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    urlRef.current = URL.createObjectURL(file)
    setPreview(urlRef.current)
    setTruth(label)
    setErr('')
    setRes(null)
    setBusy(true)
    try {
      setRes(await diagnoseImage(file))
    } catch (e) {
      setErr(`${e.message} Check that the backend is running, then try again.`)
    } finally {
      setBusy(false)
    }
  }

  async function runSample(s) {
    try {
      const blob = await fetch(sampleUrl(s.file)).then((r) => {
        if (!r.ok) throw new Error('not found')
        return r.blob()
      })
      run(new File([blob], s.file, { type: blob.type || 'image/jpeg' }), s.true_class)
    } catch {
      setErr('Could not load the sample photo from the server.')
    }
  }

  const ask = (p) => {
    const q = p.healthy ? `${p.crop} ki fasal ki dekhbhal kaise karein?` : `${p.search || `${p.crop} ${p.disease}`} ka ilaj kya hai?`
    window.location.hash = `/advisor?q=${encodeURIComponent(q)}`
  }

  return (
    <div className="doctor">
      <header className="doc-head">
        <h1>Crop Doctor</h1>
        <p>Photograph one affected leaf in daylight. The model names the disease, shows where it looked, and links to what experts advise.</p>
      </header>
      <div className="doc-grid">
        <section className="doc-in" aria-label="Choose a photo">
          <div
            className={`drop ${drag ? 'is-drag' : ''} ${preview ? 'has-img' : ''}`}
            onDragOver={(e) => {
              e.preventDefault()
              setDrag(true)
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDrag(false)
              run(e.dataTransfer.files?.[0], null)
            }}
          >
            {preview ? <img src={preview} alt="Selected leaf" /> : <Upload />}
            <p>{preview ? (busy ? 'Diagnosing…' : 'Drop another photo to try again') : 'Drop a leaf photo here, paste it, or'}</p>
            <button type="button" className="cta cta--small" onClick={() => input.current?.click()} disabled={busy}>
              Choose a photo
            </button>
            <input
              ref={input}
              type="file"
              accept="image/*"
              capture="environment"
              className="sr-only"
              onChange={(e) => {
                run(e.target.files?.[0], null)
                e.target.value = ''
              }}
            />
          </div>
          {samples.length > 0 && (
            <div className="samples">
              <h2>Or try a held-out test image</h2>
              <p className="ro-quiet">Real photos from the test splits, never used in training.</p>
              <ul>
                {samples.map((s) => (
                  <li key={s.file}>
                    <button type="button" onClick={() => runSample(s)} disabled={busy} title={pretty(s.true_class)}>
                      <img src={sampleUrl(s.file)} alt="" loading="lazy" />
                      <span>{s.crop}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
        <section className="doc-out" aria-live="polite" aria-busy={busy}>
          {err && <p className="doc-msg is-alert">{err}</p>}
          {busy && (
            <div className="doc-busy">
              <span className="scan" aria-hidden="true" />
              <p>Checking the photo, asking the leaf model, drawing the heat-map…</p>
            </div>
          )}
          {!busy && res && <Result res={res} truth={truth} onAsk={ask} />}
          {!busy && !res && !err && (
            <div className="doc-empty">
              <p>
                The model knows 38 PlantVillage classes and four Indian rice diseases: blast, brown spot, bacterial leaf blight and tungro, across apple, corn,
                grape, potato, tomato, rice and eight more crops.
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
