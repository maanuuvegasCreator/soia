# S.O.I.A.: kickstart PARCIAL de la ISO pública (Anaconda lo usa como valores por defecto).
# - Idioma, teclado y zona horaria preseleccionados; se pueden cambiar en el instalador.
# - SIN usuario ni disco: Anaconda obliga a crear la cuenta y a elegir dónde instalar.
# - Instala nuestra imagen desde la propia ISO (containers-storage, verificada por el CI al
#   meterla) y deja el sistema siguiendo ghcr.io.
# - Cada actualización pasa por /etc/containers/policy.json (default: reject + nuestra firma).
#   El %post marca además el origen como ostree-image-signed, como hace 20-soia.toml en el
#   disco de pruebas: bootc se niega a actualizar si la política por defecto llegara a ser
#   insecureAcceptAnything, y `bootc status` muestra la firma. Hace falta aquí porque
#   Anaconda ejecuta `bootc install` desde ESTE instalador, que no lleva 20-soia.toml: sin
#   el %post queda ostree-unverified-registry (visto en VM el 17/12/2026; docs/firma.md).
# La comprobación de CI image/tests/check_iso_publica.py revisa este archivo.
lang es_ES.UTF-8
keyboard --vckeymap=es --xlayouts='es'
timezone Europe/Madrid --utc
bootc --source-imgref containers-storage:@SOIA_IMAGE_REPO@:latest --target-imgref @SOIA_IMAGE_REPO@:latest

%post --erroronfail
# Apunta el sistema instalado a la imagen de GHCR y lo marca para verificar siempre la firma.
# No descarga nada: solo reescribe el origen del despliegue recién instalado.
bootc switch --mutate-in-place --transport registry --enforce-container-sigpolicy @SOIA_IMAGE_REPO@:latest
%end
