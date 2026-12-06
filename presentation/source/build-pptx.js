// Assembles the rendered slides (out/slide-NN.png, 3840x2160) into a 16:9 PowerPoint with speaker notes and alt text.
const pptxgen = require('pptxgenjs')
const fs = require('fs')

const SLIDES = [
  { alt: 'Title slide: Bhasha-Krishi, farm advice in the language of the field, over an etched pastoral landscape.',
    notes: 'Bhasha-Krishi is a farm advisor that answers questions the way Indian farmers actually type them: Hindi in Roman letters, mixed with English, and other Indian languages. Every answer is built from real expert answers given by the Kisan Call Centre, and every line can be traced back to its source.' },
  { alt: 'The question "mere gehu me yellow rust aa gaya hai, kaunsa spray karu?" with Hindi words in saffron and English words in blue; 8 Hindi words, 3 English, code-mixing index 27.3.',
    notes: 'This is how a farmer types: mere gehu me yellow rust aa gaya hai, kaunsa spray karu. Eight Hindi words and three English words, all in Roman letters. The code-mixing index (Das and Gambäck, 2014) is 27.3. Most NLP tools assume one language and one script, and this question breaks both. So the first step is a CRF that tags each word with its language. The entity tagger then finds the crop, wheat, and the disease, yellow rust, Puccinia striiformis.' },
  { alt: '11,09,500 Kisan Call Centre calls, 2009 to 2025; bar chart of 2,87,182 unique questions by topic, led by pests and diseases with 1,03,837.',
    notes: 'The data is real: 11,09,500 call records from the Kisan Call Centre, 2009 to 2025, published on data.gov.in under the Open Government Data licence. They cover 692 districts in 37 states and union territories. After cleaning we have 2,87,182 unique labelled questions. Pests and diseases dominate with over one lakh questions, followed by weather and fertiliser.' },
  { alt: 'Four tiles: Read 98.2% of words tagged correctly; Understand 82% of questions in the right topic; Retrieve 52 ms median search; Answer 0 numbers not in the sources.',
    notes: 'Four steps. Read: a CRF language tagger, 98.2% word accuracy on 1,93,547 HingLID test words. Understand: an ensemble of TF-IDF logistic regression and MuRIL picks one of 14 topics, 82% accuracy on 13,110 test questions, and a CRF tagger finds crops, pests and diseases. Retrieve: hybrid search over 1,61,490 passages in a median of 52 milliseconds. Answer: Qwen3-4B, quantised to 4 bits, writes under a number constraint, so it can only output numbers that appear in the retrieved sources.' },
  { alt: 'The word cotton written as कपास and kapas with a two-way arrow; bar showing 81,130 answers in Devanagari and 78,870 in Roman letters.',
    notes: 'The expert answers are split almost evenly: 81,130 in Devanagari and 78,870 in Roman letters. A question typed in Roman letters still has to find answers written in Devanagari, and the other way round. A character-level Transformer trained on Dakshina converts between the scripts: 80.1% exact words from Devanagari to Roman, against 63% for hand-written rules. Here it writes cotton, kapas, correctly in both directions.' },
  { alt: 'A ploughed field drawn in perspective; the search narrows from 1,61,490 answers to 192, then 30, then 5.',
    notes: 'Retrieval narrows 1,61,490 passages down to five. BM25 keyword search and multilingual E5 dense search each return 100 candidates; reciprocal rank fusion merges them, 192 unique passages in this run. A cross-encoder re-ranks the top 30, entity and intent boosts are added, and the best five go to the writer as numbered sources. The median time is 52 milliseconds. On our 2,000-query evaluation, success at 10 is 0.386 with lenient matching, so retrieval is the part with the most room to improve.' },
  { alt: 'Four identical answer lines: one kept with a 0.97 match and citations 1, 2 and 4; three struck through and merged, with arrows carrying their citations up.',
    notes: 'After generation every sentence is checked against the passages it cites, by meaning and by wording, and its numbers are checked against the sources. In this live run the model repeated the same advice four times. The checker kept one line with a 0.97 match, merged the other three, and joined citations 1, 2 and 4. Lines that no source supports, and helpline filler, are removed before the farmer sees them.' },
  { alt: 'A rice leaf in a circular frame with a warm heat map over the lesion, labelled धान का भूरा धब्बा, rice brown spot, 92%; 99.7% accuracy.',
    notes: 'Crop Doctor is a ConvNeXt-Tiny model fine-tuned on PlantVillage and an Indian rice leaf dataset: 42 classes across 15 crops, 99.74% accuracy and 99.67 macro-F1 on 11,599 held-out images. Grad-CAM shows where the model looked; here it marks the lesion on a rice leaf, brown spot at 92%. One caution: most training photos are taken in controlled conditions, so accuracy on field photos will be lower.' },
  { alt: 'Dot plots: word language, CRF 98.2% against 97.0% and 97.6%; topic, ensemble 82.0% against 79.3%, 80.7% and 81.8%; transliteration, Transformer 80.1% against rules 63.0%.',
    notes: 'Every deployed part was compared with simpler models on held-out data. Word language: CRF 98.18% against 96.99% for character n-grams and 97.56% for MuRIL. Topics: the ensemble reaches 81.98% accuracy against 79.27% for naive Bayes and 81.77% for a linear SVM; on macro-F1 the plain logistic regression is better, 0.768 against 0.740, and we report both. Transliteration: the Transformer gets 80.1% against 62.95% for rules.' },
  { alt: 'Screenshot of the advisor answering the wheat question with one line of advice, three cited Kisan Call Centre sources and a safety note.',
    notes: 'This is the advisor in the browser. The question is shown with each word underlined by language. The answer is one line with three citations, and the side notes show each Kisan Call Centre record, its year, and a link to the open data. It took 16.9 seconds, and every line is supported by a source.' },
  { alt: 'Ten Indian language names in their own scripts arranged in a ring around a wheat-sheaf emblem.',
    notes: 'An ontology of 1,011 concepts, from 74 crops, 40 pests and 55 diseases to 707 places, with 3,159 names in ten Indian languages taken from Wikidata, lets the entity tagger recognise them in any of these languages. Questions in other languages are translated with NLLB-200, the distilled 600M model, and answers go back the same way, with citation markers and numbers protected. We tested Bengali and Marathi end to end.' },
  { alt: 'Closing slide: धन्यवाद, thank you, with an etched hut, trees and sheep; team and open data sources.',
    notes: 'Thank you. All the data is open: Kisan Call Centre transcripts, PlantVillage, myScheme, Wikidata, Dakshina and HingLID. We are happy to take questions or show a live demo.' },
]

const pres = new pptxgen()
pres.layout = 'LAYOUT_16x9'
pres.title = 'Bhasha-Krishi'
pres.subject = 'Code-mixed farm advisory, CSE2707 Natural Language Processing and Text Analytics'
pres.author = 'Team 13, BML Munjal University'

SLIDES.forEach((s, i) => {
  const n = String(i + 1).padStart(2, '0')
  const file = `out/slide-${n}.jpg`
  if (!fs.existsSync(file)) throw new Error('missing ' + file)
  const slide = pres.addSlide()
  slide.background = { color: i === 2 ? '2B241B' : i === 7 ? '5D583D' : 'F7F2E6' }
  slide.addImage({ path: file, x: 0, y: 0, w: 10, h: 5.625, altText: s.alt, objectName: `Slide ${i + 1}` })
  slide.addNotes(s.notes)
})

pres.writeFile({ fileName: 'Bhasha-Krishi.pptx' }).then((f) => console.log('wrote', f))
