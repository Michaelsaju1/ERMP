"""One-shot: fetch Piper voices + Whisper + NLLB.

Uses huggingface_hub with IPv4 forced + per-file retries so we tolerate the
intermittent TLS resets we saw on this machine.
"""
from __future__ import annotations

import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Force IPv4 (this machine's IPv6 path to HF is broken). Must run before any
# import that touches the network.
from server import _force_ipv4  # noqa: F401, E402

os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")
os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "0")

VOICES_DIR = ROOT / "models" / "piper"
WHISPER_DIR = ROOT / "models" / "whisper"
VOICES_DIR.mkdir(parents=True, exist_ok=True)
WHISPER_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "ERMP-installer/1.0"

VOICES = {
    "en_US-lessac-medium": (
        "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
        "en/en_US/lessac/medium/{name}"
    ),
    "es_ES-davefx-medium": (
        "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
        "es/es_ES/davefx/medium/{name}"
    ),
}


def fetch(url: str, dest: Path, retries: int = 4) -> None:
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            print(f"  GET {url}")
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r, dest.open("wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            kb = dest.stat().st_size / 1024
            print(f"  -> {dest.name} ({kb:,.0f} KB)")
            return
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
            last_err = e
            delay = 1.5 ** attempt
            print(f"  ! attempt {attempt + 1}/{retries} failed: {e}; retry in {delay:.1f}s")
            time.sleep(delay)
    raise RuntimeError(f"Failed to download {url}") from last_err


def download_piper() -> None:
    print("=== Piper voices ===")
    for voice_name, url_template in VOICES.items():
        for ext in (".onnx", ".onnx.json"):
            fname = voice_name + ext
            dest = VOICES_DIR / fname
            if dest.exists() and dest.stat().st_size > 0:
                print(f"  cached: {fname}")
                continue
            fetch(url_template.format(name=fname), dest)
            time.sleep(0.3)


def download_hf(repo: str, label: str, max_attempts: int = 25) -> None:
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import LocalEntryNotFoundError

    print(f"\n=== {label} ({repo}) ===")
    t0 = time.time()
    last_err: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            path = snapshot_download(
                repo_id=repo,
                etag_timeout=30,
                max_workers=2,
            )
            break
        except (LocalEntryNotFoundError, OSError, ConnectionError) as e:
            last_err = e
            delay = min(3 * attempt, 30)
            print(f"  ! attempt {attempt}/{max_attempts} failed: {type(e).__name__}: {e}")
            print(f"    retrying in {delay}s (snapshot_download resumes partials)")
            time.sleep(delay)
    else:
        raise RuntimeError(f"Exhausted retries for {repo}") from last_err

    dur = time.time() - t0
    size_mb = sum(p.stat().st_size for p in Path(path).rglob("*") if p.is_file()) / (1024 * 1024)
    print(f"  -> {path} ({size_mb:,.0f} MB in {dur:.1f}s)")


def warm_hf_caches() -> None:
    download_hf("Systran/faster-whisper-medium", "Whisper-medium")
    download_hf("facebook/nllb-200-distilled-1.3B", "NLLB-200 distilled 1.3B")


def verify_load() -> None:
    print("\n=== Verifying load ===")
    from server import models  # noqa: WPS433

    models.warmup()
    print("All models loaded on:", models.DEVICE)


if __name__ == "__main__":
    download_piper()
    warm_hf_caches()
    verify_load()
    print("\nAll set.")
