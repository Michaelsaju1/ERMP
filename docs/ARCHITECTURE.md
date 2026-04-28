# Architecture

## Pipeline

```
                   ┌─────────────────────────────────────────────┐
   browser mic ───▶│  /pipeline (multipart audio + lang flags)   │
                   └────────────────────┬────────────────────────┘
                                        │
                                        ▼
                        ┌──────────────────────────────┐
                        │   faster-whisper (medium)    │  STT
                        │   CUDA, float16, beam=5      │
                        │   VAD filter on              │
                        └───────────┬──────────────────┘
                                    │  source-language transcript
                                    │  + per-segment avg_logprob
                                    ▼
                        ┌──────────────────────────────┐
                        │   NLLB-200 distilled 1.3B    │  MT
                        │   CUDA, float16, beam=4      │
                        │   per-sentence translation   │
                        └───────────┬──────────────────┘
                                    │  raw target translation
                                    ▼
                        ┌──────────────────────────────┐
                        │   Glossary override layer    │  surgical fix
                        │   ~50 entries, regex-based   │
                        │   replaces wrong renderings  │
                        │   with curated target form   │
                        └───────────┬──────────────────┘
                                    │  corrected translation
                                    ▼
                        ┌──────────────────────────────┐
                        │   Piper (medium voice)       │  TTS
                        │   ONNX, CPU, ~real-time      │
                        └───────────┬──────────────────┘
                                    │  WAV bytes
                                    ▼
                   ┌─────────────────────────────────────────────┐
                   │  JSON: transcript, translation, audio_b64,  │
                   │  confidence (green/yellow/red), hits[]      │
                   └─────────────────────────────────────────────┘
```

The whole loop runs locally. No external API is contacted at runtime.

## Model choices

| Stage | Model                               | Why                                                  |
|-------|-------------------------------------|------------------------------------------------------|
| STT   | faster-whisper Whisper-medium       | CTranslate2 backend, runs in float16 on a 4060, VAD bundled. |
| MT    | facebook/nllb-200-distilled-1.3B    | 1.3 B params fits in 8 GB VRAM at fp16; has Spanish high-resource quality without paid API. |
| TTS   | Piper (en_US-lessac-medium / es_ES-davefx-medium) | ONNX, sub-second latency, sounds human enough not to distract from the demo. |

Quantization isn't needed — the laptop GPU has headroom. If we ever needed to
go to a 4 GB card, we'd switch Whisper to int8 and NLLB to int8_float16.

## Glossary override design

The naive idea is to inject sentinel tokens around critical terms before
translation (e.g. `<TERM_5>tourniquet</TERM_5>`) and replace them on the way
out. We tried that. NLLB treats sentinels as content, hallucinates around
them, and produces worse output than no intervention at all.

What works: **post-translation surgical replacement.** NLLB translates
normally and produces fluent output. Then for every glossary entry whose
source phrase appeared in the source text, we check whether the curated
target form is in the translation. If yes, we mark it landed and move on. If
not, we look for known wrong renderings (e.g. NLLB likes to translate "cover
me" as "me cubre" instead of "cúbreme") and swap them for the curated form.

This keeps NLLB's overall fluency intact and only intervenes where it would
otherwise butcher something critical. Implementation in
[`server/glossary.py`](../server/glossary.py).

The glossary is a flat Python list of `GlossaryEntry` records:

```python
GlossaryEntry(
    en="cover me",
    es="cúbreme",
    category="military",
    es_alts=("me cubre", "cubrirme", "cubreme", "me cubra", "cúbrame"),
)
```

`*_alts` are the wrong-but-plausible renderings observed empirically when
running NLLB on the benchmark set. Adding a new term is pure data — no code
changes. Categories are `medical`, `military`, `comms`, and `civilian`.

## Why three stages, not SeamlessM4T

SeamlessM4T does end-to-end speech-to-speech translation in one model. It's
also (a) larger, (b) Spanish-only at the size we'd want, and (c) opaque: when
something goes wrong on stage you can't see *which* stage went wrong. The
three-stage pipeline is debuggable, swappable, and fails gracefully. If the
microphone picks up clipping, you see "garbled english" in the transcript
panel before the translator even runs. If NLLB hallucinates, the glossary
either fixes it or the term is visibly missing in the translated panel.

For production this might invert. For a pitch where reliability per-demo-run
matters more than ceiling quality, three stages wins.

## Confidence signal

`avg_logprob` from Whisper segments is mapped to a green / yellow / red label
in [`server/pipeline.py`](../server/pipeline.py):

| avg_logprob   | Label  | Meaning                                              |
|---------------|--------|------------------------------------------------------|
| ≥ -0.4        | green  | Clean transcript, trust the rest of the pipeline.    |
| -0.7 to -0.4  | yellow | Partial — listen to the audio playback to verify.    |
| < -0.7        | red    | Likely mishear; ask the speaker to repeat.           |

The thresholds are calibrated to Whisper-medium on clean USB-mic audio. They
should be re-tuned for noisier environments.

## Why a Python 3.11 venv specifically

Anaconda's default Python 3.13 ships on the demo machine, but `ctranslate2`
(the backend behind faster-whisper) lags on 3.13 wheels. The setup script
assumes `py -3.11`. See [`docs/SETUP.md`](SETUP.md) for the full preflight.

## Why FastAPI + plain HTML

The frontend is three files (`index.html`, `app.js`, `styles.css`), no build
step, no framework. The whole UI is two big push-to-talk buttons; React would
be overhead. FastAPI gets us automatic OpenAPI docs at `/docs` and async file
uploads for free. The pipeline endpoint takes a multipart audio blob, returns
JSON with a base64-encoded WAV — simple enough to debug with `curl`.

## Endpoints

| Method | Path        | Purpose                                                     |
|--------|-------------|-------------------------------------------------------------|
| GET    | `/`         | Serves the SPA.                                             |
| GET    | `/health`   | `{ "ready": bool, "device": "cuda" \| "cpu" }`              |
| POST   | `/translate`| Text-only path. JSON in, JSON out. Used by the benchmark.   |
| POST   | `/pipeline` | Full audio→audio path. Multipart in, JSON+base64 audio out. |

The `/translate` endpoint exists specifically so the benchmark harness can
score local NLLB without re-loading the 1.3 B model in a second process. See
[`benchmark/run_benchmark.py`](../benchmark/run_benchmark.py).
