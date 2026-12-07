# Catálogo de efectos para video de persona hablando

Plantillas HyperFrames listas para poner **encima** de un video de alguien hablando
a cámara. Cada efecto se renderiza como WebM con transparencia y `render.py` lo
monta como cualquier otro overlay del EDL.

```bash
python helpers/effect.py list
python helpers/effect.py show counter-punch
python helpers/effect.py build counter-punch --slot <edit>/animations/slot_1 \
    --size 1080x1920 --duration 3.5 --set to=12500 --set label="clientes nuevos"
```

Después, en `edl.json`:

```json
{"file": "edit/animations/slot_1/render.webm", "start_in_output": 12.4, "duration": 3.5}
```

## Efectos

| id | Qué hace | Úsalo cuando | Dur. |
| --- | --- | --- | --- |
| `comment-drop` | Tarjetas de comentario caen y se apilan | CTA "comenta X", citar a alguien | 4 s |
| `post-wall` | Cuadrícula de constancia + contador | Rachas, volumen acumulado | 4.5 s |
| `counter-punch` | Cifra grande que cuenta y rebota + etiqueta | Un dato que sostiene la idea | 3.5 s |
| `voice-note` | Nota de voz con formato de app que se reproduce (`mode=whatsapp` / `instagram`; la marca no la recolorea) | "Me llegó este audio" | 4 s |
| `sketch-words` | Frase palabra por palabra + círculo/subrayado a mano; queda quieta `hold_after_mark`. `mode=paper`: globo de cómic con la frase, sobre rayos y puntos de `matte.py paper-bg` | Frase gancho | 3.5 s (se calcula) |
| `live-cursor` | Cursor viaja a un botón y da clic | "Solo das clic aquí" | 3.5 s |
| `code-panel` | Editor con código que se escribe | Prompt, script, automatización | 4.5 s |
| `notif-stack` | Notificaciones de celular en cascada (`at` por tarjeta, `width`) | Ventas, inscripciones, leads | 4 s |
| `impact-frame` | Destello + líneas de velocidad + palabra que golpea. `mode=ink`: la palabra sobre `matte.py ink-frame` (la persona en tinta negra, con sombras de puntos) | Remate fuerte (1–2 por video) | 1.6 s (ink: 1.8) |
| `paper-tear` | Tira de papel rasgado entra de lado | Título de sección, "error #1" | 3 s |
| `day-dial` | Carátula con arco de avance y número | Progreso hacia una meta | 3.5 s |
| `orbit-ring` | Una cinta con las etiquetas gira alrededor de la cabeza. `layer=back` / `front` + `matte.py cutout` en medio: pasa **detrás** de la cabeza | Enumerar herramientas o servicios | 4 s |
| `predict-keys` | Buscador como los reales: se escribe, aparece la predicción y se toca la sugerencia (`mode=light` / `dark`; `key_label=Tab` para computadora) | "Lo que todos buscan", el dolor dicho como búsqueda | 4 s |
| `banknote` | Billetes genéricos caen y se apilan mientras cuenta el total. `mode=portrait`: billete a pantalla completa con la cara grabada (sobre `matte.py engrave`) | Dinero que entra o que se pierde | 3.5 s (portrait: 4) |
| `blade-slice` | Destello diagonal parte la frase; en el hueco entra la nueva | Romper un mito, antes → después | 3.2 s |
| `blow-away` | La frase se deshace en partículas con el viento; queda otra | Una excusa o miedo que se va | 3.5 s |
| `press-front` | Primera plana de periódico (papel envejecido, columnas, doblez) con titular y foto; la foto puede ser la persona en semitono (`matte.py halftone`, `photo_layout=center`) | Un logro contado como noticia (inserto, tapa a la persona) | 3.5 s |
| `press-highlight` | La misma palabra marcada mientras el recorte cambia: periódico, libro, revista, máquina de escribir | La palabra que es la idea del video | 3.5 s |
| `kinetic-hook` | Frase gancho gigante que entra letra por letra, con línea chica en itálica | Los primeros segundos del reel | 3 s |
| `gravity-drop` | Palabra gigante que cae letra por letra, rebota y se suelta | Lo que se acaba o se va | 3 s |
| `giant-captions` | La frase en bloques enormes sobre placas, sans y serif itálica (`at` por renglón) | La tesis o el remate, legible sin audio | 3.5 s |
| `title-card` | Cortinilla a pantalla completa con código de tiempo y título en serif | Separar partes del reel | 2.2 s |
| `eyedropper` | Un gotero toma 5 colores del cuadro, arma la paleta y el video cambia de color (con `look.py palette`) | Hablar de color, marca o edición | 4 s |
| `icon-strike` | Un ícono se tacha y se apaga, aparece el reemplazo | "Deja X, usa Y" | 3 s |
| `jiggle-delete` | Íconos que tiemblan como al borrar apps y se van; queda una frase (o uno, `keep`) | Quitar herramientas que sobran | 3.5 s |
| `file-drop` | Un archivo se arrastra a la zona, carga y queda listo | "Solo subes el archivo" | 3.5 s |
| `nle-timeline` | Panel de editor: clips, onda de audio, cabezal y código de tiempo | Hablar de editar o producir | 3.5 s |
| `storyboard-deck` | Escenas del propio video en fila de tarjetas, se marcan una por una (con `look.py thumbs`) | El video por partes | 5 s |
| `playing-grid` | Pantallas a los lados reproduciendo partes del video, con rótulo | Varias piezas de una sola grabación | 3.5 s |
| `video-card` | Reproductor: se presiona play, corre tu video con barra y título | Presentar un video o curso | 3.5 s |
| `letter-dive` | Palabra gigante cae letra por letra a la altura de la frente | Una palabra clave **detrás de la cabeza** (con `matte.py cutout`) | 3.5 s |
| `before-after` | Antes → después en dos columnas; la cifra nueva cuenta y la vieja se tacha (`at` por columna) | Comparar un resultado: alumnos, ventas, horas | 4.5 s |
| `growth-chart` | Barras que suben una por una o línea que se traza (`kind`); cifra del encabezado cuenta (`at` por barra) | Crecimiento en el tiempo | 4.5 s |
| `price-table` | Planes que entran uno por uno; el recomendado crece con etiqueta (`at` por plan) | Mensualidades, paquetes (2–3 planes) | 4.5 s |
| `review-card` | Reseña: estrellas que se llenan y texto palabra por palabra (`stars_at`, `text_at`) | Citar a un cliente, la calificación del negocio | 4.5 s |
| `goal-bar` | Barra de meta con % que cuenta, "X de Y" y sello al 100 % | Cupo, inscripciones, avance a una meta | 3.5 s |
| `chat-thread` | Chat: burbujas una por una con "escribiendo…" antes de cada mensaje del cliente (`at` por mensaje) | Lo que preguntan por mensaje y la respuesta | 5.5 s |
| `qa-card` | Caja de preguntas de historias; la respuesta aparece y se escribe debajo (`question_at`, `answer_at`; la marca no la recolorea) | Contestar una duda frecuente | 4.8 s |
| `poll` | Encuesta: barras que se llenan contando el %, votos que cuentan y ganadora marcada (`at` por opción) | "Les pregunté y ganó…" | 4 s |
| `dm-window` | Lista de chats con formato de app: llega uno nuevo arriba, empuja la lista y sube el contador (`mode=whatsapp` / `iphone`; la marca no la recolorea; `at` por mensaje) | "Me llegan mensajes preguntando…" | 4 s |
| `emoji-burst` | Emojis que brotan a un costado y suben flotando; etiqueta opcional (`at` = ráfaga o lista) | Emoción, logro, remate, "reacciona si…" | 3.5 s |
| `step-list` | Pasos 1-2-3 que se revelan uno por uno; el actual se resalta y los anteriores quedan con palomita (`at` por paso) | Explicar un proceso en orden | 4.5 s |
| `checklist` | Casillas que se van palomeando con contador "2/4"; opcional tachar (`at` por renglón, `reveal`, `strike`) | Lo que hay que llevar o cumplir | 4.5 s |
| `myth-fact` | El mito se tacha renglón por renglón con sello ✕ y la realidad se despliega debajo (`strike_at`, `fact_at`) | Desmentir una creencia común | 4.8 s |
| `timeline` | Línea con hitos fechados que engrosa al avanzar; cada hito crece y su fecha pasa a negrita (`at` por hito) | Historia o plan en fechas | 4.5 s |
| `countdown` | Número grande de N a 1 con el nombre de cada puesto y marcadores; sin nombres, cuenta regresiva pura (`at` por puesto) | Top N, contar antes de revelar | 4.5 s |
| `book-slot` | Reserva: el cursor elige día y hora y da clic; el botón confirma lo elegido (`day_at`, `time_at`, `click_at`) | "Agenda tu clase", "aparta tu cita" | 4 s |
| `map-pin` | Plano genérico con pin que cae, ruta que se traza, nombre y dirección (`pin_at`, `label_at`, `seed`) | "Estamos en…", ubicación de la sede | 4.5 s |
| `schedule` | Horario: días y horas renglón por renglón, cerrados atenuados y uno resaltado con etiqueta (`at` por renglón) | Horario de atención o de clases | 4.5 s |
| `qr-code` | QR real generado en la plantilla que se arma y se escanea, con título y liga en texto (`data`, `ecc`) | Mandar a una liga: inscripción, menú | 4.5 s |
| `spots-left` | Lugares libres que bajan mientras se ocupan en la fila; etiqueta de urgencia al final (`from`, `left`, `total`) | "Quedan 3 lugares" (cupo real) | 4 s |

Los efectos de `before-after` a `goal-bar` son del bloque 1 (datos y resultados);
su hoja y hallazgos están en [bloques/bloque-1.md](bloques/bloque-1.md). De
`chat-thread` a `emoji-burst` son del bloque 2 (conversación):
[bloques/bloque-2.md](bloques/bloque-2.md). De `step-list` a `countdown` son del
bloque 3 (estructura del reel): [bloques/bloque-3.md](bloques/bloque-3.md). De
`book-slot` a `spots-left` son del bloque 4 (llamado a la acción):
[bloques/bloque-4.md](bloques/bloque-4.md). Los modos que transforman a la persona
(`mode=portrait`, `mode=ink`, `mode=paper`, `layer=back/front`, la foto en
semitono) y los comandos de `matte.py` que los acompañan son del bloque C:
[bloques/bloque-c.md](bloques/bloque-c.md). Los cambios que pidió la votación y `press-highlight`:
[bloques/votacion.md](bloques/votacion.md). De `kinetic-hook` a `title-card`, bloque B
(texto gigante): [bloques/bloque-b.md](bloques/bloque-b.md). `eyedropper` y
`helpers/look.py`, bloque D (trucos del video): [bloques/bloque-d.md](bloques/bloque-d.md).
De `icon-strike` a `video-card`, bloque E (oficio de editar):
[bloques/bloque-e.md](bloques/bloque-e.md).

Los parámetros de cada uno están en `effects/<id>/effect.json` (`params_doc` y
`defaults`). Los colores y la tipografía por defecto son de ejemplo: se cambian por
los de la marca antes de renderizar (regla de la skill: la paleta sale de la
conversación).

### Estilo por defecto: "Pino y lima" (tarjetas de los bloques 1–4)

`dm-window` y `qa-card` salieron de este estilo: imitan el formato de la app (sin
logos ni nombres de app) para que sea creíble, con colores propios `app_*`.

Desde el bloque A las tarjetas de datos, conversación, estructura y llamado a la
acción comparten un estilo propio ([bloques/bloque-a.md](bloques/bloque-a.md)):
verde pino profundo, blanco frío y un acento lima; serif de lectura para cifras y
títulos, grotesca clara para el texto.

| Rol | Param | Default | Uso |
| --- | --- | --- | --- |
| Fondo de la tarjeta | `card` | `rgba(23,48,42,0.96)` (pino `#17302A`) | Placa |
| Texto | `ink` | `#F2F3EF` (blanco frío, sin tinte cálido) | Texto; filetes y texto tenue salen de `ink` |
| Acento | `accent` | `#C9F05A` (lima) | Cifra principal, etiquetas, lo elegido, estrellas |
| Texto sobre acento | `label_ink` | `#17302A` | Botón, insignia, palomita sobre `accent` |
| Pistas | `track` | `rgba(242,243,239,0.16)` | Barras vacías, celdas |
| Sans | `font` | `"Schibsted Grotesk"` | Palabras clave, texto corrido, etiquetas |
| Serif de display | `font_display` | `"Newsreader"` | Cifras y números grandes |
| Serif itálica | `font_accent` | `"Newsreader"` (itálica) | Títulos, citas, notas |

Contraste: texto/placa 12.6:1, acento/placa 10.8:1, `label_ink`/acento 10.8:1.

Reglas del estilo: esquinas de 6 px, sombra corta (`0 4px 14px` al 16 %), sin marco
interior; filetes finos solo entre renglones; márgenes de 40–48 px; etiquetas en
caja de oración, sin mayúsculas espaciadas; numeración (1, 2, 3) solo donde hay
orden real. Cifras con eje óptico `opsz` 36 y serif chica con `opsz` 16.

**Fuentes, sin internet.** `effects/_editorial/fonts/` trae Newsreader (redonda e
itálica, ejes `opsz` y `wght`, Production Type) y Schibsted Grotesk (eje `wght`,
Schibsted), subconjunto latino (acentos y ñ), ambas con licencia SIL Open Font
License 1.1 (`OFL-*.txt` al lado; origen: paquetes `@fontsource-variable` 5.3.0).
Si la plantilla tiene `<!-- fx:editorial -->`, `effect.py` copia las fuentes a
`<slot>/fonts/` e inserta `effects/_editorial/editorial.css` (`@font-face` + clases
`.ed`, `.ed-kick`, `.ed-ttl`, `.ed-num`, `.ed-sm`, `.ed-key`). Las tres voces llegan
como variables CSS (`--fs`, `--fd`, `--fa`) y los colores como `--card`, `--ink`,
`--accent`, `--label`.

**Con marca.** La marca reemplaza colores y `font` (la sans); las dos serif se
quedan salvo que se pasen `font_display` / `font_accent`. Si un `decisiones.json`
viejo no trae `font_display`/`font_accent`, la plantilla usa Newsreader igual.

![catálogo](catalogo.png)

La hoja se regenera con `python effects/bloques/hoja.py catalogo` (todos los efectos
con sus valores por defecto sobre la figura sintética de `effects/bloques/figura.py`;
el fork es público: ninguna imagen de una persona real).

### Fuente de marca

```bash
python helpers/effect.py build counter-punch --slot <slot> \
    --font-file marca/Brand-Black.ttf --font-file marca/Brand-Regular.ttf
```

`--font-file` (repetible: una por peso) copia el archivo a `<slot>/fonts/` y lo
declara con `@font-face` bajo el nombre `--font-name` (por defecto `Brand`; el
peso sale del nombre del archivo: Bold, Black…). Si no pasas `--set font=...`, la
familia se pone primero en `font` del efecto. Para otros parámetros de
tipografía (`serif` en `press-front`) usa el nombre: `--set serif='"Brand", serif'`.

Después del render se borra la caché `<slot>/.hyperframes/`.

## Contrato de una plantilla

- `effect.json`: `id`, `name`, `summary`, `use_when`, `avoid_when`, `placement`,
  `default_duration`, `params_doc`, `defaults`.
- `index.html`: composición HyperFrames autónoma con fondo transparente y estos tokens,
  que `effect.py` sustituye:
  - `__W__`, `__H__`: tamaño de salida
  - `__DUR__`: duración en segundos
  - `__U__`: escala (`min(W,H)/1080`). Todas las medidas se escriben a 1080 y se multiplican por `U`, así el mismo efecto sirve en 1080×1920 y 1920×1080
  - `__FX_JSON__`: parámetros combinados (valores por defecto ← `--params` ← `--set`)
- Opcional: `mode_defaults` (`{"<modo>": {param: valor}}`) cambia solo lo que un
  modo necesita; `effect.py` combina defaults ← `mode_defaults[mode]` ← params
  dados, así que la marca y lo escrito a mano siempre ganan. `file_params`: params
  que pueden ser un archivo local (la foto de `press-front`); se copia a
  `<slot>/assets/`.
- La DOM se construye de forma síncrona a partir de `FX`. Nada aleatorio sin semilla
  (`mulberry32`).
- Los textos que cambian con el tiempo (contadores, reloj) se calculan desde
  `tl.time()` en el `onUpdate` del timeline, no en el `onUpdate` de cada tween. Así
  dan el valor correcto aunque el render salte entre cuadros en cualquier orden.
- No declarar variables globales que choquen con `window` (`top`, `name`, `status`,
  `parent`…): HyperFrames vuelve a ejecutar el script y falla.
- Salida en los últimos 0.3–0.4 s; entrada después de 0.1 s.

## Agregar un efecto

1. Copiar la carpeta del efecto más parecido.
2. Cambiar `effect.json` y la composición.
3. `python helpers/effect.py build <id> --slot <tmp> --quality draft` y revisar un
   cuadro encima de un fondo con
   `ffmpeg -i fondo.mp4 -c:v libvpx-vp9 -i render.webm -filter_complex overlay ...`
   (el `-c:v libvpx-vp9` antes del `-i` es obligatorio: el decodificador nativo de
   VP9 pierde el alfa).

## Crecer el repertorio por bloques

Los efectos nuevos se agregan en bloques de 5–6, cada uno en su propia rama y
probado sobre un reel real antes de empezar el siguiente. Hechos: 1 datos y
resultados, 2 conversación, 3 estructura del reel, 4 llamado a la acción (los cuatro
quedan como repertorio de tarjetas), A estilo propio "Pino y lima" (repinta esas tarjetas)
C transformar a la persona, la votación efecto por efecto, B texto gigante, D trucos
del video y E oficio de editar. Con eso quedan cubiertos los efectos de los dos videos
de referencia. Bloques nuevos: misma regla de cierre.

Al cerrar cada bloque:

1. `effects/bloques/bloque-N.md`: tabla del bloque, filas para la tabla de arriba,
   veredicto de cada efecto sobre el clip real y hallazgos. `bloque-N.png`: hoja
   con un cuadro de cada efecto **sobre fondo neutro**.
2. **Resultado visual en local, fuera del repo:** un PNG por efecto en su momento
   más completo sobre el clip real (`<id>.png`) y una hoja `hoja.png`, en
   `C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-N\`
   (carpeta ignorada por git). Este fork es público: ninguna imagen de la persona
   entra al repo.
3. Defaults según lo aprendido en reels reales: ancho útil ≤ 790 px a 1080 (a la
   derecha van los botones de la plataforma), franja de ~230 px arriba, abajo van
   los subtítulos; `at` opcional por elemento para sincronizar con palabras; ≥1.2 s
   con el efecto completo antes de salir; nombres de color `accent`, `ink`, `card`,
   `font` para que el tema de marca los llene.
4. Integrar a `efectos-talking-head` (tabla de arriba, `SKILL.md`), push al fork y
   en Creation-vids `npx tsx scripts/sync-efectos.ts --commit <sha>`.

`hyperframes lint` marca `nested_structure_needs_subcomposition` en varios efectos.
Solo afecta cómo se ven las capas en el editor de HyperFrames, no el render.

## Efectos que tocan a la persona (`helpers/matte.py`)

Pasar algo **detrás** de la cabeza, desenfocar solo el fondo, clonar a la
persona o mover la "cámara" necesita una máscara (mate) de la persona por
cuadro. `helpers/matte.py` la saca y produce capas que `render.py` monta como
overlays normales, sin cambios en el render.

**Mate.** Por defecto MediaPipe Image Segmenter con el modelo *selfie
multiclass* (separa pelo, cara, piel, ropa y fondo): sirve para la persona
entera y para la cabeza sola (`--part head`). El modelo (16 MB) se baja una vez
de `storage.googleapis.com/mediapipe-models` a `~/.cache/video-use/models` (o
`$VIDEO_USE_CACHE`), nunca al repo. El borde se ajusta con un filtro guiado y
se estabiliza entre cuadros (lo quieto se asienta, lo que se mueve sigue al
instante, sin estela). ~0.2 s por cuadro a 1080×1920 en CPU. Si `mediapipe` no
está instalado usa OpenCV (Haar + GrabCut): funciona sin dependencias pero se
cuela pared junto a los hombros y se pierde en giros de perfil. `--matte`
acepta un video mate externo de la misma ventana y manda sobre ambos.

Instalación: `pip install mediapipe` (o `pip install -e ".[matte]"`). MediaPipe
trae `opencv-contrib-python`, que es el `cv2` que usan `matte.py` y `look.py`
(con `ximgproc` para el filtro guiado). No instalar además `opencv-python` ni
`opencv-python-headless`: comparten la carpeta `cv2` y el último que se
instala pisa al otro. Si ya conviven, `pip uninstall opencv-python-headless
opencv-python` y luego `pip install --force-reinstall --no-deps
opencv-contrib-python==<la misma versión>` para reponer los archivos.

| comando | qué produce | cómo entra al EDL |
| --- | --- | --- |
| `matte` | video gris (blanco = persona; `--part head` = pelo + cara) | insumo, o para revisar |
| `cutout` | la persona sola, WebM con alfa | **después** de un efecto: el efecto queda detrás de la cabeza (`letter-dive` o cualquier otro) |
| `rack-focus` | clip opaco: el fondo se desenfoca y oscurece, la persona sigue nítida; vuelve a foco al final | overlay de la ventana; lo que va "en foco" encima |
| `clone-row` | WebM con alfa: copias más chicas y retrasadas a los lados, con las cabezas en fila; la real encima | overlay de la ventana |
| `dolly-zoom` | clip opaco: el fondo se acerca (o aleja con `--zoom <1`) alrededor de la cara mientras la persona queda del mismo tamaño | overlay de la ventana |
| `head-stack` | WebM con alfa: copias de la cabeza brotan una sobre otra encima de la real (tótem) | overlay de la ventana |
| `layer-explode` | clip opaco: fondo, persona y un gráfico (`--overlay render.webm`) se separan en planos 3D, giran y vuelven a juntarse | overlay de la ventana (el gráfico ya va dentro) |
| `engrave` | clip opaco: billete a pantalla completa, la persona grabada en un óvalo, en vivo | **antes** de `banknote mode=portrait` (misma ventana) |
| `ink-frame` | clip opaco: en el golpe la persona pasa a dibujo de tinta con líneas de velocidad, se queda y corta | **antes** de `impact-frame mode=ink` (`hit_at` = `--at`) |
| `paper-bg` | clip opaco: el fondo se vuelve papel (entra con borde rasgado), la persona queda recortada con sombra | **antes** de `sketch-words mode=paper` |
| `halftone` | PNG con alfa: un cuadro de la persona en semitono | `press-front --set photo=<png>` |

Flujo (las capas salen de `base.mp4`, así los tiempos coinciden con `start_in_output`):

```bash
python helpers/render.py edit/edl.json -o edit/final.mp4   # deja edit/base.mp4 (sin overlays)
python helpers/effect.py build letter-dive --slot edit/animations/slot_3 --duration 3.5 --set text=ENERO
python helpers/matte.py cutout edit/base.mp4 --start 12.4 --duration 3.5 -o edit/animations/slot_3/person.webm
```

```json
{"file": "edit/animations/slot_3/render.webm", "start_in_output": 12.4, "duration": 3.5},
{"file": "edit/animations/slot_3/person.webm", "start_in_output": 12.4, "duration": 3.5}
```

Bloque C (la persona se transforma): la capa de `matte.py` va primero y el efecto
con su modo encima, con la misma ventana. Los colores de las capas se pasan con
los mismos nombres que el efecto (`--paper`, `--ink`) para
que la marca llene las dos igual:

```bash
python helpers/matte.py engrave edit/base.mp4 --start 20 --duration 4 -o edit/animations/slot_5/note.mp4
python helpers/effect.py build banknote --slot edit/animations/slot_5 --duration 4     --set mode=portrait --set value=1250 --set count=4 --set label="por alumno al mes"
python helpers/effect.py build orbit-ring --slot edit/animations/slot_6a --set layer=back
python helpers/matte.py cutout edit/base.mp4 --start 30 --duration 4 -o edit/animations/slot_6a/person.webm
python helpers/effect.py build orbit-ring --slot edit/animations/slot_6b --set layer=front
```

En el EDL: `note.mp4` y luego `render.webm` del slot 5; para la órbita, `slot_6a/render.webm`,
`slot_6a/person.webm` y `slot_6b/render.webm`, en ese orden.

Si cambian los cortes, cambia `base.mp4`: hay que regenerar las capas. Usa el
`base` del mismo modo de render (`--preview` hace `base_preview.mp4` a otra
resolución).

**Límites (probado en un primer plano de persona hablando, 1080×1920):**

- `dolly-zoom` y `layer-explode` necesitan el fondo detrás de la persona: se
  arma un "plato limpio" con los cuadros de la ventana (cámara fija) y lo que la
  persona nunca destapa se rellena y difumina. Con zoom fuerte o mucha
  separación se ve esa mancha suave junto a la cabeza; con los valores por
  defecto se lee como fondo desenfocado. Cámara en mano: el plato sale corrido.
- `clone-row` y `head-stack` lucen mejor en plano medio; en primer plano las
  copias quedan medio tapadas o se salen por arriba del cuadro.
- Pelo muy suelto, manos delante de la cara y fondos del mismo tono que la ropa
  siguen siendo los casos difíciles del mate.

## Efectos que procesan el video (`helpers/look.py`)

No van encima: cambian el cuadro. Producen un clip opaco de la ventana que
`render.py` monta como overlay, igual que las capas de `matte.py` (se sacan de
`base.mp4`; si cambian los cortes hay que regenerarlos).

| comando | qué hace | duración típica |
| --- | --- | --- |
| `grade-slider` | una cortina con perilla va y viene: un lado con color, otro original; termina en original (`--keep`: en color) | 3.5 s |
| `film` | el video pasa a look de película (tono, halo, viñeta, grano) y regresa (`--release 0`: se queda) | 3 s |
| `palette` | escribe `colors.json` para `eyedropper` y el clip que cambia de color cuando la paleta está completa (`--at`) | 4 s |
| `feed` | transición: el plano se desliza hacia arriba como en el feed, con barrido; pon la ventana a caballo de un corte (`--cut`) | 0.5 s |
| `thumbs` | tiras de cuadros del video + `thumbs.json` para `storyboard-deck`, `playing-grid` y `video-card` (no es un clip) | — |

`--look film|warm|cool|bw` elige el color; `--grain 0` quita el grano.

```bash
python helpers/look.py film edit/base.mp4 --start 20 --duration 3 -o edit/animations/slot_2/film.mp4
python helpers/look.py feed edit/base.mp4 --start 12.15 --duration 0.5 -o edit/animations/slot_4/feed.mp4
python helpers/look.py palette edit/base.mp4 --start 30 --duration 4 -o edit/animations/slot_3/grade.mp4
python helpers/effect.py build eyedropper --slot edit/animations/slot_3 --duration 4     --params edit/animations/slot_3/colors.json
```

En el EDL, para `eyedropper`: primero `grade.mp4` y encima `render.webm`, con la misma ventana.

Miniaturas del propio video (llevan a la persona: quedan en la carpeta de la edición, nunca en el repo):

```bash
python helpers/look.py thumbs edit/base.mp4 -o edit/animations/slot_7/thumbs --count 5
python helpers/effect.py build storyboard-deck --slot edit/animations/slot_7 --params edit/animations/slot_7/thumbs/thumbs.json
```

Para poner rótulos, agrega `"caption"` a cada elemento de `clips` en `thumbs.json`.
