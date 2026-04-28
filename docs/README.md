# ERMP

**Emergency Response Multilingual Platform** — offline, GPU-accelerated
speech translation for emergency dispatch. Press a button, speak English or
Spanish, hear the translation back in under a few seconds, with no network
connection required.

This is the documentation site. The full repo lives at
[github.com/Michaelsaju1/ERMP](https://github.com/Michaelsaju1/ERMP).

## What it is

A single-laptop demo built around three locally-hosted models, plus a glossary
override layer tuned for the military and medical terminology that
general-purpose translators routinely get wrong.

- [Setup guide](SETUP.md) — prerequisites, installation, model download,
  running the server.
- [Architecture](ARCHITECTURE.md) — pipeline diagram, model choices, why this
  stack and not SeamlessM4T.
- [Glossary override](GLOSSARY.md) — the differentiator: how surgical
  post-translation replacement works and why sentinel-token approaches fail.
- [Benchmark methodology](BENCHMARK.md) — how we score Google vs. NLLB vs.
  NLLB+glossary, and what the headline numbers mean.
- [API reference](API.md) — endpoints exposed by the FastAPI server.

## Headline numbers

Measured on 25 hand-written military and medical phrases:

| System                    | chrF++ | Critical-term accuracy |
|---------------------------|-------:|-----------------------:|
| Google Translate          |   73.0 | 67% (29 / 43)          |
| Local NLLB-200            |   66.3 | 60% (26 / 43)          |
| **Local NLLB + glossary** |   70.4 | **79% (34 / 43)**      |

The glossary-override layer beats Google by **+12 points** on the metric that
actually matters for emergency comms — whether the life-or-death terminology
survived translation — while staying competitive on general fluency.

## What's in scope and what isn't

**This repo:** the translation layer. STT, MT, glossary override, TTS, the
web UI, and the benchmark harness.

**Designed but not built:** triage prioritization and geospatial incident
routing. They're part of the broader ERMP vision; this build is the
translation layer in isolation so the demo runs on one laptop with no
backend dependencies.

**Not a goal:** beating Google on long-form fluency. Beating Google on
*terminology under emergency conditions* is the whole point.
