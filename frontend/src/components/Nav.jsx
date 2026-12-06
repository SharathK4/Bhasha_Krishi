import emblem from '../assets/etch-emblem.svg'

export function Logotype({ light = false, size = 'md' }) {
  return (
    <span className={`logotype logotype--${size} ${light ? 'logotype--light' : ''}`}>
      <span>Bhasha</span>
      <img src={emblem} alt="" />
      <span>Krishi</span>
    </span>
  )
}

// The title and nothing else, as on the reference page; it always leads home.
export default function Nav({ page }) {
  return (
    <header className={`nav ${page !== 'home' ? 'nav--app' : ''}`}>
      <div className="nav-inner">
        <a href="#/" className="nav-logo" aria-label="Bhasha-Krishi, home">
          <Logotype />
        </a>
      </div>
    </header>
  )
}
