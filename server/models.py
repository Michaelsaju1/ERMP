"""Lazy-loaded singleton holders for Whisper, NLLB, and Piper."""
from __future__ import annotations

import logging
from pathlib import Path

import torch
from faster_whisper import WhisperModel
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

log = logging.getLogger(__name__)

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
COMPUTE_TYPE = "float16" if DEVICE == "cuda" else "int8"

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
MODELS_DIR.mkdir(exist_ok=True)

WHISPER_SIZE = "medium"
NLLB_NAME = "facebook/nllb-200-distilled-1.3B"

PIPER_VOICES_DIR = MODELS_DIR / "piper"
VOICE_FILES = {
    "en": "en_US-lessac-medium.onnx",
    "es": "es_ES-davefx-medium.onnx",
}

_whisper = None
_nllb_tokenizer = None
_nllb_model = None
_piper_voices: dict[str, object] = {}


def get_whisper() -> WhisperModel:
    global _whisper
    if _whisper is None:
        log.info("Loading Whisper-%s on %s/%s...", WHISPER_SIZE, DEVICE, COMPUTE_TYPE)
        _whisper = WhisperModel(
            WHISPER_SIZE,
            device=DEVICE,
            compute_type=COMPUTE_TYPE,
        )
    return _whisper


def get_nllb():
    global _nllb_tokenizer, _nllb_model
    if _nllb_model is None:
        log.info("Loading NLLB-200-1.3B on %s...", DEVICE)
        _nllb_tokenizer = AutoTokenizer.from_pretrained(NLLB_NAME)
        nllb_dtype = torch.float16 if DEVICE == "cuda" else torch.float32
        _nllb_model = AutoModelForSeq2SeqLM.from_pretrained(
            NLLB_NAME, dtype=nllb_dtype
        ).to(DEVICE)
        _nllb_model.eval()
    return _nllb_tokenizer, _nllb_model


def get_piper(lang: str):
    if lang not in _piper_voices:
        from piper import PiperVoice

        voice_path = PIPER_VOICES_DIR / VOICE_FILES[lang]
        if not voice_path.exists():
            raise FileNotFoundError(
                f"Piper voice not found: {voice_path}\n"
                f"Run:  python scripts/download_models.py"
            )
        log.info("Loading Piper voice: %s", voice_path.name)
        _piper_voices[lang] = PiperVoice.load(str(voice_path))
    return _piper_voices[lang]


def warmup() -> None:
    get_whisper()
    get_nllb()
    get_piper("en")
    get_piper("es")
    log.info("All models loaded on %s.", DEVICE)
