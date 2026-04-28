# Setup

This document is the long-form version of the README quick start. If
something fails, the answer is probably here.

## Hardware

Verified on:

- Intel Core Ultra 7 155H (16 cores / 22 threads)
- 32 GB RAM
- **NVIDIA RTX 4060 Laptop, 8 GB VRAM**
- ~10 GB free disk for model weights, plus headroom

It will probably work on any CUDA-capable GPU with 6 GB+ VRAM. CPU-only mode
runs but is too slow to feel real-time and is not the supported path.

## Software prerequisites

| Tool    | Version             | Notes                                          |
|---------|---------------------|------------------------------------------------|
| Python  | 3.11                | **Not** 3.12 or 3.13 — see below.              |
| ffmpeg  | ≥ 6.0               | Must be on PATH. Whisper uses it for decoding. |
| git     | any recent          |                                                |
| NVIDIA driver | ≥ 555         | Needed for CUDA 12.x runtime.                  |
| Node    | 20.x (optional)     | Only if you plan to run any tooling against the web/.|

Verified versions on the demo machine: ffmpeg 6.1.1, git 2.50.1, Node 20.19.6,
NVIDIA driver 581.95.

### Python 3.11, not 3.13

The translation pipeline depends transitively on `ctranslate2`, which lags on
Python 3.13 wheel availability. If `pip install` complains about no matching
distribution for ctranslate2 or faster-whisper, you're on the wrong Python.

On Windows with the standard Python launcher:

```bash
py -3.11 -m venv .venv
.venv\Scripts\activate
python --version    # should print 3.11.x
```

On Linux:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

If `py -3.11` doesn't exist, install Python 3.11 from python.org and re-run.
Don't `conda activate` an Anaconda 3.13 environment — even if you can pip-install
into it, faster-whisper won't load.

## Installation

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

This pulls PyTorch with CUDA 12.x, `transformers`, `faster-whisper`,
`piper-tts`, `fastapi`, and a couple of benchmark dependencies. First install
takes a few minutes.

Verify CUDA is visible from Python:

```bash
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

You should see `True NVIDIA GeForce RTX 4060 Laptop GPU` (or whatever your
card is). If it prints `False`, your driver is too old or PyTorch installed
the CPU build — re-install with `pip install torch --index-url
https://download.pytorch.org/whl/cu121` and retry.

## Download models

```bash
python scripts/download_models.py
```

This pulls roughly:

- `Systran/faster-whisper-medium` — ~1.5 GB
- `facebook/nllb-200-distilled-1.3B` — ~5 GB
- Two Piper voices (`en_US-lessac-medium`, `es_ES-davefx-medium`) — ~60 MB

Total wire transfer is around 6–7 GB. The script:

1. Forces IPv4 (the dev machine had a broken IPv6 path to Hugging Face — see
   [`server/_force_ipv4.py`](../server/_force_ipv4.py)).
2. Retries up to 25 times with exponential backoff because TLS resets are
   common on flaky Wi-Fi.
3. Resumes partial downloads (`snapshot_download` handles this for the HF
   models).
4. Verifies the load by warming all four models on the GPU at the end.

If the script aborts mid-download, just re-run it. Cached files are skipped.

If you want to set a Hugging Face token (NLLB and Whisper are public, so this
is optional), put it in `.env`:

```
HF_TOKEN=hf_xxx
HUGGINGFACE_HUB_TOKEN=hf_xxx
```

`.env` is gitignored.

## Running the server

The shipped wrapper:

```bash
scripts/serve.bat
```

Or directly:

```bash
python -m uvicorn server.app:app --host 127.0.0.1 --port 8000
```

The first request triggers a model warmup that loads Whisper, NLLB, and both
Piper voices onto the GPU. Watch the log for `READY.` — that's your green
light. Subsequent requests are fast (sub-second translation, ~1–3 s end-to-end
including STT and TTS).

Open <http://127.0.0.1:8000> in any modern browser. Microphone permission is
required (the page uses the standard `getUserMedia` API).

## Smoke test

To verify the full pipeline without speaking into a mic:

```bash
python scripts/smoke_test.py        # end-to-end check using a sample audio file
python scripts/api_test.py          # text-only /translate round-trip
```

Both scripts assume the server is already running on port 8000.

## Running the benchmark

With the server running:

```bash
python benchmark/run_benchmark.py
```

This scores Google Translate vs. local NLLB vs. local NLLB + glossary on the
25-phrase set in [`benchmark/phrases.json`](../benchmark/phrases.json), and
writes:

- `benchmark/results.csv` — full per-phrase comparison
- `benchmark/results.txt` — summary table for slides
- `benchmark/highlights.md` — the top wins for the pitch deck

`results.csv` is gitignored (regenerated per run). `results.txt` and
`highlights.md` are committed so they're visible from GitHub without running
the harness.

The benchmark talks to Google Translate's public web endpoint, so it needs a
network connection. The translation app itself does not.

## Common issues

**`Failed to download piper voice`** — Hugging Face was rate-limiting or
blocking. Re-run `download_models.py`; it resumes.

**`CUDA out of memory`** — something else is using the GPU. Close any browser
tab running WebGL / video and any other CUDA process. NLLB-1.3B + Whisper-
medium + both Piper voices fit in 8 GB with about 1.5 GB to spare.

**`ffmpeg not found`** — install ffmpeg and add it to PATH. On Windows,
`winget install Gyan.FFmpeg` works.

**`MediaRecorder is not supported`** in the browser — use Chrome, Edge, or
Firefox. Safari support for `audio/webm` is incomplete.

**Long first response** — model warmup runs on the first request if you skip
the lifespan startup. Look for `READY.` in the server log before you click
the button.

**Phantom Spanish in the English transcript** — Whisper sometimes auto-detects
the wrong language. The frontend forces `src_lang` per button, so this only
happens if you held the wrong button.
