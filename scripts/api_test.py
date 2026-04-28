"""Hit the running /pipeline endpoint with synthetic audio.

Usage:
  1. Start the server: scripts\\serve.bat
  2. In another shell: python scripts/api_test.py
"""
from __future__ import annotations

import base64
import io
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import httpx

from server.models import get_piper

URL = "http://127.0.0.1:8000/pipeline"


def synth_test_audio(text: str, lang: str) -> bytes:
    voice = get_piper(lang)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        voice.synthesize_wav(text, wav)
    return buf.getvalue()


def call(text: str, src: str, tgt: str, use_glossary: bool = True) -> None:
    print(f"\n--- {src} -> {tgt}  glossary={use_glossary} ---")
    print(f"  in:  {text}")
    audio = synth_test_audio(text, src)
    files = {"audio": ("test.wav", audio, "audio/wav")}
    data = {
        "src_lang": src,
        "tgt_lang": tgt,
        "use_glossary": "true" if use_glossary else "false",
    }
    r = httpx.post(URL, files=files, data=data, timeout=120)
    r.raise_for_status()
    j = r.json()
    audio_kb = len(j.get("audio_b64", "")) * 3 // 4 // 1024
    print(f"  transcript:  {j['transcript']}")
    print(f"  translation: {j['translation']}")
    print(f"  conf={j['confidence']} logprob={j['avg_logprob']:.2f} hits={j['glossary_hits']} audio={audio_kb}KB")


if __name__ == "__main__":
    cases = [
        ("en", "es", "We have a casualty with a gunshot wound to the chest. Apply tourniquet."),
        ("en", "es", "Enemy contact at the perimeter. Cover me, I am falling back."),
        ("es", "en", "Tenemos un combatiente herido. Necesitamos un enfermero de combate."),
    ]
    for src, tgt, text in cases:
        call(text, src, tgt, use_glossary=True)
        call(text, src, tgt, use_glossary=False)
