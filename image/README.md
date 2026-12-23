# image/ — imagen bootc de S.O.I.A.

| Ruta | Qué es |
|---|---|
| `Containerfile` | Define la imagen. Deriva de `ghcr.io/ublue-os/kinoite-main:45` y ejecuta `build_files/build.sh`. Contexto: la raíz del repo. |
| `build_files/` | `build.sh` y los pasos `NN-*.sh` (identidad, firma, privacidad, idioma, escritorio, apps). Se montan, no se copian a la imagen. |
| `system_files/` | Árbol de archivos que se copia tal cual sobre `/`. |
| `tests/smoke.sh` | Prueba de humo sobre la imagen construida (CI y local). |
| `tests/arranque.sh` | Prueba de arranque: instala la imagen en un disco virtual, la enciende con QEMU y comprueba que llega a la pantalla de inicio sin servicios fallidos (CI y local, `just test-arranque`). |
| `tests/actualizacion.sh` | Prueba de actualización: de la versión publicada a la nueva, y vuelta atrás con `soia-version`, con su pausa de las actualizaciones (CI y local, `just test-actualizacion`). |
| `tests/iso.sh` | Prueba de la ISO: la instala sola en una VM sin internet y con 4 GB, y enciende lo instalado (CI y local, `just test-iso`). |
| `tests/vm.sh` | Lo que comparten las tres: instalar, encender, entrar y comprobar. |
| `tests/check-conexiones.sh` | Comprueba que `docs/conexiones.md` y `conexiones.list` coinciden. |
| `disk_config/vm.toml` | bootc-image-builder: qcow2/VMDK de **pruebas** (usuario `soia` sin contraseña, solo con la clave SSH de pruebas). |
| `installer/` | Contenedor instalador de la **ISO pública** (osbuild/image-builder, `generic-iso`): Anaconda, kickstart parcial, menú y marca SOIA. `bootc-en-disco.sh` lleva sus archivos temporales al disco para que baste con 4 GB de memoria. |
| `art/` | Generador del fondo de pantalla y su licencia (CC-BY-SA-4.0). |

Construir y probar: ver la sección "Probar en local" del [README principal](../README.md)
o ejecutar `just` en la raíz del repo para listar las recetas.

## Notas sobre `system_files/`

- `/etc` y `/var` son estado de la máquina en un sistema bootc: lo que pongas en `etc/` solo
  es un valor por defecto (se fusiona en la primera instalación) y `var/` no se actualiza nunca
  tras instalar. Lo que deba llegar con cada actualización va en `usr/`.
- `usr/share/soia/` está reservado para los datos propios de S.O.I.A.
