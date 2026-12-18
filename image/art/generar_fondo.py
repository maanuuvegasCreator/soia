"""Genera el fondo de pantalla de S.O.I.A., en versión clara y oscura.

Obra original del proyecto, sin recursos de terceros. Licencia: CC-BY-SA-4.0 (ver LICENCIA-ARTE.md).

Idea: ondas amplias y suaves que se superponen como capas de seda, en los azules de S.O.I.A.
y un toque verde azulado, sobre un fondo casi liso. Sin textos ni logotipos: tiene que verse
bien detrás de cualquier ventana y con iconos claros u oscuros encima.

Uso (requiere Pillow):
    python image/art/generar_fondo.py

Escribe el paquete de fondo de Plasma en
image/system_files/usr/share/wallpapers/SOIA/contents/images/<ancho>x<alto>.jpg (claro) e
images_dark/<ancho>x<alto>.jpg (oscuro). Plasma elige la versión oscura cuando el esquema de
color es oscuro (SOIAOscuro).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

RGB = tuple[int, int, int]

SIZES = [(3840, 2160), (2560, 1600)]
PACKAGE = Path(__file__).resolve().parents[1] / "system_files/usr/share/wallpapers/SOIA/contents"
# Se dibuja a la mitad de resolución y se escala: las ondas salen suaves y es rápido.
SCALE = 2


@dataclass(frozen=True)
class Wave:
    """Una capa: línea base (fracción de la altura), inclinación, dos armónicos y degradado."""

    base: float
    tilt: float
    amp1: float
    freq1: float
    phase1: float
    amp2: float
    freq2: float
    phase2: float
    top: RGB
    bottom: RGB
    sheen: RGB


@dataclass(frozen=True)
class Palette:
    sky_top: RGB
    sky_bottom: RGB
    glow: RGB
    glow_strength: int
    shadow: RGB
    shadow_strength: int
    highlight_strength: int
    waves: tuple[Wave, ...]


def waves(colors: tuple[tuple[RGB, RGB, RGB], ...]) -> tuple[Wave, ...]:
    """Misma forma en las dos versiones; solo cambia el color (de atrás hacia delante).

    Cada capa sube hacia la derecha (inclinación negativa) con una curva amplia: un solo
    armónico largo y otro muy suave, para que parezcan pliegues de tela y no olas de dibujo.
    """
    shapes = (
        (0.46, -0.38, 0.13, 0.55, 2.6, 0.012, 1.7, 0.4),
        (0.62, -0.32, 0.13, 0.60, 0.6, 0.015, 1.4, 2.0),
        (0.75, -0.24, 0.11, 0.65, 4.2, 0.012, 1.9, 1.1),
        (0.82, -0.22, 0.08, 0.70, 1.6, 0.010, 2.2, 3.4),
    )
    return tuple(
        Wave(base, tilt, a1, f1, p1, a2, f2, p2, top, bottom, sheen)
        for (base, tilt, a1, f1, p1, a2, f2, p2), (top, bottom, sheen) in zip(
            shapes, colors, strict=True
        )
    )


LIGHT = Palette(
    sky_top=(246, 247, 251),
    sky_bottom=(232, 237, 247),
    glow=(255, 255, 255),
    glow_strength=90,
    shadow=(40, 70, 150),
    shadow_strength=34,
    highlight_strength=110,
    waves=waves(
        (
            ((222, 230, 248), (205, 217, 244), (240, 244, 252)),
            ((170, 197, 246), (138, 172, 240), (205, 222, 250)),
            ((92, 140, 238), (58, 108, 226), (138, 178, 246)),
            ((40, 96, 220), (30, 70, 190), (56, 170, 205)),
        )
    ),
)

DARK = Palette(
    sky_top=(9, 12, 22),
    sky_bottom=(14, 19, 35),
    glow=(48, 96, 200),
    glow_strength=50,
    shadow=(0, 0, 0),
    shadow_strength=110,
    highlight_strength=40,
    waves=waves(
        (
            ((22, 30, 54), (17, 23, 42), (30, 42, 74)),
            ((28, 48, 98), (20, 34, 72), (40, 70, 140)),
            ((34, 82, 205), (24, 54, 146), (60, 118, 235)),
            ((18, 62, 160), (12, 38, 104), (16, 128, 140)),
        )
    ),
)


def vertical_gradient(size: tuple[int, int], top: RGB, bottom: RGB) -> Image.Image:
    """Degradado vertical: una columna de 1 px de ancho, estirada (rápido y exacto)."""
    _, height = size
    column = Image.new("RGB", (1, height))
    for y in range(height):
        t = y / max(1, height - 1)
        column.putpixel((0, y), tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return column.resize(size, Image.Resampling.NEAREST)


def horizontal_ramp(size: tuple[int, int], strength: int) -> Image.Image:
    """Máscara que vale `strength` a la izquierda y 0 a partir de la mitad (suave)."""
    width, height = size
    row = Image.new("L", (width, 1))
    for x in range(width):
        t = max(0.0, 1 - x / (width * 0.55))
        row.putpixel((x, 0), round(strength * t * t))
    return row.resize(size, Image.Resampling.NEAREST)


def wave_points(wave: Wave, width: int, height: int) -> list[tuple[float, float]]:
    points = []
    for x in range(0, width + 8, 8):
        u = x / width
        y = (
            wave.base
            + wave.tilt * (u - 0.5)
            + wave.amp1 * math.sin(2 * math.pi * wave.freq1 * u + wave.phase1)
            + wave.amp2 * math.sin(2 * math.pi * wave.freq2 * u + wave.phase2)
        )
        points.append((float(x), y * height))
    return points


def render(width: int, height: int, palette: Palette) -> Image.Image:
    w, h = width // SCALE, height // SCALE
    img = vertical_gradient((w, h), palette.sky_top, palette.sky_bottom)

    # Luz difusa arriba, hacia la derecha (donde las capas suben).
    glow = Image.new("L", (w, h), 0)
    ImageDraw.Draw(glow).ellipse(
        (w * 0.45, -h * 0.45, w * 1.15, h * 0.45), fill=palette.glow_strength
    )
    glow = glow.filter(ImageFilter.GaussianBlur(h // 5))
    img = Image.composite(Image.new("RGB", (w, h), palette.glow), img, glow)

    for wave in palette.waves:
        crest = wave_points(wave, w, h)
        polygon = [*crest, (float(w), float(h)), (0.0, float(h))]
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon(polygon, fill=255)

        # Sombra suave sobre la capa de detrás: da profundidad sin líneas duras.
        shadow = ImageChops.offset(mask, 0, -h // 60).filter(ImageFilter.GaussianBlur(h // 18))
        shadow = shadow.point(lambda v, s=palette.shadow_strength: v * s // 255)
        img = Image.composite(Image.new("RGB", (w, h), palette.shadow), img, shadow)

        # La capa: degradado vertical desde la cresta más alta y un brillo que entra por la
        # izquierda y se apaga hacia la derecha (como luz sobre una tela).
        top_y = int(min(y for _, y in crest))
        band = Image.new("RGB", (w, h), wave.top)
        band.paste(vertical_gradient((w, h - top_y), wave.top, wave.bottom), (0, top_y))
        sheen = horizontal_ramp((w, h), 200)
        band = Image.composite(Image.new("RGB", (w, h), wave.sheen), band, sheen)
        img = Image.composite(band, img, mask.filter(ImageFilter.GaussianBlur(2)))

        # Brillo fino en la cresta (como el borde de una tela).
        line = Image.new("L", (w, h), 0)
        ImageDraw.Draw(line).line(crest, fill=palette.highlight_strength, width=max(1, h // 400))
        line = line.filter(ImageFilter.GaussianBlur(max(1, h // 500)))
        img = Image.composite(Image.new("RGB", (w, h), (255, 255, 255)), img, line)

    img = img.resize((width, height), Image.Resampling.BICUBIC)
    # Un poco de grano casi invisible: evita las bandas de los degradados en pantallas de 8 bits.
    # (ruido gaussiano centrado en 128 con σ = 1,5 niveles: img + ruido − 128).
    noise = Image.effect_noise((width, height), 1.5).convert("RGB")
    return ImageChops.add(img, noise, scale=1.0, offset=-128)


def main() -> None:
    for folder, palette in (("images", LIGHT), ("images_dark", DARK)):
        out_dir = PACKAGE / folder
        out_dir.mkdir(parents=True, exist_ok=True)
        for w, h in SIZES:
            # JPEG de calidad alta y sin submuestreo de color: con el grano, un PNG pesaría
            # siete veces más sin diferencia visible.
            path = out_dir / f"{w}x{h}.jpg"
            render(w, h, palette).save(path, quality=92, subsampling=0, optimize=True)
            print(f"escrito {path} ({path.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
