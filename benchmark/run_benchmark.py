"""Score Google Translate vs. local NLLB vs. local NLLB+glossary.

Two metrics:
  - chrF++ (sacrebleu)               general translation fluency vs. reference
  - critical-term accuracy            % of military/medical glossary terms
                                      that appear correctly in the output

Term accuracy is the demo-relevant metric: in combat/triage, getting "medic"
or "tourniquet" right matters more than overall fluency. Our glossary-override
should dominate this metric while staying competitive on chrF++.

Talks to the running ERMP server over HTTP for the local translations so we
don't double-load NLLB onto the GPU. Run scripts/serve.bat first.

Outputs:
  benchmark/results.csv     side-by-side comparison
  benchmark/results.txt     summary table (paste into slide)
  benchmark/highlights.md   top wins for the slide
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server import _force_ipv4  # noqa: F401, E402
from server.glossary import find_source_hits  # noqa: E402

PHRASES_PATH = ROOT / "benchmark" / "phrases.json"
RESULTS_CSV = ROOT / "benchmark" / "results.csv"
RESULTS_TXT = ROOT / "benchmark" / "results.txt"
HIGHLIGHTS_MD = ROOT / "benchmark" / "highlights.md"
SERVER = "http://127.0.0.1:8000"


def google_translate(text: str, src: str, tgt: str) -> str:
    url = "https://translate.googleapis.com/translate_a/single?" + urllib.parse.urlencode(
        {"client": "gtx", "sl": src, "tl": tgt, "dt": "t", "q": text}
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return "".join(seg[0] for seg in data[0])
    except Exception as e:  # noqa: BLE001
        return f"[google error: {e}]"


def local_translate(text: str, src: str, tgt: str, with_glossary: bool) -> str:
    r = httpx.post(
        f"{SERVER}/translate",
        json={"text": text, "src": src, "tgt": tgt, "use_glossary": with_glossary},
        timeout=60,
    )
    r.raise_for_status()
    return r.json()["translation"]


def chrf(hypothesis: str, reference: str) -> float:
    from sacrebleu.metrics import CHRF
    return CHRF(word_order=2).sentence_score(hypothesis, [reference]).score


def expected_terms(en: str) -> list[str]:
    """Critical military/medical Spanish terms expected for this English source."""
    return [e.es for e in find_source_hits(en, "en")]


def term_hits(translation: str, terms: list[str]) -> tuple[int, int]:
    if not terms:
        return (0, 0)
    t_lower = translation.lower()
    hits = sum(1 for term in terms if term.lower() in t_lower)
    return (hits, len(terms))


def main() -> None:
    try:
        h = httpx.get(f"{SERVER}/health", timeout=5).json()
        assert h.get("ready"), h
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: server not responding at {SERVER}: {e}")
        print("Start it first with scripts\\serve.bat")
        sys.exit(1)

    phrases = json.loads(PHRASES_PATH.read_text(encoding="utf-8"))
    print(f"Scoring {len(phrases)} phrases against running server.\n")

    rows = []
    chrf_total = {"google": 0.0, "local": 0.0, "local_gloss": 0.0}
    term_total = {"google": [0, 0], "local": [0, 0], "local_gloss": [0, 0]}

    for i, p in enumerate(phrases, 1):
        en, ref = p["en"], p["es"]
        terms = expected_terms(en)

        g = google_translate(en, "en", "es")
        l = local_translate(en, "en", "es", with_glossary=False)
        lg = local_translate(en, "en", "es", with_glossary=True)

        sg, sl, slg = chrf(g, ref), chrf(l, ref), chrf(lg, ref)
        gh, gn = term_hits(g, terms)
        lh, ln = term_hits(l, terms)
        lgh, lgn = term_hits(lg, terms)

        chrf_total["google"] += sg
        chrf_total["local"] += sl
        chrf_total["local_gloss"] += slg
        term_total["google"][0] += gh; term_total["google"][1] += gn
        term_total["local"][0] += lh; term_total["local"][1] += ln
        term_total["local_gloss"][0] += lgh; term_total["local_gloss"][1] += lgn

        rows.append({
            "i": i, "en": en, "ref_es": ref,
            "expected_terms": "; ".join(terms),
            "google": g, "google_chrf": round(sg, 1), "google_terms": f"{gh}/{gn}",
            "local": l, "local_chrf": round(sl, 1), "local_terms": f"{lh}/{ln}",
            "local_gloss": lg, "local_gloss_chrf": round(slg, 1), "local_gloss_terms": f"{lgh}/{lgn}",
        })
        print(
            f"[{i:02d}] terms={gh}/{lh}/{lgh} of {gn}  "
            f"chrF G={sg:5.1f} L={sl:5.1f} L+G={slg:5.1f}  | {en[:55]}"
        )

    n = len(phrases)
    chrf_avg = {k: v / n for k, v in chrf_total.items()}
    term_pct = {
        k: (100.0 * v[0] / v[1]) if v[1] else 0.0
        for k, v in term_total.items()
    }

    summary_lines = [
        "ERMP translation benchmark",
        f"  {n} military/medical phrases",
        "",
        "                            chrF++   critical-term accuracy",
        f"  Google Translate          {chrf_avg['google']:5.1f}    {term_pct['google']:5.1f}%   ({term_total['google'][0]}/{term_total['google'][1]})",
        f"  Local NLLB                {chrf_avg['local']:5.1f}    {term_pct['local']:5.1f}%   ({term_total['local'][0]}/{term_total['local'][1]})",
        f"  Local NLLB + glossary     {chrf_avg['local_gloss']:5.1f}    {term_pct['local_gloss']:5.1f}%   ({term_total['local_gloss'][0]}/{term_total['local_gloss'][1]})",
    ]
    print("\n" + "\n".join(summary_lines))

    with RESULTS_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    with RESULTS_TXT.open("w", encoding="utf-8") as f:
        f.write("\n".join(summary_lines) + "\n")

    # Highlights: cases where Google AND raw NLLB miss critical terms but
    # glossary-override gets them all. These are the demo gold.
    def gain_score(r):
        # Term accuracy gain of glossary over the better of (Google, NLLB)
        def acc(s):
            h, t = map(int, s.split("/"))
            return h / t if t else 0.0
        gloss = acc(r["local_gloss_terms"])
        baseline = max(acc(r["google_terms"]), acc(r["local_terms"]))
        return gloss - baseline

    rows_by_gain = sorted(rows, key=gain_score, reverse=True)
    top = [r for r in rows_by_gain if gain_score(r) > 0][:6]

    with HIGHLIGHTS_MD.open("w", encoding="utf-8") as f:
        f.write("# ERMP Translation Benchmark — Slide Material\n\n")
        f.write(f"Tested on **{n}** military/medical phrases.\n\n")
        f.write("## Summary\n\n")
        f.write("| System | chrF++ | Critical-term accuracy |\n|---|---:|---:|\n")
        f.write(f"| Google Translate | {chrf_avg['google']:.1f} | **{term_pct['google']:.0f}%** ({term_total['google'][0]}/{term_total['google'][1]}) |\n")
        f.write(f"| Local NLLB | {chrf_avg['local']:.1f} | **{term_pct['local']:.0f}%** ({term_total['local'][0]}/{term_total['local'][1]}) |\n")
        f.write(f"| **Local NLLB + glossary** | {chrf_avg['local_gloss']:.1f} | **{term_pct['local_gloss']:.0f}%** ({term_total['local_gloss'][0]}/{term_total['local_gloss'][1]}) |\n\n")
        f.write("> chrF++ measures fluency; critical-term accuracy measures whether life-or-death\n")
        f.write("> military/medical terminology survived translation. Glossary override is\n")
        f.write("> tuned for terminology, not fluency — that's the trade we want.\n\n")
        f.write("## Cases where the glossary saves the message\n\n")
        for r in top:
            f.write(f"### {r['en']}\n")
            f.write(f"- Reference (ES): {r['ref_es']}\n")
            f.write(f"- Critical terms expected: `{r['expected_terms']}`\n")
            f.write(f"- Google ({r['google_terms']} terms, chrF {r['google_chrf']:.0f}): {r['google']}\n")
            f.write(f"- Local NLLB ({r['local_terms']} terms, chrF {r['local_chrf']:.0f}): {r['local']}\n")
            f.write(f"- **Local + glossary ({r['local_gloss_terms']} terms, chrF {r['local_gloss_chrf']:.0f}): {r['local_gloss']}**\n\n")

    print(f"\nWrote {RESULTS_CSV}, {RESULTS_TXT}, and {HIGHLIGHTS_MD}.")


if __name__ == "__main__":
    main()
