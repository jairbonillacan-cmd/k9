---
trigger: always_on
description: "Regla indispensable permanente (always_on) de desarrollo de historia y calidad narrativa para todos los YouTube Shorts (9:16) y episodios largos (16:9) de Kiro Blox: Fase 0 obligatoria (logline, beat sheet con tiempos, tabla de siembra/pago, arco del protagonista), métricas duras validadas por demo_1min_v2/tools/story_lint.py y rúbrica mínima 4.0/5 antes de sintetizar voces."
---

# Regla de Desarrollo de Historia y Calidad Narrativa (`Kiro Blox`)

**Regla Indispensable Permanente (`always_on`).** Aplica a **todo guion nuevo** (Shorts `9:16` y episodios largos `16:9`). Se ejecuta **antes** de la Fase 1 de `shorts-kiro-baam.md` / `motor-roblox-studio.md` y antes de sintetizar cualquier voz (`audio-gemini-tts.md`). No reescribas los guiones históricos (`piloto_1min/`, `historia_15min/`, `demo_1min_v2/`); úsalos solo como referencia de lo que hay que mejorar.

---

## 1. Fase 0 Obligatoria — Desarrollo de Historia (antes del JSON)

Crear en la carpeta del Short/episodio un archivo `story_dev.md` con estas 6 piezas:

1. **Banco de 5 loglines → elegir 1.** Formato: *"[Kiro] quiere X, pero Y; así que hace Z… y le sale al revés / con karma."* Usar `guiones_desarrollo/banco_premisas.md` como fuente y marcar la premisa como usada.
2. **Prueba de 3 segundos:** la primera oración debe entenderse **sin conocer el canal** (cero lore de gremios/rangos en Shorts) y contener **conflicto + contradicción** (*"Me tocó el peor poder del servidor… y aun así me inscribí al torneo del millón."*).
3. **Beat sheet con tiempos** (plantillas §2 y §3).
4. **Tabla de siembra → pago (*setup/payoff*):** todo objeto, regla o habilidad que resuelve el clímax debe aparecer **antes, disfrazado de chiste o detalle inocente**, y **nunca** mencionarse en el gancho ni anticiparse con frases tipo *"en ese momento ni yo sabía que…"* o *"antes de ver cómo X rompió todo…"*.
5. **Arco del protagonista (solo largos, opcional en Storytime):** defecto de Kiro → cómo le cuesta en el punto más bajo → qué aprende → cómo ese aprendizaje (no solo su ingenio) gana el clímax.
6. **Motivación de antagonistas:** el rival tiene una razón comprensible y al menos **un momento humano o un pago cómico propio**; ningún personaje secundario recurrente con menos de 4 líneas en un episodio largo.

---

## 2. Plantilla de Short (`50–60 s`, `145–175 palabras`)

| Tiempo | Beat | Test de aprobación |
| :-- | :-- | :-- |
| `0.0–3 s` | Gancho: conflicto + contradicción en 1 frase (sobre `shorts_scroll_hook`) | ¿Un extraño sigue viendo? |
| `3–12 s` | Regla / situación + primer gag visual | ¿Hay gag visual antes de `8 s`? |
| `12–40 s` | 3 escaladas con marcador temporal | ¿Cada golpe es más absurdo que el anterior? |
| `40–50 s` | Clímax con pago de algo sembrado | ¿Se sembró antes, disfrazado? |
| `50–53 s` | Doble remate sorpresa de 1 línea | ¿Es inesperado de verdad? |
| `53–55 s` | `"Suscríbete y comenta [dilema]"` | ¿La pregunta divide opiniones? |

**Storytime (`95–120 s`):** mismo esqueleto con 4–5 escenas escaladas, un mini-giro al ~50 % y doble remate.

**Estilo 3 — Fábula de Regla Imposible (`105–155 s`, `290–430 palabras`, 6 actos):** regla `"En este pueblo / En este mundo..."` en `0:00` + ráfaga de 4–5 gags de mundo + Kiro forastero inmune + pistas ambientales + doble giro de recontextualización (`3A` / `3B` / `3C` / `3D`). **Solo Kiro es fijo; todos los personajes secundarios rotan en cada Short.** Ver regla dedicada [`.agents/rules/shorts-estilo3-fabula.md`](shorts-estilo3-fabula.md).

**Reglas específicas de Shorts:**
- Cada línea **escala, hace reír o revela** (si no hace ninguna, se borra).
- **Un gag visual por línea** (los subtítulos de 1 palabra no cargan el chiste solos); preferir palabras de ≤ 3 sílabas en las de impacto.
- **Rotación libre de elenco:** no es obligatorio incluir a Beto, Nube, Mía, Dante o Rocco en cada Short; fuera de Kiro, rota personajes según la historia.
- El Short debe ser **una historia autónoma**, nunca un tráiler resumido de un episodio ni un CTA meta (*"si te gustó esta demo…"*).

---

## 3. Plantilla de Episodio Largo (`10–30 min`) — 5 Actos con Re-ganchos

| % duración | Beat | Obligatorio |
| :-: | :-- | :-- |
| `0–3 %` | *Cold open* in media res | Muestra el **problema**, nunca la solución del clímax. |
| `3–20 %` | Planteamiento: mundo, herida, lo que está en juego **personalizado** (afecta a un personaje que queremos) | Primera prueba/acción **antes del 25 %**. |
| `20–45 %` | Escalada 1 + aliados + siembras disfrazadas | **Re-gancho al 30 %**. |
| `~50 %` | Giro de punto medio (revelación que cambia el objetivo) | **Re-gancho al 50 %**. |
| `50–75 %` | Escalada 2: el plan de Kiro empieza a fallar por **su defecto** | **Re-gancho al 70 %**. |
| `75–80 %` | **Punto más bajo**: pierde algo real (aliado eliminado, plan roto, culpa propia) | Sin salida aparente. |
| `80–92 %` | Clímax: el aprendizaje + las siembras se combinan | Pago sorpresa, no anunciado. |
| `92–100 %` | Resolución + doble remate + pregunta de comentario | Callback a un *runner*. |

- **Bucle abierto cada `60–90 s`:** una pregunta pendiente, un mini-cliffhanger o una amenaza nueva.
- **Runners cómicos:** cada personaje recurrente con 1 chiste recurrente que reaparezca en ≥ 3 actos (Beto/tacos, Nube/gravedad-estornudo) y cierre con callback.
- **Mostrar, no contar:** acciones físicas, peleas y montajes se dramatizan con diálogo y cámara; la voz en off de Kiro solo da ironía, contexto mínimo y transiciones.
- **Mecánicas numéricas en el HUD:** pesos, distancias y contadores se muestran en pantalla (`hud`); en voz se dicen **solo** en la explicación inicial de la regla y en el momento del truco.

---

## 4. Métricas Duras (validadas por `story_lint.py`)

| Métrica | Short (E1/E2) | Short Estilo 3 | Largo |
| :-- | :-: | :-: | :-: |
| Palabras por minuto estimadas | `175–225` | `185–235` | `145–190` |
| % palabras de voz en off de Kiro (`direct_dialogue=False`) | `≤ 55 %` | `≤ 92 %` (`≥ 2` micro-diálogos directos) | `≤ 45 %` |
| Oraciones `> 18` palabras | `0` | `≤ 3 %` | `≤ 3 %` |
| Densidad de números/unidades | `≤ 3 %` | `≤ 4.5 %` | `≤ 1.5 %` |
| Palabras del gancho (bloque 1) y pausas | `≤ 25` (`0` `<short pause>`) | `≤ 28` (`0` `<short pause>`) | `≤ 45` |
| Elenco secundario rotativo (sin `dante/rocco/mia/beto/nube`) | Opcional | **Obligatorio (`0` recurrentes)** | — |
| Separación máxima entre bloques con gag (`<laugh>`, `gag`, `runner`) | `≤ 12 s` | `≤ 20 s` | `≤ 45 s` |
| Spoiler del pago (objeto del clímax antes de su siembra) | `0` | `0` | `0` |
| Frases de anticipación (*"ni yo sabía"*, *"antes de que veas"*) | `0` | `0` | `0` |
| Personaje recurrente con `< 4` líneas | — | — | `0` |
| Cierre CTA | `≤ 10` pal. (`≤ 1.8 s`) | `≤ 10` pal. en `3A/3B/3D`; **`0 s` sin CTA en `3C`** | obligatorio (pregunta) |

**Campos opcionales en `script_XX.json` que el linter aprovecha:** `"beat"` (`hook`, `setup`, `escalation`, `midpoint`, `low_point`, `climax`, `button`, `cta`; y en Estilo 3: `rule_hook`, `newcomer_break`, `twist`, `payoff`), `"gag": true`, `"runner": "<id>"`, `"setup_of": "<payoff_id>"`, `"payoff_of": "<payoff_id>"`. Además, a nivel de guion se puede declarar `{"meta": {"format": "short"|"short_estilo3"|"long", "subvariant": "3A"|"3B"|"3C"|"3D", "payoffs": {"<id>": ["gomita", ...]}}, "blocks": [...]}`.

Comando obligatorio (debe terminar con `PASS`; `WARN` se justifica en `story_dev.md`):
```bash
python3 demo_1min_v2/tools/story_lint.py shorts/shXX_<slug>/script_shXX.json --format short
python3 demo_1min_v2/tools/story_lint.py shorts/shXX_<slug>/script_shXX.json --format short_estilo3 --target-seconds 115
python3 demo_1min_v2/tools/story_lint.py episodios/epXX_<slug>/script_epXX.json --format long
```

---

## 5. Rúbrica Editorial (mínimo `4.0 / 5` de promedio, ningún criterio `< 3`)

Puntuar en `story_dev.md` antes de sintetizar voces:
1. **Gancho** (claro, sin contexto, con contradicción).
2. **Escalada** (cada golpe supera al anterior).
3. **Sorpresa del clímax** (pagado, no anunciado).
4. **Arco / costo para Kiro** (en Shorts: Kiro arriesga o pierde algo).
5. **Humor por minuto** (gags visuales + verbales + runners).
6. **Personajes** (rival con motivo, secundarios con momento propio).
7. **Claridad visual** (cada línea tiene una imagen/prop que la cuenta).

---

## 6. Lectura de Mesa con TTS (antes de la síntesis completa)

Tras pasar linter y rúbrica, sintetizar **solo gancho + clímax + doble remate** (`~20 s`, siguiendo `audio-gemini-tts.md`) y escucharlos: si el chiste no funciona en voz, reescribir antes de producir el resto.
