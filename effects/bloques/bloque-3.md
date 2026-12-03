# Bloque 3 — estructura del reel

Cinco efectos para ordenar lo que la persona dice: pasos en orden, una lista que
se va palomeando, un mito que se desmiente, una historia en fechas y un top que
cuenta hacia atrás. Mismo contrato que el resto del catálogo
(`effects/README.md`): medidas a 1080 × `U`, DOM síncrona, todo lo que cambia con
el tiempo (paso actual, palomitas, contador "2/4", tachado, línea de avance,
puesto en escena) calculado desde `tl.time()`, sin azar, entrada después de 0.1 s y
salida en los últimos 0.35 s. Si los `at` no dejan 1.2 s con el efecto completo,
los tiempos se comprimen en proporción (igual que en los bloques 1 y 2).

![bloque 3](bloque-3.png)

## Los cinco

| id | Qué hace | Cuándo usarlo | Dur. | Parámetros clave |
| --- | --- | --- | --- | --- |
| `step-list` | Pasos numerados que entran uno por uno; el actual se resalta (círculo lleno, barra de acento, un poco más grande) y los anteriores se atenúan con palomita | Explicar un proceso en orden: cómo inscribirse, reservar, la rutina | 4.5 s | `steps` = `[{text, at?}]`, `title`, `first_at`, `gap`, `dim`, `check_done` |
| `checklist` | Lista con casillas vacías que se van palomeando (la palomita se dibuja) mientras sube el contador "2/4"; opcional tachar lo hecho | Lo que hay que llevar, revisar o cumplir | 4.5 s | `items` = `[{text, at?}]`, `title`, `reveal` (`list`/`each`), `counter`, `strike` |
| `myth-fact` | El mito entra, una línea lo tacha renglón por renglón, se atenúa con un sello ✕ y debajo se despliega la realidad palabra por palabra | Desmentir una creencia común y decir lo que sí es | 4.8 s | `myth`, `fact`, `myth_label`, `fact_label`, `myth_at`, `strike_at`, `fact_at`, `word_gap` |
| `timeline` | Línea horizontal con hitos fechados; el avance corre de un punto al siguiente, cada hito aparece al llegar y el actual queda resaltado con halo | Historia o plan en fechas: años, meses, "semana 1 / 4 / 8" | 4.5 s | `milestones` = `[{date, text, at?}]`, `title`, `travel`, `dim` |
| `countdown` | Número grande que baja de N a 1 con el nombre de cada puesto; fila de marcadores abajo; sin nombres es cuenta regresiva pura | Un top ("3 errores…") o contar antes de revelar algo | 4.5 s | `items` = `[{label, at?}]` (en el orden en que se dicen), `title`, `start`, `prefix`, `pips` |

Comunes a los cinco: `width` (790), `x_pct` (44.5), `top_pct` (12.5), `font`, y
colores `card`, `ink`, `accent`, `label_ink` (texto o palomita sobre `accent`);
`timeline` y `countdown` suman `track`. El tachado de `myth-fact` y su sello ✕ van
en `ink` (no hay rojo fijo: la marca decide). No hay nombres de color nuevos: el
mapeo de marca de Creation-vids (`paramsDeMarca`) ya los cubre todos.

Sobre la lista pedida: se quedó igual. "Cuenta regresiva" y "top N" son el mismo
efecto (`countdown`): con `label` vacío en cada puesto el número queda solo y
centrado.

## Filas para la tabla del README

```markdown
| `step-list` | Pasos 1-2-3 que se revelan uno por uno; el actual se resalta y los anteriores quedan con palomita (`at` por paso) | Explicar un proceso en orden | 4.5 s |
| `checklist` | Casillas que se van palomeando con contador "2/4"; opcional tachar (`at` por renglón, `reveal`, `strike`) | Lo que hay que llevar o cumplir | 4.5 s |
| `myth-fact` | El mito se tacha renglón por renglón con sello ✕ y la realidad se despliega debajo (`strike_at`, `fact_at`) | Desmentir una creencia común | 4.8 s |
| `timeline` | Línea horizontal con hitos fechados; el avance llega a cada punto y resalta el actual (`at` por hito) | Historia o plan en fechas | 4.5 s |
| `countdown` | Número grande de N a 1 con el nombre de cada puesto y marcadores; sin nombres, cuenta regresiva pura (`at` por puesto) | Top N, contar antes de revelar | 4.5 s |
```

## Ejemplos

```bash
python helpers/effect.py build step-list --slot edit/animations/slot_2 --duration 3.5 \
    --set 'steps=[{"text":"Reserva","at":0.8},{"text":"Paga en línea","at":1.9},{"text":"Llega 10 min antes","at":2.8}]'
python helpers/effect.py build checklist --slot ... --set reveal=each --set strike=true
python helpers/effect.py build myth-fact --slot ... --set myth="Necesitas saber flotar" \
    --set fact="La primera clase es para aprender a flotar." --set strike_at=0.9 --set fact_at=1.6
python helpers/effect.py build timeline --slot ... \
    --set 'milestones=[{"date":"Semana 1","text":"Flotar"},{"date":"Semana 4","text":"Crol"},{"date":"Semana 8","text":"25 m sin parar"}]'
python helpers/effect.py build countdown --slot ... --set title="" --set prefix="" \
    --set 'items=[{"label":""},{"label":""},{"label":""}]'   # 3, 2, 1
```

## Prueba sobre un reel real

Tramo de 6 s copiado de `reel-6389-final.mp4` (Creation-vids, primer plano
vertical 1080×1920, con sus subtítulos ya quemados; el original no se tocó); cada
efecto compuesto con `ffmpeg ... -c:v libvpx-vp9 -i render.webm -filter_complex
overlay` y revisado en 2–3 cuadros (entrando, a medias, completo) y sobre fondo
neutro. Los cuadros con la persona se quedaron fuera del repo: un PNG por efecto en
su momento más completo y `hoja.png`, en
`C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-3\`
(carpeta ignorada por git en Creation-vids, solo local).

| id | Veredicto | Qué se corrigió |
| --- | --- | --- |
| `step-list` | Bien: 3 pasos terminan en ~y 600, sobre el pelo; con `at` tardíos en 3.5 s se comprime y el último queda 1.2 s | — |
| `checklist` | Bien: 4 renglones terminan en ~y 660; `reveal=each` y `strike` probados | — |
| `myth-fact` | Bien: el más alto del bloque, con mito de 2 renglones y realidad de 3 termina en ~y 705, sobre la frente; no llega a las cejas | — |
| `timeline` | Bien con 4 hitos: la tarjeta más corta del bloque (termina en ~y 515). Probado también en 1920×1080 (`width=1100`, `x_pct=50`, `top_pct=8`) | El hito actual se ponía en negrita y el texto cambiaba de ancho: "Clases para adultos" pasaba a 3 renglones y se cortaba con "…". Ahora todos van en el mismo grosor y el actual se distingue por opacidad, halo y fecha más grande |
| `countdown` | Bien: termina en ~y 605. Probado con 3 puestos y en modo cuenta regresiva pura | En el cambio de puesto el número que salía y el que entraba se encimaban ("#3" sobre "#2"): el nuevo espera 0.14 s y el viejo sale en 0.16 s |

## Hallazgos

- **Todo el bloque cabe en la franja de arriba.** Son tarjetas de texto corto: de
  ~y 240 a ~y 515–705. Más de 4 pasos, renglones o hitos, o textos de 3 renglones,
  bajan a las cejas: mejor partir en dos efectos.
- **`timeline` aguanta textos de ≤ 3 palabras por hito.** Con 4 hitos en 790 px
  cada columna mide ~180 px; el texto va a 27 px y se corta en 2 renglones.
- **`myth-fact` sin rojo.** Mito tachado en `ink` y realidad en `accent`: se lee el
  contraste sin depender de un color que la marca no tiene.
- **El tachado se hace con el fondo del texto**, no con una línea encima: así recorre
  el mito renglón por renglón aunque cambie la fuente o el ancho.
- `hyperframes lint` da solo el aviso conocido `nested_structure_needs_subcomposition`
  en los cinco; no afecta el render.

## Pendiente

- Probar con la fuente de marca (`--font-file`) desde Creation-vids: `countdown`
  usa peso 900 en el número; si la marca no trae ese peso, el navegador lo simula.
