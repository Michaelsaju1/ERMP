"""STT -> glossary -> translate -> glossary-restore -> TTS."""
from __future__ import annotations

import io
import logging
import re
import wave
from pathlib import Path

from server import models
from server.glossary import apply_post_translation

log = logging.getLogger(__name__)

NLLB_LANG = {"en": "eng_Latn", "es": "spa_Latn"}

# NLLB-200 was trained on FLORES sentence pairs and tends to drop everything
# after the first sentence. Split on sentence boundaries and translate each.
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ſ¿¡])")


def _split_sentences(text: str) -> list[str]:
    text = text.strip()
    if not text:
        return []
    parts = _SENT_SPLIT.split(text)
    return [p.strip() for p in parts if p.strip()]


def transcribe(audio_path: Path, language: str) -> dict:
    whisper = models.get_whisper()
    segments, info = whisper.transcribe(
        str(audio_path),
        language=language,
        beam_size=5,
        vad_filter=True,
    )
    segments = list(segments)
    text = " ".join(s.text.strip() for s in segments).strip()
    avg_logprob = (
        sum(s.avg_logprob for s in segments) / len(segments) if segments else -1.0
    )
    return {
        "text": text,
        "avg_logprob": avg_logprob,
        "detected_language": info.language,
    }


def _translate_one(text: str, src: str, tgt: str) -> str:
    tokenizer, model = models.get_nllb()
    tokenizer.src_lang = NLLB_LANG[src]
    inputs = tokenizer(text, return_tensors="pt").to(model.device)
    forced_bos = tokenizer.convert_tokens_to_ids(NLLB_LANG[tgt])
    output = model.generate(
        **inputs,
        forced_bos_token_id=forced_bos,
        max_length=256,
        num_beams=4,
    )
    return tokenizer.batch_decode(output, skip_special_tokens=True)[0].strip()


def translate(text: str, src: str, tgt: str) -> str:
    sentences = _split_sentences(text)
    if not sentences:
        return ""
    return " ".join(_translate_one(s, src, tgt) for s in sentences)


def synthesize(text: str, lang: str) -> bytes:
    if not text.strip():
        return b""
    voice = models.get_piper(lang)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        voice.synthesize_wav(text, wav)
    return buf.getvalue()


def confidence_label(avg_logprob: float) -> str:
    if avg_logprob >= -0.4:
        return "green"
    if avg_logprob >= -0.7:
        return "yellow"
    return "red"


def process(audio_path: Path, src: str, tgt: str, use_glossary: bool = True) -> dict:
    stt = transcribe(audio_path, src)
    src_text = stt["text"]
    if not src_text:
        return {
            "transcript": "",
            "translation": "",
            "audio_wav": b"",
            "confidence": "red",
            "avg_logprob": stt["avg_logprob"],
            "glossary_hits": [],
        }

    raw = translate(src_text, src, tgt)
    if use_glossary:
        translated, glossary_hits = apply_post_translation(src_text, raw, src, tgt)
    else:
        translated = raw
        glossary_hits = []

    audio_wav = synthesize(translated, tgt)
    return {
        "transcript": src_text,
        "translation": translated,
        "audio_wav": audio_wav,
        "confidence": confidence_label(stt["avg_logprob"]),
        "avg_logprob": stt["avg_logprob"],
        "glossary_hits": glossary_hits,
    }
