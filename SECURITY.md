# Política de seguridad

## Cómo avisar de un fallo de seguridad

**No lo publiques en una incidencia ni en las conversaciones.** Usa el aviso privado de
GitHub:
[Security → Report a vulnerability](https://github.com/maanuuvegasCreator/soia/security/advisories/new).
Solo lo ve el equipo.

Cuéntanos:

- qué parte afecta (la imagen del sistema, el asistente y sus herramientas, el instalador,
  la firma o las actualizaciones, la web…);
- cómo reproducirlo, paso a paso;
- qué podría hacer alguien que lo aprovechara;
- la versión: la salida de `cat /etc/os-release` y de `bootc status`.

No incluyas contraseñas, claves ni datos personales, tampoco los tuyos.

## Qué pasa después

1. Te contestamos en el propio aviso para confirmar que lo hemos recibido.
2. Lo reproducimos, lo arreglamos y publicamos una versión nueva firmada. Los equipos la
   reciben en su actualización automática.
3. Publicamos el aviso cuando el arreglo ya está disponible, con tu nombre si quieres.

Somos un equipo pequeño: no podemos prometer plazos, pero los fallos de seguridad van
siempre delante del resto del trabajo.

## Qué nos interesa especialmente

S.O.I.A. hace promesas concretas, y un fallo que rompa una de ellas es grave:

- que el asistente de IA o el motor del modelo **lleguen a la red**, aunque sea
  indirectamente (están aislados por systemd: ver [docs/arquitectura.md](docs/arquitectura.md));
- que el asistente ejecute algo **fuera de su catálogo de herramientas** o se salte la
  confirmación de un cambio;
- que el sistema acepte una imagen o un modelo **sin nuestra firma**
  ([docs/firma.md](docs/firma.md));
- que el sistema se conecte a algún sitio que **no esté en**
  [docs/conexiones.md](docs/conexiones.md).

## Versiones con soporte

Solo la última versión publicada (la que sale de la rama `produccion`). Si algo va mal tras
actualizar, `sudo bootc rollback` vuelve a la anterior mientras lo arreglamos.
