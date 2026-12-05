# Auditoría Honesta y Plan de Mejora: `Kiro Blox` vs. `SoyGelo (@Gelo2MC)`

**Fecha:** 5 de diciembre de 2026 · **Base empírica:** 20 piezas de `@Gelo2MC` (14 guiones de `estilo3_estudio_referencias.md` y `mapa_viralidad_guiones.md` + 5 Shorts adicionales y 1 episodio largo `16:9` investigados en vivo) cruzadas contra las métricas reales de `YouTube Studio` de **`Kiro Blox`** (canal nuevo de 48 h: `10,435` vistas, `+27` subs, `24 %` México, cuentas `Mujer 25–34` = niños viendo en el celular de mamá) y auditoría técnica/visual de `sh01`, `sh02`, `sh03`, `sh04`, `sh05`, `sh06`, `sh10`, `sh19` y `sh20`.

---

## 0. Hallazgos Clave de la Investigación Adicional en `@Gelo2MC` (FASE 2)

Sin repetir los 14 Shorts ya transcritos en GitHub, se auditaron **5 Shorts adicionales** + **1 video largo `16:9`** + las grillas completas de **Shorts** y **Videos** de `@Gelo2MC` (`5.34M` subs, `486` videos):

| ID | Tipo | Título | Dur. | Vistas | Likes (`%`) | Com. | Palabras | WPM real | Cierre / CTA |
| :--- | :-: | :--- | :-: | --: | --: | --: | --: | :-: | :--- |
| `1klR6ZAp18c` | Short | `EN ESTE PUEBLO SI TE RIES PIERDES...` | `2:01` | `30,548,814` | `894,389` (`2.93 %`) | `3,315` | `483` | **`239.5`** | CTA ultracorto `<1.5 s` (*"Dale like y suscríbete."*) |
| `bhWUMpZ4iy8` | Short | `AQUI EL ROJO ESTA PROHIBIDO!!!` | `1:55` | `28,019,094` | `744,630` (`2.66 %`) | `2,445` | `429` | **`223.8`** | **Sin CTA** (corte seco en el chiste del toro y el alcalde) |
| `J3tThnzlaZo` | Short | `NADIE PUEDE DECIR "TE AMO"` | `2:01` | `25,249,285` | `660,270` (`2.62 %`) | `4,005` | `490` | **`243.0`** | CTA temático `~1.8 s` (*"Dale like y suscríbete si amas a alguien."*) |
| `fRNAyFWcg7A` | Short *(5 días)* | `EN ESTE MUNDO, UN NÚMERO TE DICE DÓNDE ESTÁ TU ALMA GEMELA!!!` | `2:16` | **`14,616,166`** | `438,237` (`3.00 %`) | `1,925` | `543` | **`239.6`** | **Sin CTA** (corte limpio en remate romántico con `0`) |
| `eO32YUFeZvE` | Short *(dic 4)* | `EN ESTE PUEBLO, LAS PAREDES SE ACERCAN TODOS LOS DÍAS!!!` | `1:54` | `1,009,723` | `36,974` (`3.66 %`) | `318` | `471` | **`247.9`** | **Sin CTA** (corte emotivo en la palma de la mano gigante) |
| `MLl_j28kEeU` | Largo `16:9` *(2 sem)* | `En Este Pueblo, Todos Son MONSTRUOS... Menos YO!!!` | `16:40` | **`4,981,957`** | `16,842` (`0.34 %`) | `356` | — | *(~2.5–4 s/plano)* | Twist frente al espejo + CTA seco (`<1.5 s`) |

### Dos revelaciones críticas que NO estaban en el estudio previo
1. **El ritmo vocal real de `@Gelo2MC` NO es `165–185 WPM`, sino `224–248 WPM` sin huecos muertos:** mete `430–540` palabras en `1:54–2:16` encadenando frases al corte, con cambios de plano cada **`1.5–2.5 s`** en los primeros 15 segundos.
2. **Ecosistema `Videos` largos `16:9` en explosión:** en las últimas 2 semanas `@Gelo2MC` está escalando exactamente sus mismas premisas de Shorts a episodios `16:9` de `12–30 min` con millones de vistas (`MLl_j28kEeU` `4.98M` en 16m; `uTazBdWMHQo` `3.2M` en 24m; `-bUTudxL2_4` *Si Paso Un Año Sin Novia, Me Vuelvo Estatua* `2.9M` en 30m en 3 días; compilaciones de `2–4 h` hasta `6M`). Sus miniaturas `16:9` son limpísimas: protagonista + monstruos/contraste + un globo de diálogo de 2–3 palabras (`"huele a humano..."`, `"¿Quién eres?"`) o split `HORA 1 | HORA 24`. Cuando nuestras premisas de Shorts despeguen, este es el puente natural hacia RPM largo en `Kiro Blox`.

---

## 1. Brecha Exacta entre `Kiro Blox` y `@Gelo2MC` (6 Ejes)

### Tabla Diagnóstica Real de `Kiro Blox` (`alignment.json`, `render_shXX.py` y YouTube Studio)

| Short | Dur. | Pal. | **WPM real** | Pausas entre bloques | Silencios `>0.15 s` (`%` video) | Conectores vacíos (`%`) | Palabra `0:00` | `CTA` final (`s`) | HUD / Nametags | Elenco | YT Studio (48 h) |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :--- | :--- |
| `sh01` | `109.5 s` | `284` | **`155.6`** | `3.78 s` | `23.78 s` (**`21.7 %`**) | `37.3 %` | `"en"` | **`4.92 s`** | No / No | Kiro, Mía, Dante, Rocco, Mamá | **`5,251`** · `70.8 %` stayed · `~56 s` (`51 %`) · `1.65 %` likes · caída en `1:45` |
| `sh02` | `139.0 s` | `436` | **`188.3`** | `3.16 s` | `18.86 s` (`13.6 %`) | `38.8 %` | `"traía"` | `3.71 s` | No / No | Kiro, Karen, Kevincito, Rocco | **`3,377`** · `5` com. |
| `sh03` | `143.9 s` | `423` | **`176.4`** | `3.16 s` | `19.64 s` (`13.6 %`) | `33.8 %` | `"En"` | `3.78 s` | No / No | Kiro, Dante, Beto, Mía, Rocco | `1,153` |
| `sh04` | `108.5 s` | `358` | **`197.9`** | `2.91 s` | `14.68 s` (`13.5 %`) | `35.8 %` | `"El"` | **`5.26 s`** | No / No | Kiro, Dante, Mía, Mamá, Rocco, Beto | `440` |
| `sh05` | `117.2 s` | `304` | `155.6` | `3.21 s` | `17.44 s` (`14.9 %`) | `37.2 %` | `"En"` | `4.52 s` | No / No | Kiro, Dante, Beto, Mía, Rocco | `12` *(frenado por ráfaga)* |
| `sh06` | `118.3 s` | `267` | **`135.4`** | `3.46 s` | `23.44 s` (**`19.8 %`**) | `34.8 %` | `"En"` | `3.79 s` | **Sí / Sí** | Kiro, Dante, Beto, Mía, Rocco | `55` *(frenado por ráfaga)* |
| `sh10` | `96.8 s` | `251` | **`155.5`** | `4.66 s` | `18.88 s` (**`19.5 %`**) | **`39.0 %`** | `"En"` | `4.36 s` | **Sí / Sí** | Kiro, Dante, Beto, Mía, Rocco | *(pendiente subir)* |
| `sh19` | `103.0 s` | `236` | **`137.5`** | **`7.35 s`** | `21.14 s` (**`20.5 %`**) | `33.5 %` | `"En"` | **`5.42 s`** | **Sí / Sí** | Kiro, Dante, Beto, Mía, Rocco | *(pendiente subir)* |
| `sh20` | `93.9 s` | `207` | **`132.3`** | **`7.97 s`** | `23.08 s` (**`24.6 %`**) | `36.7 %` | `"En"` | `4.14 s` | **Sí / Sí** | Kiro, Dante, Beto, Mía, Rocco | *(pendiente subir)* |
| **`@Gelo2MC` (5 nuevos)** | **`114–136 s`** | **`429–543`** | **`224–248`** | **`~0 s`** | **`< 3 %`** | **Agrupados (`2–4` pal.)** | **`"En este pueblo"`** | **`0 s` o `≤ 1.8 s`** | **No / No** *(solo diegético)* | **Secundarios rotativos** | **`14.6M–30.5M`** · **`2.6–3.7 %` likes** |

> **Nota sobre `sh05`/`sh06` (`12` y `55` vistas):** subir 6 Shorts en 36 horas en un canal de 48 horas canibaliza el *seed pool* inicial de YouTube Shorts. Regla operativa inmediata: **máximo 1 Short cada 12–24 horas** (idealmente 1 diario a las 16:00–19:00 hora CDMX, justo cuando los niños toman el celular de mamá después de la escuela).

---

### Eje (a) — Gancho `0:00–0:03` (cómo subir *Stayed to Watch* de `70.8 %` a `80 %+`)
- **Qué pasó en `Kiro Blox`:**
  - `sh01` logró `70.8 %` porque abrió con un primer plano súper expresivo (ojos en espiral `cortocircuito_mareo`) y una contradicción personal instantánea (*"me dio pánico exponer… así que fingí que solo hablaba inglés"*), aunque metió un `<short pause>` justo en el segundo 1.8 y abrió con el subtítulo suelto `"en"`.
  - **Regresión grave en `sh19` y `sh20`:** `sh19` mete `<short pause>` en la frase 1 (`"En mi escuela... <short pause> nadie puede hablar"`), y `sh20` gasta los primeros `1.84 s` diciendo **`"En mi salón hay una tradición."`** — cero conflicto, cero contradicción, cero imagen rara. Visualmente, ambos (`qa_01_hook_00s.png` en `sh19` y `sh20`) abren con **Kiro parado de frente `0°` frente al pizarrón con los dos brazos arriba (`\o/`)** y la palabra **`"en"`**. Para un niño deslizando Shorts en el celular de su mamá, eso no detiene el pulgar.
- **Qué hace `@Gelo2MC` (verificado en capturas):**
  - En `t = 0.00 s` la **imagen ya cuenta la anomalía física antes de terminar la primera frase**: una mano blanca gigante bajando de las nubes atrapando a un niño que se ríe (`1klR6ZAp18c`), una pareja pegada con un corazón de goma rosa en una puerta (`J3tThnzlaZo`), un protagonista 100 % rojo en un pueblo sin color rojo (`bhWUMpZ4iy8`), o un letrero `800 m` flotando encima de un señor esperando el camión (`fRNAyFWcg7A`).
  - **Cero `<short pause>` en los primeros 3 segundos** y la primera frase entrega regla + consecuencia de golpe (*"En este pueblo si te ríes pierdes y el que pierde desaparece"*).

### Eje (b) — Ráfaga Visual `0:03–0:18` (4 risas antes del segundo 18)
- **Brecha:** En `sh01`, los primeros 18 s son planteamiento escolar; en `sh10`, `sh19` y `sh20`, `0:03–0:18` se queda pegado en el mismo pizarrón o plaza mientras Rocco dicta la regla verbalmente.
- **Qué hace `@Gelo2MC`:** Dispara **4–5 micro-viñetas visuales en escenarios distintos en solo 13 segundos** (cortes cada `1.5–2.5 s`): examen de no reírse en el pizarrón (`[X cara feliz] ✓ [cara seria]`), tomates azules, bomberos rosas, suéter de 4 mangas, señor con `800 m` bajando el número en autobús. El niño recibe **4 golpes visuales absurdos antes de `0:18`**, lo que empuja la retención más allá de la marca crítica de los 30 segundos (en `sh01` el promedio cayó a `~56 s` / `51 %` porque a mitad de historia el ritmo visual afloja).

### Eje (c) — Duración, Velocidad Real (WPM / Cortes / Cero Silencios)
- **Brecha cuantificada (el descubrimiento más fuerte de esta auditoría):**
  - `@Gelo2MC` narra a **`224–248 WPM`** prácticamente sin silencios entre frases.
  - En `Kiro Blox`, **`sh19` cayó a `137.5 WPM`** y **`sh20` a `132.3 WPM`** (`~100 WPM` más lento que `@Gelo2MC`!).
  - **Causa raíz exacta en código:** en `shorts/sh19_nadie_puede_hablar/build_audio_sh19.py` (y `sh20`), `PAUSE_AFTER_BY_BLOCK` inserta entre **`0.12 s` y `0.80 s`** de *room tone* después de cada uno de los `32` bloques (`7.35 s` en `sh19`, `7.97 s` en `sh20`), y `TRIM_MAX_PAUSE = 0.18` más los `<short pause>` internos dejan **`21–24.6 %` de todo el Short en silencio sin voz**.
  - Además, `sh02` (`2:19`) y `sh03` (`2:24`) se alargaron demasiado para un público infantil nuevo; las piezas más explosivas deben alternar entre **Estilo 1 Rápido (`50–60 s`)** para maximizar `%` completado (`85–100 %` AVD) y **Estilo 3 (`110–125 s` a `195–215 WPM`)** sin un solo segundo muerto.

### Eje (d) — Claridad Visual en Motor V8 (sin rebajar calidad 3D, corrigiendo 4 regresiones comprobadas)
Nuestro Motor V8 (`Roblox Future Lighting`, sombras Poisson, texturas HD `1024×1024`, peinados UGC 2-piezas y caras `faces_ugc_v5/`) es **muy superior visualmente** a la animación plana de `@Gelo2MC`. El problema en `sh19` y `sh20` NO es falta de calidad 3D, sino **4 regresiones de dirección y UI** confirmadas en `_qa_contact_sheet_sh19.png`, `_qa_contact_sheet_sh20.png`, `qa_portadas_sh19.png` y `qa_portadas_sh20.png`:

1. **HUD superior invasivo permanente + nametags flotantes (`draw_nametag`):**
   - `sh01` y `sh02` (los más vistos del canal) tenían `hud=False` y `nametags=False`. Desde `sh06`/`sh10`/`sh19`/`sh20` se metió una barra negra/neón gigante arriba en el **100 % de los cuadros** (incluso en `sh20`, que ni siquiera tenía regla numérica: `TRADICIÓN DEL 4°B / BORRADORES PRESTADOS: 5`) + nametags MMO sobre cada cabeza (`Kiro`, `[DIRECTOR] Rocco`, `[PROFE] Rocco`) que chocan con la barra superior (`sh19` `02_rule`) y tapan el Fedora (`sh20` `04_brain_off`).
   - En `@Gelo2MC` la pantalla está **100 % limpia**: cero barra superior fija, cero nametags; solo aparece un **número diegético flotante** (`800 m`, `00:00`) o prop 3D (`corazón TE AMO`) cuando la regla lo exige.
2. **Planos frontales estáticos a `0°` repetidos en el mismo salón (`verify_hero_facing_camera` mal aprovechado):**
   - En `_qa_contact_sheet_sh19.png` y `_qa_contact_sheet_sh20.png`, más de 25 de 37 planos son el **mismo encuadre frontal plano a `0°` frente al pizarrón verde** con la misma pose simétrica de ambos brazos levantados (`\o/`). Eso contradice la regla de `shorts-kiro-baam.md` (*PROHIBIDOS los frontales planos a `0°`*) y hace que el video parezca estático al hacer *scroll*. En cambio `sh01` tuvo *close-ups* dramáticos, insertos macro de cuaderno, celular, araña, tupper y pasillo.
3. **Textos, letreros y portadas recortados / tapados:**
   - Evidencia exacta en capturas:
     - `sh19` (`qa_03_rocco`, `qa_29_usted`, `qa_36_why`): el nametag `[DIRECTOR] Rocco` sale cortado como **`DIRECTOR] Roc`**.
     - `sh20` (`qa_02_rule`): la tarjeta flotante sale cortada a la derecha (**`+ ❤️ LE GUSTA`** sin cierre).
     - `sh20` (`qa_08_hour`): el cartel temporal sale cortado a la izquierda (**`NA HORA DESPUÉS`**).
     - `qa_portadas_sh19.png` y `qa_portadas_sh20.png`: el cuadro amarillo del menú superior derecho de YouTube Shorts **tapa las letras finales del título** (`PUED[E]`, `BORRAD[OR]`), la cinta `...¿LE GUSTO?` cae **encima del sombrero Fedora de Kiro**, y `qa_portadas_sh20.png` **spoilea todo el giro** mostrando los 5 borradores `K-I-R-O-♥` en portada.
4. **Subtítulos de 1 sola palabra mostrando conectores vacíos (`33.5 % – 39.0 %` de los cuadros):**
   - `sh01`, `sh10`, `sh19` y `sh20` abren en `0:00` con **`"en"`** solo en pantalla, y más de **1 de cada 3 subtítulos** son preposiciones/artículos sin carga emocional (`"en"`, `"de"`, `"y"`, `"la"`, `"ni"`, `"me"`, `"los"`, `"o"`).
   - `@Gelo2MC` (comprobado en `step_18`, `step_20`, `step_26`, `step_28`, `step_34`) quema **micro-frases de `2–4` palabras** (`"En este pueblo"`, `"de no reírse"`, `"No te amo..."`, `"de los monstruos."`), manteniendo cada golpe visual lleno de significado y sin parpadeo nervioso.

### Eje (e) — Narrativa Estilo 3 (`3A/3B/3C/3D` + Elenco Rotativo + Filtro Anti-Flop + `story_lint.py`)
- **Diagnóstico de `sh10` y `sh19`:** Ambos usaron la plantilla vieja de "Sección 3" (Kiro es la excepción secreta + **exactamente los mismos 5 personajes** `Kiro, Dante, Beto, Mía, Rocco` + Dante vendiendo rampas/cartulinas + desastre de agua + Mía dice *"Kiro, salta/habla"*). Aunque se ven limpios en 3D, **narrativamente se sienten repetitivos** y carecen de:
  - Ráfaga de 4–5 gags de mundo (`0:03–0:18`),
  - Personajes secundarios 100 % rotativos (autoridad, víctima y entidad nuevas cada episodio),
  - 2–3 pistas ambientales sembradas sin explicación (`0:36–0:55`), y
  - Doble giro de recontextualización (`3A` monstruo incomprendido / `3B` estafa o *exploit* legal / `3C` sacrificio o desamor / `3D` giro oscuro o cuarta pared).
- **Bug real detectado al correr `demo_1min_v2/tools/story_lint.py`:**
  - Al ejecutar `story_lint.py` sobre `sh01`, `sh02`, `sh10`, `sh19` y `sh20`, devolvió `0 palabras / 0 ppm` (`FAIL` falso) porque la línea 92 lee únicamente `b.get("text", "")`, mientras los guiones de Shorts usan `clean_text` y `tts_text`. Corregir esa lectura + añadir chequeos de ritmo y rotación volverá el linter 100 % efectivo desde Fase 0.

### Eje (f) — Cierres / CTAs Temáticos o Corte en Seco `3C` (Eliminar caída en `1:45` y subir Likes `1.65 % → 4–5 %+`)
- **Causa exacta de la caída brusca en `1:45` de `sh01`:**
  - El bloque final `LAST` de `sh01` dura **`4.92 s`** (`1:44.6` a `1:49.5`: *"Suscríbete y comenta: `<short pause>` ¿cuántos días hubieras aguantado tú sin hablar español?"* + botón rojo `SUSCRÍBETE`). En `sh19` dura **`5.42 s`** y en `sh04` **`5.26 s`**.
  - En cuanto suena *"Suscríbete y comenta..."* con un `<short pause>`, el cerebro del niño entiende **"ya terminó el cuento"** y desliza al siguiente Short **5 segundos antes del final**, destruyendo la tasa de finalización y matando el *loop* de repetición.
- **Solución validada en `@Gelo2MC` (`2.62 % – 3.66 %` likes en 1M–49M vistas):**
  1. **En `3A / 3B / 3D` y Estilo 1:** eliminar el bloque largo de `4–5 s` y sustituirlo por un **CTA-juego ultracorto (`≤ 1.8 s`, máx. 7 palabras) integrado al último chiste** (*"Dale like y suscríbete, pero con el pie"*, *"…caminando como robot"*). Al niño en el celular de su mamá le genera un micro-reto físico inmediato y pulsa Like antes de deslizar.
  2. **En `3C` (emotivo / contador / romántico):** **CERO CTA verbal (`0.0 s`) y CERO botón rojo.** Cortar a los `0.35 s` exactos tras la frase final (`fRNAyFWcg7A` `3.00 %` likes, `eO32YUFeZvE` `3.66 %` likes, `ULsAvt8uPEg` `2.92 %` = `1.17M` likes, `Mce8KdeZdn8` `5,346` comentarios). La emoción sin interrupción dispara *rewatches*, likes y comentarios espontáneos.
  3. **Comentario fijado de 2 opciones en 1 toque:** fijar dentro del primer minuto tras subir un comentario corto de `Kiro Blox` tipo encuesta (`"¿Team A 🤖 o Team B 📦? Los leo 👇"`) pensado para que un niño responda en 2 segundos.

---

## 2. Cambios Exactos Propuestos a `.agents/rules/` y al Pipeline (Pendientes de tu Aprobación)

> **Nota:** Ninguno de estos cambios se ha aplicado aún (salvo la fusión limpia de `origin/main` de FASE 1). Aquí tienes la lista exacta para aprobar cuáles activamos antes del Short #21:

| # | Archivo objetivo | Cambio exacto propuesto | Impacto estimado en métricas |
| :-: | :--- | :--- | :--- |
| **1** | `.agents/rules/shorts-kiro-baam.md` + `.agents/rules/shorts-estilo3-fabula.md` | **Unificar Sección 3 = Estilo 3** (retirar la plantilla vieja de "Rocco/Dante/Mía + botón de Roblox" y dejar una sola especificación 6 actos `3A/3B/3C/3D` + elenco secundario 100 % rotativo + triple compuerta) y **prohibir barras HUD superiores fijas y `draw_nametag` sobre cabezas** (solo contadores diegéticos flotantes limpios cuando la regla sea numérica). | **+15–25 % AVD** (adiós fatiga visual y repetición de fórmula), **+10 % *Stayed to Watch*** en `0:00`. |
| **2** | `.agents/rules/audio-gemini-tts.md` + plantilla `build_audio_shXX.py` | **Acelerar ritmo Shorts a `190–215 WPM`** (instrucción vocal *rápida y ágil sin pausas dramáticas largas* en `speechMetadata.style`), **prohibir `<short pause>` en los primeros `3.0 s`**, reducir `PAUSE_AFTER_BY_BLOCK` a **`0.02–0.06 s`** (máx. `0.25 s` solo en *ComedyStop* puntual) y endurecer `trim_silence` (`pad_ms=14.0`, `max_internal_pause=0.09`). | Reduce silencios de **`21–24 %` → `< 5 %`**, recorta ~`15–20 s` de grasa y eleva **AVD de `51 %` → `70–85 %`**. |
| **3** | `demo_1min_v2/v6/cinematography_subs_v6.py` (`build_baam_words_v8` / `build_subtitle_chunks_v6`) | **Agrupador semántico de `2–3` palabras (`≤ 16` caracteres)** estilo `@Gelo2MC` + estética Baam: fusionar automáticamente conectores átonos (`en`, `de`, `la`, `el`, `y`, `a`, `que`, `me`, `ni`, `mi`, `los`) con la palabra llena adyacente (`"en este pueblo"`, `"de no reírse"`), prohibiendo subtítulos de 1 conector en `0:00`, conservando contorno grueso y resaltado rojo `#FF3B3B` / dorado `#FFD166` / rosa en palabras clave. | Elimina el parpadeo en **`37 %` de las palabras**, mejora comprensión en móvil para niños (`7–11` años) y sube **retención `0:00–0:03` (`+5–8 pts`)**. |
| **4** | `.agents/rules/motor-roblox-studio.md` + scripts `render_shXX.py` / `render_portada_shXX.py` | Agregar **2 compuertas automáticas** a la triple compuerta existente: **(a) `verify_not_flat_frontal`** (prohíbe planos `0°` planos repetidos: exige `|yaw_cam_vs_hero| >= 18°` en `>= 75 %` de planos y `>= 4` zonas/viñetas distintas en `0:00–0:18`, prohibiendo la pose default `\o/` simétrica) y **(b) `verify_overlay_bounds`** (valida que ningún texto 2D/3D ni título de portada invada bordes `[60..1020]`, la caja amarilla de Shorts `[x>860, y<260]` ni tape el Fedora de Kiro). | Elimina el **100 %** de recortes (`DIRECTOR] Roc`, `NA HORA DESPUÉS`), evita portadas con texto tapado y multiplica el dinamismo visual `0:00–0:18`. |
| **5** | `.agents/rules/shorts-kiro-baam.md` + `.agents/rules/shorts-estilo3-fabula.md` | **Nueva política de cierre sin caída en los últimos 5 s:** en `3A/3B/3D` y Estilo 1 usar **CTA-juego `≤ 1.8 s` (`≤ 7` palabras)** sobre la imagen del remate (sin bloque aparte de 5 s ni `<short pause>`); en `3C` usar **corte en seco `0.0 s` sin CTA verbal ni botón `SUSCRÍBETE`** + comentario fijado de encuesta 1-tap. | Elimina la caída en picada de `1:45` (**`+6–10 %` completion**) y sube **Likes de `1.65 %` → `3.5–5 %+`** y comentarios **3×–5×**. |
| **6** | `demo_1min_v2/tools/story_lint.py` | **Corregir bug de lectura de texto** (`b.get("clean_text") or b.get("tts_text") or b.get("text")`), actualizar rango `ppm` de Shorts Estilo 3 a **`185–230`**, añadir chequeos automáticos: **(a)** cero `<short pause>` en `B001`, **(b)** alerta si aparecen `dante/rocco/mia/beto` en `short_estilo3`, y **(c)** bloque CTA `≤ 8` palabras (o ausente en `3C`). | Bloquea en Fase 0 (antes de gastar TTS o render) todos los fallos que pasaron en `sh19` y `sh20`. |
| **7** | Operación de canal (`YouTube Studio`) | **Cadencia controlada:** publicar máximo **1 Short diario** (espaciado mínimo `18–24 h`, ventana `16:00–19:00` CDMX) + **prohibido spoilear el giro en título o portada** (`sh02` *"El Chofer Era Mi Tío"* y `sh20` borradores `K-I-R-O-♥` mataban la curiosidad). | Evita el estrangulamiento del *seed pool* sufrido por `sh05`/`sh06` (`12`/`55` vistas) y sube el **CTR en Shorts Shelf**. |

---

## 3. Top 3 de Próximos Shorts Propuestos (`sh21`, `sh22`, `sh23`)

Seleccionados de [`guiones_desarrollo/banco_premisas.md`](banco_premisas.md) verificando **cero repetición** con `sh01..sh20` *(se descartó `S1` de momento porque `sh10` ya usó saltar y `sh05` ya usó pagar `$1` por acción; se descartaron borradores/hablar/correr/lonchera ya usados en `sh14–sh20`)* y alineados con los motores más fuertes comprobados en `@Gelo2MC` y `@SoyEMEX`:

### 1. **`sh21` — Contador de Sonrisas (`S2` · Estilo 3 · Sub-variante `3C` Emotivo con Contador Diegético)**
- **Por qué abrir con este:** Replica la combinación más explosiva de `@Gelo2MC`: `FL4XrIosV2g` (*Reloj en el pecho*, `30.5M`) + el *hit* más reciente verificado en FASE 2, `fRNAyFWcg7A` (*Número flotante sobre la cabeza*, **`14.6M` en 5 días** y `3.0 %` likes). Explota al máximo las expresiones faciales 2D V8 (`faces_ugc_v5/`) y prueba el **cierre poético `3C` sin CTA verbal (`0.0 s`)** para medir el salto directo en `Likes %` y *completion*.
- **Duración y ritmo objetivo:** **`112–120 s`** · `380–420` palabras · **`~205 WPM`** · cortes cada `1.8–2.5 s` en `0:00–0:18` (4 gags: bebé con `10,000`, clase cobrando por chistes malos, niños colgando mochilas a estatuas en la plaza, payaso millonario).
- **Elenco secundario 100 % rotativo (cero Dante/Rocco/Mía/Beto):** **Kiro** (nació con `0` flotante limpio sobre su Fedora), **Sofi** (hermana pequeña con `1` atascado), **Director Amargo** (`99,999`), vecinos y maestro de música nuevos.
- **Visual `0:00`:** Plaza soleada en `3/4` con varios vecinos teniendo números brillantes (`4,820`, `12`, `0` estatua gris con mochila colgada) flotando limpios sobre sus cabezas — **cero HUD superior, cero nametags**.
- **Título principal (cero spoiler):** `EN ESTE MUNDO TU CONTADOR DE SONRISAS NO PUEDE LLEGAR A CERO!!! 😱0️⃣`
  - *A/B:* `TODOS TIENEN UN NÚMERO EN LA CABEZA... EL MÍO SIEMPRE FUE CERO 😳`

### 2. **`sh22` — El Vecino Millonario vs. Mi Truco de Roblox (`S8` · Estilo 1 Rápido Karma `55 s`)**
- **Por qué va segundo:** En un canal de 48 h con audiencia infantil, intercalar un **Short ultrarrápido de `< 60 s`** con justicia poética explosiva y gancho directo de **Roblox (*Bloxburg*)** (`3QlVL23QDmQ`, `9.8M` en `@SoyEMEX`) dispara la retención porcentual (`85–100 %` AVD) y balancea los Shorts de 2 minutos. Además ocurre 100 % al aire libre (patio + obra + demolición), rompiendo el encierro escolar.
- **Duración y ritmo objetivo:** **`52–58 s`** · `175–190` palabras · **`~200 WPM`** · **CTA-juego ultracorto `≤ 1.6 s`** (*"Dale like si tú también lo reportabas."*).
- **Elenco secundario 100 % rotativo:** **Kiro**, **Don Víctor** (vecino millonario con cadena y planos de alberca), **Papá de Kiro**, **Inspector Municipal**.
- **Visual `0:00`:** Contrapicado dinámico `3/4` de un muro de cemento invadiendo el jardín de Kiro con un letrero `"ALBERCA VIP"` mientras el vecino presume a sus abogados.
- **Título principal (cero spoiler):** `Mi Vecino MILLONARIO Se Robó Mi Patio... Y No Sabía Que Juego ROBLOX 💀🏗️`
  - *A/B:* `SE ROBÓ 3 METROS DE MI PATIO Y LO ARREGLÉ CON ROBLOX 😱🧱`

### 3. **`sh23` — Escuela de Robots: `Humanos Restantes: 1` (`S4` · Estilo 3 · Sub-variante `3B` Infiltración + Giro Masivo)**
- **Por qué va tercero:** Es la apuesta de comedia física pura para niños (`04etBYASqAs`, `25.9M` en `@CusterkBloxy`), con **marcador gigante diegético en la pared del patio** (`HUMANOS RESTANTES: 1` + cuenta regresiva `10m → 2m → 1m`), 3 pruebas físicas ridículas (caminata tiesa contagiosa, comer "tuercas" de galleta, lluvia derritiendo la caja de cartón) y un giro masivo de risa explosiva (`HUMANOS RESTANTES: 501`) que además sirve como piloto ideal para escalar después a **video largo `16:9` de `15 min`** (modelo `MLl_j28kEeU` de `@Gelo2MC`).
- **Duración y ritmo objetivo:** **`115–125 s`** · `400–435` palabras · **`~205–210 WPM`** · **CTA-juego `≤ 1.8 s`** (*"Dale like y suscríbete… pero caminando como robot."*).
- **Elenco secundario 100 % rotativo:** **Kiro** (con caja de cartón pintada encima de su traje + Fedora escondido adentro), **Director Robot MK-9**, **Perro Escáner**, **Alumno #404** y patio lleno de robots `Blocky R6`.
- **Visual `0:00`:** Kiro en `3/4` entrando caminando tieso con una caja de cartón en la cabeza entre robots tomando jugo de tuerca, con el letrero gigante `HUMANOS RESTANTES: 1` brillando al fondo.
- **Título principal (cero spoiler):** `SOY EL ÚNICO HUMANO EN ESTA ESCUELA DE ROBOTS!!! 😱🤖`
  - *A/B:* `HUMANOS RESTANTES: 1... Y MI CAJA SE ESTÁ MOJANDO 😭📦`

*(Reservas Tier-S listas para `sh24`/`sh25`: **`E5` · Todos caminan de espaldas (`3A+3B`)** y **`S6` · En este pueblo solo caben 10 vecinos (`3D` Cuarta Pared)**.)*
