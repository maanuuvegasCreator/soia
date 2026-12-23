#!/usr/bin/env python3
"""Escribe el texto de la página de descarga de una versión, con las órdenes ya listas para copiar.

Uso: notas_version.py <carpeta que deja partir-iso.sh>
"""

import sys
from pathlib import Path

GUIDE = "https://github.com/maanuuvegasCreator/soia/blob/produccion/docs/usuarios"

# Cada párrafo va en una sola línea: en las versiones, GitHub dibuja cada salto de línea.
TEXT = """\
**S.O.I.A. es un sistema operativo libre con un asistente de IA que funciona dentro de tu ordenador.** Esta es una beta: pruébala en una máquina virtual o en un ordenador de pruebas.

> ⚠️ **Instalarla borra el disco que elijas**, con todo lo que tenga. Solo la hemos probado en máquinas virtuales: en un ordenador físico puede que algo no funcione.

## Descargar

GitHub no admite archivos tan grandes, así que la ISO va en **{total} trozos**. Necesitas unos {space} GB libres para bajarlos y unirlos, y un ordenador de 64 bits con **4 GB de memoria** como mínimo (mejor 8).

1. **Descarga los {total} trozos** en la misma carpeta. Están abajo, en *Assets*:
{part_list}
2. **Abre una terminal en esa carpeta.** En Windows 11: botón derecho en un hueco vacío de la carpeta → *Abrir en Terminal*.
3. **Únelos.** Copia la orden de tu sistema, pégala y pulsa Intro.

   Windows:
   ```
   cmd /c copy /b {parts_plus} {iso}
   ```
   Linux o macOS:
   ```
   cat {parts} > {iso}
   ```
4. **Comprueba que ha salido bien.**

   Windows:
   ```
   Get-FileHash {iso}
   ```
   Linux:
   ```
   sha256sum {iso}
   ```
   macOS:
   ```
   shasum -a 256 {iso}
   ```
   Tiene que salir este número, en mayúsculas o en minúsculas:
   ```
   {sha}
   ```
   Si no coincide, algún trozo se ha descargado mal: bájalos otra vez.

Ya puedes borrar los trozos. Ahora sigue la **[guía de instalación]({guide}/instalar.md)**.

## Después

- S.O.I.A. **se actualiza sola**: no hace falta descargar otra ISO para tener lo último.
- [Cómo se usa el asistente]({guide}/asistente.md) · [Problemas frecuentes]({guide}/problemas.md)
- **[Cuéntanos cómo te ha ido](https://github.com/maanuuvegasCreator/soia/issues/new?template=beta.yml)** en 3 minutos. El sistema no nos envía nada, así que solo sabemos lo que nos cuentes.

<details><summary>Comprobar la firma (opcional)</summary>

`SHA256SUMS` va firmado con la clave de S.O.I.A., [`cosign.pub`](https://github.com/maanuuvegasCreator/soia/blob/produccion/cosign.pub):

```
openssl dgst -sha256 -verify cosign.pub -signature SHA256SUMS.sig SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS
```

</details>
"""


def release_notes(folder: Path) -> str:
    """La primera línea de SHA256SUMS es la ISO entera; las demás, sus trozos en orden."""
    lines = (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    entries = [(line[:64], line[64:].lstrip(" *")) for line in lines]
    (sha, iso), parts = entries[0], [name for _, name in entries[1:]]
    if (
        not iso.endswith(".iso")
        or not parts
        or any(not p.startswith(f"{iso}.") for p in parts)
    ):
        raise SystemExit(f"SHA256SUMS no tiene la forma esperada: {lines}")
    size = sum((folder / name).stat().st_size for name in parts)
    return TEXT.format(
        total=len(parts),
        space=int(2 * size / 1e9) + 1,
        part_list="\n".join(f"   - `{name}`" for name in parts),
        parts_plus="+".join(parts),
        parts=" ".join(parts),
        iso=iso,
        sha=sha,
        guide=GUIDE,
    )


if __name__ == "__main__":
    sys.stdout.buffer.write(release_notes(Path(sys.argv[1])).encode())
