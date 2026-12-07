# Votación — cambios pedidos efecto por efecto

> Nota escrita el 2026-12-07 al poner al día la documentación: el bloque se construyó y se revisó sobre un reel real en otra sesión; esta hoja neutra se regeneró aparte (fondo neutro o figura sintética de `figura.py`, nunca la persona).

Después del bloque C el usuario revisó el catálogo en una hoja de votación (solo local:
`Creation-vids\output\efectos-bloques\votacion\index.html`) y pidió cambios. Commits
`4f5cd0c` (bloques 1–3) y `dbbd53f` (bloques 4–5 y `press-highlight`).

![votación](votacion.png)

| id | Cambio |
| --- | --- |
| `dm-window`, `voice-note`, `qa-card`, `predict-keys` | Formato de app (`mode=whatsapp` / `iphone` / `instagram`, `light` / `dark`), sin logos ni nombres de marca; colores `app_*` que la marca no pisa |
| `timeline` | La línea engrosa al avanzar; el hito actual crece y su fecha pasa a negrita |
| `orbit-ring` | Una sola cinta con las etiquetas encima (`layer=back/front` con `matte.py cutout`) |
| `sketch-words mode=paper` | Globo de cómic con la frase sobre rayos y puntos (`matte.py paper-bg --comic`) |
| `impact-frame mode=ink` | La persona en blanco y negro con sombras de puntos (`matte.py ink-frame --tone`) |
| `press-front` | Página de periódico con papel envejecido, columnas y doblez |
| `press-highlight` (nuevo) | La misma palabra marcada mientras cambia el impreso: periódico, libro, revista, máquina de escribir |

La hoja muestra los que van encima del video (sobre fondo neutro); los modos que
transforman a la persona están en [bloque-c.md](bloque-c.md) con la figura sintética.

## Prueba

Cuadros sobre el reel real (con la persona, solo local, fuera del repo): `C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-r1\`.
a `bloque-r5\`.

## Pendiente

- `growth-chart` y `banknote mode=portrait` no se votaron. Hoja para votarlos (figura
  sintética, vertical, tema por defecto y AG): [votacion-2.png](votacion-2.png); la
  versión con botones vive fuera del repo, en Creation-vids
  `output/efectos-bloques/votacion-2/index.html`. Los efectos base se votaron solo
  por descripción.
