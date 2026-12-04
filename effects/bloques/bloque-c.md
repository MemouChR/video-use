# Bloque C — transformar a la persona

En los dos TikTok de referencia el efecto cambia a la **persona**: la cara grabada
en un billete, la persona en tinta de cómic, hecha de código, deshecha en polvo, el
fondo que pasa a papel. Las versiones del catálogo ponían una tarjeta encima. Este
bloque agrega lo que faltaba sin romper nada: un `decisiones.json` viejo produce lo
mismo que antes.

![bloque C sobre una figura sintética](bloque-c.png)

La hoja usa un maniquí dibujado por código (`effects/bloques/figura.py`: cabeza,
cuello y hombros sombreados, con su mate exacto), no una persona real: el fork es
público. Los cuadros sobre un reel real quedaron fuera del repo.

## Qué hace cada uno

| Efecto | Cómo se pide | Qué pasa en pantalla |
| --- | --- | --- |
| Code body | `matte.py code-body` (nuevo) | La persona (o solo la cabeza, `--part head`) se vuelve caracteres de pseudocódigo que se escriben renglón por renglón, de la frente hacia abajo. Cada carácter brilla como la cara debajo de él, y un mosaico tenue de los mismos tonos va detrás: la cara se reconoce. El fondo no se toca. Al final el código se disuelve y vuelve la persona. |
| Blow away (persona) | `matte.py blow-away` (nuevo) | La persona se deshace en partículas desde el lado a favor del viento; el polvo vuela, sube y se apaga; queda el set vacío. Vuelve de tres formas: `--back reverse` (el polvo regresa y la arma, default), `fade` o `cut` (se queda vacío; el corte lo pone la edición). |
| Banknote retrato | `matte.py engrave` + `banknote mode=portrait` | Cortina de arriba abajo y un billete genérico a pantalla completa: la persona, en vivo, grabada a líneas en un óvalo (las líneas se doblan con el volumen de la cara y engordan en las sombras; trama cruzada en lo más oscuro; rayos y anillos fijos detrás). Encima: marco con trenza guilloché, rosetón alrededor del óvalo, sello en el acento, "Banco de la constancia" en itálica, la cifra contando en Newsreader y las cuatro esquinas con la misma cifra. Sale con la misma cortina. |
| Impact frame tinta | `matte.py ink-frame` + `impact-frame mode=ink` | En el golpe el cuadro se congela y pasa a dibujo de tinta de alto contraste (líneas XDoG, sombras sólidas, contorno de cómic) sobre papel, con líneas de velocidad hacia la cara y un pequeño zoom de golpe. Encima, la palabra en lima con contorno pino y un destello del color del papel que tapa el corte. Vuelve al video con corte seco. |
| Sketch words papel | `matte.py paper-bg` + `sketch-words mode=paper` | El fondo se vuelve papel (entra con borde rasgado, textura y fibras con semilla), la persona queda recortada con sombra suave encima; la frase se escribe en tinta oscura sin sombra y el subrayado es un marcatextos lima **detrás** de las letras. |
| Orbit ring detrás | `orbit-ring layer=back`, `matte.py cutout`, `orbit-ring layer=front` | Las etiquetas giran y las de atrás quedan tapadas por la cabeza: la mitad de atrás del anillo va debajo del recorte de la persona y la de adelante encima. |
| Press front con foto | `matte.py halftone` (nuevo) + `press-front photo=<png> photo_layout=center` | La primera plana lleva un cuadro de la persona en semitono a 45° (cabeza y hombros, fondo lavado), al centro entre dos columnas. |

## Modo o comando

Regla: **lo que procesa los píxeles de la persona va en `matte.py`; lo que es
tipografía, marco y tiempo va en HyperFrames.** Python ve el video y el mate; el
navegador dibuja letras y cifras que cuentan desde `tl.time()` con las fuentes OFL
del estilo. Cuando un efecto necesita las dos cosas son dos capas con la misma
ventana: la de `matte.py` abajo y la del efecto encima.

- **Comandos nuevos** de `matte.py`: `code-body`, `blow-away`, `engrave`, `ink-frame`,
  `paper-bg` (capas de la ventana) y `halftone` (un PNG). `code-body` y `blow-away`
  son efectos completos por sí solos: no llevan texto.
- **Modos nuevos** de efectos existentes, sin tocar sus params actuales:
  `banknote mode=portrait`, `impact-frame mode=ink`, `sketch-words mode=paper`,
  `orbit-ring layer=back|front`, y en `press-front` la foto local (`photo`) más
  `photo_layout` y `photo_height`. `effect.json` gana dos claves opcionales:
  `mode_defaults` (lo que cambia un modo: colores y fuentes "Pino y lima") y
  `file_params` (params que pueden ser un archivo local; `effect.py` lo copia a
  `<slot>/assets/`). Orden de mezcla: defaults ← `mode_defaults[mode]` ← params
  dados; la marca y lo escrito a mano siempre ganan. Un modo que no existe falla con
  la lista de modos.
- **Colores por los mismos nombres** en las dos capas: `engrave --paper --ink` =
  `banknote` `paper`/`ink`; `ink-frame --paper --ink` = el destello y el contorno del
  `impact-frame` en modo `ink`; `paper-bg --paper`; `code-body --card --ink --accent`.
  Defaults "Pino y lima" (`#F2F3EF`, `#17302A`, `#C9F05A`).
- **Tiempos compartidos**: `engrave --wipe-at/--wipe` = `banknote` `wipe_at`/`wipe`
  (la cortina se calcula igual en Python y desde `tl.time()`); `ink-frame --at` =
  `impact-frame` `hit_at` y ambos cortan a `DUR − 0.3`; el óvalo (`oval_y`,
  `oval_w`, `oval_h`) es el mismo en los dos.
- **Mate de cabeza**: `engrave` y `halftone` encuadran por la cabeza. MediaPipe da
  persona y cabeza en una sola pasada (`part="both"`); la piel de la cara baja por el
  cuello, así que la caja de la cabeza se limita a 1.3 × su ancho. Con un mate
  externo (`--matte`) la cabeza se estima del contorno (hasta el cuello).

## Prueba sobre un reel real

Tramo sin cortes de `assets/inbox/reel-6390-base.mp4` de Creation-vids (18–24 s;
1080×1920, 30 fps; es el base que arma `render.py`, sin subtítulos, el mismo de
donde salen las capas en el flujo real). Primer plano con cámara en mano. Revisado
cuadro por cuadro en cada efecto; composición con
`ffmpeg -i capa.mp4 -c:v libvpx-vp9 -i render.webm -filter_complex overlay`.
`hyperframes lint`: 0 errores en los cinco slots (`banknote` mantiene el aviso
conocido `nested_structure_needs_subcomposition` del modo de billetes).

Tiempos en CPU (Windows, sin GPU; los de `matte.py` incluyen la pasada de
MediaPipe, que es la mitad o más; los de HyperFrames son renders `draft`):

| Efecto | Ventana | `matte.py` | HyperFrames | Veredicto |
| --- | --- | --- | --- | --- |
| Code body | 4 s | 68 s (cabeza: 68 s) | — | Bien. La cara se reconoce gracias al mosaico y al brillo por carácter; sin ellos (primera versión) era una mancha de texto. El código cubre también el micrófono y la mano cuando el mate los toma. |
| Blow away | 5 s | 80 s | — | **Aceptable con reservas.** El polvo y la vuelta en reversa se ven bien; el set vacío no: con plato estimado queda una mancha difusa con la forma del cuerpo. Usar `--plate`. |
| Banknote retrato | 4 s | 52 s | 43 s | Muy bien. Capas alineadas cuadro a cuadro, la cara se reconoce en el grabado, la cortina de las dos capas coincide. |
| Impact frame tinta | 1.8 s | 17 s | 16 s | Bien. Lectura de cómic clara; el corte seco a `DUR − 0.3` cae igual en las dos capas. |
| Sketch words papel | 4 s | 71 s | 30 s | Bien. El borde del pelo queda limpio (mate suavizado + sombra); la frase se lee sin sombra. |
| Orbit ring detrás | 4 s | 65 s (`cutout`) | 29 s + 28 s | Bien. Las etiquetas pasan detrás de la cabeza sin parpadeo; el borde del recorte sigue al de MediaPipe. |
| Press front con foto | 4 s | 6 s (`halftone`) | 41 s | Bien. El semitono es legible a tamaño de periódico; el fondo lavado aísla la cabeza. |

Sin parpadeo en ninguna capa de `matte.py` (los mates se suavizan en el tiempo y
el PRNG lleva semilla). La hoja sobre el reel real quedó fuera del repo, en la
carpeta de salida de Creation-vids.

## Límites

- **Plato limpio** (`blow-away`): en un primer plano la persona tapa casi toda la
  mitad de abajo y nunca la destapa; ese hueco se rellena difuminado. Se nota como
  una mancha suave donde estaba el cuerpo. Para un resultado limpio: grabar 2 s del
  set vacío con la cámara fija y pasarlo con `--plate foto.png`. Con cámara en mano
  el plato sale corrido (mismo límite que `dolly-zoom`).
- **Recorte**: pelo suelto, manos frente al cuerpo y objetos en la mano (el
  micrófono de solapa, una pluma) siguen el mate de MediaPipe: entran o salen con la
  persona según el cuadro. En `ink-frame` se conserva solo la mancha más grande del
  mate (una hoja suelta de la planta se volvía una mancha de tinta flotando).
- **Fuente de código**: `code-body` usa una mono del sistema (Consolas, Menlo o
  DejaVu Sans Mono en negritas) o `--font`; no se agregó una al repo. Sin ninguna,
  usa la de Pillow (no es monoespaciada) y avisa.
- **Retratos**: `engrave` y `halftone` necesitan ver la cara de frente o de tres
  cuartos; de perfil o mirando abajo el grabado pierde los ojos.
- Ninguno imita billetes, periódicos ni marcas reales: el billete es genérico
  ("Banco de la constancia", sin escudos ni números de serie) y la cabecera de
  `press-front` es inventada.
