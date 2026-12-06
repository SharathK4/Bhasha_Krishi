<p align="center">
  <img src="docs/images/hero.jpg" alt="Bhasha-Krishi landing page: an etched pastoral landscape under the headline" width="100%">
</p>

<h1 align="center">Bhasha-Krishi</h1>

<p align="center"><i>Farm advice in the language of the field.</i></p>

<p align="center">
  <img src="docs/images/slide-02.jpg" alt="A code-mixed farmer question with Hindi words in saffron and English words in blue" width="49%">
  <img src="docs/images/slide-06.jpg" alt="The search narrowing from 1,61,490 answers to 5, drawn as a ploughed field" width="49%">
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/images/advisor.jpg" alt="The advisor answering a wheat yellow-rust question with three cited Kisan Call Centre sources"></td>
    <td width="50%"><img src="docs/images/crop-doctor.jpg" alt="Crop Doctor diagnosing rice brown spot with a Grad-CAM heat map"></td>
  </tr>
  <tr>
    <td align="center"><b>Advisor</b>: every line of advice cites its source</td>
    <td align="center"><b>Crop Doctor</b>: a leaf photo, a diagnosis and where the model looked</td>
  </tr>
</table>

<p align="center">
  <img src="docs/images/slide-04.jpg" alt="Four steps: Read 98.2%, Understand 82%, Retrieve 52 ms, Answer 0 invented numbers" width="32%">
  <img src="docs/images/slide-07.jpg" alt="The verifier keeping one line and merging three repeats" width="32%">
  <img src="docs/images/slide-08.jpg" alt="A rice leaf with a heat map and 99.7% accuracy" width="32%">
</p>
<p align="center">
  <img src="docs/images/slide-09.jpg" alt="Dot plots comparing the deployed models with simpler baselines" width="32%">
  <img src="docs/images/slide-11.jpg" alt="Ten Indian languages arranged in a ring" width="32%">
  <img src="docs/images/slide-01.jpg" alt="Title slide" width="32%">
</p>

<p align="center">
  <a href="docs/images/poster.jpg"><img src="docs/images/poster.jpg" alt="A0 research poster" width="62%"></a>
</p>

---

## What it is

Farmers in India often ask about their crops in Hindi typed in Roman letters, with English words mixed in:
*"mere gehu me yellow rust aa gaya hai, kaunsa spray karu?"* Bhasha-Krishi reads questions like this word by word,
searches 1.6 lakh real expert answers from the Kisan Call Centre, and writes a reply in which every line is checked
against a cited source. A second tool, Crop Doctor, diagnoses diseases from a leaf photo.

| Step | How | Result on held-out data |
|---|---|---|
| Read | CRF language ID per word, character Transformer between scripts | 98.2% words, 80.1% transliteration |
| Understand | MuRIL + TF-IDF ensemble for 14 topics, CRF entity tagger | 82.0% topic accuracy |
| Retrieve | BM25 + multilingual E5, reciprocal rank fusion, cross-encoder | 52 ms median, success@10 0.386 |
| Answer | Qwen3-4B (4-bit), numbers limited to the sources, sentence-level verifier | every line cited |
| Translate | NLLB-200 for ten Indian languages | |
| Crop Doctor | ConvNeXt-Tiny, CLIP leaf check, Grad-CAM | 99.7% on 11,599 test images |

All data is public: Kisan Call Centre transcripts (data.gov.in), PlantVillage, an Odisha rice-leaf dataset, HingLID,
Dakshina, Amazon MASSIVE, myScheme and Wikidata. No synthetic data.

## Run it locally

You need **Python 3.11+**, **Node 18+**, and an NVIDIA GPU with 8 GB or more for the full language model.
It runs on CPU too, more slowly; set `BK_USE_LLM=0` to answer straight from the retrieved sources instead.

**1. Install**

```bash
git clone https://github.com/SharathK4/Bhasha_Krishi.git
cd Bhasha_Krishi

python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128   # or the CPU build
pip install -r backend/requirements.txt

cd frontend && npm install && npm run build && cd ..
```

**2. Build the data and models** (once; downloads several GB into `BK_ARTIFACTS`, default `C:/tmp/bhasha_krishi`)

```bash
cd backend
python scripts/dl_raw.py                 # KCC logs, Dakshina, PlantVillage, rice leaves
python scripts/dl_models.py              # Qwen3, NLLB-200, CLIP, cross-encoder
python training/prepare_kcc.py
python training/prepare_massive.py       # needs massive.tar.gz (Amazon MASSIVE v1.1) in raw/
python training/build_ontology.py
python scripts/scrape_kisansarathi.py
python training/scrape_plantvillage_library.py
python training/build_kb.py
python training/build_index.py
python training/train_lid.py             # needs the HingLID corpus in raw/hinglid
python training/train_translit.py
python training/train_intent_baselines.py
python training/train_ner_crf.py
python training/train_nlu.py --task joint
python training/train_disease.py --arch convnext_tiny.fb_in22k_ft_in1k --epochs 6
python eval/collect_metrics.py
```

**3. Start**

```bash
cd backend
uvicorn server:app --port 8000
```

Open **http://localhost:8000**. For frontend development, run `npm run dev` in `frontend/` as well; it proxies `/api` to port 8000.

## Repository

```
backend/       FastAPI server, NLP pipeline (bhasha/), training and evaluation scripts, small data files
frontend/      Vite + React site: landing page, advisor, Crop Doctor
presentation/  Slide deck (.pptx, .pdf), A0 poster (.pdf) and their sources
docs/images/   Pictures used in this README
```

<p align="center"><sub>Team 13, BML Munjal University, CSE2707 Natural Language Processing and Text Analytics</sub></p>
