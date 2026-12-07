# Bloque E — oficio de editar

> Nota escrita el 2026-12-07 al poner al día la documentación: el bloque se construyó y se revisó sobre un reel real en otra sesión; esta hoja neutra se regeneró aparte (fondo neutro o figura sintética de `figura.py`, nunca la persona).

Piezas del oficio de edición para hablar de herramientas, del proceso o del propio
video. Commits `05d5688` y `48cf139`. Los tres de miniaturas usan tiras del propio
video que saca `look.py thumbs` (`thumbs.json`; `effect.py` acepta listas en
`file_params`); en la hoja de abajo las tiras son de la figura sintética.

![bloque E](bloque-e.png)

| id | Qué hace | Cuándo usarlo | Dur. | Parámetros clave | Dónde va |
| --- | --- | --- | --- | --- | --- |
| `icon-strike` | Un ícono se tacha y se apaga, aparece el reemplazo | "Deja X, usa Y" | 3 s | `old_label`, `old_glyph`/`old_image`, `new_label`, `new_glyph`/`new_image`, `strike_at` | Bajo la barbilla (top_pct 62) |
| `jiggle-delete` | Íconos que tiemblan como al borrar apps y se van; queda una frase (o uno, `keep`) | Quitar herramientas que sobran | 3.5 s | `apps`, `title`, `keep`, `delete_at`, `after` | Bajo la barbilla (top_pct 62) |
| `file-drop` | Un archivo se arrastra a la zona, carga y queda listo | "Solo subes el archivo" | 3.5 s | `file_name`, `file_meta`, `thumb`, `kind`, `drop_at` | Bajo la barbilla (top_pct 60) |
| `nle-timeline` | Panel de editor: clips, onda de audio, cabezal y código de tiempo | Hablar de editar o producir | 3.5 s | `title`, `clips`, `timecode_at`, `fps`, `seed` | Bajo la barbilla (top_pct 60) |
| `storyboard-deck` | Escenas del propio video en fila de tarjetas, se marcan una por una | El video por partes | 5 s | `clips` (de `thumbs.json`), `frames`, `strip_fps`, `aspect` | Bajo la barbilla (top_pct 63) |
| `playing-grid` | Pantallas a los lados reproduciendo partes del video, con rótulo | Varias piezas de una sola grabación | 3.5 s | `clips`, `tile`, `margin` | Dos columnas; el centro libre |
| `video-card` | Reproductor: se presiona play, corre tu video con barra y título | Presentar un video o curso | 3.5 s | `clips`, `title`, `subtitle`, `play_at`, `total` | Bajo la barbilla (top_pct 59) |

Íconos: glifos o imágenes propias (`*_image`); ningún logo de marca viene en el repo.

## Prueba

Cuadros sobre el reel real (con la persona, solo local, fuera del repo): `C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-e1\`.
y `bloque-e2\`. Las miniaturas con la persona quedan en la carpeta de la
edición o en `assets/efectos/` de Creation-vids (ignorado por git), nunca en el fork.

## Pendiente

- Verlos en un reel completo.
