"""Genera los esquemas de color de KDE de S.O.I.A. (claro y oscuro).

Obra original del proyecto. Idea: grises neutros, cabeceras unificadas con la ventana (la
barra de título y las barras de herramientas son del mismo color que el contenido) y un solo
color de acento, el azul de S.O.I.A. Comprueba que cada texto tiene contraste suficiente
(WCAG AA: 4,5:1 para texto normal) sobre su fondo y falla si no.

Uso (solo la biblioteca estándar):
    python image/art/generar_colores.py

Escribe image/system_files/usr/share/color-schemes/SOIAClaro.colors y SOIAOscuro.colors, y
copia los colores del esquema por defecto (el claro) en image/system_files/etc/xdg/kdeglobals,
entre las marcas BEGIN_MARK y END_MARK: las apps de KDE leen los colores de las secciones
[Colors:*] de kdeglobals, no del archivo .colors cuyo nombre figura en ColorScheme.
"""

from __future__ import annotations

from pathlib import Path

SYSTEM_FILES = Path(__file__).resolve().parents[1] / "system_files"
OUT_DIR = SYSTEM_FILES / "usr/share/color-schemes"
KDEGLOBALS = SYSTEM_FILES / "etc/xdg/kdeglobals"
DEFAULT_SCHEME = "SOIAClaro"
BEGIN_MARK = "# >>> colores de SOIAClaro (generados por image/art/generar_colores.py; no editar)"
END_MARK = "# <<< fin de los colores generados"
# Secciones que kdeglobals ya escribe a mano (y no deben repetirse).
HANDWRITTEN = ("[General]", "[KDE]")
# Letra de los títulos de ventana (Inter seminegrita), que va en la sección [WM] de kdeglobals.
WM_FONT = "activeFont=Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1"
Hex = str

# Por esquema: fondo/alternativo de cada grupo de KDE, textos y acento.
PALETTES: dict[str, dict[str, Hex]] = {
    "SOIAClaro": {
        "name": "S.O.I.A. claro",
        "window": "#f3f3f5",
        "window_alt": "#e9e9ec",
        "view": "#ffffff",
        "view_alt": "#f6f6f8",
        "button": "#ffffff",
        "button_alt": "#f0f0f2",
        "header_inactive": "#f8f8fa",
        "tooltip": "#fbfbfd",
        "complementary": "#1c1c1e",
        "complementary_alt": "#2c2c2e",
        "text": "#1d1d1f",
        "text_inactive": "#62626a",
        "text_complementary": "#f5f5f7",
        "accent": "#2563eb",
        "accent_text": "#ffffff",
        "focus": "#2563eb",
        "hover": "#3b82f6",
        "link": "#1d4ed8",
        "visited": "#6d28d9",
        "negative": "#c81e1e",
        "neutral": "#a15c07",
        "positive": "#15803d",
        "shadow": "#000000",
    },
    "SOIAOscuro": {
        "name": "S.O.I.A. oscuro",
        "window": "#232326",
        "window_alt": "#2a2a2e",
        "view": "#1c1c1e",
        "view_alt": "#242427",
        "button": "#323236",
        "button_alt": "#38383d",
        "header_inactive": "#1f1f22",
        "tooltip": "#2c2c30",
        "complementary": "#141416",
        "complementary_alt": "#1c1c1e",
        "text": "#f5f5f7",
        "text_inactive": "#a1a1a8",
        "text_complementary": "#f5f5f7",
        "accent": "#2563eb",
        "accent_text": "#ffffff",
        "focus": "#60a5fa",
        "hover": "#3b82f6",
        "link": "#60a5fa",
        "visited": "#b69cf8",
        "negative": "#f87171",
        "neutral": "#fbbf24",
        "positive": "#4ade80",
        "shadow": "#000000",
    },
}

# Grupos de KDE → (fondo, fondo alternativo, texto normal, texto inactivo).
GROUPS = {
    "Window": ("window", "window_alt", "text", "text_inactive"),
    "View": ("view", "view_alt", "text", "text_inactive"),
    "Button": ("button", "button_alt", "text", "text_inactive"),
    "Header": ("window", "window_alt", "text", "text_inactive"),
    "Header][Inactive": ("header_inactive", "window", "text_inactive", "text_inactive"),
    "Tooltip": ("tooltip", "window", "text", "text_inactive"),
    "Selection": ("accent", "hover", "accent_text", "accent_text"),
    "Complementary": (
        "complementary",
        "complementary_alt",
        "text_complementary",
        "text_inactive",
    ),
}


def rgb(value: Hex) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def kde(value: Hex) -> str:
    return ",".join(str(c) for c in rgb(value))


def luminance(value: Hex) -> float:
    def channel(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: Hex, b: Hex) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check_contrast(name: str, p: dict[str, Hex]) -> list[str]:
    """Parejas texto/fondo que se leen a diario: AA (4,5:1); estados y enlaces también."""
    pairs = [
        ("text", "window"),
        ("text", "view"),
        ("text", "button"),
        ("text_inactive", "window"),
        ("text_inactive", "view"),
        ("accent_text", "accent"),
        ("link", "view"),
        ("visited", "view"),
        ("negative", "view"),
        ("neutral", "view"),
        ("positive", "view"),
        ("text_complementary", "complementary"),
        ("text", "tooltip"),
    ]
    errors = []
    for fg, bg in pairs:
        ratio = contrast(p[fg], p[bg])
        if ratio < 4.5:
            errors.append(f"{name}: {fg} sobre {bg} = {ratio:.2f}:1 (< 4,5:1)")
    return errors


def render(scheme: str, p: dict[str, Hex]) -> str:
    lines = [
        f"# {p['name']}: esquema de color de S.O.I.A. Generado por image/art/generar_colores.py;",
        "# no lo edites a mano. Licencia: CC-BY-SA-4.0 (image/art/LICENCIA-ARTE.md).",
        "",
        "[ColorEffects:Disabled]",
        "Color=56,56,56",
        "ColorAmount=0",
        "ColorEffect=0",
        "ContrastAmount=0.65",
        "ContrastEffect=1",
        "IntensityAmount=0.1",
        "IntensityEffect=2",
        "",
        "[ColorEffects:Inactive]",
        "ChangeSelectionColor=true",
        "Color=112,111,110",
        "ColorAmount=0.025",
        "ColorEffect=2",
        "ContrastAmount=0.1",
        "ContrastEffect=2",
        "Enable=false",
        "IntensityAmount=0",
        "IntensityEffect=0",
    ]
    for group, (bg, bg_alt, fg, fg_inactive) in GROUPS.items():
        lines += [
            "",
            f"[Colors:{group}]",
            f"BackgroundAlternate={kde(p[bg_alt])}",
            f"BackgroundNormal={kde(p[bg])}",
            f"DecorationFocus={kde(p['focus'])}",
            f"DecorationHover={kde(p['hover'])}",
            f"ForegroundActive={kde(p['accent'] if group != 'Selection' else p['accent_text'])}",
            f"ForegroundInactive={kde(p[fg_inactive])}",
            f"ForegroundLink={kde(p['link'] if group != 'Selection' else p['accent_text'])}",
            f"ForegroundNegative={kde(p['negative'])}",
            f"ForegroundNeutral={kde(p['neutral'])}",
            f"ForegroundNormal={kde(p[fg])}",
            f"ForegroundPositive={kde(p['positive'])}",
            f"ForegroundVisited={kde(p['visited'] if group != 'Selection' else p['accent_text'])}",
        ]
    lines += [
        "",
        "[General]",
        f"ColorScheme={scheme}",
        f"Name={p['name']}",
        "shadeSortColumn=true",
        "",
        "[KDE]",
        "contrast=4",
        "",
        "[WM]",
        f"activeBackground={kde(p['window'])}",
        f"activeBlend={kde(p['window'])}",
        f"activeForeground={kde(p['text'])}",
        f"inactiveBackground={kde(p['header_inactive'])}",
        f"inactiveBlend={kde(p['header_inactive'])}",
        f"inactiveForeground={kde(p['text_inactive'])}",
        "",
    ]
    return "\n".join(lines)


def kdeglobals_block(text: str) -> str:
    """Secciones del esquema para kdeglobals: sin cabecera ni las escritas a mano."""
    sections = text.split("\n\n")
    kept = [
        sec.strip("\n")
        for sec in sections
        if sec.startswith("[") and not sec.startswith(HANDWRITTEN)
    ]
    kept = [sec + "\n" + WM_FONT if sec.startswith("[WM]") else sec for sec in kept]
    return "\n\n".join([BEGIN_MARK, *kept, END_MARK]).rstrip("\n") + "\n"


def update_kdeglobals(block: str) -> None:
    text = KDEGLOBALS.read_text(encoding="utf-8")
    start, end = text.find(BEGIN_MARK), text.find(END_MARK)
    if start == -1 or end == -1:
        raise SystemExit(f"{KDEGLOBALS}: faltan las marcas de los colores generados")
    end = text.index("\n", end) + 1
    KDEGLOBALS.write_text(text[:start] + block + text[end:], encoding="utf-8", newline="\n")


def main() -> int:
    errors = [e for name, p in PALETTES.items() for e in check_contrast(name, p)]
    if errors:
        print("Contraste insuficiente:\n  " + "\n  ".join(errors))
        return 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for scheme, palette in PALETTES.items():
        path = OUT_DIR / f"{scheme}.colors"
        path.write_text(render(scheme, palette), encoding="utf-8", newline="\n")
        print(path.relative_to(SYSTEM_FILES.parent))
    update_kdeglobals(kdeglobals_block(render(DEFAULT_SCHEME, PALETTES[DEFAULT_SCHEME])))
    print(KDEGLOBALS.relative_to(SYSTEM_FILES.parent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
