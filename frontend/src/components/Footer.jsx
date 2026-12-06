import { REPO_URL, TEAM } from '../config.js'
import heroUrl from '../assets/etch-hero.svg?url'
import card from '../assets/etch-card.svg'
import ear from '../assets/etch-ear.svg'

// Two cream business cards, front and back, laid on a dusk-dark meadow (the hero etching, inked in pale lines).
export default function Footer() {
  return (
    <footer className="footer">
      <img className="footer-meadow" src={heroUrl} alt="" aria-hidden="true" loading="lazy" />
      <div className="bcards">
        <div className="bcard bcard--front">
          <img className="bcard-art" src={card} alt="" />
          <p className="bcard-mark">Bhasha-Krishi</p>
          <p className="bcard-tag">Farm advice in the language of the field</p>
        </div>
        <div className="bcard bcard--back">
          <div className="bcard-copy">
            <p className="bcard-head">
              Farm advice
              <br />
              in your own words
            </p>
            <p className="bcard-sub">
              Ask in Hindi, English or Hinglish.
              <br />
              Every answer names its source.
            </p>
            <div className="bcard-contact">
              <p>
                {TEAM.name}, {TEAM.school}
              </p>
              <p>{TEAM.course}</p>
              <p>
                Kisan Call Centre <a href="tel:18001801551">1800-180-1551</a>
              </p>
              {REPO_URL && (
                <p>
                  <a href={REPO_URL} target="_blank" rel="noreferrer">
                    {REPO_URL.replace(/^https?:\/\//, '')}
                  </a>
                </p>
              )}
            </div>
          </div>
          <img className="bcard-ear" src={ear} alt="" />
        </div>
      </div>
      <p className="footer-fine">
        Built from public data: Kisan Call Centre transcripts (Ministry of Agriculture and Farmers Welfare, data.gov.in, OGD licence), PlantVillage, Indian rice leaf
        diseases (AgML), Dakshina, HingLID, MASSIVE, Wikidata, myScheme and official scheme portals. Advice is informational: check doses on the product label and with
        your Krishi Vigyan Kendra.
      </p>
    </footer>
  )
}
