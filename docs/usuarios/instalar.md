# Instalar S.O.I.A.

[← Guía de S.O.I.A.](README.md)

> ## ⚠️ La instalación borra el disco que elijas
>
> Todo lo que haya en ese disco (documentos, fotos, Windows…) se pierde y no se puede
> recuperar. Instala en una **máquina virtual**, en un ordenador de pruebas o en un disco
> vacío, y haz antes una copia de seguridad de lo que te importe.
>
> Es una beta y **solo la hemos probado en máquinas virtuales**: en un ordenador físico puede que
> algo no funcione.

## Lo que necesitas

- Un ordenador de 64 bits (Intel o AMD) con **8 GB de memoria**. Con menos, la instalación de la
  beta publicada ahora (la 0.1.0 del 22 de diciembre) se corta a medias; la próxima se podrá
  instalar con 4 GB, y el asistente usará un modelo más pequeño y algo menos listo.
- Unos **40 GB** de disco libres.
- Un **USB de 8 GB** o más (se borra entero), o un programa de máquinas virtuales como
  VirtualBox.
- **Conexión a internet** la primera vez que arranques: así se instalan las aplicaciones y
  se descarga el modelo del asistente. Después, el asistente funciona sin conexión.

## 1. Descargar la ISO

Está en la **[página de descarga](https://github.com/maanuuvegasCreator/soia/releases/latest)**, gratis y sin
cuenta. La ISO ocupa casi 5 GB y va en varios trozos, porque GitHub no admite archivos tan grandes.
Necesitas unos 10 GB libres.

1. Descarga todos los trozos (`.iso.001`, `.iso.002`…) en la misma carpeta.
2. Únelos y comprueba el resultado con las órdenes que trae esa misma página: ya están escritas
   para tu versión, solo hay que copiarlas y pegarlas.
3. Borra los trozos y quédate con el archivo que acaba en `.iso`.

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
3. Pulsa **Comenzar la instalación**. Suele tardar entre 10 y 25 minutos. La **barra se queda quieta
   cerca del principio casi todo ese tiempo**, mientras copia el sistema, y al final avanza de golpe. Es
   normal: no lo apagues.
4. Al terminar, **Reiniciar sistema** y quita el USB (o la ISO de la máquina virtual).

## 4. El primer arranque

- Inicia sesión con el usuario que creaste. Sale una **bienvenida** de tres pasos que puedes
  saltar; no hay más preguntas, porque todo se configuró en el instalador.
- Con internet, en unos **minutos** aparecen solas **Firefox**, **LibreOffice** y **VLC**.
  Si no había conexión, se instalan cuando la haya.
- El **modelo del asistente** empieza a descargarse solo al minuto de encender, y solo en redes
  que no sean de datos móviles. Ocupa entre 1,8 y 9 GB según tu equipo, así que la primera
  vez puede tardar. Mientras tanto, el asistente aún no puede
  responder, y te dice cuánto falta.

Siguiente: [el asistente](asistente.md).
