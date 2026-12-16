# S.O.I.A.: kickstart PARCIAL de la ISO pública (Anaconda lo usa como valores por defecto).
# - Idioma, teclado y zona horaria preseleccionados; se pueden cambiar en el instalador.
# - SIN usuario ni disco: Anaconda obliga a crear la cuenta y a elegir dónde instalar.
# - Instala nuestra imagen desde la propia ISO (containers-storage, verificada por el CI al
#   meterla) y deja el sistema siguiendo ghcr.io: las actualizaciones exigen nuestra firma
#   (policy.json y enforce-container-sigpolicy de /usr/lib/bootc/install/20-soia.toml).
# La comprobación de CI image/tests/check_iso_publica.py revisa este archivo.
lang es_ES.UTF-8
keyboard --vckeymap=es --xlayouts='es'
timezone Europe/Madrid --utc
bootc --source-imgref containers-storage:@SOIA_IMAGE_REPO@:latest --target-imgref @SOIA_IMAGE_REPO@:latest
