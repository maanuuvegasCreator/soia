"""Logotipo PROVISIONAL de S.O.I.A. para la barra lateral del instalador (Anaconda).

Sustituye la imagen dentro del contenedor instalador (no se toca ningún paquete de Fedora en
el sistema instalado). Mismo tamaño que la original; texto blanco con la fuente sans del
sistema y un anillo como el del fondo de pantalla. Licencia del dibujo: CC-BY-SA-4.0, como
el fondo (image/art/LICENCIA-ARTE.md).
Uso: python3 generar_logo.py /usr/share/anaconda/pixmaps/sidebar-logo.png
"""

import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

destino = sys.argv[1]
with Image.open(destino) as original:
    ancho, alto = original.size
print(f"logo original: {ancho}x{alto}")

fuente_archivo = subprocess.run(
    ["fc-match", "-f", "%{file}", "sans:bold"], capture_output=True, text=True, check=True
).stdout
logo = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
dibujo = ImageDraw.Draw(logo)

# Anillo a la izquierda (como los del fondo de pantalla).
lado = int(alto * 0.62)
margen_y = (alto - lado) // 2
dibujo.ellipse([4, margen_y, 4 + lado, margen_y + lado], outline=(255, 255, 255, 255), width=max(3, lado // 9))

# Texto "SOIA", lo más grande que quepa en el espacio restante.
x_texto = 4 + lado + max(6, lado // 4)
espacio = ancho - x_texto - 4
tam = alto
while tam > 8:
    fuente = ImageFont.truetype(fuente_archivo, tam)
    caja = dibujo.textbbox((0, 0), "SOIA", font=fuente)
    if caja[2] - caja[0] <= espacio and caja[3] - caja[1] <= alto * 0.7:
        break
    tam -= 1
caja = dibujo.textbbox((0, 0), "SOIA", font=fuente)
y_texto = (alto - (caja[3] - caja[1])) // 2 - caja[1]
dibujo.text((x_texto, y_texto), "SOIA", font=fuente, fill=(255, 255, 255, 255))
logo.save(destino)
print(f"logo SOIA escrito en {destino} ({ancho}x{alto}, fuente {fuente_archivo}, {tam} px)")
