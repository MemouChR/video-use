# Bloque D — trucos del video

> Nota escrita el 2026-12-07 al poner al día la documentación: el bloque se construyó y se revisó sobre un reel real en otra sesión; esta hoja neutra se regeneró aparte (fondo neutro o figura sintética de `figura.py`, nunca la persona).

Efectos que **procesan el cuadro** en vez de ir encima: `helpers/look.py` saca un clip
opaco de la ventana desde `base.mp4` (igual que `matte.py`) y `render.py` lo monta como
overlay. Commit `d1231e9`. Uso y comandos: sección "Efectos que procesan el video" de
[../README.md](../README.md).

![bloque D](bloque-d.png)

| pieza | Qué hace | Dur. |
| --- | --- | --- |
| `look.py grade-slider` | Cortina con perilla: un lado con color, otro original; termina en original (`--keep`: en color) | 3.5 s |
| `look.py film` | El video pasa a look de película (tono, halo, viñeta, grano) y regresa (`--release 0`: se queda) | 3 s |
| `look.py palette` + `eyedropper` | Un gotero toma 5 colores del cuadro (`colors.json`), arma la paleta y el clip cambia de color | 4 s |
| `look.py feed` | Transición: el plano se desliza hacia arriba como en el feed, con barrido; a caballo de un corte (`--cut`) | 0.5 s |

`--look film|warm|cool|bw` elige el color; `--grain 0` quita el grano.

En Creation-vids son entradas `{"look": "film" | "grade-slider" | "feed" | "palette"}` de
`decisiones.efectos[]` (mp4 opacos: van antes de lo que se dibuja encima).

## Prueba

Cuadros sobre el reel real (con la persona, solo local, fuera del repo): `C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-d\`.
Recetas de color en `recetas-look\`.

## Pendiente

- ~~Con el tema AG, el color más oscuro de `eyedropper` casi se pierde sobre la placa oscura.~~
  Resuelto: una muestra con contraste < 2:1 contra la placa lleva un contorno del
  color `ink` (que contrasta con la placa en cualquier tema). Antes y después, tema
  por defecto y AG, sobre la figura sintética: [eyedropper-contraste.png](eyedropper-contraste.png).
- `look.py palette` solo daba grises cuando el cuadro tiene poco color: k-means guarda
  los colores de más área y una mancha chica de color vivo se pierde. Ahora, si hay
  una zona con croma ≥ 22 (Lab) que cubre ≥ 0.4 % de la zona segura y no cae en otro
  grupo, uno de los 5 lugares es para ella (el gotero va a ese punto). Sin color
  vivo, igual que antes. Figura sintética: [eyedropper-acento.png](eyedropper-acento.png)
  (su color más vivo es el marco café de la pared).
- Verlos en un reel completo.
