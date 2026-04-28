"""Military/medical terminology override layer.

Strategy: post-translation surgical replacement.

  1. NLLB translates the source normally (no markup) -> fluent output.
  2. For each glossary entry whose source phrase appears in the source text,
     ensure the curated target translation is in the output. If a known wrong
     rendering is there instead (e.g. NLLB rendered "cover me" as "me cubre"
     instead of "cúbreme"), swap it for the curated form.

This keeps NLLB's fluency and only intervenes where it would otherwise butcher
critical terminology. Sentinels were tried first; NLLB interprets them as
content and produces hallucinated translations, so they were abandoned.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class GlossaryEntry:
    en: str
    es: str
    category: str
    # Common WRONG renderings that NLLB tends to produce. These are what we
    # search for in the translated text and replace with `en` or `es` above.
    en_alts: tuple[str, ...] = ()
    es_alts: tuple[str, ...] = ()


# Curated. Alts populated from observed NLLB failure modes; empty alts means
# NLLB usually produces the curated form on its own and no surgery is needed.
GLOSSARY: list[GlossaryEntry] = [
    # Medical
    GlossaryEntry("tourniquet", "torniquete", "medical"),
    GlossaryEntry("gunshot wound", "herida de bala", "medical",
                  es_alts=("herida por arma de fuego", "herida por bala")),
    GlossaryEntry("cardiac arrest", "paro cardíaco", "medical",
                  es_alts=("ataque cardíaco", "paro cardiaco")),
    GlossaryEntry("compound fracture", "fractura abierta", "medical",
                  es_alts=("fractura compuesta",)),
    GlossaryEntry("airway obstruction", "obstrucción de la vía aérea", "medical"),
    GlossaryEntry("bleeding out", "se está desangrando", "medical",
                  es_alts=("sangrando", "desangrada", "desangrado", "desangrándose")),
    GlossaryEntry("unconscious", "inconsciente", "medical"),
    GlossaryEntry("not breathing", "no respira", "medical"),
    GlossaryEntry("spine injury", "lesión de columna", "medical",
                  es_alts=("lesión espinal", "lesión de la columna")),
    GlossaryEntry("chest wound", "herida en el pecho", "medical"),
    GlossaryEntry("shrapnel", "metralla", "medical"),
    GlossaryEntry("triage", "triaje", "medical"),
    GlossaryEntry("medic", "enfermero de combate", "medical",
                  es_alts=("médico", "paramédico", "enfermera", "el médico", "combat nurse"),
                  en_alts=("combat nurse", "combat medic")),
    GlossaryEntry("morphine", "morfina", "medical"),
    GlossaryEntry("burn victim", "víctima de quemaduras", "medical"),
    GlossaryEntry("hypothermia", "hipotermia", "medical"),
    # Military / tactical
    GlossaryEntry("IED", "artefacto explosivo improvisado", "military",
                  es_alts=("dispositivo explosivo improvisado", "artefacto improvisado")),
    GlossaryEntry("friendly fire", "fuego amigo", "military"),
    GlossaryEntry("enemy combatant", "combatiente enemigo", "military"),
    GlossaryEntry("hostile", "hostil", "military"),
    GlossaryEntry("cease fire", "alto el fuego", "military",
                  es_alts=("cesar el fuego", "ceses el fuego")),
    GlossaryEntry("perimeter", "perímetro", "military"),
    GlossaryEntry("breach", "brecha", "military"),
    GlossaryEntry("ambush", "emboscada", "military"),
    GlossaryEntry("sniper", "francotirador", "military"),
    GlossaryEntry("grenade", "granada", "military"),
    GlossaryEntry("machine gun", "ametralladora", "military"),
    GlossaryEntry("ammunition", "munición", "military"),
    GlossaryEntry("magazine", "cargador", "military",
                  es_alts=("revista",)),
    GlossaryEntry("frag out", "granada lanzada", "military",
                  es_alts=("granada fuera", "granada saliendo", "fragmento")),
    GlossaryEntry("fire in the hole", "fuego en el hoyo", "military"),
    GlossaryEntry("danger close", "peligro cercano", "military",
                  es_alts=("peligro cerca", "cerca peligrosa")),
    GlossaryEntry("rules of engagement", "reglas de enfrentamiento", "military",
                  es_alts=("reglas de combate", "reglas de compromiso", "normas de enfrentamiento")),
    GlossaryEntry("casualty", "baja", "military",
                  es_alts=("víctima",)),
    GlossaryEntry("secure the area", "asegurar la zona", "military",
                  es_alts=("asegure la zona", "asegurar el área", "asegure el área")),
    GlossaryEntry("hold position", "mantener la posición", "military",
                  es_alts=("mantenga su posición", "mantenga la posición", "mantén la posición")),
    GlossaryEntry("fall back", "retirarse", "military",
                  es_alts=("retroceder", "retrocediendo", "caer atrás")),
    GlossaryEntry("cover me", "cúbreme", "military",
                  es_alts=("me cubre", "cubrirme", "cubreme", "me cubra", "cúbrame")),
    GlossaryEntry("reinforcements", "refuerzos", "military"),
    # Comms
    GlossaryEntry("check fire", "suspender fuego", "comms",
                  es_alts=("verificar fuego", "comprobar fuego", "fuego de verificación")),
    GlossaryEntry("landing zone", "zona de aterrizaje", "comms"),
    GlossaryEntry("recon", "reconocimiento", "comms"),
    GlossaryEntry("intel", "inteligencia", "comms"),
    GlossaryEntry("target acquired", "objetivo adquirido", "comms",
                  es_alts=("objetivo conseguido",)),
    # Civilian emergency
    GlossaryEntry("ambulance", "ambulancia", "civilian"),
    GlossaryEntry("evacuation", "evacuación", "civilian"),
    GlossaryEntry("hostage", "rehén", "civilian"),
    GlossaryEntry("surrender", "rendirse", "civilian"),
    GlossaryEntry("evacuate", "evacuar", "civilian",
                  es_alts=("evacúe", "evacuad", "evacua")),
    GlossaryEntry("hospital", "hospital", "civilian"),
]


def _wb(s: str) -> re.Pattern[str]:
    """Word-boundary case-insensitive matcher for `s`."""
    return re.compile(r"\b" + re.escape(s) + r"\b", re.IGNORECASE)


def _smart_sub(pat: re.Pattern[str], replacement: str, text: str) -> str:
    """Replace first match, capitalizing the replacement if the matched span
    started with an uppercase letter (so a sentence-initial swap stays
    capitalized)."""
    def repl(m: re.Match[str]) -> str:
        matched = m.group(0)
        if matched[:1].isupper() and replacement[:1].islower():
            return replacement[:1].upper() + replacement[1:]
        return replacement
    return pat.sub(repl, text, count=1)


def find_source_hits(text: str, src: str) -> list[GlossaryEntry]:
    """Glossary entries whose source-language phrase appears in `text`."""
    hits = []
    for entry in GLOSSARY:
        phrase = getattr(entry, src)
        if _wb(phrase).search(text):
            hits.append(entry)
    return hits


def apply_post_translation(
    source_text: str,
    translated: str,
    src: str,
    tgt: str,
) -> tuple[str, list[str]]:
    """Surgically swap NLLB's wrong renderings for the curated target form.

    Returns (corrected_text, list_of_curated_terms_now_present).
    """
    hits = find_source_hits(source_text, src)
    out = translated
    landed: list[str] = []

    # Sort by curated length descending so longer terms get priority on overlap.
    hits.sort(key=lambda e: -len(getattr(e, tgt)))

    for entry in hits:
        curated = getattr(entry, tgt)
        alts = getattr(entry, f"{tgt}_alts")

        # Already present? mark as landed and move on.
        if _wb(curated).search(out):
            landed.append(curated)
            continue

        # Try alternates, longest first, replace first match with curated.
        replaced = False
        for alt in sorted(alts, key=len, reverse=True):
            pat = _wb(alt)
            if pat.search(out):
                out = _smart_sub(pat, curated, out)
                landed.append(curated)
                replaced = True
                break

        if not replaced:
            # NLLB produced something we can't recognize. Skip; the term is
            # missing from the output. Caller can see this via the returned
            # `landed` list (curated will be absent).
            pass

    return out, landed
