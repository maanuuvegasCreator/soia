# Problemas frecuentes

[← Guía de S.O.I.A.](README.md)

## El asistente

**No responde o tarda mucho la primera vez.**
Es normal: la primera pregunta carga el modelo en memoria. En ordenadores sin tarjeta
gráfica dedicada, cada respuesta puede tardar de unos segundos a un minuto y medio. Si
nunca responde, mira los puntos siguientes.

**Acabo de instalar y no responde nada.**
Seguramente aún no tiene modelo: se descarga solo, con internet, unos minutos después de
arrancar, y ocupa entre 1,8 y 9 GB. Conéctate a una red que no sea de datos móviles y
espera: el propio asistente te dice cuánto falta. Si no había conexión, lo reintenta solo: a menudo al principio y luego cada 15 minutos.

**Dice que la IA está apagada o no abre.**
Comprueba si la apagaste: clic derecho en «Asistente SOIA» en el menú → **Encender la IA**,
o en la terminal `soia-ia estado`.

**Al pulsar «Hacerlo» dice que no tengo permiso.**
Instalar programas o cambiar el perfil de energía solo se permite a un usuario
**administrador** con la sesión abierta en el escritorio. Si tu usuario no es
administrador, pídeselo a quien lo sea.

**Hizo algo que no quería.**
Pulsa **Deshacer** en la conversación o en **Historial**. Recuerda que el asistente solo
cambia algo después de que pulses **Hacerlo**.

**El ordenador va lento con el asistente abierto.**
Mientras el modelo está cargado ocupa memoria (de 2 a 10 GB, según el modelo). Se libera solo a los 10
minutos sin preguntas. Si no lo usas nunca, puedes [apagar la IA](asistente.md#apagar-y-encender-la-ia).

## El sistema

**No aparecen Firefox, LibreOffice ni VLC.**
Se instalan solas unos minutos después del primer arranque **con internet**. Si arrancaste
sin conexión, se instalan cuando la haya (lo reintenta solo; como mucho, en 15 minutos).

**Después de una actualización algo falla.**
Vuelve a la versión anterior: Asistente → **Ajustes** → **Actualizaciones** → **Volver a la versión
anterior**, y reinicia ([qué cambia y qué no](sistema.md#volver-a-la-versión-anterior)). Tus archivos no se tocan.
Avísanos para que lo arreglemos (abajo).

**El teclado escribe mal la ñ o los símbolos.**
Menú de inicio → Preferencias del sistema → Teclado, y elige la distribución de tu
teclado (por ejemplo, *Español*).

**Firefox muestra un aviso la primera vez.**
Es el aviso de condiciones de uso de Mozilla. S.O.I.A. no lo acepta por ti; Firefox no
envía telemetría igualmente ([detalle](../apps.md)).

## Pedir ayuda o avisar de un fallo

- **Dudas:** pregunta en las [conversaciones de la comunidad](https://github.com/maanuuvegasCreator/soia/discussions). Hace falta una cuenta
  de GitHub, que es gratuita.
- **Un fallo:** abre una [incidencia](https://github.com/maanuuvegasCreator/soia/issues/new/choose)
  con la plantilla «Avisar de un fallo»: te pide qué hacías, qué esperabas y qué pasó. Si es
  un problema del hardware, adjunta el informe que genera la terminal con
  `soia-informe-hardware` (no incluye tu nombre, números de serie ni direcciones de red;
  revísalo antes de enviarlo).
- **Un fallo de seguridad:** no lo publiques. Avísanos en privado como explica la
  [política de seguridad](../../SECURITY.md).

S.O.I.A. no envía informes de errores por su cuenta: solo sabemos lo que tú nos cuentes.
Las normas de la comunidad están en [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md).
