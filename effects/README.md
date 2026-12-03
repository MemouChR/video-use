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
| `voice-note` | Nota de voz que se reproduce | "Me llegó este audio" | 4 s |
| `sketch-words` | Frase palabra por palabra + círculo/subrayado a mano | Frase gancho | 3.5 s |
| `live-cursor` | Cursor viaja a un botón y da clic | "Solo das clic aquí" | 3.5 s |
| `code-panel` | Editor con código que se escribe | Prompt, script, automatización | 4.5 s |
| `notif-stack` | Notificaciones de celular en cascada | Ventas, inscripciones, leads | 4 s |
| `impact-frame` | Destello + líneas de velocidad + palabra que golpea | Remate fuerte (1–2 por video) | 1.6 s |
| `paper-tear` | Tira de papel rasgado entra de lado | Título de sección, "error #1" | 3 s |
| `day-dial` | Carátula con arco de avance y número | Progreso hacia una meta | 3.5 s |
| `orbit-ring` | Etiquetas giran en elipse alrededor de la cabeza | Enumerar herramientas o servicios | 4 s |
| `predict-keys` | Barra de búsqueda: se escribe, aparece la predicción, se pulsa Tab | "Lo que todos buscan", el dolor dicho como búsqueda | 4 s |
| `banknote` | Billetes genéricos caen y se apilan mientras cuenta el total | Dinero que entra o que se pierde | 3.5 s |
| `blade-slice` | Destello diagonal parte la frase; en el hueco entra la nueva | Romper un mito, antes → después | 3.2 s |
| `blow-away` | La frase se deshace en partículas con el viento; queda otra | Una excusa o miedo que se va | 3.5 s |
| `press-front` | Primera plana entra girando con titular y foto | Un logro contado como noticia (inserto, tapa a la persona) | 3.5 s |
| `letter-dive` | Palabra gigante cae letra por letra a la altura de la frente | Una palabra clave **detrás de la cabeza** (con `matte.py cutout`) | 3.5 s |

Los parámetros de cada uno están en `effects/<id>/effect.json` (`params_doc` y
`defaults`). Los colores y la tipografía por defecto son de ejemplo: se cambian por
los de la marca antes de renderizar (regla de la skill: la paleta sale de la
conversación).

![catálogo](catalogo.png)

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

`hyperframes lint` marca `nested_structure_needs_subcomposition` en varios efectos.
Solo afecta cómo se ven las capas en el editor de HyperFrames, no el render.

## Efectos que tocan a la persona (`helpers/matte.py`, prototipo)

Pasar algo **detrás** de la cabeza, desenfocar solo el fondo o clonar a la
persona necesita una máscara (mate) de la persona por cuadro. `helpers/matte.py`
la saca con OpenCV (detector de cara Haar + GrabCut guiado por la cara y por el
cuadro anterior), sin modelos ni dependencias nuevas, y produce capas que
`render.py` monta como overlays normales, sin cambios en el render:

| comando | qué produce | cómo entra al EDL |
| --- | --- | --- |
| `matte` | video gris (blanco = persona) de una ventana | insumo de los demás (calcúlalo una vez) |
| `cutout` | la persona sola, WebM con alfa | **después** de un efecto: el efecto queda detrás de la cabeza (`letter-dive`, o cualquier otro) |
| `rack-focus` | clip opaco: el fondo se desenfoca (y oscurece) mientras la persona sigue nítida; vuelve a foco al final | overlay de la ventana; los efectos que van "en foco" encima |
| `clone-row` | WebM con alfa: copias más chicas y retrasadas de la persona salen a los lados, la real encima | overlay de la ventana |

Flujo (las capas salen de `base.mp4`, así los tiempos coinciden con `start_in_output`):

```bash
python helpers/render.py edit/edl.json -o edit/final.mp4   # deja edit/base.mp4 (sin overlays)
python helpers/matte.py matte  edit/base.mp4 --start 12.4 --duration 3.5 -o edit/animations/slot_3/matte.mp4
python helpers/effect.py build letter-dive --slot edit/animations/slot_3 --duration 3.5 --set text=ENERO
python helpers/matte.py cutout edit/base.mp4 --start 12.4 --duration 3.5 \
    --matte edit/animations/slot_3/matte.mp4 -o edit/animations/slot_3/person.webm
```

```json
{"file": "edit/animations/slot_3/render.webm", "start_in_output": 12.4, "duration": 3.5},
{"file": "edit/animations/slot_3/person.webm", "start_in_output": 12.4, "duration": 3.5}
```

Si cambian los cortes, cambia `base.mp4`: hay que regenerar las capas. Usa el
`base` del mismo modo de render (`--preview` hace `base_preview.mp4` a otra
resolución).

**Límites del mate de OpenCV (probado en un primer plano de persona hablando,
1080×1920):** pelo con halo suave del fondo, objetos de color parecido a la ropa
que se cuelan junto a los hombros, y en giros de perfil el detector de cara se
pierde uno o dos cuadros. Para texto detrás de la cabeza y desenfoque de fondo
se ve bien a velocidad normal; para recortes limpios (pelo suelto, manos
delante, fondos del mismo color) haz el mate con un modelo de segmentación —
MediaPipe Selfie Segmentation, `rembg`, RobustVideoMatting o el "quitar fondo" de
un editor — y pásalo con `--matte`: todos los comandos aceptan un video mate
externo de la misma ventana. Instalar esos paquetes no se hizo aquí (quedó
pendiente de aprobación). `clone-row` luce mejor en plano medio: en primer plano
las copias quedan medio tapadas por la persona.

**Aún no construidos** (necesitan más que un mate):

- `dolly-zoom` — el fondo debe crecer mientras la persona queda igual. Escalar el
  cuadro completo agranda también a la persona y deja su silueta "fantasma"
  detrás; hace falta rellenar el fondo donde está la persona (inpainting por
  cuadro o una toma del fondo vacío) y un mate limpio.
- `head-stack` (cabezas apiladas) — necesita recortar solo la cabeza, con
  cuello limpio, y seguirla; GrabCut no separa cabeza de torso con calidad.
- `layer-explode` (fondo, persona y gráficos se separan en 3D) — necesita
  mate limpio y relleno del fondo, igual que `dolly-zoom`; la parte 3D sí sale
  en HyperFrames.
