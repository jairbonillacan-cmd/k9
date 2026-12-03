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
2. **Mallas 3D UGC (`assets_roblox_catalog/meshes/`) — Estándar Blender UGC (CERO "tubos/plátanos" de plástico):**
   - Primero intentar obtener la malla `.mesh`/`.rbxm` y textura oficial pública de Roblox por vías documentadas y convertirla a `.obj` + PNG con normales suaves, cargándola mediante `load_obj_or_glb_mesh()` (`demo_1min_v2/v6/ugc_meshes_clothing_v6.py`).
   - **Cumplimiento estricto de acceso:** si `assetdelivery.roblox.com` requiere sesión autenticada para un `Asset ID` y no se cuenta con el archivo exportado desde Roblox Studio, **nunca** evadir controles de acceso ni cookies; exportar desde Studio o modelar el `.obj` replicando fielmente la miniatura oficial `420×420` del `Asset ID` referenciado, verificando cero *clipping* y cero *Z-fighting* sobre `r6_head`.
   - **Geometría y sombreado obligatorios para cabello UGC modelado:** queda **ESTRÍCTAMENTE PROHIBIDO** construir cabellos con tiras cilíndricas gruesas tipo "salchicha/plátano", cascos con borde horizontal visible sobre la frente o color negro mate/gris plástico. Todo cabello UGC modelado desde miniatura debe construirse mediante `assets_roblox_catalog/build_female_hairs_ugc.py` aplicando obligatoriamente:
     - **Mezcla de normales de cascarón elipsoidal (`_blend_hair_shell_normals`):** ~72 % normal suave de cascarón + ~28 % normal geométrica de onda para eliminar reflejos tubulares tipo "croissant" y lograr sombreado sedoso unificado estilo Roblox UGC.
     - **Casquete interno oculto (`y_front >= 0.56`)** cubierto por una cortina continua de flequillo ligero (`y >= 0.28`, que **nunca tape cejas ni ojos**).
     - **Rig dividido en 2 piezas (`<mesh>_head.obj` + `<mesh>_drape.obj`)** para cabellos largos: la coronilla/flequillo/mechones de mejilla siguen a `head_m`, mientras que la caída trasera (`z <= -0.56`) y los mechones frontales sobre pecho/hombros (`z_front in [+0.56 .. +0.68]`, estrictamente fuera de `r6_torso`) se parentan a un pivote amortiguado de cuello (`drape_m = torso_pivot @ mat_trs(..., (hp*0.12, hy*0.35, hr*0.15))`) para garantizar **100 % consistencia de silueta y cero clipping contra el torso** en cualquier giro o inclinación de cabeza.
     - **Textura `1024×1024` de hebras sedosas** con tono fiel a la miniatura oficial (`spec_str <= 0.25`, `rim_str <= 0.30` para evitar lavado gris en cabellos negros/castaños).
3. **Ropa Clásica 2D R6 (`Shirts` y `Pants`) — Estándar HD V8 `1024×1024`:**
   - **Kiro** usa obligatoriamente su traje grafito tejido HD `1024×1024`, Fedora carbón y bufanda roja `R` originales de `demo_1min_v2/v6/ugc_meshes_clothing_v6.py` (`generate_v6_hd_clothing`).
   - Para el resto del elenco (Mía, Mamá, Dante, Rocco, maestros y alumnos), usar plantillas reales del catálogo o generar sus texturas `1024×1024` con el **mismo motor textil HD** (`_hd_fabric_canvas`, costuras `_draw_stitch`, cierres `_draw_zipper_hd`, botones `_draw_button_hd`, pliegues suaves, AO de bordes `_apply_hd_edge_ao`, falda tableada con caída textil y calzado `_draw_hd_sneaker`). **Prohibido** pintar ropa plana o improvisada.
4. **Caras 2D (`Classic Faces` y `UGC 2D Anime/Cartoon Faces`) — PROHIBIDO `PIL.ImageDraw`:**
   - **PROHIBICIÓN ABSOLUTA:** queda estrictamente prohibido dibujar caras, ojos, cejas, dientes, lágrimas o bocas con primitivas geométricas de `PIL.ImageDraw` (`line`, `arc`, `ellipse`, `polygon`), ya que producen aspecto rígido de "MS Paint".
   - **Flujo obligatorio de estudio:** reutilizar las expresiones ya validadas de `demo_1min_v2/faces_ugc_v5/` y generar cualquier expresión nueva (cómicas de Kiro estilo `@Baamcito` o caras femeninas Gacha/Anime UGC) con el subagente `image-generator` en **láminas `3×3` sobre fondo piel plano uniforme `#F5CBA7`** (sin rejillas, bordes ni texto), extrayéndolas en `512×512` RGBA sin halos mediante `extract_cell_rgba` (`demo_1min_v2/extract_v5_faces.py`) e integrándolas en `RobloxFaceRig` (`demo_1min_v2/roblox_face_engine.py`, carpeta `assets_roblox_catalog/faces/` o `demo_1min_v2/faces_ugc_v5/`).
   - **Inspección obligatoria:** abrir las caras extraídas (sobre piel `#F5CBA7` y sonrojo `#FF4D6D`) y compararlas visualmente contra `@Baamcito` y `demo_1min_v2/qa_v8/` antes de renderizar.

---

## 3. Estándar Visual de Personajes Femeninas en R6 (Estilo `@Baamcito` + Catálogo UGC)

### A. Anatomía Base: 100 % `Blocky R6`
- **Todas las mujeres** (crushes, amigas, populares, maestras, mamás, hermanitas, Karens y extras) usan exactamente el **mismo torso rectangular y extremidades cuadradas R6** (`r6_torso` `1.98×1.98×0.98`, `r6_limb` `0.96×1.98×0.96`) que los hombres.
- **Prohibido** usar torsos curvos `Roblox Girl/Woman` o esqueletos R15.
- **Escala infantil:** para niñas pequeñas (hermanita o flashbacks de ~6 años), escalar todo el rig R6 cuadrado uniformemente a **`0.65× – 0.70×`**.

### B. Los 3 Pilares de la Silueta Femenina (Basados en Catálogo Real)

1. **Librería Base Oficial de 11 Peinados Femeninos Icónicos y en Tendencia del Catálogo de Roblox (registrados en `assets_roblox_catalog/manifest.json`):**
   Todo personaje femenino nuevo (crushes, amigas, populares, mamás, maestras y alumnas) debe elegir y variar preferentemente de estos 11 `Asset ID`s icónicos en tendencia (modelados siempre con **láminas fluidas tipo Blender UGC + textura sedosa anisotrópica `1024×1024`** si el `.mesh` oficial requiere auth):

   | # | `Asset ID` | Nombre oficial en Roblox Catalog | URL oficial | Uso recomendado |
   | :-: | :--- | :--- | :--- | :--- |
   | 1 | `113320278187007` | *moe princess long wavy hair brown* | `https://www.roblox.com/es/catalog/113320278187007/moe-princess-long-wavy-hair-brown` | Crush dulce / amiga castaña. |
   | 2 | `92665221022756` | *Voluminous Layered Blowout Brown* | `https://www.roblox.com/es/catalog/92665221022756/Voluminous-Layered-Blowout-Brown` | **Mamá** / maestra joven con volumen en capas. |
   | 3 | `106930030080665` | *Curly Wet Salon Hair Doll Blonde* | `https://www.roblox.com/es/catalog/106930030080665/Curly-Wet-Salon-Hair-Doll-Blonde` | Popular rubia / alumna destacada / Karen joven. |
   | 4 | `75899827898381` | *Baddie Long Wavy Hair Brown w/ Highlights* | `https://www.roblox.com/es/catalog/75899827898381/Baddie-Long-Wavy-Hair-Brown-w-Highlights` | Popular / amiga con mechas luminosas. |
   | 5 | `80925007114760` | *moe princess long wavy hair black* | `https://www.roblox.com/es/catalog/80925007114760/moe-princess-long-wavy-hair-black` | **Mía** / crush tímida principal (con audífonos Y2K). |
   | 6 | `120326139004957` | *Cute Anime Girl Hair w/ Moon Clips Black White* | `https://www.roblox.com/es/catalog/120326139004957/Cute-Anime-Girl-Hair-w-Moon-Clips-Black-White` | Mía (variante casual) / compañera escolar anime. |
   | 7 | `13251161977` | *Braided Ponytail Brown* | `https://www.roblox.com/es/catalog/13251161977/Braided-Ponytail-Brown` | Alumna deportista / maestra con coleta trenzada. |
   | 8 | `132992913696734` | *Curly Fashionable Girly Waves Brown* | `https://www.roblox.com/es/catalog/132992913696734/Curly-Fashionable-Girly-Waves-Brown` | Amiga de infancia / compañera escolar. |
   | 9 | `100726750622646` | *cute long swirly wavy hair dark brown* | `https://www.roblox.com/es/catalog/100726750622646/cute-long-swirly-wavy-hair-dark-brown` | Compañera tierna / extra escolar. |
   | 10 | `102984879476409` | *long dreamy wavy flowy hairstyle in brown* | `https://www.roblox.com/es/catalog/102984879476409/long-dreamy-wavy-flowy-hairstyle-in-brown` | Crush alternativa / hermana mayor. |
   | 11 | `132261591718352` | *Curly Wet Salon Hair Black* | `https://www.roblox.com/es/catalog/132261591718352/Curly-Wet-Salon-Hair-Black` | Alumna elegante / popular cabello negro rizado. |

   **Combinación por arquetipo (cabello + 1 accesorio firma del catálogo):**
   | Arquetipo femenino | Cabello UGC de la librería | Accesorio firma del catálogo |
   | :--- | :--- | :--- |
   | **Crush tímida / gamer (Mía)** | `80925007114760` (*moe princess long wavy hair black*) o `120326139004957`. | Audífonos negros con estrella y picos radiales (`103775102214248`): **diadema superior 100 % lisa mate** (cero picos arriba) + **10 picos cromados radiales alrededor del borde exterior de cada copa** rodeando la estrella plateada. |
   | **Compañera escolar tierna** | `113320278187007`, `100726750622646` o `120326139004957`. | Broche rosa de flor sakura o moñito lateral. |
   | **Popular / amiga de infancia** | `75899827898381`, `106930030080665` o `132261591718352`. | Moño o diadema / bolso escolar. |
   | **Maestra (salón / deportes)** | `92665221022756` o `13251161977` (*Braided Ponytail*). | Visera deportiva roja (en deportes) o lentes discretos. |
   | **Mamá** | `92665221022756` (*Voluminous Layered Blowout Brown*). | Collar 3D de cuentas de colores (`87514376857332`). |
   | **Hermanita (`0.68×`)** | `100726750622646` o coletitas bajas con flequillo. | Broche de flor/estrella naranja + mochilita negra. |
   | **"Karen" (adulta abusiva)** | `106930030080665` (*Curly Wet Salon Hair Doll Blonde*). | Lentes de sol blancos redondos gigantes + **uñas acrílicas rosas 3D larguísimas** en manos R6 + bolsa rosa acolchada. |

2. **Caras 2D Femeninas estilo Anime/Gacha UGC (Generadas como Decals de Estudio, CERO `PIL.ImageDraw`):**
   - Rasgos base (calibrados con `@Baamcito`): ojos suaves anchos y ubicados ligeramente bajos, pestañas superiores oscuras gruesas con difuminado natural en las puntas (sin contornos rosas rígidos de MS Paint), iris grandes con gradiente suave y brillo blanco cristalino, cejas delgadas expresivas, boca pequeña delicada (`v`, línea corta o `o` rosada al dormir) y rubor rosado aerografiado suave permanente.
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

Trazo negro orgánico expresivo de alto contraste sobre la cabeza R6 (reutilizando `demo_1min_v2/faces_ugc_v5/` y láminas `3×3` generadas con `image-generator` sobre `#F5CBA7` extraídas sin halos — **PROHIBIDO `PIL.ImageDraw`**, cero dientes con cuadrícula), alternando en cada corte de cámara para cargar el humor visual:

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
