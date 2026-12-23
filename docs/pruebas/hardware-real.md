# Prueba de S.O.I.A. en hardware real

Para quien quiera probar S.O.I.A. en un ordenador físico. Es **opcional**: el equipo no tiene uno
libre y esta prueba quedó fuera de alcance ([decisión 60](../arquitectura.md)), así que cualquier
resultado es información nueva. Tiempo estimado: 1 hora.

> ## ⚠️ AVISO: LA INSTALACIÓN BORRA EL DISCO QUE ELIJAS
>
> **Todo lo que haya en el disco donde instales S.O.I.A. se pierde: documentos, fotos,
> Windows, otras particiones. No hay forma de recuperarlo.**
>
> - Usa un equipo de pruebas o un disco que esté vacío, o haz antes una copia de seguridad.
> - En el paso "Destino de la instalación", comprueba **dos veces** el modelo y el tamaño
>   del disco seleccionado.
> - Si el equipo tiene varios discos, desconecta los que no quieras tocar.

## 1. Descargar y comprobar la ISO

1. Abre la [página de descarga](https://github.com/maanuuvegasCreator/soia/releases/latest) y baja
   todos los trozos (`.iso.001`, `.iso.002`…) en la misma carpeta. No hace falta cuenta.
2. Únelos y comprueba la suma con las órdenes que trae esa página, ya escritas para esa versión.
   Si la suma no coincide, no sigas: vuelve a bajar los trozos.

## 2. Grabar la ISO en un USB (8 GB o más; se borra entero)

**Opción A — Fedora Media Writer** (Windows, macOS y Linux; la más sencilla):
1. Descárgalo de <https://fedoraproject.org/workstation/download> ("Fedora Media Writer").
2. "Select .iso file" → elige `soia-<versión>-x86_64.iso` → elige el USB → **Write**.

**Opción B — Rufus** (Windows):
1. Descárgalo de <https://rufus.ie>.
2. Dispositivo: tu USB. Selección de arranque: la ISO de SOIA. Pulsa **EMPEZAR**.
3. Cuando pregunte el modo, elige **"Escribir en modo Imagen DD"** (no el modo ISO).

**Opción C — Linux, con `dd`** (cuidado: escribir en el disco equivocado lo borra):
```bash
lsblk -d -o NAME,SIZE,TRAN,MODEL        # identifica el USB (TRAN=usb), p. ej. /dev/sdX
sudo dd if=soia-<versión>-x86_64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

## 3. Instalar

1. Arranca desde el USB (tecla de menú de arranque: F12, F11, F8 o Esc según el fabricante).
   Si el equipo tiene **Secure Boot**, prueba primero con él activado y anota el resultado.
2. En el instalador: idioma, teclado y zona ya vienen en español / Madrid. **Destino de la
   instalación** → elige el disco (relee el aviso de arriba) → **Creación de usuario**
   (marca "administrador") → **Comenzar la instalación**.
3. Al terminar, **Reiniciar sistema** y quita el USB cuando el equipo se apague.

## 4. Lista de pruebas

Marca cada punto y anota en la *issue* "Prueba hardware real <modelo>" lo que falle.

| # | Prueba | Cómo |
|---|---|---|
| H.1 | El equipo arranca SOIA sin el USB | Aparece "SOIA" en el menú de arranque y llega a la pantalla de inicio de sesión. |
| H.2 | **Wifi** | Icono de red (abajo a la derecha) → conecta a una wifi con contraseña → abre una web en Firefox. |
| H.3 | **Sonido** | Reproduce un vídeo o un audio en VLC o Firefox; sube y baja el volumen con las teclas. |
| H.4 | **Suspender / reanudar** | Menú de inicio → Suspender. Espera 1 minuto y despierta (tecla o tapa). La sesión vuelve tal cual, con wifi y sonido. |
| H.5 | **Teclado físico español** | En Konsole o KWrite: `ñ Ñ ç ¿ ¡ € @ # ~ \| [ ] { }` y las tildes `á é í ó ú ü`. |
| H.6 | **Batería** (portátil) | El icono de batería muestra el porcentaje; al desenchufar pasa a "descargando". |
| H.7 | **Brillo** (portátil) | Teclas de brillo de la pantalla. |
| H.8 | Pantalla y gráfica | Resolución nativa correcta; mover ventanas va fluido. |
| H.9 | Aplicaciones | A los ~5 min de arrancar con red aparecen Firefox, LibreOffice y VLC. |
| H.10 | **Informe de hardware** | En Konsole: `soia-informe-hardware` (pide la contraseña de administrador). Genera `~/informe-hardware-soia.txt`. Revísalo y adjúntalo a la *issue*: no lleva números de serie, MAC ni tu nombre de usuario. |
| H.11 | Privacidad | `sudo soia-privacy-check`: nada en rojo. |
| H.12 | Actualizar y volver atrás | `sudo bootc upgrade` (puede decir que no hay nada nuevo), y si hay versión nueva, reinicia y prueba `sudo bootc rollback` + reinicio. |
| H.13 | Contenedores (toolbox) | En Konsole: `toolbox create` y luego `toolbox enter` (descarga ~1 GB). En la VM de pruebas el equipo virtual se congelaba durante esa descarga; anota si en hardware real termina bien. |

## 5. Al terminar

- Si todo está bien, cuéntalo en
  [Lo he probado](https://github.com/maanuuvegasCreator/soia/issues/new?template=beta.yml) con el modelo del equipo.
- Si algo falla, la *issue* con el informe de hardware y el número del punto basta para
  investigarlo.
