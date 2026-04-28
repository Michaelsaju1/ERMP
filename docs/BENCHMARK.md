# Benchmark methodology

The benchmark harness is at
[`benchmark/run_benchmark.py`](https://github.com/Michaelsaju1/ERMP/blob/main/benchmark/run_benchmark.py).
It scores three systems on the same phrase set:

1. **Google Translate** — public web endpoint. The baseline most non-technical
   reviewers will compare to.
2. **Local NLLB-200 (raw)** — our pipeline with the glossary override
   disabled. Shows what the underlying model does without intervention.
3. **Local NLLB-200 + glossary** — the full system as deployed. This is the
   number we care about.

## Phrase set

[`benchmark/phrases.json`](https://github.com/Michaelsaju1/ERMP/blob/main/benchmark/phrases.json)
is a 25-phrase fixture covering military tactical, military medical, and
civilian emergency scenarios. Each entry has:

- `en` — the English source.
- `es` — a Spanish reference translation, written by hand to use the
  terminology a Spanish-speaking dispatcher or medic would actually use.

The reference translations are the ground truth. They're what the systems
are scored against.

## Metrics

### chrF++

A character-n-gram F-score from `sacrebleu`. Captures *fluency* — does the
system produce Spanish that overlaps with the reference at the
character/word-fragment level. Higher is better; 100 is identical.

chrF++ is forgiving on synonym swaps and word-order variation, which is what
we want for measuring fluency: many translations are equally good.

### Critical-term accuracy

For each phrase, we compute the set of glossary terms expected in the
reference (using `find_source_hits` from
[`server/glossary.py`](https://github.com/Michaelsaju1/ERMP/blob/main/server/glossary.py))
and check whether the curated Spanish form appears in each system's output.

This is the metric that actually matters. A translation can score 80 on
chrF++ and still drop "tourniquet" — chrF++ won't penalize it heavily because
all the surrounding words are fine, but the message has lost its load-bearing
content.

Reported as `hits / total` across all phrases, plus a percentage.

## Procedure

The harness:

1. Verifies the local server is running on `127.0.0.1:8000` and ready.
2. For each phrase, makes three translations:
   - HTTP GET to Google Translate's `translate_a/single` endpoint.
   - HTTP POST to our `/translate` with `use_glossary: false`.
   - HTTP POST to our `/translate` with `use_glossary: true`.
3. Scores each output against the reference for chrF++.
4. Counts critical-term hits in each output.
5. Aggregates and writes results to:
   - `benchmark/results.csv` — per-phrase comparison (gitignored, regenerated).
   - `benchmark/results.txt` — summary table.
   - `benchmark/highlights.md` — top "glossary saves the message" cases for
     the pitch deck.

## Headline results (current)

From the most recent run committed to the repo:

| System                    | chrF++ | Critical-term accuracy   |
|---------------------------|-------:|--------------------------|
| Google Translate          |   73.0 | 67.4% (29 / 43)          |
| Local NLLB-200            |   66.3 | 60.5% (26 / 43)          |
| **Local NLLB + glossary** |   70.4 | **79.1% (34 / 43)**      |

Three things to notice:

- **Glossary override beats Google by ~12 points on terminology.** That's the
  pitch-deck headline.
- **Raw NLLB is worse than Google.** The 1.3 B distilled model isn't a
  full-strength replacement for Google on its own. The glossary is what
  closes the gap and overshoots it.
- **chrF++ takes a small hit (-2.6 vs. Google).** That's the trade. We're
  optimizing for terminology correctness in emergencies, not for sounding
  natural in newswire.

## Honesty notes

- The phrase set is small (25). Numbers will move with a larger set.
- It's hand-curated, which means it's biased toward the kinds of phrases the
  glossary was tuned on. A truly held-out evaluation set would be smaller
  glossary advantage but the same direction.
- Google's web endpoint is unauthenticated and undocumented; results may
  differ slightly from the paid API.
- NLLB-200 distilled 1.3B is the smallest production-viable NLLB. The 3.3B
  and 54B models would close the raw-NLLB gap but don't fit on an 8 GB GPU
  without aggressive quantization, which would itself drop quality.

The benchmark is meant as a *demo-credibility* artifact, not a peer-reviewed
evaluation. The right way to read it is: "the glossary override has a
measurable, repeatable effect on the metric this product cares about, and
the size of the effect is large." That's what it shows.

## Reproducing

With the server running:

```bash
python benchmark/run_benchmark.py
```

It needs an internet connection (for Google) and a running ERMP server (for
the local pipeline). It does not retrain or re-download anything.
