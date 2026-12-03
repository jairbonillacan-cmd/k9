---
trigger: always_on
description: "Regla permanente para basar e importar todos los estilos, peinados UGC, accesorios, ropa clásica R6, props y caras 2D desde el catálogo real de Roblox (https://rolimons.com/roblox-catalog y https://roblox.com/catalog), incluyendo diseño anatómico R6 de mujeres, hombres, niños y librería de expresiones 2D para Kiro y el elenco."
---

# Regla de Assets Reales del Catálogo de Roblox, Diseño R6 y Expresiones 2D

Esta regla aplica de forma permanente a **todas las animaciones del canal `Kiro Blox`** (YouTube Shorts `9:16` y episodios largos de 1, 10, 15 o 30 minutos). Trabaja en conjunto con `.agents/rules/motor-roblox-studio.md`, `.agents/rules/shorts-kiro-baam.md` y `.agents/rules/audio-gemini-tts.md`.

---

## 1. Fuentes Oficiales Obligatorias de Assets Reales de Roblox

Todo personaje, peinado, sombrero, accesorio, prenda o cara nueva **debe basarse o importarse de ítems reales del catálogo oficial de Roblox**, consultados en:
- **`https://rolimons.com/roblox-catalog`** — exploración rápida y filtrable por categorías reales:
  - *Hair Accessories* (peinados UGC anime, flequillos, coletas, cabellos puntiagudos, cortes *wolfcut*/*hime*).
  - *Accessories* (`Hat`, `Face`, `Neck`, `Shoulder`, `Front`, `Back`, `Waist`: fedoras, gorras, audífonos Y2K, broches, viseras, lentes, cadenas, mochilas, bufandas).
  - *Faces* (caras clásicas 2D de Roblox y caras UGC estilo anime/cartoon).
  - *Clothing* (`Shirts` y `Pants` clásicos R6: blazers escolares, *seifuku*, sudaderas, conjuntos deportivos, uniformes de oficio).
- **`https://roblox.com/catalog`** — ficha oficial de cada ítem con su **`Asset ID` numérico** (`https://www.roblox.com/catalog/<ASSET_ID>/...`).

### Prohibiciones y Trazabilidad
- **Búsqueda activa obligatoria al incorporar nuevos estilos (videos largos y Shorts):** cada vez que se diseñe o agregue un nuevo personaje, estilo, peinado, prenda, accesorio o cara, el agente **debe entrar y buscar activamente** en `https://rolimons.com/roblox-catalog` y `https://roblox.com/catalog` (usando sus herramientas de búsqueda/navegador) para elegir un ítem real existente e inspeccionar su vista previa oficial antes de crearlo; **prohibido** inventar o adivinar `Asset ID`s de memoria.
- **Prohibido inventar geometría procedural genérica o estética ajena a Roblox:** cero cabellos construidos con conos/esferas improvisadas, cero ropa corporativa/SaaS y cero caras fuera del lenguaje visual Roblox Classic / UGC Anime-Cartoon.
- **Manifiesto local obligatorio (`assets_roblox_catalog/manifest.json`):** cada ítem incorporado al proyecto debe registrar su `asset_id`, nombre oficial del catálogo, categoría, `rolimons_url`, `roblox_url` y ruta local cacheada para que el render GPU corra **100 % offline** a `~75–80 fps`.

---

## 2. Flujo Técnico de Integración con el Motor V8 (`demo_1min_v2/`)

1. **Referencias visuales oficiales sin autenticación:**
   - Usar la API pública de miniaturas `https://thumbnails.roblox.com/v1/assets?assetIds=<ASSET_ID>&size=420x420&format=Png` junto con `https://www.rolimons.com/item/<ASSET_ID>` y `https://www.roblox.com/catalog/<ASSET_ID>` para validar silueta, proporciones, UVs y paleta exacta.
2. **Mallas 3D UGC (`assets_roblox_catalog/meshes/`):**
   - Exportar `.obj`/`.glb` directamente desde **Roblox Studio** o convertir mallas públicas `.mesh` obtenidas por vías documentadas a `.obj` con normales suaves, cargándolas mediante `load_obj_or_glb_mesh()` (`demo_1min_v2/v6/ugc_meshes_clothing_v6.py`).
   - **Cumplimiento estricto de acceso:** si `assetdelivery.roblox.com` requiere sesión autenticada para un `Asset ID` y no se cuenta con el archivo exportado desde Roblox Studio, **nunca** evadir controles de acceso ni cookies; exportar desde Studio o modelar el `.obj` replicando fielmente la miniatura `420×420` del `Asset ID` referenciado, verificando cero *clipping* y cero *Z-fighting* sobre `r6_head`.
3. **Ropa Clásica 2D R6 (`Shirts` y `Pants`):**
   - Mapear plantillas clásicas R6 (`ShirtTemplate` / `PantsTemplate` `585×559` o texturas HD `1024×1024` fieles al `Asset ID` del catálogo) sobre `r6_torso` y `r6_limb` usando `MaterialMode.FABRIC`.
4. **Caras 2D (`Classic Faces` y `UGC 2D Anime/Cartoon Faces`):**
   - Preparar texturas RGBA `512×512` sin halos blancos (`clean_decal_alpha` / *flood-fill* exterior de `demo_1min_v2/extract_v5_faces.py`) integradas en `RobloxFaceRig` (`demo_1min_v2/roblox_face_engine.py`, almacenadas en `demo_1min_v2/faces_ugc_v5/` o `assets_roblox_catalog/faces/`).

---

## 3. Estándar Visual de Personajes Femeninas en R6 (Estilo `@Baamcito` + Catálogo UGC)

### A. Anatomía Base: 100 % `Blocky R6`
- **Todas las mujeres** (crushes, amigas, populares, maestras, mamás, hermanitas, Karens y extras) usan exactamente el **mismo torso rectangular y extremidades cuadradas R6** (`r6_torso` `1.98×1.98×0.98`, `r6_limb` `0.96×1.98×0.96`) que los hombres.
- **Prohibido** usar torsos curvos `Roblox Girl/Woman` o esqueletos R15.
- **Escala infantil:** para niñas pequeñas (hermanita o flashbacks de ~6 años), escalar todo el rig R6 cuadrado uniformemente a **`0.65× – 0.70×`**.

### B. Los 3 Pilares de la Silueta Femenina (Basados en Catálogo Real)

1. **Cabello UGC voluminoso con flequillo (*bangs*) + mechones frontales sobre el pecho + 1 accesorio firma:**
   | Arquetipo femenino | Cabello UGC del catálogo | Accesorio firma del catálogo |
   | :--- | :--- | :--- |
   | **Crush tímida / gamer** | Cabello negro largo ondulado con flequillo recto tupido. | Audífonos negros con picos plateados y estrella (estilo Y2K). |
   | **Compañera escolar tierna** | Cabello negro lacio corte *hime* con flequillo recto. | Broche rosa de flor sakura a un costado. |
   | **Popular / amiga de infancia** | Melena larga en capas negra con mechas rojo carmesí. | Moño negro con listón rojo en la coronilla. |
   | **Maestra (salón / deportes)** | Cabello en capas a los hombros, o **coleta alta (*ponytail*)** separada de la nuca. | Visera deportiva roja (en deportes) o lentes discretos. |
   | **Mamá** | Cabello castaño corto/medio despeinado en puntas (*bob/wolfcut*). | Collar 3D de cuentas de colores con dije. |
   | **Hermanita (`0.68×`)** | Cabello castaño con flequillo y dos coletitas bajas. | Broche de flor/estrella naranja + mochilita negra. |
   | **"Karen" (adulta abusiva)** | Cabello rubio platinado largo con mechones al frente. | Lentes de sol blancos redondos gigantes + **uñas acrílicas rosas 3D larguísimas** en manos R6 + bolsa rosa acolchada. |

2. **Caras 2D Femeninas estilo Anime/Gacha UGC:**
   - Rasgos base: pestañas superiores gruesas curvadas en los extremos, iris grandes con color/brillo (rojo, ámbar, café, negro brillante), cejas finas, boca pequeña (`v`, línea corta o `o` rosada al dormir) y rubor rosado suave permanente.
   - **Estados de actuación obligatorios:**
     - **Dormida tierna:** ojos cerrados en arco inferior con pestañas (`︶ ︶`), chapas rosas suaves y boquita `o`.
     - **Sonrojo explosivo de pena:** mitad inferior o cabeza completa pintada en **degradado rojo/fucsia intenso (`#FF4D6D`)**, ojos `^ ^` o entrecerrados y **ambos brazos cuadrados tapándose la cara**.
     - **Shock en blanco:** cambio instantáneo de ojos anime detallados a **óvalos blancos simples `O_O`**.
     - **Concentrada / gamer:** ojos apretados `> <` y lengua roja afuera riéndose.
     - **Karen indignada / Mamá troleando:** labial rosa torcido en disgusto (`︵`) para Karen; ojos a media asta mirando de lado + boca `:3` para Mamá.

3. **Vestuario Clásico R6 del Catálogo:**
   - Blazers escolares oscuros con camisa blanca y moño/corbata + **falda tableada** (escocesa o negra) impresa en la parte alta de las piernas dejando franja color piel en la rodilla antes de calcetas/zapatos oscuros; *seifuku* japonés azul marino; chándal rosa (Karen); suéter lila (Mamá); vestido/overol rosa con calcetas blancas (Hermanita).

---

## 4. Estándar de Personajes Masculinos, Rivales, Adultos y Extras Reutilizables

- **Kiro (Identidad inmutable):** conserva siempre su **Classic Fedora carbón + cinta carmesí**, **bufanda roja `R`** y **traje grafito** en cualquier rol narrativo (alumno, paciente, millonario secreto, gamer).
- **Bullies / Rivales escolares:**
  - *Variante A (tipo "Brian"):* cabello puntiagudo de cristales azul/cian (`Crystal Hair` clásico Roblox), sudadera roja abierta sobre playera negra y **cadena gruesa plateada 3D**.
  - *Variante B ("el que me molesta"):* cabello anime espinoso verde neón o negro despeinado, audífonos con picos o **cadena dorada `$`**, sudadera negra o camisa roja con tirantes negros.
- **Capitán / Chico popular:** cabello anime rojo despeinado, chamarra deportiva roja, cadena dorada, ojos rasgados seguros y boca `:3`.
- **Adultos de autoridad y familia:**
  - **Director:** pelo blanco puntiagudo estilo científico, lentes redondos bajos, bigote canoso 2D, saco café con chaleco de rombos y corbata.
  - **Chofer:** gorra negra de chofer sobre cabeza calva, bigote canoso 2D, uniforme blanco/azul y guantes negros.
  - **Paramédico:** cabello negro corto, bigote negro mexicano clásico, uniforme blanco con franja roja.
  - **Contraste físico puntual (gag):** cuando el chiste lo exija (ej. Papá ultra serio que nunca habla), se permite usar brazos musculosos tipo paquete Roblox *Superhero* como contraste cómico frente al elenco `Blocky R6`.

---

## 5. Catálogo Obligatorio de 12 Expresiones 2D Cómicas para Kiro

Trazo negro grueso de alto contraste sobre la cabeza R6, alternando en cada corte de cámara para cargar el humor visual:

| # | ID de expresión | Diseño visual exacto | Uso narrativo ideal |
| :-: | :--- | :--- | :--- |
| 1 | `picara_dientes` | Cejas altas arqueadas, ojos cerrados felices `^ ^` + sonrisa ancha triangular llena de dientes blancos. | Inicio de historia, presunción o travesura. |
| 2 | `aguantando_risa` | Ojos cerrados `^ ^`, cejas altas + comisura apretada con curva de cachete inflado `)¬`. | Aguantar risa en silencio o recuerdo tierno. |
| 3 | `pena_sudor` | Óvalos blancos verticales `0 0`, gota de sudor en la mejilla izquierda + boca caída `︵`. | Pena, incomodidad o cuando el bully lo acorrala. |
| 4 | `panico_alma` | Ojos blancos gigantes desorbitados, pupila de alfiler, rayitas diagonales `///` arriba/abajo + boca ondulada de grito mudo. | Shock extremo (*"se me fue el alma a los pies"*). |
| 5 | `congelado_espera` | Ojos grandes en forma de `D` con pupila centrada, ceja fruncida asimétrica + boca rectangular plana `▭`. | Incredulidad o congelarse (*"Espera…"*). |
| 6 | `cortocircuito_mareo` | Ojos en espiral/rejilla garabateada a lápiz + boca temblorosa en zigzag `~~~~~`. | Colapso mental en el gancho `0:00` (con *motion blur*). |
| 7 | `tieso_grunon` | Cejas rectas bajas con doble rayita de ceño `||`, mirada lateral entrecerrada + puchero tenso. | Quedarse tieso 4 horas o molestia contenida. |
| 8 | `curioso_dientitos` | Ojos redondos negros brillantes *kawaii* + sonrisa chiquita con **2 dientes cuadrados blancos**. | Chisme, curiosidad tonta o espionaje inocente. |
| 9 | `llanto_comico` | Ojo entrecerrado con lágrima gruesa blanca bordeada en negro colgando de la esquina. | Desesperación cómica o súplica exagerada. |
| 10 | `karma_sobrado` | Párpados caídos a media asta con doble línea + sonrisa ancha relajada. | Remate de karma satisfactorio al final. |
| 11 | `poder_neon` | Destello o aura azul cian brillante delante de ojos entrecerrados con ceño serio. | Superpoderes (Rayos X, parar tiempo, magia). |
| 12 | `sonrojo_cabeza_roja` | **Cambio de color de toda la pieza 3D `Head` a rojo coral `#FF4D6D`** conservando ojos 2D encima. | Vergüenza máxima (revelación de crush). |
