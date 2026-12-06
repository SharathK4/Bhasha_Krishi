// Render helper: HTML -> PNG screenshots / PDF with the locally installed Chrome.
// usage:
//   node render.js png  <file.html|url> <out.png> <width> <height> [scale] [selector]
//   node render.js pdf  <file.html> <out.pdf>
//   node render.js slides <deck.html> <outdir> [scale]      (every .slide element -> slide-NN.png, plus deck.pdf)
const puppeteer = require('puppeteer-core')
const path = require('path')
const fs = require('fs')

const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const toUrl = (p) => (/^https?:|^file:/.test(p) ? p : 'file:///' + path.resolve(p).replace(/\\/g, '/'))

async function main() {
  const [mode, src, out, a, b, c, d] = process.argv.slice(2)
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: 'new', args: ['--allow-file-access-from-files', '--font-render-hinting=none'] })
  const page = await browser.newPage()
  try {
    if (mode === 'png') {
      const w = +a, h = +b, scale = +(c || 1)
      await page.setViewport({ width: w, height: h, deviceScaleFactor: scale })
      await page.goto(toUrl(src), { waitUntil: 'networkidle0', timeout: 120000 })
      await page.evaluate(() => document.fonts.ready)
      await new Promise((r) => setTimeout(r, 400))
      if (d) {
        const el = await page.$(d)
        await el.screenshot({ path: out })
      } else await page.screenshot({ path: out, clip: { x: 0, y: 0, width: w, height: h } })
    } else if (mode === 'pdf') {
      await page.goto(toUrl(src), { waitUntil: 'networkidle0', timeout: 180000 })
      await page.evaluate(() => document.fonts.ready)
      await page.pdf({ path: out, preferCSSPageSize: true, printBackground: true })
    } else if (mode === 'slides') {
      const scale = +(a || 2)
      fs.mkdirSync(out, { recursive: true })
      await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: scale })
      await page.goto(toUrl(src), { waitUntil: 'networkidle0', timeout: 180000 })
      await page.evaluate(() => document.fonts.ready)
      await new Promise((r) => setTimeout(r, 600))
      const n = await page.$$eval('.slide', (els) => els.length)
      const only = b ? b.split(',').map(Number) : null
      for (let i = 0; i < n; i++) {
        if (only && !only.includes(i + 1)) continue
        const el = (await page.$$('.slide'))[i]
        await el.screenshot({ path: path.join(out, `slide-${String(i + 1).padStart(2, '0')}.png`) })
      }
      if (!only) await page.pdf({ path: path.join(out, 'deck.pdf'), preferCSSPageSize: true, printBackground: true })
      console.log(n, 'slides')
    }
  } finally {
    await browser.close()
  }
}
main().catch((e) => {
  console.error(e)
  process.exit(1)
})
