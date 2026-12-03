# Bloque 2 — conversación

Cinco efectos para cuando la persona habla de lo que le dicen sus clientes o su
comunidad: un chat, una duda frecuente, una encuesta, los mensajes que llegan y la
reacción del público. Mismo contrato que el resto del catálogo
(`effects/README.md`): medidas a 1080 × `U`, DOM síncrona, todo lo que cambia con
el tiempo (puntos de "escribiendo…", barras, porcentajes, contador, emojis)
calculado desde `tl.time()`, azar con semilla, entrada después de 0.1 s y salida en
los últimos 0.35 s. Si los `at` no dejan 1.2 s con el efecto completo, los tiempos
se comprimen en proporción (igual que en el bloque 1).

![bloque 2](bloque-2.png)

## Los cinco

| id | Qué hace | Cuándo usarlo | Dur. | Parámetros clave |
| --- | --- | --- | --- | --- |
| `chat-thread` | Encabezado con el contacto y burbujas que entran una por una; antes de cada mensaje del cliente, "escribiendo…" con tres puntos; palomitas en los del negocio | Lo que le preguntan por mensaje y cómo responde (precio, horario, inscripción) | 5.5 s | `messages` = `[{from: them/me, text, at?, time?}]`, `contact`, `status`, `typing`, `gap`, `ticks`, `time` |
| `qa-card` | Etiqueta "Pregunta de un seguidor" y la pregunta palabra por palabra; la tarjeta crece y la respuesta se escribe debajo con barra de acento | Contestar una duda frecuente, responder un comentario | 4.8 s | `question`, `answer`, `label`, `handle`, `answer_label`, `question_at`, `answer_at` |
| `poll` | Pregunta y opciones; las barras se llenan contando el %, el total de votos cuenta y la ganadora se marca con palomita | "Les pregunté y ganó…", abrir una pregunta para que comenten | 4 s | `question`, `options` = `[{label, pct, at?}]`, `votes`, `highlight`, `fill_at` |
| `dm-window` | Bandeja de mensajes directos con conversaciones anteriores; llega uno nuevo arriba, empuja la lista, queda resaltado como no leído y el contador sube | "Me llegan mensajes preguntando…", el resultado de un video | 4 s | `threads` = `[{name, preview, when}]`, `incoming` = `[{name, preview, when, at?}]`, `title`, `badge` |
| `emoji-burst` | Emojis brotan a un costado de la persona y suben con vaivén, como reacciones en vivo; etiqueta opcional con el conteo | Momento de emoción, logro, remate gracioso, "reacciona si…" | 3.5 s | `emojis`, `count`, `at` (número o lista de ráfagas), `side` (`left`/`right`/`both`/`center`), `label` |

Comunes a los cuatro de tarjeta: `width` (790), `x_pct` (44.5), `top_pct` (12.5),
`font`, y colores `card`, `ink`, `accent`, `label_ink` (texto sobre `accent`);
`poll` y `dm-window` suman `track`. En `chat-thread` las burbujas del cliente van en
`card`/`ink` y las del negocio en `accent`/`label_ink`. `emoji-burst` solo usa
`card`/`ink` en la etiqueta. No hay nombres de color nuevos: el mapeo de marca de
Creation-vids (`paramsDeMarca`) ya los cubre todos.

Sobre la lista pedida: se quedó igual. `dm-window` se hizo como **bandeja** (lista
de conversaciones con una que llega) y no como conversación abierta, porque eso ya
lo cubre `chat-thread`; así los dos no se repiten.

## Filas para la tabla del README

```markdown
| `chat-thread` | Chat: burbujas una por una con "escribiendo…" antes de cada mensaje del cliente (`at` por mensaje) | Lo que preguntan por mensaje y la respuesta | 5.5 s |
| `qa-card` | Pregunta de un seguidor; la respuesta se despliega y se escribe debajo (`question_at`, `answer_at`) | Contestar una duda frecuente | 4.8 s |
| `poll` | Encuesta: barras que se llenan contando el %, votos que cuentan y ganadora marcada (`at` por opción) | "Les pregunté y ganó…" | 4 s |
| `dm-window` | Bandeja de mensajes directos: llega uno nuevo arriba, empuja la lista y sube el contador (`at` por mensaje) | "Me llegan mensajes preguntando…" | 4 s |
| `emoji-burst` | Emojis que brotan a un costado y suben flotando; etiqueta opcional (`at` = ráfaga o lista) | Emoción, logro, remate, "reacciona si…" | 3.5 s |
```

## Ejemplos

```bash
python helpers/effect.py build chat-thread --slot edit/animations/slot_2 --duration 3.5 \
    --set 'messages=[{"from":"them","text":"¿Abren los domingos?","at":0.8},{"from":"me","text":"Sí, de 9 a 2","at":1.6}]'
python helpers/effect.py build qa-card --slot ... --set question="¿Cuánto dura cada clase?" \
    --set answer="Una hora, y la primera es gratis." --set answer_at=1.4
python helpers/effect.py build poll --slot ... --set question="¿Te gustaría una clase de prueba?" \
    --set 'options=[{"label":"Sí","pct":72},{"label":"No","pct":28}]'
python helpers/effect.py build emoji-burst --slot ... --set side=both --set 'label=+120 reacciones' --set 'at=[0.2,1.4]'
```

## Prueba sobre un reel real

Tramo de 6 s copiado de `reel-6391-v4.mp4` (Creation-vids, primer plano vertical
1080×1920, con sus subtítulos ya quemados; el original no se tocó); cada efecto
compuesto con `ffmpeg ... -c:v libvpx-vp9 -i render.webm -filter_complex overlay` y
revisado en 2–3 cuadros (entrando, a medias, completo) y sobre fondo neutro. Los
cuadros con la persona se quedaron fuera del repo: un PNG por efecto en su momento
más completo y `hoja.png`, en
`C:\Users\Administrador\Proyectos\activos\Creation-vids\output\efectos-bloques\bloque-2\`
(carpeta ignorada por git en Creation-vids, solo local).

| id | Veredicto | Qué se corrigió |
| --- | --- | --- |
| `chat-thread` | Bien: con encabezado y 4 mensajes termina en ~y 735, tapa pelo y frente, no las cejas | La hora iba en renglón propio en cada burbuja y la conversación llegaba a y 830 (casi a las cejas): ahora la hora flota a la derecha en el último renglón; iniciales de "Mamá de Sofi" salían "MD": ahora toman las palabras con mayúscula ("MS") |
| `qa-card` | Bien; con la respuesta de ejemplo (18 palabras) queda completa 1.25 s antes de salir: respuestas más largas se comprimen, subir `--duration` | El signo "?" decorativo pisaba la última palabra del primer renglón de la pregunta: la pregunta deja margen a la derecha |
| `poll` | Bien con 3 opciones (vertical) y con 2 en 1920×1080 (`x_pct=50`, `top_pct=20`, `at` por opción) | — |
| `dm-window` | Bien: 3 renglones, termina en ~y 650 | — |
| `emoji-burst` | Bien con la persona al centro: el chorro izquierdo sube por el hueco entre el borde y la mejilla. Si la persona se inclina hacia el chorro, le roza la mejilla; `right`/`both` en primer plano pasan sobre la oreja | Emojis de 76 a 84 px (se perdían en el cuadro completo); chorro izquierdo de x 162 a 130, `spread` de 170 a 120 y vaivén menor: con lo anterior rozaba la cara aun con la persona al centro; los nombres de fuentes de emoji en el CSS hacían fallar `hyperframes lint` (`font_family_without_font_face`): se quitaron, el navegador cae solo a la fuente de emoji del sistema como en `notif-stack` |

También probado: `chat-thread` con `at` tardíos en 3.5 s (se comprime y queda
completo 1.2 s antes de salir) y `emoji-burst` con `side=both` y etiqueta.

## Hallazgos

- **Conversaciones caben arriba con 4 mensajes cortos.** Con encabezado, 4
  burbujas de 1–2 renglones llegan a ~y 735. Un quinto mensaje o textos de 3
  renglones bajan a la cara: mejor partir la conversación en dos efectos.
- **`emoji-burst` depende del encuadre.** No hay forma de saber de qué lado está
  la cara: `side` se elige viendo el cuadro (lado libre). En el tramo probado la
  persona se mueve entre centro e izquierda; con `side=left` el chorro roza la
  mejilla cuando se inclina hacia ese lado. Sugerencia para Creation-vids: no ponerlo en automático, que
  la decisión diga el lado.
- **Emojis a color.** Se dibujan con la fuente de emoji del sistema (Segoe UI
  Emoji en Windows, probado). En Linux/WSL no se probó: sin
  `fonts-noto-color-emoji` lo esperable es que salgan en cuadros o en blanco y
  negro. Aplica también a `notif-stack` y al 🏊 de `chat-thread`.
- **Altura que crece (`qa-card`, `dm-window`).** La respuesta y el mensaje nuevo
  se despliegan con `height: "auto"` de GSAP: se mide al llegar a ese momento,
  así que una fuente de marca que carga tarde no deja texto cortado.
- **Nada imita una app.** Sin logos ni colores de WhatsApp/Instagram; el verde
  "en línea" es el `accent`. Usar solo mensajes reales y nombres de pila o
  iniciales.
- `hyperframes lint` da el aviso conocido `nested_structure_needs_subcomposition`
  en los de tarjeta; no afecta el render. `emoji-burst` pasa limpio.

## Pendiente

- Probar con la fuente de marca (`--font-file`) desde Creation-vids.
- Revisar en WSL (render de Linux) que los emojis salgan a color.
