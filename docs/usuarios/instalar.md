# Instalar S.O.I.A.

[← Guía de S.O.I.A.](README.md)

> ## ⚠️ La instalación borra el disco que elijas
>
> Todo lo que haya en ese disco (documentos, fotos, Windows…) se pierde y no se puede
> recuperar. Instala en una **máquina virtual**, en un ordenador de pruebas o en un disco
> vacío, y haz antes una copia de seguridad de lo que te importe.

## Lo que necesitas

- Un ordenador de 64 bits (Intel o AMD). Con **8 GB de memoria** el asistente puede usar
  un modelo mediano; con menos funciona igual, con uno más pequeño y algo menos listo.
- Unos **40 GB** de disco libres.
- Un **USB de 8 GB** o más (se borra entero), o un programa de máquinas virtuales como
  VirtualBox.
- **Conexión a internet** la primera vez que arranques: así se instalan las aplicaciones y
  se descarga el modelo del asistente. Después, el asistente funciona sin conexión.

## 1. Descargar la ISO

Mientras S.O.I.A. está en desarrollo, la ISO se descarga de GitHub (necesitas una cuenta
gratuita e iniciar sesión):

1. Entra en [Construir imagen](https://github.com/maanuuvegasCreator/soia/actions/workflows/build.yml?query=branch%3Aproduccion+is%3Asuccess)
   y abre la ejecución más reciente (arriba del todo).
2. Baja hasta **Artifacts** y descarga `soia-iso-…`. Es un `.zip` con la ISO y un archivo
   `SHA256SUMS`. Descomprímelo.
3. **Comprueba que la descarga está bien** (recomendado):
   - Windows (PowerShell): `Get-FileHash .\soia-*.iso -Algorithm SHA256` y compara el
     resultado con el número que hay en `SHA256SUMS`.
   - Linux: `sha256sum -c SHA256SUMS` debe decir `La suma coincide` (o `OK`).

## 2a. Probarlo en una máquina virtual (lo más seguro)

En VirtualBox: crea una máquina de tipo **Linux / Fedora (64-bit)**, con **8 GB** de
memoria, **4 procesadores**, **EFI activado** y un disco de **40 GB**, y pon la ISO en la
unidad óptica. La guía paso a paso, con todos los detalles, está en
[pruebas-virtualbox.md](../pruebas-virtualbox.md).

## 2b. Grabar la ISO en un USB (para un ordenador real)

- **Fedora Media Writer** (Windows, macOS y Linux; la opción más sencilla): descárgalo de
  [fedoraproject.org](https://fedoraproject.org/workstation/download), elige *Select .iso
  file*, la ISO de S.O.I.A., tu USB y pulsa **Write**.
- **Rufus** (Windows): elige tu USB y la ISO, pulsa **EMPEZAR** y, cuando pregunte el modo,
  elige **«Escribir en modo Imagen DD»**.

Después, arranca el ordenador desde el USB. Normalmente se elige pulsando **F12**, **F11**,
**F8** o **Esc** nada más encenderlo (depende del fabricante).

## 3. Instalar

<p align="center"><img src="../pruebas/capturas/2026-12-17-instalador-resumen.png" alt="Resumen de la instalación de SOIA, en español" width="640"></p>

El instalador ya viene en **español**, con el teclado español y la hora de Madrid. Si
necesitas otro idioma o zona, cámbialo en la primera pantalla.

1. **Destino de la instalación:** elige el disco. Comprueba **dos veces** el modelo y el
   tamaño: es el que se va a borrar.
2. **Creación de usuario:** escribe tu nombre y una contraseña, y deja marcada la opción de
   **administrador** (la necesitarás para instalar aplicaciones o apagar la IA).
3. Pulsa **Comenzar la instalación**. Tarda unos minutos.
4. Al terminar, **Reiniciar sistema** y quita el USB (o la ISO de la máquina virtual).

## 4. El primer arranque

- Inicia sesión con el usuario que creaste. No hay más preguntas: todo se configuró en el
  instalador.
- Con internet, en unos **minutos** aparecen solas **Firefox**, **LibreOffice** y **VLC**.
  Si no había conexión, se instalan cuando la haya.
- El **modelo del asistente** se descarga solo, también a los pocos minutos y solo en redes
  que no sean de datos móviles. Ocupa entre 1,8 y 9 GB según tu equipo, así que la primera
  vez puede tardar. Mientras tanto, el asistente aún no puede responder.

Siguiente: [el asistente](asistente.md).
