---
trigger: always_on
description: "Regla permanente para YouTube Shorts Estilo 3 de Kiro Blox (Fábula de Regla Imposible, 105–155 s): 4 sub-variantes (3A/3B/3C/3D), filtro Anti-Flop, estructura de 6 actos, elenco rotativo con solo Kiro fijo, y estándar visual 100 % Motor V8."
---

# Regla Oficial de YouTube Shorts Estilo 3 (`Kiro Blox`) — Fábula de Regla Imposible

**Regla Indispensable Permanente (`always_on`).** Define el **Estilo 3** de YouTube Shorts verticales (`1080×1920`, `9:16`): **Fábula de Regla Imposible ("En este pueblo / En este mundo")**. Se suma al Estilo 1 (`50–60 s` Rápido) y al Estilo 2 (`95–120 s` Storytime `@Baamcito`), y trabaja junto con `.agents/rules/motor-roblox-studio.md`, `.agents/rules/catalogo-assets-roblox.md`, `.agents/rules/shorts-kiro-baam.md`, `.agents/rules/audio-gemini-tts.md` y `.agents/rules/guion-historias.md`.

- **Estudio completo y transcripciones de referencia:** [`guiones_desarrollo/estilo3_estudio_referencias.md`](../../guiones_desarrollo/estilo3_estudio_referencias.md)
- **Mapa empírico de viralidad (`65+` Shorts y `19` guiones):** [`guiones_desarrollo/mapa_viralidad_guiones.md`](../../guiones_desarrollo/mapa_viralidad_guiones.md)
- **Capturas de referencia narrativa (local):** [`referencias/estilo3_shorts/`](../../referencias/estilo3_shorts/README.md)

---

## 1. Identidad del Estilo 3, Sub-variantes y Filtro Anti-Flop

- **Duración y ritmo objetivo:** **`105–155 s`** (`~340–460 palabras`, ritmo **`185–235 ppm`**, *sweet spot* **`200–215 ppm`**, cero silencios muertos entre bloques; `110–135 s` ideal, extendible hasta `155 s` en arcos de *exploit* o infiltración con contador). **Prohibido** `<short pause>` en el bloque 1 (`0:00–0:03`).
- **Premisa cero lore:** se entiende en 2 segundos sin conocer el canal. Prohibido mencionar gremios, rangos o continuidad de episodios largos.
- **Alternar entre las 4 sub-variantes probadas** para evitar historias repetitivas:

| Sub-variante | Tono y motor del giro | Cierre obligatorio |
| :-: | :--- | :--- |
| **3A — Monstruo Incomprendido / Regla Literal** | Comedia + corazón. La amenaza temida no es malvada: está sola, tiene cosquillas, es educada o sigue una regla literal. | Justicia poética + **CTA ligado a la regla** (`"Suscríbete y..."` / `"Dale like y suscríbete..."`). |
| **3B — Estafa de Autoridad o Exploit / Bug Legal** | Misterio/karma económico + motivo familiar. La autoridad lucra con el miedo **o** Kiro rompe un monopolio hallando un **"bug" legal** dentro de la propia regla. | La autoridad paga con su propia ley o sistema + **CTA ligado a la regla**. |
| **3C — Emotivo / Contador de Vida / Giro Romántico Desgarrador** | ~80 % tensión, rechazo social o anhelo + contador/objeto sembrado → golpe de sacrificio, perdón o desamor. | **Cierre poético limpio** (sin CTA verbal ni chiste; declarar `"subvariant": "3C"` en `meta`). |
| **3D — Giro Oscuro / Identidad Legendaria o Cuarta Pared** | El protagonista resulta ser la figura mítica temida o la historia apunta a la cámara para que el espectador complete el contador final. | Revelación final escalofriante o participativa + **CTA ligado a la regla** (`"subvariant": "3D"`). |

### Filtro Anti-Flop Obligatorio (antes de escribir el guion)
Rechaza cualquier premisa que caiga en estas 4 trampas medidas por debajo de `1.2M` vistas:
1. **Sin persecución social ni antagonista:** prohibidas historias meramente ambientales o domésticas (*el bosque se acerca*, *casas migrando*) donde el pueblo/autoridad no acorrale al protagonista.
2. **Terror genérico sin recontextualización:** prohibido terminar en susto cliché sin invertir moral o identitariamente las pistas previas.
3. **POV de objetos inanimados:** evitar narrar desde objetos (*cepillo*, *auricular*) salvo justificación excepcional.
4. **Cierre prematuro o falta de ancla visual:** nunca resolver el conflicto principal antes del `75 %` ni alargar epílogos flojos; cuando la regla lo permita, mostrar un **contador visible en escena/HUD** (`00:00`, `+$1`, `Humanos restantes: 1`, `Faltan 7 días`) para sostener la retención.

---

## 2. Esqueleto Narrativo de 6 Actos con Tiempos Exactos

| Acto | Tiempo | Palabras aprox. | Qué debe ocurrir y etiqueta `beat` en JSON |
| :-: | :-- | :-: | :--- |
| **1** | `0:00–0:18` | `45–65` | **Gancho (`beat: "rule_hook"`):** abre sobre `shorts_scroll_hook` (`0.00 s`) con regla absoluta de 1 frase (≤ 28 pal.) + **ráfaga de 4–5 gags concretos en 5 escenarios distintos** (calle, transporte, escuela, hogar/oficio, plaza) + mito del castigo. **NO mostrar a Kiro todavía en `0:00–0:18`** para maximizar el contraste de su llegada en el Acto 2. |
| **2** | `0:18–0:36` | `50–65` | **Ruptura del forastero (`beat: "newcomer_break"`):** entrada de **Kiro forastero** (variar detonador: vacaciones, intercambio escolar, casa de la abuela, trabajo de verano, torneo, mudanza — **prohibido** repetir *"nos mudamos un lunes"* en todos los Shorts). Kiro rompe la regla de frente (su Fedora o bufanda `R` puede detonar el conflicto), **no le pasa nada**, el entorno reacciona en dominó (3 golpes) y le ponen un apodo. |
| **3** | `0:36–0:55` | `50–65` | **Pistas + incidente catalizador:** **2–3 pistas ambientales ocultas a simple vista** (nunca explicadas antes de tiempo) + una **víctima inocente rotativa** rompe la regla por accidente y desaparece dejando **1 prop abandonado** en el suelo. |
| **4** | `0:55–1:12` | `40–55` | **Cerco de autoridad:** la **autoridad hipócrita rotativa** reúne al pueblo, muestra **1 rasgo físico/prop sembrado** sin explicarlo y deja a Kiro solo en el punto crítico a medianoche. |
| **5** | `1:12–1:42` | `70–95` | **Confrontación y doble giro (`beat: "twist"`):** cara a cara / descubrimiento / *exploit* que **resignifica todas las pistas** de los Actos 1–3 y libera a los afectados (o revela el perdón/desamor en `3C`, o identidad/cuarta pared en `3D`). |
| **6** | `1:42–2:30` | `40–65` | **Resolución y pago (`beat: "payoff"`):** montaje de liberación con *callbacks* a los gags del Acto 1 + **justicia poética sobre la autoridad** (`3A/3B/3D`) + **CTA temático integrado a la regla** (ej. *"Suscríbete, pero con el pie"*, *"Suscríbete o..."*) o silencio poético en `3C`. |

---

## 3. Regla de Rotación de Personajes (Solo Kiro Fijo)

- **Solo Kiro es fijo e inmutable:** voz `Puck` (`es-419` mexicano), Classic Fedora carbón + cinta carmesí + bufanda roja `R` + traje grafito HD `1024×1024`.
- **Prohibido forzar al elenco recurrente** (`Beto`, `Nube`, `Mía`, `Dante`, `Rocco`) en los Shorts Estilo 3. Cada episodio **debe rotar libremente** sus personajes secundarios para mantener frescura:
  - **Autoridad rotativa:** variar cargo, silueta y motivación en episodios seguidos (Alcalde, Director escolar, Juez, Dueña de fábrica, Guardabosques, Presidenta de colonia, Comisario, Capitán de puerto, Dueño de inmobiliaria). Nunca reciclar el mismo diseño visual consecutivo.
  - **Víctima / Aliado del episodio:** 1–2 personajes ordinarios con oficio reconocible en 1 segundo (panadero, heladero, vecina, compañero nuevo) y 1 prop icónico.
  - **Entidad / Criatura / Artefacto único:** esculpido a medida en Motor V8 con animación propia.
- **Banco de voces `gemini-3.8-flash-tts` (`es-419`):** `Puck` queda exclusivo para Kiro; `Kore`, `Fenrir`, `Leda`, `Charon` y `Orus` rotan como actores de doblaje para los personajes nuevos de cada Short, definiendo un `speechMetadata.style` propio para cada rol en `script_shXX.json`.
- **Activos reales obligatorios:** todo personaje rotativo es **100 % `Blocky R6`** armado con ítems reales buscados en `rolimons.com/roblox-catalog` y `roblox.com/catalog` (`.agents/rules/catalogo-assets-roblox.md`), usando los 11 peinados femeninos UGC de 2 piezas, ropa textil HD `1024×1024` y caras 2D `faces_ugc_v5/`.

---

## 4. Estándar Visual y Sonoro (100 % Motor V9 "Mundos de Fábula" — CERO Rebajar Animación)

- **Prohibido copiar la animación plana de las referencias:** el Estilo 3 adopta la **arquitectura de guion**, el **ritmo ágil (`200–215 ppm`)**, la **pantalla limpia**, la **prosa hipnótica con ironía seca (*deadpan*, cero `<laugh>` forzados explicando el chiste)** y la **riqueza de mundos (`estudio_mundos_vivos_gelo_5s.md`)**, renderizados siempre con la calidad completa del **Motor Roblox Studio V9 (`fable_worlds_v9.py` + `living_world_v86.py`)**:
  - `1080×1920 @ 30 fps`, *Roblox Future Lighting*, godrays, sombras Poisson `2048`/`4096`, SSAO, DoF bokeh controlado, ángulos dinámicos `3/4` (`|yaw| >= 18°`), poses *Moon Animator*, locomoción continua `apply_r6_locomotion_v86`, caras 30 fps `eval_v86_character_face`, props héroe esculpidos en `Grip` y **7 compuertas pre-render (`0/0/0/0/0/0/0`)** (`verify_no_collisions` + `verify_no_camera_occlusions` + `verify_hero_facing_camera` + `verify_not_flat_frontal` + `verify_overlay_bounds` + `verify_no_counter_overlap` + `verify_shot_continuity_and_obstacles_v86`).
  - **Estándar obligatorio V9 "Mundos de Fábula" (`fable_worlds_v9.py`):**
    * **`8–10` escenarios verticales `9:16` distintos por Short (`0 %` *void stages* y `<= 25 %` del tiempo en cualquier set individual):** alternar calle residencial estrecha con porches/buzones, transporte/vehículo, aula llena vista **desde el frente hacia atrás**, interiores domésticos (comedor, recámara nocturna con ventana, jardín), comercio/panadería, frontera/reja y set monumental de clímax.
    * **Arquitectura transformada físicamente por la regla:** modificar las fachadas, señales, espejos, relojes, puentes o mobiliario del mapa para que el escenario cuente la regla incluso sin sonido.
    * **Escala colosal real (`30–45 u.`) en revelaciones gigantescas:** cuando la fábula incluya un gigante o criatura monumental, construirlo a escala verdadera (`~6–8×` la altura de Kiro) con animación y caras 2D de estudio (cero `PIL.ImageDraw`).
    * **Equilibrio de Close-Ups (`5–6` quirúrgicos con `dof <= 0.35`):** evitar abusar de primeros planos con bokeh agresivo que borran el escenario; mantener `>= 75 %` del Short en planos medios-abiertos verticales, picados `70°`, macros narrativos y contrapicados donde luzcan tanto los personajes como los escenarios.
  - **Cero barra HUD fija superior y cero `draw_nametag`:** pantalla 100 % limpia; solo **contadores diegéticos en perspectiva 3D (`1/w`)** (`0`, `800 m`, `HUMANOS RESTANTES: 1`) ocultos en primeros planos emocionales y validados con `verify_no_counter_overlap`.
  - **Subtítulos V8.5 agrupados (`1–3` palabras, `≤ 16` chars):** sin conectores sueltos (`"en"` en `0:00`), blanco `#FFFFFF`, rojo `#FF3B3B` y dorado `#FFD166` en revelaciones `3C`.
  - **Cierres sin caída final:** CTA-juego `≤ 1.8 s` (`≤ 10` palabras) en `3A/3B/3D`; **corte en seco `0.0 s` sin CTA verbal ni botón rojo `SUSCRÍBETE`** en `3C`.
  - Portada GPU Ultra (`4096` sombras, cero *speedlines* en caras, cero spoilers del giro, título despejado de la caja superior derecha de Shorts) y paquete limpio local `shorts/Short_XX_<Nombre>/`.
- **Claridad visual narrativa (qué SÍ tomamos de puesta en escena):**
  - En `0:00`, incluir siempre una **señal física, arco o prop obvio de la regla** junto a la acción absurda del pueblo (sin Kiro todavía).
  - Usar pistas físicas claras (huellas apuntando al revés, gorro solitario en el adoquín, sombra pasando tras la ventana nocturna).
  - Aprovechar el contraste de escala colosal en revelaciones nocturnas y, opcionalmente en `3C`, aplicar acento dorado `#FFD166` en palabras clave de perdón/revelación dentro de los subtítulos Baam.
- **Disciplina de narración y micro-diálogos (Estilo hipnótico, cero caricatura gritada):**
  - Narración en 1.ª persona de Kiro (`≤ 92 %` voz en off con boca quieta, tono seco e intrigante y **cero `<laugh>` forzados**).
  - Incluir **2–4 micro-diálogos directos cortos** (`direct_dialogue: true`, con *lip-sync* 30 fps real, evitando gritos caricaturescos de secundarios) reservados para los golpes de susto, sentencia, corazón del clímax y CTA.
- **Audio obligatorio:** `shorts_scroll_hook` en `t = 0.00 s` + camas atmosféricas `Vertex AI Lyria` / `CC0-1.0` vía `audio_library/studio_mixer.py` (`-14.5 LUFS`, `True Peak <= -1.5 dBFS`).

---

## 5. Validación Obligatoria en Fase 0 (antes de TTS)

```bash
python3 demo_1min_v2/tools/story_lint.py shorts/shXX_<slug>/script_shXX.json --format short_estilo3 --target-seconds 115
```

- Debe terminar con **`PASS`** (`0 FAIL`). Cualquier `WARN` debe justificarse en `story_dev.md` junto a la rúbrica editorial (`≥ 4.0 / 5`).
