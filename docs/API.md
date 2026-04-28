# API reference

The server is a FastAPI app at
[`server/app.py`](https://github.com/Michaelsaju1/ERMP/blob/main/server/app.py).
By default it binds to `127.0.0.1:8000`.

FastAPI's auto-generated interactive docs are available at `/docs` (Swagger
UI) and `/redoc` (ReDoc).

## `GET /`

Serves the SPA (`web/index.html`).

## `GET /health`

Liveness and readiness check.

```json
{
  "ready": true,
  "device": "cuda"
}
```

`ready` flips to `true` after model warmup completes on startup. `device` is
`"cuda"` or `"cpu"` depending on what PyTorch can see.

## `POST /translate`

Text-only translation. Used by the benchmark harness so we don't double-load
NLLB into a second process.

**Request:**

```json
{
  "text": "Apply tourniquet to the casualty.",
  "src": "en",
  "tgt": "es",
  "use_glossary": true
}
```

| Field          | Type     | Default | Notes                                       |
|----------------|----------|---------|---------------------------------------------|
| `text`         | string   | —       | Source text. Multi-sentence input is split. |
| `src`          | string   | —       | `"en"` or `"es"`.                            |
| `tgt`          | string   | —       | `"en"` or `"es"`.                            |
| `use_glossary` | boolean  | `true`  | If false, returns raw NLLB output.          |

**Response:**

```json
{
  "translation": "Aplica torniquete a la baja.",
  "glossary_hits": ["torniquete", "baja"]
}
```

`glossary_hits` is the list of curated target-language terms that ended up in
the output (either because NLLB produced them or because the override layer
swapped them in). It does **not** include terms that were expected but
missing.

## `POST /pipeline`

The full audio-to-audio path. Multipart form upload.

**Request fields:**

| Field          | Type   | Default | Notes                                        |
|----------------|--------|---------|----------------------------------------------|
| `audio`        | file   | —       | Audio blob. WebM/Opus from the browser, or any format ffmpeg understands. |
| `src_lang`     | string | `"en"`  | `"en"` or `"es"`.                             |
| `tgt_lang`     | string | `"es"`  | `"en"` or `"es"`.                             |
| `use_glossary` | bool   | `true`  | Same semantics as `/translate`.              |

**Response:**

```json
{
  "transcript": "Apply tourniquet to the casualty.",
  "translation": "Aplica torniquete a la baja.",
  "audio_b64": "<base64 WAV>",
  "confidence": "green",
  "avg_logprob": -0.32,
  "glossary_hits": ["torniquete", "baja"]
}
```

| Field           | Type             | Notes                                                |
|-----------------|------------------|------------------------------------------------------|
| `transcript`    | string           | What Whisper heard.                                  |
| `translation`   | string           | Final translation (post-glossary if enabled).        |
| `audio_b64`     | string (base64)  | TTS output as a WAV file. Empty if translation was empty. |
| `confidence`    | string           | `"green"`, `"yellow"`, or `"red"` — see below.       |
| `avg_logprob`   | float            | Mean Whisper segment log-probability.                |
| `glossary_hits` | array of string  | Same as `/translate`.                                |

### Confidence labels

`avg_logprob` thresholds, applied in
[`server/pipeline.py`](https://github.com/Michaelsaju1/ERMP/blob/main/server/pipeline.py):

| `avg_logprob`   | Label    | Interpretation                                       |
|-----------------|----------|------------------------------------------------------|
| `≥ -0.4`        | `green`  | Clean transcript; trust the rest of the pipeline.    |
| `-0.7` to `-0.4`| `yellow` | Partial — listen to the audio playback to verify.    |
| `< -0.7`        | `red`    | Likely mishear; ask the speaker to repeat.           |

These thresholds are calibrated to Whisper-medium on USB-mic audio in a quiet
room. Re-tune for noisy environments.

## Example: curl

Text translation:

```bash
curl -s http://127.0.0.1:8000/translate \
  -H "Content-Type: application/json" \
  -d '{"text":"Apply tourniquet to the casualty.","src":"en","tgt":"es","use_glossary":true}'
```

Audio translation from a local file:

```bash
curl -s http://127.0.0.1:8000/pipeline \
  -F "audio=@sample.wav" \
  -F "src_lang=en" \
  -F "tgt_lang=es" \
  -F "use_glossary=true"
```
