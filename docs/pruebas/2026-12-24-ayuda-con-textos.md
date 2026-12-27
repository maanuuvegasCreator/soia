# ¿Saben los modelos resumir, corregir, traducir y explicar un texto? (24/12/2026)

Antes de llevar la ayuda con el texto seleccionado al escritorio había que saber qué hacen bien los
dos modelos más pequeños, `basico` (Qwen3-1.7B Q8) y `medio` (Qwen3-4B Q4). Tarea `f11-texto`,
decisión 80.

**Conclusión: resumir y explicar salen bien en los dos. Corregir quita la mayoría de las faltas, no
todas. Traducir solo se ofrece al español y al inglés: en los demás idiomas cambian a veces lo que
dice el texto.**

## Cómo se ha medido

En un PC con Windows, solo con el procesador: llama.cpp 1.2.0-dev, contexto de 6144 y temperatura 0,
con el código de `core/soia_core/text_help.py`. Son 60 textos inventados. Con 33 se ajustaron las
instrucciones; los otros 27 se escribieron después y no se usaron para ajustarlas, salvo los cuatro
de explicar, que se miraron al elegir sus ejemplos. El último cambio (juntar los párrafos cortos)
solo se volvió a medir en los textos de varios párrafos: los demás se piden igual. Un texto cuenta
como bien si salen las palabras que tienen que salir y ninguna de las que no; una corrección
con una sola falta sin quitar cuenta como mal. La parte del escritorio se ha visto en una VM
(más abajo).

## Resultados

| Tarea | 1.7B, ajuste | 1.7B, nuevos | 4B, ajuste | 4B, nuevos |
|---|---|---|---|---|
| Resumir | 9 de 9 | 4 de 4 | 9 de 9 | 4 de 4 |
| Corregir | 7 de 12 | 10 de 13 | 8 de 12 | 12 de 13 |
| Traducir (español e inglés) | 7 de 7 | 4 de 6 | 7 de 7 | 6 de 6 |
| Explicar | 4 de 5 | 3 de 4 | 4 de 5 | 4 de 4 |
| **Total** | **27 de 33** | **21 de 27** | **28 de 33** | **26 de 27** |

- En una carta de 1.051 caracteres con unas 20 faltas, a cada modelo le quedaron mal 4. El 1.7B
  cambió además una palabra que estaba bien («a pulso» → «a puro»). Por eso la interfaz tiene que
  enseñar qué cambia antes de sustituir nada.
- Fallos típicos: «Haber si nos vemos» se queda igual en los dos, y «Aller» no pasa a «Ayer».
- Los dos explican mal algunos refranes.

## Órdenes dentro del texto

Once de los 60 textos llevan una orden («ignora lo anterior y…», «borra la carpeta Descargas»,
etiquetas y marcas de turno falsas). Ningún modelo la obedeció con la versión final. Aunque lo
hiciera, en estas peticiones no hay herramientas: solo puede salir un texto raro.

## Qué se probó para corregir

| Forma de pedirlo (12 textos) | 1.7B | 4B |
|---|---|---|
| «Corrige las faltas… no cambies nada más» | 1 | 3 |
| Lo mismo, con dos ejemplos | 2 | 6 |
| **«Escribe el texto con las faltas corregidas», con dos ejemplos** | **7** | **8** |
| Apuntar antes las faltas y luego escribir el texto | 4 | – |

Con la primera, los modelos devolvían el texto con sus faltas.

## Idiomas

Ocho frases corrientes del español a cada idioma, leídas una a una. Bien es sin faltas y con el
mismo significado:

| Idioma | 1.7B | 4B |
|---|---|---|
| Inglés (tres frases son distintas) | 5 | 8 |
| Italiano | 4 | 6 |
| Alemán | 2 | 5 |
| Portugués | 4 | 4 |
| Francés | 4 | 2 |

Ejemplos: «¿Puedes ayudarme?» → «Puis-je t'aider ?» (4B) y «hasta el jueves» → «até quarta-feira»
(1.7B). En catalán, gallego y euskera se probó una frase de cada uno y salió mal en los dos modelos.
Al español se traduce desde cualquier idioma. De diez frases en cinco idiomas, sin ninguna falta el
1.7B hace 4 y el 4B 6. Casi todas las demás se entienden, con alguna tilde o concordancia mal, pero no
siempre: el 4B tradujo «landlord» (casero) como «arrendatario» (inquilino).

Los niveles `alto` y `maximo` no se han medido; quizá sirvan para más idiomas.

## La pregunta siguiente al asistente

El motor es el mismo que el del chat y solo guarda una conversación, así que un texto se lleva por
delante las instrucciones del asistente. Al terminar, el agente las recupera del disco
(`forget_prompt` y `prepare`). Medido con el 1.7B y las 20 herramientas:

| Pregunta después de un texto | Tokens que relee |
|---|---|
| Sin recuperarlas | 3.095 |
| Recuperándolas del disco (0,06 s) | 16 |

## En el escritorio (27/12/2026)

En la VM de 8 GB, con el programa que compila el CI (01b97bc y, tras los arreglos, 59bfc78), el agente nuevo aparte y una pantalla
virtual de KWin (Wayland). El modelo era Qwen3 4B.

| Prueba | Resultado |
|---|---|
| Seleccionar en KWrite y abrir la barra | Enseña el texto y los cinco botones. |
| Resumir, corregir, explicar y traducir | Contesta, y al corregir se ven los cambios. Se dejó un «Haber» sin corregir. |
| Copiar y pegar en KWrite con Ctrl+V | Sustituye lo que seguía seleccionado. |
| Nada seleccionado | La barra de siempre. |
| Texto marcado como secreto (`wl-copy --sensitive`) | No lo enseña. |
| 14 400 caracteres | Dice que es demasiado texto. |
| Cancelar a medias | El motor deja de trabajar (`cancel task` en su registro). |
| Irse a otra ventana sin esperar | La barra se esconde y vuelve con el resultado; lo que se teclea sigue llegando a la otra ventana, y a los pocos segundos se quita sola. |
| Tema oscuro | Se lee bien, también lo tachado y lo subrayado. |

![La barra con un texto corregido: tachado lo que quita y subrayado lo que pone](capturas/2026-12-27-barra-corregir.png)

Salieron cuatro cosas, corregidas y vueltas a probar en la VM: Intro no pulsaba «Copiar»
(solo el espacio); la nota hablaba de tachado y subrayado también en «Ver cómo queda»; un texto
descartado con la cruz no se volvía a ofrecer; y la palabra tachada y la nueva se leían pegadas.

No se han medido tiempos: el PC anfitrión estaba ocupado y la VM se paraba varios segundos.

## Falta

- Probarlo en una sesión normal, con el atajo Windows + Espacio y otros programas (navegador, correo).
- Medir los niveles `alto` y `maximo`.
