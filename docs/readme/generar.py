"""Genera las imágenes del README principal a partir de capturas reales y de la marca SOIA.

Uso (requiere Pillow, solo en desarrollo; no va a la imagen):
    python docs/readme/generar.py      # o: just readme-imagenes

Escribe en docs/readme/:
- banner.svg      cabecera con el logotipo (un punto recorre la órbita).
- asistente.svg   demo animada del asistente: recreación de conversaciones reales de la
                  prueba en VM del 17/12/2026 (docs/pruebas/2026-12-17-ia-local-en-vm.md).
- recorrido.gif   de la ISO al escritorio, con capturas reales de docs/pruebas/capturas/.
- capturas/*.png  galería (capturas reales enmarcadas).

Obra original del proyecto, sin recursos de terceros más allá de las capturas del propio
sistema. Licencia de las imágenes: CC-BY-SA-4.0, como el fondo (image/art/LICENCIA-ARTE.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
CAPTURAS = ROOT / "docs/pruebas/capturas"

# Paleta del fondo de pantalla (image/art/generar_fondo.py).
NAVY = (11, 30, 58)
TEAL = (15, 118, 110)
GLOW = (94, 234, 212)

FONT_STACK = "'Segoe UI', 'Noto Sans', Ubuntu, Cantarell, 'Helvetica Neue', Arial, sans-serif"


# --------------------------------------------------------------------------- banner.svg

BANNER = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="340" viewBox="0 0 1200 340" role="img" aria-labelledby="t d">
  <title id="t">S.O.I.A.</title>
  <desc id="d">Sistema operativo libre con IA local y privada</desc>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0b1e3a"/>
      <stop offset="1" stop-color="#0f766e"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.78" cy="0.5" r="0.45">
      <stop offset="0" stop-color="#5eead4" stop-opacity="0.32"/>
      <stop offset="1" stop-color="#5eead4" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="round"><rect width="1200" height="340" rx="22"/></clipPath>
  </defs>
  <g clip-path="url(#round)">
    <rect width="1200" height="340" fill="url(#bg)"/>
    <rect width="1200" height="340" fill="url(#glow)"/>
    <g fill="none" stroke="#ffffff">
      <circle cx="935" cy="170" r="110" stroke-opacity="0.30" stroke-width="1.5"/>
      <circle cx="935" cy="170" r="170" stroke-opacity="0.20" stroke-width="1.5"/>
      <circle cx="935" cy="170" r="235" stroke-opacity="0.12" stroke-width="1.5"/>
    </g>
    <g>
      <circle cx="935" cy="0" r="6" fill="#ccfbf1"/>
      <animateTransform attributeName="transform" type="rotate" from="0 935 170" to="360 935 170" dur="24s" repeatCount="indefinite"/>
    </g>
    <circle cx="935" cy="60" r="5" fill="#ccfbf1" opacity="0.9">
      <animateTransform attributeName="transform" type="rotate" from="0 935 170" to="-360 935 170" dur="16s" repeatCount="indefinite"/>
    </circle>
  </g>
  <circle cx="118" cy="132" r="42" fill="none" stroke="#ffffff" stroke-width="7"/>
  <text x="186" y="160" font-family="{FONT_STACK}" font-size="76" font-weight="600" fill="#ffffff" letter-spacing="2">S.O.I.A.</text>
  <text x="80" y="228" font-family="{FONT_STACK}" font-size="30" fill="#e6fffb">Sistema operativo libre con IA local y privada</text>
  <text x="80" y="276" font-family="{FONT_STACK}" font-size="20" fill="#99f6e4" letter-spacing="0.5">Fedora KDE  ·  Asistente que funciona sin internet  ·  Sin telemetría  ·  En español</text>
</svg>
"""


# ------------------------------------------------------------------------ asistente.svg

CYCLE = 22.0  # segundos que dura la demo antes de repetirse


@dataclass
class Step:
    """Un elemento que aparece en `start` y sigue visible hasta el final del ciclo."""

    cls: str
    start: float
    svg: str
    end: float | None = None  # si se indica, desaparece en ese momento (p. ej. "escribiendo")


def _pct(t: float) -> str:
    return f"{100 * t / CYCLE:.2f}%"


def _keyframes(step: Step) -> str:
    a = step.start
    b = a + 0.35
    if step.end is not None:
        c, d = step.end, step.end + 0.25
    else:
        c, d = CYCLE - 1.6, CYCLE - 0.9
    return (
        f"@keyframes {step.cls} {{ 0%, {_pct(a)} {{ opacity: 0; transform: translateY(10px); }} "
        f"{_pct(b)}, {_pct(c)} {{ opacity: 1; transform: translateY(0); }} "
        f"{_pct(d)}, 100% {{ opacity: 0; transform: translateY(0); }} }}\n"
        f".{step.cls} {{ opacity: 0; animation: {step.cls} {CYCLE}s linear infinite; }}\n"
    )


def _text(x: int, y: int, lines: list[str], size: int, fill: str, weight: int = 400) -> str:
    tspans = "".join(
        f'<tspan x="{x}" dy="{0 if i == 0 else round(size * 1.4)}">{line}</tspan>'
        for i, line in enumerate(lines)
    )
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}">'
        f"{tspans}</text>"
    )


def _user(y: int, text: str, width: int) -> str:
    x = 820 - width
    return f'<rect x="{x}" y="{y}" width="{width}" height="44" rx="18" fill="#0f766e"/>' + _text(
        x + 20, y + 28, [text], 17, "#ffffff"
    )


def _bot(y: int, lines: list[str], width: int) -> str:
    h = 26 + 24 * len(lines)
    return (
        f'<rect x="60" y="{y}" width="{width}" height="{h}" rx="18" fill="#ffffff" stroke="#d6dee6"/>'
        + _text(80, y + 30, lines, 17, "#1f2937")
    )


def _chip(y: int, text: str) -> str:
    return (
        f'<rect x="60" y="{y}" width="{round(7.3 * len(text)) + 48}" height="28" rx="14" fill="#e6fffb" stroke="#99f6e4"/>'
        f'<circle cx="78" cy="{y + 14}" r="4" fill="#0f766e"/>'
        + _text(92, y + 19, [text], 13, "#115e59", 600)
    )


def _typing(y: int) -> str:
    dots = "".join(
        f'<circle class="dot" style="animation-delay:{i * 0.18:.2f}s" cx="{86 + i * 16}" cy="{y + 20}" r="4.5" fill="#94a3b8"/>'
        for i in range(3)
    )
    return f'<rect x="60" y="{y}" width="90" height="40" rx="18" fill="#ffffff" stroke="#d6dee6"/>{dots}'


def asistente_svg() -> str:
    card_y = 346
    steps = [
        Step("u1", 0.6, _user(92, "¿Qué procesador y gráfica tengo?", 316)),
        Step("t1", 1.4, _typing(150), end=2.0),
        Step("c1", 2.2, _chip(150, "Consultando el equipo · hardware_info · solo lectura")),
        Step(
            "b1",
            3.8,
            _bot(
                190,
                [
                    "Tienes un procesador Intel i7-12650H y una",
                    "tarjeta gráfica virtual de VMware.",
                ],
                430,
            ),
        ),
        Step("u2", 6.4, _user(284, "Pon el escritorio en modo oscuro", 304)),
        Step("t2", 7.2, _typing(card_y), end=8.6),
        Step(
            "p1",
            8.8,
            f'<rect x="60" y="{card_y}" width="470" height="150" rx="18" fill="#ffffff" stroke="#d6dee6"/>'
            + _text(80, card_y + 32, ["Te propongo un cambio:"], 17, "#1f2937", 600)
            + _text(80, card_y + 60, ["Esquema de colores:  Claro  →  Oscuro"], 17, "#1f2937")
            + _text(80, card_y + 86, ["Todavía no he cambiado nada."], 14, "#64748b")
            + f'<rect class="press" x="80" y="{card_y + 102}" width="112" height="34" rx="10" fill="#0f766e"/>'
            + _text(102, card_y + 124, ["Confirmar"], 15, "#ffffff", 600)
            + f'<rect x="204" y="{card_y + 102}" width="104" height="34" rx="10" fill="#ffffff" stroke="#cbd5e1"/>'
            + _text(226, card_y + 124, ["Cancelar"], 15, "#334155", 600),
        ),
        Step(
            "r1",
            11.6,
            f'<rect x="60" y="{card_y + 166}" width="470" height="44" rx="14" fill="#ecfdf5" stroke="#a7f3d0"/>'
            + _text(
                80, card_y + 194, ["✓ Hecho. Puedes deshacerlo cuando quieras."], 16, "#065f46", 600
            ),
        ),
    ]
    # El botón "Confirmar" se pulsa a los 10,8 s.
    press = (
        f"@keyframes press {{ 0%, {_pct(10.6)} {{ fill: #0f766e; }} {_pct(10.8)}, {_pct(11.4)} "
        f"{{ fill: #5eead4; }} {_pct(11.6)}, 100% {{ fill: #0f766e; }} }}\n"
        f".press {{ animation: press {CYCLE}s linear infinite; }}\n"
    )
    css = "".join(_keyframes(s) for s in steps) + press
    css += (
        "@keyframes dot { 0%, 60%, 100% { opacity: 0.35; } 30% { opacity: 1; } }\n"
        ".dot { animation: dot 1s ease-in-out infinite; }\n"
        "@media (prefers-reduced-motion: reduce) {\n"
        "  .u1, .c1, .b1, .u2, .p1, .r1 { animation: none; opacity: 1; }\n"
        "  .t1, .t2, .dot, .press { animation: none; } .t1, .t2 { opacity: 0; }\n}\n"
    )
    body = "\n    ".join(f'<g class="{s.cls}">{s.svg}</g>' for s in steps)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="640" viewBox="0 0 880 640" role="img" aria-labelledby="t d">
  <title id="t">Demo del asistente de S.O.I.A.</title>
  <desc id="d">El asistente responde qué procesador y gráfica tiene el equipo consultando una herramienta de solo lectura, y propone cambiar el escritorio a modo oscuro, que solo se aplica al confirmar y se puede deshacer.</desc>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0b1e3a"/><stop offset="1" stop-color="#0f766e"/>
    </linearGradient>
    <filter id="shadow" x="-10%" y="-10%" width="120%" height="130%">
      <feDropShadow dx="0" dy="10" stdDeviation="14" flood-color="#000" flood-opacity="0.35"/>
    </filter>
  </defs>
  <style>
    text {{ font-family: {FONT_STACK}; }}
    {css}
  </style>
  <rect width="880" height="640" rx="22" fill="url(#bg)"/>
  <g filter="url(#shadow)">
    <rect x="30" y="20" width="820" height="600" rx="16" fill="#f4f6f8"/>
  </g>
  <path d="M30 36 a16 16 0 0 1 16 -16 h788 a16 16 0 0 1 16 16 v34 h-820 z" fill="#ffffff"/>
  <line x1="30" y1="70" x2="850" y2="70" stroke="#e2e8f0"/>
  <circle cx="62" cy="45" r="11" fill="none" stroke="#0f766e" stroke-width="3"/>
  <text x="84" y="51" font-size="17" font-weight="600" fill="#0f172a">Asistente SOIA</text>
  <rect x="606" y="31" width="226" height="28" rx="14" fill="#e6fffb" stroke="#99f6e4"/>
  <rect x="622" y="43" width="12" height="9" rx="2" fill="#0f766e"/>
  <path d="M624.5 43 v-3 a3.5 3.5 0 0 1 7 0 v3" fill="none" stroke="#0f766e" stroke-width="1.8"/>
  <text x="642" y="50" font-size="13" font-weight="600" fill="#115e59">IA local · sin internet</text>
  <g>
    {body}
  </g>
</svg>
"""


# ---------------------------------------------------------------- capturas y recorrido


@dataclass
class Shot:
    file: str
    caption: str
    gallery: str | None = None  # nombre en capturas/ si va también en la galería
    crop: tuple[int, int, int, int] | None = None  # recorte (izq., arriba, der., abajo)


SHOTS = [
    Shot(
        "2026-12-17-instalador-logo-soia.png",
        "Instalador en español, con la marca SOIA"),
    Shot("2026-12-17-instalador-resumen.png", "Idioma, teclado y zona horaria ya configurados"),
    Shot("2026-12-17-fondo-inicio-sesion.png", "Inicio de sesión", "inicio-sesion.png"),
    Shot(
        "2026-12-17-escritorio-primera-sesion.png",
        "Escritorio KDE Plasma, familiar si vienes de Windows",
        "escritorio.png",
    ),
    Shot(
        "2026-12-17-writer-corrector-es.png",
        "LibreOffice preinstalado, con corrector en español",
        "writer.png",
        crop=(240, 0, 1560, 955),
    ),
    Shot(
        "2026-12-17-firefox-about-policies.png",
        "Firefox sin telemetría ni contenido patrocinado",
        "firefox.png",
        crop=(320, 24, 1600, 884),
    ),
]

FRAME = (960, 640)
SHOT_BOX = (880, 520)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("NotoSans-Regular.ttf", "DejaVuSans.ttf", "segoeui.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _background(size: tuple[int, int]) -> Image.Image:
    w, h = size
    small = Image.new("RGB", (96, round(96 * h / w)))
    px = small.load()
    assert px is not None
    for y in range(small.height):
        for x in range(small.width):
            t = min(1.0, x / small.width * 0.6 + y / small.height * 0.4)
            px[x, y] = tuple(round(NAVY[i] + (TEAL[i] - NAVY[i]) * t) for i in range(3))
    return small.resize(size, Image.Resampling.BICUBIC)


def _framed(shot: Shot, index: int | None) -> Image.Image:
    """Captura con esquinas redondeadas y sombra sobre el degradado SOIA, con su pie."""
    img = Image.open(CAPTURAS / shot.file).convert("RGB")
    if shot.crop:
        img = img.crop(shot.crop)
    img.thumbnail(SHOT_BOX, Image.Resampling.LANCZOS)
    canvas = _background(FRAME)
    x = (FRAME[0] - img.width) // 2
    y = 28 + (SHOT_BOX[1] - img.height) // 2
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), 12, fill=255)
    shadow = Image.new("L", FRAME, 0)
    ImageDraw.Draw(shadow).rounded_rectangle(
        (x, y + 10, x + img.width, y + img.height + 10), 14, fill=150
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas = Image.composite(Image.new("RGB", FRAME, (0, 0, 0)), canvas, shadow)
    canvas.paste(img, (x, y), mask)
    draw = ImageDraw.Draw(canvas)
    label = shot.caption if index is None else f"{index}/{len(SHOTS)}   {shot.caption}"
    font = _font(24)
    tw = draw.textlength(label, font=font)
    draw.text(((FRAME[0] - tw) / 2, FRAME[1] - 62), label, font=font, fill=(236, 254, 255))
    return canvas


def recorrido_gif(frames: list[Image.Image]) -> None:
    """GIF en bucle: cada captura 2,8 s, con un fundido corto entre una y otra."""
    seq: list[Image.Image] = []
    durations: list[int] = []
    for i, frame in enumerate(frames):
        seq.append(frame)
        durations.append(2800)
        nxt = frames[(i + 1) % len(frames)]
        for alpha in (0.33, 0.66):
            seq.append(Image.blend(frame, nxt, alpha))
            durations.append(90)
    palette_src = Image.new("RGB", (FRAME[0], FRAME[1] * len(frames)))
    for i, frame in enumerate(frames):
        palette_src.paste(frame, (0, FRAME[1] * i))
    palette = palette_src.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in seq]
    quantized[0].save(
        OUT / "recorrido.gif",
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=1,
    )


def main() -> None:
    (OUT / "capturas").mkdir(parents=True, exist_ok=True)
    (OUT / "banner.svg").write_text(BANNER, encoding="utf-8", newline="\n")
    (OUT / "asistente.svg").write_text(asistente_svg(), encoding="utf-8", newline="\n")
    frames = []
    for i, shot in enumerate(SHOTS, start=1):
        frames.append(_framed(shot, i))
        if shot.gallery:
            _framed(shot, None).save(OUT / "capturas" / shot.gallery, optimize=True)
    recorrido_gif(frames)
    for path in sorted(OUT.rglob("*")):
        if path.is_file() and path.suffix in {".svg", ".gif", ".png"}:
            print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
