# Glossary override

The glossary override is the differentiator. Everything else in the stack
(Whisper, NLLB, Piper) is off-the-shelf. This layer is what turns a generic
translation pipeline into one that can be trusted in an emergency.

## The problem

NLLB-200 is a strong general translator. It's also trained predominantly on
news and FLORES-style sentence pairs, which means it does what general
translators do under domain pressure: it picks fluent, *plausible-sounding*
renderings that are wrong in context.

A handful of real failures observed on the benchmark set:

| Source (EN)                   | NLLB raw output                  | What we need                 |
|-------------------------------|----------------------------------|------------------------------|
| `cover me`                    | `me cubre`                       | `cúbreme`                    |
| `compound fracture`           | `fractura compuesta`             | `fractura abierta`           |
| `casualty`                    | `víctima`                        | `baja`                       |
| `IED`                         | left as `IED` or `dispositivo`   | `artefacto explosivo improvisado` |
| `bleeding out`                | `sangrando`                      | `se está desangrando`        |

Each one is technically a Spanish word that means roughly the right thing.
None of them are what a Spanish-speaking medic or Marine actually says. In
context, the difference can shift the urgency of the message — or change
which body part the recipient runs to.

## What didn't work: sentinel tokens

The instinctive fix is to wrap critical terms in sentinels before
translation:

```
Apply <TERM_5>tourniquet</TERM_5> to the casualty.
```

…then strip the sentinels and substitute the curated translation on the way
out. This fails. NLLB treats sentinel tokens as content, hallucinates around
them, and produces *worse* output than no intervention at all. We tried it,
threw it away, and don't recommend it.

## What works: post-translation surgical replacement

Translate normally. Then check the result against the glossary.

For each glossary entry whose source phrase appeared in the source text:

1. **Already correct?** If the curated target form is present in the
   translation, mark it landed and move on.
2. **Wrong but recognizable?** Look for known wrong renderings (the
   `*_alts` field) and swap the first match for the curated form.
3. **Unrecognizable?** Skip it. The term is missing from the output, and the
   caller can see this in the returned `glossary_hits` list — the curated
   string will be absent.

This keeps NLLB's overall fluency intact and only intervenes where it would
otherwise butcher something critical.

## The data structure

Glossary entries are flat dataclasses in
[`server/glossary.py`](https://github.com/Michaelsaju1/ERMP/blob/main/server/glossary.py):

```python
@dataclass(frozen=True)
class GlossaryEntry:
    en: str
    es: str
    category: str
    en_alts: tuple[str, ...] = ()
    es_alts: tuple[str, ...] = ()
```

A typical entry:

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
changes.

## Categories

The current glossary covers ~50 entries across four categories:

- **medical** — tourniquet, cardiac arrest, gunshot wound, compound
  fracture, airway obstruction, etc.
- **military** — IED, casualty, cease fire, perimeter, ambush, sniper, hold
  position, fall back, cover me, etc.
- **comms** — landing zone, recon, intel, target acquired, check fire.
- **civilian** — ambulance, evacuation, hostage, surrender, hospital.

Categories are advisory — they're useful for slicing benchmark results
(e.g. "how does the system do on medical specifically?") but the runtime
treats them all the same.

## Matching rules

- **Word-boundary case-insensitive regex.** `\b<phrase>\b` with
  `re.IGNORECASE`. This catches `Tourniquet` at the start of a sentence and
  `tourniquet` inside one, but not `tourniqueted` (which would be a different
  morphological form not present in the benchmark set anyway).
- **Capitalization-aware replacement.** If the matched span started with a
  capital letter and the replacement starts lowercase, the replacement is
  capitalized to preserve sentence-initial casing.
- **Longest-match priority.** When multiple entries could overlap, longer
  curated terms are checked first so that a 3-word phrase isn't pre-empted
  by a 1-word substring.
- **First-match-only per entry.** Each entry replaces at most once per
  translation. This avoids cascading rewrites if the same term appears
  twice.

## Adding a new term

1. Open [`server/glossary.py`](https://github.com/Michaelsaju1/ERMP/blob/main/server/glossary.py).
2. Run the benchmark on a phrase that uses the new term to see what NLLB
   produces. Write the wrong renderings into `*_alts`.
3. Add the entry to the `GLOSSARY` list.
4. Re-run [`benchmark/run_benchmark.py`](https://github.com/Michaelsaju1/ERMP/blob/main/benchmark/run_benchmark.py) and check that
   critical-term accuracy didn't regress on existing phrases.

## What this is *not*

It's not a translation memory. It doesn't override whole sentences. It
doesn't do morphological analysis. It's the smallest possible thing that
fixes a specific class of errors — wrong terminology — while leaving NLLB's
fluency alone. Anything more ambitious would re-introduce the failure modes
of the sentinel-token approach.
