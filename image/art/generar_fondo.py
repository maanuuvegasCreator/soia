"""Genera el fondo de pantalla provisional de S.O.I.A.

Obra original del proyecto, sin recursos de terceros. Licencia: CC-BY-SA-4.0 (ver LICENCIA-ARTE.md).

Uso (requiere Pillow):
    python image/art/generar_fondo.py

Escribe el paquete de fondo de Plasma en
image/system_files/usr/share/wallpapers/SOIA/contents/images/<ancho>x<alto>.png
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

# Paleta: azul noche → verde azulado (sobrio, legible con iconos claros encima).
TOP_LEFT = (11, 30, 58)
BOTTOM_RIGHT = (15, 118, 110)
GLOW = (94, 234, 212)

SIZES = [(3840, 2160), (2560, 1600)]
OUT_DIR = (
    Path(__file__).resolve().parents[1]
    / "system_files/usr/share/wallpapers/SOIA/contents/images"
)


def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


def render(width: int, height: int) -> Image.Image:
    # Degradado diagonal, calculado a baja resolución y escalado (suave y rápido).
    small_w, small_h = 384, round(384 * height / width)
    grad = Image.new("RGB", (small_w, small_h))
    px = grad.load()
    for y in range(small_h):
        for x in range(small_w):
            t = (x / small_w * 0.6) + (y / small_h * 0.4)
            px[x, y] = lerp(TOP_LEFT, BOTTOM_RIGHT, min(1.0, t))
    img = grad.resize((width, height), Image.Resampling.BICUBIC)

    # Halo suave a la derecha.
    glow = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(glow)
    cx, cy, r = int(width * 0.72), int(height * 0.45), int(height * 0.42)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(height // 8))
    img = Image.composite(Image.new("RGB", (width, height), GLOW), img, glow)

    # Anillos concéntricos finos ("órbitas"), semitransparentes.
    rings = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(rings)
    stroke = max(2, height // 540)
    for i, scale in enumerate((0.30, 0.44, 0.60)):
        rr = int(height * scale)
        alpha = 60 - i * 15
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(255, 255, 255, alpha), width=stroke)
    # Un punto sobre la órbita media.
    ang = math.radians(215)
    rr = int(height * 0.44)
    px_, py_ = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
    dot = max(6, height // 150)
    d.ellipse((px_ - dot, py_ - dot, px_ + dot, py_ + dot), fill=(255, 255, 255, 170))

    img = Image.alpha_composite(img.convert("RGBA"), rings).convert("RGB")
    return img


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for w, h in SIZES:
        path = OUT_DIR / f"{w}x{h}.png"
        render(w, h).save(path, optimize=True)
        print(f"escrito {path} ({path.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
