import { useEffect, useState } from 'react'
import Nav from './components/Nav.jsx'
import Footer from './components/Footer.jsx'
import Landing from './pages/Landing.jsx'
import Advisor from './pages/Advisor.jsx'
import Doctor from './pages/Doctor.jsx'

// Hash routes: #/ (landing, with #/how, #/pipeline, #/results scrolling to sections), #/advisor, #/doctor.
function readRoute() {
  const h = window.location.hash.replace(/^#/, '') || '/'
  const [path, qs = ''] = h.split('?')
  return { path: path || '/', params: Object.fromEntries(new URLSearchParams(qs)) }
}

export default function App() {
  const [route, setRoute] = useState(readRoute)
  useEffect(() => {
    const on = () => setRoute(readRoute())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])

  const page = route.path.startsWith('/advisor') ? 'advisor' : route.path.startsWith('/doctor') ? 'doctor' : 'home'

  useEffect(() => {
    if (page !== 'home') {
      window.scrollTo(0, 0)
      return
    }
    const id = route.path.replace(/^\//, '')
    if (!id) {
      window.scrollTo(0, 0) // newer browsers return a Promise here, so never return it from the effect
      return
    }
    const t = setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 60)
    return () => clearTimeout(t)
  }, [route.path, page])

  return (
    <>
      <button
        type="button"
        className="skip"
        onClick={() => {
          const m = document.getElementById('main')
          m?.focus()
          m?.scrollIntoView()
        }}
      >
        Skip to content
      </button>
      <Nav page={page} />
      <main id="main" tabIndex={-1} className={`page page--${page}`}>
        {page === 'advisor' ? <Advisor key={route.params.q || 'advisor'} params={route.params} /> : page === 'doctor' ? <Doctor /> : <Landing />}
      </main>
      {page === 'home' || page === 'doctor' ? <Footer /> : null}
    </>
  )
}
