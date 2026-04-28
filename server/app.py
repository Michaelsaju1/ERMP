"""FastAPI entry: serves the SPA and the /pipeline endpoint."""
from __future__ import annotations

import base64
import logging
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from server import models, pipeline
from server.glossary import apply_post_translation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("ermp")

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"

_ready = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _ready
    log.info("Warming up models...")
    models.warmup()
    _ready = True
    log.info("READY.")
    yield


app = FastAPI(title="ERMP Translation Layer", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/")
async def root():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
async def health():
    return {"ready": _ready, "device": models.DEVICE}


class TranslateRequest(BaseModel):
    text: str
    src: str
    tgt: str
    use_glossary: bool = True


@app.post("/translate")
async def translate_endpoint(req: TranslateRequest):
    raw = pipeline.translate(req.text, req.src, req.tgt)
    if req.use_glossary:
        translated, hits = apply_post_translation(req.text, raw, req.src, req.tgt)
    else:
        translated = raw
        hits = []
    return {"translation": translated, "glossary_hits": hits}


@app.post("/pipeline")
async def pipeline_endpoint(
    audio: UploadFile = File(...),
    src_lang: str = Form("en"),
    tgt_lang: str = Form("es"),
    use_glossary: bool = Form(True),
):
    audio_bytes = await audio.read()
    suffix = Path(audio.filename or "").suffix or ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
        f.write(audio_bytes)
        tmp_path = Path(f.name)
    try:
        result = pipeline.process(tmp_path, src_lang, tgt_lang, use_glossary)
    finally:
        try:
            tmp_path.unlink()
        except OSError:
            pass

    audio_b64 = (
        base64.b64encode(result["audio_wav"]).decode("ascii")
        if result["audio_wav"]
        else ""
    )
    return JSONResponse(
        {
            "transcript": result["transcript"],
            "translation": result["translation"],
            "audio_b64": audio_b64,
            "confidence": result["confidence"],
            "avg_logprob": result["avg_logprob"],
            "glossary_hits": result["glossary_hits"],
        }
    )
