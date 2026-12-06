"""Bhasha-Krishi API (FastAPI).

    uvicorn server:app --port 8000          (from the backend/ folder, with the project virtualenv)

Endpoints
  POST /api/chat        {"message", "sid"?, "lang"?} -> text/event-stream of pipeline events (session, stage, token, answer)
  POST /api/diagnose    multipart "file" (leaf photo) -> diagnosis card (quality, CLIP gate, top-5, Grad-CAM, library)
  POST /api/analyze     {"text"} -> normalisation / LID / transliteration / NLU only (the "NLP lab")
  POST /api/reset       {"sid"} -> forget a conversation
  GET  /api/stats       datasets, knowledge base, model and evaluation numbers for the website
  GET  /api/health      component status
  GET  /api/samples     real held-out test images for the Crop Doctor demo (served from /samples/...)
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from bhasha import pipeline as PL
from bhasha.config import DATA_DIR, EVAL_DIR
from bhasha.generation import llm as LLM
from bhasha.nlu import state as ST

app = FastAPI(title="Bhasha-Krishi API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
SAMPLES = DATA_DIR / "samples"
FRONTEND = Path(__file__).resolve().parents[1] / "frontend" / "dist"
STARTED = time.time()
WARM = {"status": "starting", "ready": {}}


class ChatIn(BaseModel):
    message: str = Field("", max_length=1000)
    sid: str | None = None
    lang: str | None = None


class TextIn(BaseModel):
    text: str = Field(..., max_length=1000)


class SidIn(BaseModel):
    sid: str


def _warm():
    try:
        WARM["status"] = "warming"
        p = PL.get()
        WARM["ready"] = p.warmup(llm=os.environ.get("BK_WARM_LLM", "1") == "1")
        if os.environ.get("BK_WARM_VISION", "1") == "1":
            from bhasha.vision import diagnose as DG
            t = time.time()
            DG.get()._load_clip()
            WARM["ready"]["vision"] = round((time.time() - t) * 1000, 1)
        WARM["status"] = "ready"
    except Exception as e:  # pragma: no cover
        WARM["status"] = f"error: {e!r}"


@app.on_event("startup")
def startup():
    threading.Thread(target=_warm, daemon=True).start()


# ---------------------------------------------------------------------------------------------- chat
def _sse(ev: dict) -> bytes:
    return f"event: {ev['type']}\ndata: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n".encode("utf-8")


@app.post("/api/chat")
async def chat(body: ChatIn):
    lang = body.lang if body.lang in (None, "en", "hi", "hi-Latn") else None
    q: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def work():
        try:
            for ev in PL.get().run(body.message, body.sid, lang):
                loop.call_soon_threadsafe(q.put_nowait, ev)
        except Exception as e:  # pragma: no cover
            loop.call_soon_threadsafe(q.put_nowait, {"type": "error", "message": repr(e)})
        finally:
            loop.call_soon_threadsafe(q.put_nowait, None)

    threading.Thread(target=work, daemon=True).start()

    async def gen():
        while True:
            ev = await q.get()
            if ev is None:
                yield b"event: done\ndata: {}\n\n"
                break
            yield _sse(ev)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/reset")
def reset(body: SidIn):
    ST.STORE.reset(body.sid)
    return {"ok": True}


@app.post("/api/analyze")
def analyze(body: TextIn):
    return PL.get().analyze(body.text)


# ---------------------------------------------------------------------------------------------- vision
@app.post("/api/diagnose")
async def diagnose(file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        raise HTTPException(400, "empty file")
    if len(data) > 12 * 1024 * 1024:
        raise HTTPException(413, "image larger than 12 MB")
    from bhasha.vision import diagnose as DG

    try:
        res = await asyncio.to_thread(DG.get().diagnose, data)
    except Exception as e:
        return JSONResponse({"status": "bad_image", "message": f"Could not read this file as an image ({type(e).__name__})."}, 200)
    return res


@app.get("/api/samples")
def samples():
    p = SAMPLES / "samples.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


if SAMPLES.exists():
    app.mount("/samples", StaticFiles(directory=SAMPLES), name="samples")


# ---------------------------------------------------------------------------------------------- stats / health
@app.get("/api/stats")
def stats():
    p = EVAL_DIR / "results" / "summary.json"
    s = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    s["live"] = {"llm": LLM.status(), "warm": WARM, "uptime_s": round(time.time() - STARTED)}
    return s


@app.get("/api/health")
def health():
    return {"ok": True, "warm": WARM, "llm": LLM.status(), "sessions": len(ST.STORE.s)}


# ---------------------------------------------------------------------------------------------- website (production build)
if FRONTEND.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = FRONTEND / path
        return FileResponse(f if path and f.is_file() else FRONTEND / "index.html")
