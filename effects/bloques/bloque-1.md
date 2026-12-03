# Bloque 1 — datos y resultados

Cinco efectos para cuando la persona habla de números: comparar, crecer, precios,
lo que dicen los clientes y el avance hacia una meta. Mismo contrato que el resto
del catálogo (`effects/README.md`): medidas a 1080 × `U`, DOM síncrona, textos que
cambian calculados desde `tl.time()`, nada aleatorio, entrada después de 0.1 s y
salida en los últimos 0.35 s.

![bloque 1](bloque-1.png)

## Los cinco

| id | Qué hace | Cuándo usarlo | Dur. | Parámetros clave |
| --- | --- | --- | --- | --- |
| `before-after` | Dos columnas: entra "antes", luego "después" con flecha; la cifra de después cuenta desde la de antes y la de antes se tacha | Comparar un resultado: alumnos al mes, ventas, horas, precio | 4.5 s | `before`/`after` = `{label, value, note, at?}`, `title`, `count`, `strike`, `size` |
| `growth-chart` | Panel con barras que suben una por una (o línea que se traza); la última se resalta y la cifra del encabezado cuenta | Crecimiento en el tiempo: alumnos por mes, ventas por semana | 4.5 s | `items` = `[{label, value, at?}]`, `kind` (`bars`/`line`), `headline`, `title`, `highlight`, `chart_height` |
| `price-table` | Columnas de planes entran una por una; el recomendado crece, toma borde y etiqueta, los demás bajan de tono | Explicar mensualidades o paquetes (2–3 planes) | 4.5 s | `plans` = `[{name, price, period, features, at?}]`, `recommended`, `badge`, `highlight_at` |
| `review-card` | Tarjeta con avatar de iniciales, nombre y contexto; estrellas que se llenan una por una (admite 4.5) y texto palabra por palabra | Citar a un cliente o alumno, presumir la calificación | 4.5 s | `name`, `meta`, `rating`, `text`, `stars_at`, `text_at`, `star`, `source` |
| `goal-bar` | Meta con barra que se llena, marcas intermedias, % grande que cuenta y "X de Y"; sello si se llega al 100 % | Cupo de un grupo, inscripciones del mes, fondos de una causa | 3.5 s | `label`, `current`, `goal`, `unit`, `ticks`, `done_text`, `start_at`, `count_seconds` |

Comunes a los cinco: `width` (790), `x_pct` (44.5), `top_pct` (12.5; 13.5 en
`price-table` por la etiqueta que sobresale), `font`, y colores `card`, `ink`,
`accent`, `label_ink` (texto sobre `accent`). `growth-chart` y `goal-bar` suman
`track` (barras sin resaltar / pista), `review-card` suma `star` y `star_empty`.

## Filas para la tabla del README

```markdown
| `before-after` | Antes → después en dos columnas; la cifra nueva cuenta y la vieja se tacha (`at` por columna) | Comparar un resultado: alumnos, ventas, horas | 4.5 s |
| `growth-chart` | Barras que suben una por una o línea que se traza (`kind`); cifra del encabezado cuenta (`at` por barra) | Crecimiento en el tiempo | 4.5 s |
| `price-table` | Planes que entran uno por uno; el recomendado crece con etiqueta (`at` por plan) | Mensualidades, paquetes (2–3 planes) | 4.5 s |
| `review-card` | Reseña: estrellas que se llenan y texto palabra por palabra (`stars_at`, `text_at`) | Citar a un cliente, la calificación del negocio | 4.5 s |
| `goal-bar` | Barra de meta con % que cuenta, "X de Y" y sello al 100 % | Cupo, inscripciones, avance a una meta | 3.5 s |
```

## Ejemplos

```bash
python helpers/effect.py build before-after --slot edit/animations/slot_2 \
    --set 'before={"label":"Antes","value":"$4,500","note":"al mes en volantes"}' \
    --set 'after={"label":"Ahora","value":"$1,200","note":"en anuncios","at":1.6}'
python helpers/effect.py build growth-chart --slot ... --set kind=line \
    --set 'items=[{"label":"Sem 1","value":4},{"label":"Sem 2","value":9,"at":1.2},{"label":"Sem 3","value":21,"at":2.0}]'
python helpers/effect.py build goal-bar --slot ... --set current=100 --set label="Grupo de los sábados"
```

## Prueba sobre un reel real

Tramo de 6 s copiado de `reel-6391-v3.mp4` (Creation-vids, primer plano vertical
1080×1920, sin tocar el original); cada efecto compuesto con
`ffmpeg ... -c:v libvpx-vp9 -i render.webm -filter_complex overlay` y revisado en
2–3 cuadros con las guías de zona segura de reels de Creation-vids (`SocialSafeArea`:
arriba 230, derecha 151–194, abajo 346). Los cuadros con la persona se quedaron
fuera del repo: un PNG por efecto en su momento más completo y `hoja.png`, en
`C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-1\`
(carpeta ignorada por git en Creation-vids, solo local).

| id | Veredicto | Qué se corrigió |
| --- | --- | --- |
| `before-after` | Bien: queda entre la franja de 230 px y el pelo; no toca ojos | Cifras de 120 a 150 px (se veían chicas en las columnas) |
| `growth-chart` | Bien en barras y en línea | En línea la escala iba de 0 al máximo y se veía plana: ahora va del mínimo al máximo; etiqueta del último punto separada del punto |
| `price-table` | Bien con 3 planes y 2–3 beneficios | Precio y periodo en la misma línea no cabían en 208 px y el precio encogía a ~45 px: periodo en línea propia, precio 70 px, beneficios 25 px; los no recomendados bajaban a 0.62 de opacidad y se transparentaba el fondo: ahora 0.82 |
| `review-card` | Bien; texto completo a ~2.5 s, queda quieta ~1.6 s | — |
| `goal-bar` | Bien, también con `current=100` y sello | Etiqueta larga se cortaba junto al "100%": ahora hasta 2 líneas |

También probado: `at` por barra en `growth-chart` con 3.5 s y salida 1920×1080
(`price-table`, `x_pct=50`, `top_pct=20`).

## Hallazgos

- **Zona útil en primer plano vertical.** La cabeza arranca en ~y 450 y los ojos
  en ~y 960 (a 1920). Entre la franja de la plataforma (230) y las cejas (~850)
  caben ~600 px: todos los efectos caben ahí con los valores por defecto (borde
  inferior entre ~y 500 y ~y 700). Tapan pelo y frente, no la cara. Abajo no hay
  lugar en primer plano: entre la barbilla (~1400) y el límite de subtítulos
  (1574) no cabe un panel.
- **Centrar en el área segura, no en el cuadro.** Con 790 px centrados en 540 el
  borde derecho llega a 935 y entra en la columna de botones (886 en
  TikTok/crosspost). `x_pct` = 44.5 centra en 481: el panel va de 86 a 876.
  Sugerencia para la sesión principal: dar el mismo `x_pct` a `notif-stack` y
  demás efectos anchos.
- **`at` que no cabe se comprime.** Si los `at` más la animación no dejan 1.2 s
  completos antes de la salida, la plantilla escala todos los tiempos hacia
  atrás (en proporción) en vez de cortar el final. Así nunca sale incompleto,
  pero el efecto deja de ir sincronizado con la voz: si se dan `at` tardíos,
  subir `--duration`. `effect.py` no avisa de esto (solo tiene la regla de
  `sketch-words`); se podría agregar a `needed_duration`.
- **Cifras que cuentan.** `before-after` y el encabezado de `growth-chart`
  cuentan cualquier texto con un número dentro (`$4,500`, `+167%`, `4.5 h`)
  conservando lo de antes y después; con texto sin número se muestra tal cual.
- **Tarjeta clara en `review-card`.** Es la única de fondo claro (como
  `notif-stack`): se lee como captura de una reseña. Con el mapeo de marca de
  Creation-vids (`card` = surface, `ink` = text) toma el color de la marca;
  si la marca es oscura queda oscura, también funciona.
- **Reseñas reales.** `review-card` no imita ninguna plataforma (sin logos); el
  texto de `source` es libre. Usar solo reseñas reales y con nombre de pila o
  iniciales.
- `hyperframes lint` da el aviso conocido `nested_structure_needs_subcomposition`
  en los cinco; no afecta el render.

## Pendiente

- Integración a `effects/README.md`, `catalogo.png` y la skill (sesión principal).
- Revisar en Creation-vids que `paramsDeMarca` llene `track`, `star` y
  `label_ink` como se espera (nombres nuevos: `track` ya existía en `day-dial`;
  `star`/`star_empty` son nuevos).
- Probar con la fuente de marca (`--font-file`): los textos se ajustan con la
  fuente de respaldo si la de marca carga tarde; `before-after` y `price-table`
  miden el texto al construir.
