# Optimización según el hardware (fase 5)

S.O.I.A. se ajusta al equipo en el que se instala, sin pedir nada y sin tocar lo que el
usuario elija. Decisión de diseño: [arquitectura.md, decisión 42](arquitectura.md#decisiones).

## Memoria comprimida (zram) · `f5-zram`

Fedora ya crea un intercambio en RAM comprimida (`/dev/zram0`, tan grande como la RAM y
hasta 8 GiB; solo ocupa lo que se usa). S.O.I.A. lo ajusta:

| Ajuste | Fedora | S.O.I.A. | Por qué |
|---|---|---|---|
| Compresión | `lzo-rle` | `zstd` | Comprime bastante más (cabe más en la misma RAM) con un coste de CPU asumible. |
| `vm.swappiness` | 60 | 180 | El intercambio es RAM, no disco: compensa usarlo antes que tirar la caché de archivos. |
| `vm.page-cluster` | 3 | 0 | En disco convenía leer páginas en bloque; en RAM, no. |
| `vm.watermark_boost_factor` | 15000 | 0 | Menos picos de liberación de memoria (tirones). |
| `vm.watermark_scale_factor` | 10 | 125 | Liberar memoria antes y de forma gradual. |

Archivos: `/usr/lib/systemd/zram-generator.conf.d/50-soia.conf` y
`/usr/lib/sysctl.d/60-soia-zram.conf`.

**Comprobar:** `zramctl` (columna ALGORITHM = `zstd`) y `sysctl vm.swappiness`.

**Volver a lo de Fedora** (y reiniciar):

```bash
sudo ln -s /dev/null /etc/systemd/zram-generator.conf.d/50-soia.conf
sudo touch /etc/sysctl.d/60-soia-zram.conf   # un archivo vacío en /etc anula el de /usr
```

## Perfil del equipo · `f5-perfiles`

`soia-perfil.service` se ejecuta en cada arranque, antes de la pantalla de inicio de sesión,
sin red y sin privilegios (root sin ninguna capacidad). Lee el hardware (el mismo detector que la IA,
`python -m soia_core hardware`) y decide:

| Perfil | Cuándo | Qué cambia |
|---|---|---|
| `ligero` | Menos de 6 GiB de RAM, o 2 núcleos lógicos o menos | Animaciones a la mitad de duración, sin desenfoque ni transparencias de KWin, y Baloo indexa solo los nombres de archivo (no el contenido). |
| `equilibrado` | El resto | Nada. |
| `potente` | 15 GiB o más y 8 núcleos lógicos o más | Nada (de momento). |

Cómo se aplica sin pisar al usuario: el servicio deja los valores en
`/run/soia-perfil/xdg/` (memoria, se borra al apagar) y
`/etc/xdg/plasma-workspace/env/soia-perfil.sh` añade esa carpeta a `XDG_CONFIG_DIRS` al
abrir la sesión de Plasma. KDE lee la configuración en este orden: `~/.config` (lo que el
usuario elige en Preferencias del sistema, **siempre gana**), después `/run/soia-perfil/xdg`
y por último `/etc/xdg`.

**Comprobar:** `cat /run/soia-perfil/perfil.json` (perfil y motivo) o
`PYTHONPATH=/usr/share/soia/core python3 -P -m soia_core perfil`.

**Fijarlo o quitarlo** (el cambio se nota al reiniciar):

```bash
echo ligero  | sudo tee /etc/soia/perfil   # ligero | equilibrado | potente
echo ninguno | sudo tee /etc/soia/perfil   # no aplicar ningún perfil
sudo rm /etc/soia/perfil                     # volver a la detección automática
```

## Modo juego y modo batería · `f5-modos`

Se piden al asistente («voy a jugar», «necesito que dure la batería»). Es la herramienta
`device_mode` del catálogo: el asistente lo propone, se aplica al confirmar y se puede
deshacer desde el historial.

| Modo | Perfil de energía | Indexación de archivos (Baloo) |
|---|---|---|
| Juego | rendimiento | en pausa |
| Batería | ahorro | en pausa |

Deshacer vuelve a poner el perfil de antes y reanuda Baloo **solo si estaba en marcha**
(si la persona lo tenía en pausa, se respeta). El perfil de energía solo se puede cambiar
desde la sesión del escritorio (polkit), igual que con el applet de batería de KDE.

## Pendiente

- `f5-drivers-gpu`: controladores de GPU (NVIDIA) según lo detectado.
- `f5-medicion-pc-antiguo`: medir antes y después en un PC antiguo real.
