# Bloque A — estilo editorial

Las 20 tarjetas de los bloques 1–4 se veían "de app": placa blanca o negra con
esquinas de 32 px, sombra grande, acento violeta o amarillo y una sola sans en
negritas. Este bloque no agrega efectos: las repinta con un estilo de revista
propio, que ahora es el de fábrica. Nombres, comportamiento y tiempos de todos los
params existentes quedan igual; un `decisiones.json` viejo sigue funcionando.

![antes vs después](bloque-a.png)

## El estilo

**Paleta** (valores propios; la marca los reemplaza con `paramsDeMarca`):

| Param | Antes (la mayoría) | Ahora | |
| --- | --- | --- | --- |
| `card` | `rgba(250,250,252,0.97)` | `rgba(28,31,26,0.95)` | tinta musgo, bajo brillo |
| `ink` | `#111111` | `#F0E7D4` | papel/crema |
| `accent` | `#4F46E5` | `#D9773F` | terracota |
| `label_ink` | `#FFFFFF` | `#1C1F1A` | texto sobre terracota |
| `track` | `rgba(17,17,17,0.10)` | `rgba(240,231,212,0.16)` | pistas, celdas |
| `star` (review-card) | `#FFB800` | `#E3A83E` | oro más cálido |
| `font` | `Inter` | `"Archivo"` | |

**Tres voces tipográficas:**

| Voz | Param | Fuente | Dónde |
| --- | --- | --- | --- |
| Serif de display | `font_display` (nuevo) | Bodoni Moda | cifras: 38, +167 %, $799, 72 %, 4/4, el número del top, lugares libres, fechas |
| Serif itálica | `font_accent` (nuevo) | Bodoni Moda Italic | títulos, la pregunta, el mito, la reseña, notas y horas |
| Sans negra | `font` | Archivo (eje de ancho) | palabras clave, la realidad, texto corrido, antetítulos espaciados |

**Composición:** esquinas de 2–4 px, sombra mínima (`0 6px 22px` al 18 %), filete
interior de 1.5 px a 12 px del borde (marco de revista) donde la tarjeta es una sola
placa, filetes de 1.5 px entre renglones y bajo el título, márgenes de 40–48 px,
antetítulos en mayúsculas con 0.2 em de espaciado, píldoras cambiadas por
rectángulos o por texto subrayado. Chats, bandeja de mensajes y mapa no llevan el
marco interior (su contenido llega al borde).

## Fuentes y licencias

`effects/_editorial/fonts/` (≈190 KB en total, subconjunto latino: acentos, ñ, ¿¡):

| Archivo | Familia | Licencia | Origen |
| --- | --- | --- | --- |
| `bodoni-moda-latin-standard-normal.woff2` | Bodoni Moda (variable `opsz`, `wght`) | SIL OFL 1.1 — `OFL-BodoniModa.txt` | `@fontsource-variable/bodoni-moda` 5.3.0 (indestructible-type/Bodoni) |
| `bodoni-moda-latin-standard-italic.woff2` | Bodoni Moda Italic | SIL OFL 1.1 | mismo paquete |
| `archivo-latin-standard-normal.woff2` | Archivo (variable `wdth`, `wght`) | SIL OFL 1.1 — `OFL-Archivo.txt` | `@fontsource-variable/archivo` 5.3.0 (Omnibus-Type/Archivo) |

Las tres ya estaban instaladas en Creation-vids (`node_modules`); no se bajó nada.
La OFL permite incluirlas y redistribuirlas con su licencia al lado.

**Cómo llegan al render.** Las plantillas tienen `<!-- fx:editorial -->` en el
`<head>`; `effect.py build` lo cambia por `effects/_editorial/editorial.css`
(`@font-face` + clases `.ed`, `.ed-kick`, `.ed-ttl`, `.ed-num`, `.ed-sm`, `.ed-key`)
y copia las fuentes a `<slot>/fonts/`. Nada sale a internet salvo GSAP, igual que
antes. `--font-file` (marca) sigue funcionando: se declara después y queda primero
en `font`.

**Hallazgo: el eje óptico.** Bodoni de titular (`opsz` 96) tiene trazos finos de
1 px: en video el "4" de "4/4" se leía "1/1" y el "+" de "+167 %" desaparecía. Las
cifras van con `font-variation-settings: "opsz" 11` (trazos de texto, más
gruesos), que se sigue viendo Bodoni y aguanta la compresión.

## Params nuevos

| Param | Default | Si no viene |
| --- | --- | --- |
| `font_display` | `"Bodoni Moda", Didot, Georgia, serif` | la plantilla usa el mismo valor |
| `font_accent` | `"Bodoni Moda", Didot, Georgia, serif` (se usa en itálica) | ídem |

En Creation-vids `paramsDeMarca` no los llena: la marca cambia colores y la sans
(`font`, con el archivo de fuente del tema); las serif se quedan como voz editorial.
Para usar la serif del tema se escriben a mano en `params` de la decisión (y hay que
pasar su archivo de fuente). Prueba nueva en `scripts/efectos.test.ts`
("bloque A"): las 20 tarjetas tienen el marcador y las dos serif; las fuentes y sus
licencias están en vendor; con marca clara (`archive-technical`) y oscura (`ag`)
`paramsDeMarca` no toca las serif y el contraste es ≥ 4.5 texto/placa y ≥ 3
texto/acento.

## Prueba sobre un reel real

Tramo de 6 s de `reel-6390-final.mp4` (Creation-vids, 1080×1920, subtítulos ya
quemados; el original no se tocó). Cada efecto renderizado con
`effect.py build <id> --quality draft` con sus defaults, compuesto con
`ffmpeg -i clip.mp4 -c:v libvpx-vp9 -i render.webm -filter_complex overlay` y
revisado en su momento más completo (0.7 s antes del final) sobre el clip y sobre
fondo neutro. En este clip las cejas están en ~y 930 y los ojos en ~y 990. Los
cuadros con la persona quedaron fuera del repo:
`C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-a\`
(`<id>.png`, `hoja.png` y `marca-<tema>-<id>.png`).

"Termina en" incluye la sombra. Todas siguen en x 87–877 (790 px).

| id | Termina en | Veredicto |
| --- | --- | --- |
| `before-after` | y 656 | Bien. Cifras en Bodoni a 150 px; el hueco entre columnas pasó de 26 a 96 px para que la flecha no toque el "38" |
| `growth-chart` | y 750 | Bien, la más alta (título en itálica + cifra de 112 px). Barras y línea (`kind=line`) probadas |
| `price-table` | y 714 | Bien. Los planes no elegidos quedan al 78 %: dejan ver el video, como antes |
| `review-card` | y 633 | Bien. La reseña pasa a itálica (cita de revista), hasta 4 renglones; el texto de ejemplo ocupa 3 |
| `goal-bar` | y 556 | Bien. Barra de 16 px recta, sin brillo |
| `chat-thread` | y 731 | Bien. Burbujas de esquina recta; las de la persona en `accent` con `label_ink` |
| `qa-card` | y 651 | Bien |
| `poll` | y 732 | Bien |
| `dm-window` | y 673 | Bien. Sin marco interior (las filas van de borde a borde) |
| `emoji-burst` | y 858 (emojis, a un lado) | Bien. Solo cambia la etiqueta: placa recta con itálica. Los emojis suben por la columna izquierda como antes |
| `step-list` | y 645 | Bien. Números "01 02 03" en Bodoni; el actual en `accent` con barra de 5 px |
| `checklist` | y 681 | Bien. El contador "4/4" se leía "1/1" con el eje óptico de titular: corregido con `opsz` 11 |
| `myth-fact` | y 695 | Bien. Mito en itálica tachado con línea de 3 px; realidad en sans negra |
| `timeline` | y 568 | Bien |
| `countdown` | y 682 | Bien. Número de 210 px |
| `book-slot` | y 704 | Bien. Cursor igual que antes |
| `map-pin` | y 734 | Bien. Calles más finas (7/16 px); mismo plano con la misma semilla |
| `schedule` | y 698 | Bien |
| `qr-code` | y 582 | Bien. La placa del QR sigue clara con módulos oscuros aunque la tarjeta sea oscura |
| `spots-left` | y 731 | Bien. Butacas cuadradas |

**Marca clara y oscura** (`paramsDeMarca` de Creation-vids + `--font-file` con la
sans del tema): `step-list`, `before-after`, `chat-thread` y `spots-left` con
`archive-technical` (placa crema `#f2ead6`, tinta `#27241f`, acento petróleo,
Archivo) y con `ag` (placa `#13211F`, texto blanco, acento menta `#2EF2B0`,
Bricolage Grotesque). Se leen en los dos; ningún texto se corta con la sans de
marca; los filetes salen del `ink` de cada marca y se ven en ambas.

`hyperframes lint` (0.10.10): 0 errores en las 20. Avisos: el conocido
`nested_structure_needs_subcomposition` y, en `before-after`,
`gsap_callback_dom_measurement`, que ya salía antes del cambio.

## Hallazgos

- **El cambio de fuente no cortó texto** en ningún efecto con los textos de ejemplo.
  Bodoni itálica es más angosta que la sans de antes; Archivo con `font-stretch`
  88–112 % queda parecida a Inter.
- **Bodoni necesita el eje óptico bajo en video** (ver arriba). Las cifras chicas
  (valores de barras, horas, porcentajes) usan `.ed-sm` (`opsz` 11, peso 700).
- **Las tarjetas crecieron poco** (márgenes de 40–48 px, títulos de 46–50 px): la
  más alta termina en y 750, lejos de las cejas (~y 930).
- **No hay colores nuevos**: filetes y textos tenues salen de `ink` con `color-mix`,
  así que el mapeo de marca no cambió.
- En `bloque-a.png` el ANTES de 13 efectos sale de las hojas `bloque-2/3/4.png`
  (fondo degradado); los otros 7 se renderizaron desde el commit anterior (fondo gris).

## Pendiente

- Decidir si `font_accent` toma la serif del tema cuando la tiene (fraunces en
  `cinematic-dark`, `cosmic-editorial`, `cutout-poster`; playfair en
  `editorial-brutalist`). Hoy hay que escribirla en `params` y pasar su archivo.
- Probar en un reel completo vía `decisiones.json`.
- Los efectos que no son tarjeta (impact-frame, blow-away, banknote…) siguen en su
  estilo anterior: les toca en el bloque C.
