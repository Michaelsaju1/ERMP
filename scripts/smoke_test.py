"""End-to-end smoke test: NLLB translation only (no audio I/O)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server import pipeline, models
from server.glossary import apply_post_translation

print("Warming up models...")
models.warmup()
print("Models loaded.\n")

cases = [
    ("en", "es", "We have a casualty with a gunshot wound to the chest. Apply tourniquet now."),
    ("en", "es", "Enemy contact at the perimeter. Cover me, I am falling back."),
    ("es", "en", "Tenemos un combatiente herido. Necesitamos un enfermero de combate."),
]

for src, tgt, text in cases:
    print(f"--- {src.upper()} -> {tgt.upper()} ---")
    print(f"  in:        {text}")
    raw = pipeline.translate(text, src, tgt)
    print(f"  raw NLLB:  {raw}")
    fixed, hits = apply_post_translation(text, raw, src, tgt)
    print(f"  +glossary: {fixed}")
    print(f"  hits: {hits}")
    print()

print("Smoke test complete.")
