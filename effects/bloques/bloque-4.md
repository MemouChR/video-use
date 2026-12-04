# Bloque 4 — llamado a la acción

Cinco efectos para cerrar el reel con algo que hacer: reservar día y hora, ir al
lugar, saber cuándo está abierto, entrar a una liga y apurarse porque quedan pocos
lugares. Mismo contrato que el resto del catálogo (`effects/README.md`): medidas a
1080 × `U`, DOM síncrona, todo lo que cambia con el tiempo (cursor y selecciones,
caída del pin y ruta, renglones y resaltado, armado del QR y escaneo, número que
baja y lugares que se ocupan) calculado desde `tl.time()`, sin azar sin semilla,
entrada después de 0.1 s y salida en los últimos 0.35 s. Si los tiempos pedidos no
dejan 1.2 s con el efecto completo, se comprimen en proporción (igual que en los
bloques 1–3).

![bloque 4](bloque-4.png)

## Los cinco

| id | Qué hace | Cuándo usarlo | Dur. | Parámetros clave |
| --- | --- | --- | --- | --- |
| `book-slot` | Tarjeta de reserva: un cursor elige el día, luego la hora y da clic en el botón, que cambia a "Listo: Mié 10 · 18:30" | "Agenda tu clase de prueba", "aparta tu cita": mostrar que reservar son tres toques | 4 s | `days` = `[{label, num}]`, `times`, `day`, `time`, `day_at`, `time_at`, `click_at`, `button`, `done_text`, `cursor` |
| `map-pin` | Plano de calles genérico (con semilla) que se abre desde el centro; cae un pin con rebote y pulso, se traza la ruta y aparecen nombre, dirección y nota | "Estamos en…", "a 5 min del metro", una sede nueva | 4.5 s | `place`, `address`, `note`, `pin_at`, `label_at`, `route`, `seed`, `map_height` |
| `schedule` | Tabla de días y horas que entra renglón por renglón; los cerrados se atenúan y uno se resalta con barra, fondo y etiqueta | Horario de atención o de clases | 4.5 s | `rows` = `[{day, hours, at?}]`, `closed_word`, `highlight`, `highlight_at`, `badge`, `note` |
| `qr-code` | QR real codificado en la plantilla que se arma desde el centro; una línea lo escanea y se marcan las esquinas; al lado título, indicación y la liga en texto | Mandar a una liga: inscripción, menú, catálogo | 4.5 s | `data`, `ecc`, `title`, `caption`, `url_text`, `draw_at`, `scan`, `qr_size` |
| `spots-left` | Número grande de lugares libres que baja mientras se ocupan los lugares de la fila; al final una etiqueta de urgencia late | "Quedan 3 lugares", grupo que se llena | 4 s | `total`, `from`, `left`, `start_at`, `count_seconds`, `label`, `label_one`, `badge`, `note` |

Comunes a los cinco: `width` (790), `x_pct` (44.5), `top_pct` (12.5), `font`, y
colores `card`, `ink`, `accent`, `label_ink`; `book-slot`, `map-pin`, `schedule` y
`spots-left` suman `track` (chips sin elegir, manzanas del plano, líneas entre
renglones, lugares ocupados). No hay nombres de color nuevos: el mapeo de marca de
Creation-vids (`paramsDeMarca`) ya los cubre todos.

### Ajustes a la lista pedida

- **"Botón de agenda" → `book-slot`.** Un botón solo con un clic ya existe
  (`live-cursor`). Para que el bloque sume algo, este efecto enseña la reserva
  completa: día, hora y confirmación con lo elegido. Si solo hace falta el botón,
  sigue siendo `live-cursor`.
- **"Horario" → `schedule`** y **"cupo limitado" → `spots-left`**: ids en inglés
  como el resto del catálogo. `spots-left` cuenta hacia abajo (lo que queda);
  `goal-bar` sigue siendo el de avance hacia una meta.
- **`map-pin` no imita ninguna app de mapas.** El plano es una cuadrícula de
  manzanas con una avenida diagonal y un parque, dibujada con los colores de la
  marca (`track` y `card`) y una semilla; el pin va en `accent`. No es un mapa
  real: sirve para decir "aquí estamos", no para guiar calle por calle.
- **`qr-code` genera un QR de verdad** dentro de la plantilla (modo byte UTF-8,
  versiones 1–10, corrección L/M/Q/H, elige la máscara con la penalización del
  estándar). No llama a ningún servicio. Los módulos siempre salen oscuros sobre
  placa clara: si la marca trae tarjeta oscura y tinta clara, la plantilla las
  invierte solo en el QR para que se pueda leer.

## Filas para la tabla del README

```markdown
| `book-slot` | Reserva: el cursor elige día y hora y da clic; el botón confirma lo elegido (`day_at`, `time_at`, `click_at`) | "Agenda tu clase", "aparta tu cita" | 4 s |
| `map-pin` | Plano genérico con pin que cae, ruta que se traza, nombre y dirección (`pin_at`, `label_at`, `seed`) | "Estamos en…", ubicación de la sede | 4.5 s |
| `schedule` | Horario: días y horas renglón por renglón, cerrados atenuados y uno resaltado con etiqueta (`at` por renglón) | Horario de atención o de clases | 4.5 s |
| `qr-code` | QR real generado en la plantilla que se arma y se escanea, con título y liga en texto (`data`, `ecc`) | Mandar a una liga: inscripción, menú | 4.5 s |
| `spots-left` | Lugares libres que bajan mientras se ocupan en la fila; etiqueta de urgencia al final (`from`, `left`, `total`) | "Quedan 3 lugares" (cupo real) | 4 s |
```

## Ejemplos

```bash
python helpers/effect.py build book-slot --slot edit/animations/slot_4 --duration 3.5 \
    --set 'days=[{"label":"Sáb","num":"14"},{"label":"Dom","num":"15"}]' \
    --set 'times=["9:00","11:00"]' --set day=0 --set time=1 --set click_at=2.0
python helpers/effect.py build map-pin --slot ... --set place="Sede Norte" \
    --set address="Calle 5 #120, Col. Industrial" --set note="" --set route=false --set seed=3
python helpers/effect.py build schedule --slot ... --set highlight=-1 --set badge="" \
    --set 'rows=[{"day":"Martes y jueves","hours":"18:00 – 19:00"},{"day":"Sábado","hours":"10:00 – 11:00"}]'
python helpers/effect.py build qr-code --slot ... --set data="https://ejemplo.com/menu" --set title="Mira el menú"
python helpers/effect.py build spots-left --slot ... --set total=10 --set from=3 --set left=1 --set badge="Último lugar"
```

## Prueba sobre un reel real

Tramo de 6 s copiado de `reel-6390-final.mp4` (Creation-vids, primer plano
vertical 1080×1920, con sus subtítulos ya quemados; el original no se tocó); cada
efecto compuesto con `ffmpeg ... -c:v libvpx-vp9 -i render.webm -filter_complex
overlay` y revisado en 3 cuadros (entrando, a medias, completo) y sobre fondo
neutro. Esta tabla es de la primera versión (tarjeta clara); la revisión con el
estilo de fábrica actual está en la sección siguiente. Los cuadros con la persona se quedaron fuera del repo: un PNG por efecto en
su momento más completo y `hoja.png`, en
`C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-4\`
(carpeta ignorada por git en Creation-vids, solo local).

| id | Veredicto | Qué se corrigió |
| --- | --- | --- |
| `book-slot` | Bien: termina en ~y 660, sobre el pelo. Con `--duration 3` y clics tardíos se comprime y la confirmación queda 1.2 s | El chip elegido perdía el acomodo en columna (día y número en un renglón). El cursor se quedaba flotando debajo de la tarjeta tras el clic: ahora se aparta un poco y se desvanece |
| `map-pin` | Bien: termina en ~y 680, sobre la frente; no llega a las cejas | La ruta salía de la misma calle que el pin y quedaba recta: ahora arranca en otra calle y da una vuelta |
| `schedule` | Bien con 3 renglones y nota: termina en ~y 640. Probado también en 1920×1080 (`width=1000`, `x_pct=50`, `top_pct=8`) | — |
| `qr-code` | Bien: la tarjeta más baja del bloque (termina en ~y 550). El cuadro final, ya compuesto sobre el reel, se decodifica con OpenCV (`cv2.QRCodeDetector`) y devuelve la liga exacta; también una liga de 122 caracteres en versión ≥ 7 con `ecc=Q` sobre tarjeta oscura | — |
| `spots-left` | Bien: termina en ~y 685. Probado con 20 lugares (2 filas de 10) y bajando a 1 ("lugar disponible", `label_one`) | — |

## Revisión con el estilo de fábrica "Pino y lima" (bloque A)

El bloque A repintó estos cinco (`b7b6a89`: tarjeta pino `rgba(23,48,42,0.96)`,
tinta `#F2F3EF`, acento lima `#C9F05A`, Bodoni Moda + Archivo). Se volvieron a
renderizar, componer sobre el mismo tramo del 6390 y revisar en 3 cuadros; la hoja
de arriba ya es la nueva. No hizo falta cambiar ninguna plantilla.

| id | Termina en (antes → ahora) | Veredicto |
| --- | --- | --- |
| `book-slot` | ~y 660 → ~y 688 | Bien. El botón apagado antes de elegir hora se lee como desactivado (lima al 40 %) |
| `map-pin` | ~y 680 → ~y 725 | Bien, el más alto del bloque; sigue sobre la frente. Ruta y pin en lima resaltan sobre las manzanas; el pulso del pin queda tenue |
| `schedule` | ~y 640 → ~y 636 | Bien |
| `qr-code` | ~y 550 → ~y 566 | Bien. La placa del QR sale clara aunque la tarjeta sea oscura (la plantilla invierte solo el QR). OpenCV lo decodifica sobre el reel, también la liga de 122 caracteres con `ecc=Q` |
| `spots-left` | ~y 685 → ~y 709 | Bien |

Los márgenes editoriales bajaron las tarjetas 15–45 px. Con más texto que el de
ejemplo (`map-pin` con nombre de 2 renglones y nota larga) hay que vigilar que no
pase de ~y 740.

## Hallazgos

- **Todo el bloque cabe en la franja de arriba**: de ~y 240 a ~y 550–685. Ninguno
  toca ojos ni boca en el 6390.
- **El QR se lee en el video, pero hay que cuidarlo.** Con `qr_size` 290 cada
  módulo mide ~7 px a 1080: aguanta la compresión del render. Ligas largas suben de
  versión y achican los módulos; mejor una liga corta (o acortada) y `ecc=M`.
  En el celular nadie escanea su propia pantalla: el QR sirve cuando el reel se ve
  en otra pantalla, en presentaciones o en historias que se proyectan.
- **El cursor de `book-slot` es el mismo trazo genérico de `live-cursor`**; vive
  dentro de la tarjeta, así entra y sale con ella.
- **`spots-left` solo con cupo real.** El `avoid_when` lo dice: no inventar
  escasez.
- `hyperframes lint` da solo el aviso conocido `nested_structure_needs_subcomposition`
  en los cinco; no afecta el render.

## Pendiente

- Probar con la fuente de marca (`--font-file`) desde Creation-vids: `spots-left`
  usa peso 900 en el número; si la marca no lo trae, el navegador lo simula.
- Probar `qr-code` con un celular real frente a la pantalla (hoy solo verificado
  con OpenCV sobre el cuadro compuesto).
