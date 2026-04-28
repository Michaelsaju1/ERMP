# ERMP — Emergency Response Multilingual Platform

Offline, GPU-accelerated speech translation for emergency dispatch. Press a
button, speak English or Spanish, hear the translation back in under a few
seconds — with **no network connection required**.

ERMP is a single-laptop demo built around three locally-hosted models, plus a
glossary-override layer tuned for the military and medical terminology that
general translators routinely get wrong.

## Documentation

Full docs are in [`docs/`](docs/) and are set up as a [docsify](https://docsify.js.org)
site (no build step). To browse them locally:

```bash
# Option 1: any static file server. From the repo root:
python -m http.server 3000 --directory docs
# then open http://localhost:3000/

# Option 2: docsify-cli (live reload)
npm i -g docsify-cli
docsify serve docs
```

To publish the same site on GitHub Pages: in the repo settings, enable Pages
on `main` / `/docs`. The site goes live at
`https://Michaelsaju1.github.io/ERMP/`.

Direct links to the underlying markdown:

- [Setup](docs/SETUP.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Glossary override](docs/GLOSSARY.md)
- [Benchmark methodology](docs/BENCHMARK.md)
- [API reference](docs/API.md)

## The 30-second pitch

A 911 dispatcher takes a call from a Spanish-speaking civilian reporting a
casualty. A Marine medic on a forward base needs to brief a local national.
General-purpose machine translation will mangle words like *tourniquet*,
*compound fracture*, *IED*, *hold position*, or *cease fire* — the words that
matter most. ERMP keeps the fluency of a modern neural translator and adds a
surgical override layer that guarantees the critical terminology lands
correctly. It runs entirely on-device, so it works in a field tent with no
connectivity and never sends sensitive comms to a third-party API.

## Benchmark headline

Measured on 25 hand-written military and medical phrases, comparing each
system against a curated reference translation:

| System                    | chrF++ | Critical-term accuracy |
|---------------------------|-------:|-----------------------:|
| Google Translate          |   73.0 | 67% (29 / 43)          |
| Local NLLB-200            |   66.3 | 60% (26 / 43)          |
| **Local NLLB + glossary** |   70.4 | **79% (34 / 43)**      |

The glossary-override layer beats Google by **+12 points** on the metric that
actually matters — whether the life-or-death terminology survived translation
— while staying competitive on general fluency. See
[`benchmark/highlights.md`](benchmark/highlights.md) for the side-by-side
phrase-level breakdown.

## Architecture (one line)

`mic → faster-whisper (STT) → NLLB-200 1.3B (MT) → glossary override → Piper (TTS) → speaker`

Three discrete stages, all on the same GPU, all swappable. Full design notes
in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Quick start

Prerequisites: Windows or Linux with an NVIDIA GPU (~8 GB VRAM), Python 3.11,
ffmpeg on PATH, ~10 GB free disk for model weights.

```bash
py -3.11 -m venv .venv
.venv\Scripts\activate              # Windows; on Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py   # one-shot, ~5 GB download
scripts/serve.bat                   # or: python -m uvicorn server.app:app --port 8000
```

Then open <http://127.0.0.1:8000> and hold **SPACE** (Marine, EN→ES) or
**SHIFT+SPACE** (Civilian, ES→EN) to talk.

Detailed setup, troubleshooting, and the IPv4 workaround we ran into are in
[`docs/SETUP.md`](docs/SETUP.md).

## Project layout

```
server/         FastAPI app, model loaders, pipeline, glossary engine
web/            Plain HTML/CSS/JS — no build step, no framework
scripts/        download_models.py, serve.bat, smoke_test.py, api_test.py
benchmark/      run_benchmark.py + 25-phrase fixture + last-run results
models/         (gitignored) downloaded weights live here after setup
docs/           Architecture and setup notes
```

## Status and scope

**Built and demoable:**
- Offline EN↔ES speech translation pipeline (STT + MT + TTS).
- Glossary override layer covering ~50 military, medical, comms, and civilian
  emergency terms.
- Web UI with push-to-talk, transcript display, confidence indicator, and a
  glossary on/off toggle (so the override layer can be A/B'd live).
- Benchmark harness that scores Google / NLLB / NLLB+glossary against a
  reference set.

**Designed but not in this build:** triage prioritization and geospatial
incident routing. They're part of the broader ERMP vision — this repo is the
translation layer only.

**Not a goal:** beating Google on long-form fluency. Beating Google on
*terminology under emergency conditions* is the whole point.

## Why this stack

Three small, debuggable models beat one large end-to-end model when you need
to demo on hardware you control. If Whisper mishears, you see it in the
transcript. If NLLB hallucinates, you see it before TTS speaks it. If a
glossary swap fires, you can show exactly which term changed and why. A
SeamlessM4T-style monolith collapses all three failures into one opaque
output, which is fine in production and terrible in a pitch.

The full reasoning, including alternatives we tried and rejected (sentinel
tokens, on-the-fly biasing), is in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
