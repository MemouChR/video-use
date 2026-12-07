# Bloque B — texto gigante

> Nota escrita el 2026-12-07 al poner al día la documentación: el bloque se construyó y se revisó sobre un reel real en otra sesión; esta hoja neutra se regeneró aparte (fondo neutro o figura sintética de `figura.py`, nunca la persona).

Tipografía a casi todo el ancho, con física o en bloques: la frase **es** el efecto.
Estilo "Pino y lima" (Newsreader + Schibsted Grotesk, `font_display`/`font_accent`).
Commit `87d07a4`.

![bloque B](bloque-b.png)

| id | Qué hace | Cuándo usarlo | Dur. | Parámetros clave | Dónde va |
| --- | --- | --- | --- | --- | --- |
| `kinetic-hook` | Frase gancho gigante que entra letra por letra, con línea chica en itálica | Los primeros segundos del reel | 3 s | `lines`, `accent_line`, `kicker`, `size`, `stagger`, `start_at` | Arriba (top_pct 12), width 960 |
| `gravity-drop` | Palabra gigante que cae letra por letra, rebota y se suelta | Lo que se acaba o se va | 3 s | `text`, `kicker`, `release_at`, `seed` | Arriba; al soltarse cruza el cuadro |
| `giant-captions` | La frase en bloques enormes sobre placas, sans y serif itálica (`at` por renglón) | La tesis o el remate, legible sin audio | 3.5 s | `lines`, `accent_line`, `gap`, `plate` | Sobre el pecho (top_pct 61) |
| `title-card` | Cortinilla a pantalla completa con código de tiempo y título en serif | Separar partes del reel | 2.2 s | `lines`, `kicker`, `timecode_at`, `fps`, `wipe` | Pantalla completa (tapa a la persona) |

## Prueba

Cuadros sobre el reel real (con la persona, solo local, fuera del repo): `C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-b1\`.
y `bloque-b2\` (segunda pasada).

## Pendiente

- Verlos en un reel completo (hasta hoy, tramos cortos).
