# ERMP Translation Benchmark — Slide Material

Tested on **25** military/medical phrases.

## Summary

| System | chrF++ | Critical-term accuracy |
|---|---:|---:|
| Google Translate | 73.0 | **67%** (29/43) |
| Local NLLB | 66.3 | **60%** (26/43) |
| **Local NLLB + glossary** | 70.4 | **79%** (34/43) |

> chrF++ measures fluency; critical-term accuracy measures whether life-or-death
> military/medical terminology survived translation. Glossary override is
> tuned for terminology, not fluency — that's the trade we want.

## Cases where the glossary saves the message

### IED detected on the road. Hold position and request EOD.
- Reference (ES): Artefacto explosivo improvisado detectado en la carretera. Mantener la posición y solicitar EOD.
- Critical terms expected: `artefacto explosivo improvisado; mantener la posición`
- Google (0/2 terms, chrF 58): IED detectado en la carretera. Mantenga la posición y solicite EOD.
- Local NLLB (0/2 terms, chrF 62): Detectamos un artefacto improvisado en la carretera. Mantenga su posición y solicite EOD.
- **Local + glossary (2/2 terms, chrF 82): Detectamos un artefacto explosivo improvisado en la carretera. Mantener la posición y solicite EOD.**

### Compound fracture in the left leg. Need morphine and a stretcher.
- Reference (ES): Fractura abierta en la pierna izquierda. Necesito morfina y una camilla.
- Critical terms expected: `fractura abierta; morfina`
- Google (1/2 terms, chrF 87): Fractura compuesta en la pierna izquierda. Necesito morfina y una camilla.
- Local NLLB (1/2 terms, chrF 87): Fractura compuesta en la pierna izquierda. Necesito morfina y una camilla.
- **Local + glossary (2/2 terms, chrF 100): Fractura abierta en la pierna izquierda. Necesito morfina y una camilla.**

### We have a casualty with a gunshot wound to the chest. Apply tourniquet now.
- Reference (ES): Tenemos una baja con una herida de bala en el pecho. Aplica torniquete ahora.
- Critical terms expected: `torniquete; herida de bala; baja`
- Google (2/3 terms, chrF 78): Tenemos un herido con una herida de bala en el pecho. Aplique el torniquete ahora.
- Local NLLB (2/3 terms, chrF 82): Tenemos una víctima con una herida de bala en el pecho. Aplique el torniquete ahora.
- **Local + glossary (3/3 terms, chrF 91): Tenemos una baja con una herida de bala en el pecho. Aplique el torniquete ahora.**

### Two casualties, one bleeding out. Evacuate to the field hospital immediately.
- Reference (ES): Dos bajas, una se está desangrando. Evacuar al hospital de campaña de inmediato.
- Critical terms expected: `se está desangrando; evacuar; hospital`
- Google (1/3 terms, chrF 54): Dos víctimas, una desangrada. Evacue inmediatamente al hospital de campaña.
- Local NLLB (2/3 terms, chrF 85): Dos bajas, una sangrando. Evacuar al hospital de campaña de inmediato.
- **Local + glossary (3/3 terms, chrF 100): Dos bajas, una se está desangrando. Evacuar al hospital de campaña de inmediato.**

### The medic is treating shrapnel wounds at the casualty collection point.
- Reference (ES): El enfermero de combate está tratando heridas de metralla en el punto de recogida de bajas.
- Critical terms expected: `metralla; enfermero de combate; baja`
- Google (1/3 terms, chrF 61): El médico está atendiendo heridas de metralla en el punto de recogida de heridos.
- Local NLLB (1/3 terms, chrF 70): El médico está tratando heridas de metralla en el punto de recogida de víctimas.
- **Local + glossary (2/3 terms, chrF 87): Enfermero de combate está tratando heridas de metralla en el punto de recogida de víctimas.**

