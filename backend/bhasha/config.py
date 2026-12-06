"""Central configuration for Bhasha-Krishi.

Small, version-controlled artefacts (ontology, knowledge base, metrics) live inside the
repository under ``backend/data``. Heavy artefacts (raw datasets, trained weights, the
virtualenv) live outside OneDrive in ``BK_ARTIFACTS`` (default ``C:/tmp/bhasha_krishi``)
so that syncing never touches multi-gigabyte files.
"""
from __future__ import annotations

import os
from pathlib import Path

# transformers >= 5 auto-loads Hub kernels (liger) that need Triton, which has no Windows build
os.environ.setdefault("USE_HUB_KERNELS", "NO")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
ONTOLOGY_DIR = DATA_DIR / "ontology"
KB_DIR = DATA_DIR / "kb"
GAZ_DIR = DATA_DIR / "gazetteers"
EVAL_DIR = DATA_DIR / "eval"

ARTIFACTS = Path(os.environ.get("BK_ARTIFACTS", "C:/tmp/bhasha_krishi"))
RAW_DIR = ARTIFACTS / "raw"
MODELS_DIR = ARTIFACTS / "models"
CACHE_DIR = ARTIFACTS / "cache"

for _d in (DATA_DIR, ONTOLOGY_DIR, KB_DIR, GAZ_DIR, EVAL_DIR, MODELS_DIR, CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Hugging Face model ids (all public, ungated)
NLU_BACKBONE = os.environ.get("BK_NLU_BACKBONE", "google/muril-base-cased")
EMBED_MODEL = os.environ.get("BK_EMBED_MODEL", "intfloat/multilingual-e5-small")
RERANK_MODEL = os.environ.get("BK_RERANK_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
MT_MODEL = os.environ.get("BK_MT_MODEL", "facebook/nllb-200-distilled-600M")
LLM_MODEL = os.environ.get("BK_LLM_MODEL", "Qwen/Qwen3-4B-Instruct-2507")
CLIP_MODEL = os.environ.get("BK_CLIP_MODEL", "openai/clip-vit-base-patch32")

# Runtime switches
USE_LLM = os.environ.get("BK_USE_LLM", "1") == "1"
LLM_4BIT = os.environ.get("BK_LLM_4BIT", "1") == "1"
DEVICE = os.environ.get("BK_DEVICE", "auto")  # auto | cuda | cpu

# Public sample key published on data.gov.in for the open Agmarknet resource
# (rate-limited, 10 records per call). Override with your own key via env.
DATA_GOV_KEY = os.environ.get("DATA_GOV_API_KEY", "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b")

KCC_HELPLINE = "1800-180-1551"


def device() -> str:
    if DEVICE != "auto":
        return DEVICE
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:  # pragma: no cover
        return "cpu"
