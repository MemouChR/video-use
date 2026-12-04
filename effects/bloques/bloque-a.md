# Bloque A — estilo propio de las tarjetas ("Pino y lima")

Las 20 tarjetas de los bloques 1–4 se veían "de app": placa blanca o negra con
esquinas de 32 px, sombra grande, acento violeta o amarillo y una sola sans en
negritas. Este bloque no agrega efectos: las repinta con un estilo propio, que ahora
es el de fábrica. Nombres, comportamiento y tiempos de todos los params existentes
quedan igual; un `decisiones.json` viejo sigue funcionando.

![antes vs después](bloque-a.png)

## Cómo se llegó al estilo

1. **Primera pasada, descartada.** Placa musgo casi negra, texto crema, acento
   terracota, Bodoni Moda + Archivo, marco interior, antetítulos en mayúsculas
   espaciadas y números 01/02/03. Se veía igual de genérica: es la combinación que
   sale por reflejo de un modelo cuando se le pide "no SaaS, editorial". La skill
   *impeccable* la describe tal cual: el fondo crema/papel, el antetítulo espaciado en
   cada bloque y la numeración por costumbre son señales de IA, y "no SaaS ⇒
   editorial-tipográfico" es el reflejo de segundo orden.
2. **Dos direcciones de composición** (consulta a Codex con *impeccable* y
   *gpt-taste*): piezas que encajan, y silueta escalonada. No convencieron; se decidió
   partir de lo básico, fuente y color, antes de tocar forma y movimiento.
3. **Cuatro combinaciones OFL** comparadas sobre fondo neutro y sobre un reel real:
   pino y lima, cobalto, vino y mostaza, concreto y señal. Se buscó "frescura y
   madurez" sin caer en los pares de listicle (Playfair + Source Sans, Montserrat +
   Lora) ni en los que ya van a cliché (Inter, Instrument Serif). Se eligió **pino y
   lima**.

## El estilo

**Paleta** (valores propios; la marca los reemplaza con `paramsDeMarca`):

| Param | Antes (la mayoría) | Ahora | |
| --- | --- | --- | --- |
| `card` | `rgba(250,250,252,0.97)` | `rgba(23,48,42,0.96)` | pino `#17302A` |
| `ink` | `#111111` | `#F2F3EF` | blanco frío, sin tinte cálido |
| `accent` | `#4F46E5` | `#C9F05A` | lima |
| `label_ink` | `#FFFFFF` | `#17302A` | texto sobre lima |
| `track` | `rgba(17,17,17,0.10)` | `rgba(242,243,239,0.16)` | pistas, celdas |
| `star` (review-card) | `#FFB800` | `#C9F05A` | |
| `font` | `Inter` | `"Schibsted Grotesk"` | |

Contraste: texto/placa 12.6:1, lima/placa 10.8:1, `label_ink`/lima 10.8:1.

**Tres voces tipográficas:**

| Voz | Param | Fuente | Dónde |
| --- | --- | --- | --- |
| Serif de display | `font_display` (nuevo) | Newsreader (`opsz` 36) | cifras: 38, +167 %, $799, 72 %, 4/4, el número del top, lugares libres, fechas |
| Serif itálica | `font_accent` (nuevo) | Newsreader Italic | títulos, la pregunta, el mito, la reseña, notas |
| Sans | `font` | Schibsted Grotesk | palabras clave, la realidad, texto corrido, etiquetas |

Newsreader es una serif de lectura (Production Type, pensada para noticias en
pantalla): tiene voz de quien escribe y enseña, no de revista de moda. Schibsted
Grotesk es una grotesca de diario, más humana que una sans de interfaz.

**Composición:** esquinas de 6 px, sombra corta (`0 4px 14px` al 16 %), sin marco
interior, filetes finos solo entre renglones, márgenes de 40–48 px. Etiquetas en caja
de oración, en lima o tenue, sin mayúsculas espaciadas. En `step-list` los pasos van
1, 2, 3 (hay orden real), sin cero a la izquierda.

## Fuentes y licencias

`effects/_editorial/fonts/` (subconjunto latino: acentos, ñ, ¿¡):

| Archivo | Familia | Licencia | Origen |
| --- | --- | --- | --- |
| `newsreader-latin-standard-normal.woff2` | Newsreader (variable `opsz` 6–72, `wght` 200–800) | SIL OFL 1.1 — `OFL-Newsreader.txt` | `@fontsource-variable/newsreader` 5.3.0 (productiontype/Newsreader) |
| `newsreader-latin-standard-italic.woff2` | Newsreader Italic | SIL OFL 1.1 | mismo paquete |
| `schibsted-grotesk-latin-wght-normal.woff2` | Schibsted Grotesk (variable `wght` 400–900) | SIL OFL 1.1 — `OFL-SchibstedGrotesk.txt` | `@fontsource-variable/schibsted-grotesk` 5.3.0 (schibsted/schibsted-grotesk) |

La OFL permite incluirlas y redistribuirlas con su licencia al lado.

**Cómo llegan al render.** Las plantillas tienen `<!-- fx:editorial -->` en el
`<head>`; `effect.py build` lo cambia por `effects/_editorial/editorial.css`
(`@font-face` + clases `.ed`, `.ed-kick`, `.ed-ttl`, `.ed-num`, `.ed-sm`, `.ed-key`)
y copia las fuentes a `<slot>/fonts/`. Nada sale a internet salvo GSAP, igual que
antes. `--font-file` (marca) sigue funcionando: se declara después y queda primero
en `font`.

**Eje óptico.** En la primera pasada, Bodoni de titular perdía los trazos finos en
video ("4/4" se leía "1/1"). Newsreader tiene menos contraste; las cifras van con
`opsz` 36 y la serif chica (< 48 px: horas, valores de barras) con `opsz` 16.

## Params nuevos

| Param | Default | Si no viene |
| --- | --- | --- |
| `font_display` | `"Newsreader", Georgia, serif` | la plantilla usa el mismo valor |
| `font_accent` | `"Newsreader", Georgia, serif` (se usa en itálica) | ídem |

En Creation-vids `paramsDeMarca` no los llena: la marca cambia colores y la sans
(`font`, con el archivo de fuente del tema); las serif se quedan. Para usar la serif
del tema se escriben a mano en `params` de la decisión (y hay que pasar su archivo de
fuente). Prueba en `scripts/efectos.test.ts` ("bloque A"): las 20 tarjetas tienen el
marcador y las dos serif; las fuentes y sus licencias están en vendor; con marca
clara (`archive-technical`) y oscura (`ag`) `paramsDeMarca` no toca las serif y el
contraste es ≥ 4.5 texto/placa y ≥ 3 texto/acento.

## Prueba sobre un reel real

Tramo de 6 s de `reel-6390-final.mp4` (Creation-vids, 1080×1920, subtítulos ya
quemados; el original no se tocó). Cada efecto renderizado con
`effect.py build <id> --quality draft` con sus defaults, compuesto con
`ffmpeg -i clip.mp4 -c:v libvpx-vp9 -i render.webm -filter_complex overlay` y
revisado 0.7 s antes del final sobre el clip y sobre fondo neutro. En este clip las
cejas están en ~y 930 y los ojos en ~y 990. Los cuadros con la persona quedaron fuera
del repo (`output/efectos-bloques/bloque-a/` de Creation-vids: `<id>.png`,
`hoja.png`, `combinaciones.png`).

"Termina en" es el borde inferior de la placa (sin sombra). Todas siguen en
x 86–876 (790 px).

| id | Termina en | Veredicto |
| --- | --- | --- |
| `before-after` | y 652 | Bien. "38" en Newsreader a 150 px; tachado del "12" en lima |
| `growth-chart` | y 743 | Bien. Última barra en lima con su valor; meses en caja de oración |
| `price-table` | y 690 | Bien. Plan elegido con borde e insignia lima ("Más elegido"); los otros al 78 % |
| `review-card` | y 608 | Bien. Reseña en itálica, estrellas lima |
| `goal-bar` | y 523 | Bien |
| `chat-thread` | y 801 | Bien, la más alta. Burbujas de la persona en lima con texto pino |
| `qa-card` | y 636 | Bien |
| `poll` | y 654 | Bien |
| `dm-window` | y 660 | Bien |
| `emoji-burst` | y 850 (emojis, a un lado) | Bien. Solo cambia la etiqueta; los emojis suben por la columna izquierda como antes |
| `step-list` | y 632 | Bien. Pasos 1, 2, 3; el actual en lima con barra |
| `checklist` | y 666 | Bien. "4/4" se lee bien |
| `myth-fact` | y 697 | Bien. Mito tachado en itálica; realidad en sans |
| `timeline` | y 554 | Bien |
| `countdown` | y 668 | Bien |
| `book-slot` | y 689 | Bien. Día y hora elegidos en lima |
| `map-pin` | y 726 | Bien. Pin y ruta en lima |
| `schedule` | y 637 | Bien |
| `qr-code` | y 567 | Bien. La placa del QR sigue clara con módulos oscuros |
| `spots-left` | y 710 | Bien. Butacas libres en lima |

`hyperframes lint` (0.10.10): 0 errores en las 20. Avisos: el conocido
`nested_structure_needs_subcomposition` y, en `before-after`,
`gsap_callback_dom_measurement`, que ya salía antes del cambio.

**Con marca.** La primera pasada se probó con `archive-technical` (clara) y `ag`
(oscura) en `step-list`, `before-after`, `chat-thread` y `spots-left`: se leían en los
dos. El cambio a pino y lima solo toca defaults, fuentes y etiquetas: el mapeo de
marca es el mismo y la prueba de contraste de `paramsDeMarca` sigue pasando.

## Hallazgos

- **Ningún texto se cortó** con los textos de ejemplo. Las etiquetas en caja de
  oración son 30 % más grandes que las mayúsculas espaciadas y caben igual.
- **Las tarjetas no crecieron**: la más alta termina en y 801, lejos de las cejas
  (~y 930).
- **No hay colores nuevos**: filetes y texto tenue salen de `ink` con `color-mix`.
- En `bloque-a.png` el ANTES de 13 efectos sale de las hojas `bloque-2/3/4.png`
  (fondo degradado); los otros 7 se renderizaron desde el commit anterior al bloque
  (fondo gris).

## Pendiente

- Decidir si `font_accent` toma la serif del tema cuando la tiene (fraunces,
  playfair). Hoy hay que escribirla en `params` y pasar su archivo.
- Probar en un reel completo vía `decisiones.json`.
- Forma y movimiento propios (más allá de color y fuente) quedan para cuando se
  retomen las tarjetas.
- Los efectos que no son tarjeta (impact-frame, blow-away, banknote…) siguen en su
  estilo anterior.
