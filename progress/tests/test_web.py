"""Web pública (f7-web-publica): misma promesa de privacidad que la página de progreso
(nada externo, sin JavaScript) y estructura del sitio con la web en la raíz."""

from __future__ import annotations

import datetime as dt
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from conftest import make_yaml, phase
from test_render import ResourceCollector

from soia_progress.__main__ import main
from soia_progress.model import parse_roadmap
from soia_progress.web import README_IMAGES, WebError, render_web

REPO_DIR = Path(__file__).resolve().parents[2]
WEB_DIR = REPO_DIR / "web"
NOW = dt.datetime(2026, 12, 18, 23, 30, tzinfo=dt.UTC)  # ya es 19 en Madrid
ROADMAP = parse_roadmap(
    make_yaml(
        phase("f0", 40, ["t1:hecho", "t2:hecho"]) + phase("f1", 60, ["t3:hecho", "t4:pendiente"])
    )
)


class Links(HTMLParser):
    """Enlaces <a href> de la página."""

    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.hrefs.append(href)


def web_page() -> str:
    return render_web((WEB_DIR / "index.html").read_text(encoding="utf-8"), ROADMAP, NOW)


def test_web_loads_nothing_external_and_has_strict_csp() -> None:
    collector = ResourceCollector()
    collector.feed(web_page())
    assert collector.scripts == 0
    assert collector.inline_styles == 0
    assert collector.resources
    for url in collector.resources:
        assert not re.match(r"^(https?:)?//", url), f"recurso externo: {url}"
    assert collector.csp is not None
    assert "default-src 'none'" in collector.csp
    assert "script-src" not in collector.csp
    assert "unsafe" not in collector.csp


def test_web_css_loads_nothing_external() -> None:
    css = (WEB_DIR / "estilo.css").read_text(encoding="utf-8")
    assert "@import" not in css
    assert "url(" not in css


def test_web_shows_published_progress_by_phase() -> None:
    html = web_page()
    assert "{{" not in html
    # f0 al 100 % (peso 40) y f1 al 50 % (peso 60) → 70 %
    assert "Beta · 70 % hecho" in html
    assert html.count('<li class="fase">') == 2
    assert '<rect class="relleno" width="50" height="10"/>' in html
    assert "En curso · 50 %" in html and ">Hecha · en pruebas<" in html  # sin validar
    assert "a 19 de diciembre de 2026" in html  # fecha en hora de Madrid


def test_web_shows_each_stage_apart() -> None:
    text = make_yaml(phase("f0", 100, ["t1:hecho"]) + phase("f1", 100, ["t2:pendiente"], stage=2))
    html = render_web(
        (WEB_DIR / "index.html").read_text(encoding="utf-8"), parse_roadmap(text), NOW
    )
    assert "Beta · primera etapa, 100 % · segunda etapa, 0 %" in html
    first, second = html.index("Primera etapa · 100 %"), html.index("Segunda etapa · 0 %")
    assert first < html.index("0 · Fase f0") < second < html.index("1 · Fase f1")


def test_web_escapes_roadmap_text() -> None:
    text = make_yaml(phase("f0", 100, ["t1:hecho"])).replace(
        "Fase f0", "Fase <script>alert(1)</script>"
    )
    html = render_web(
        (WEB_DIR / "index.html").read_text(encoding="utf-8"), parse_roadmap(text), NOW
    )
    assert "<script>" not in html


def test_template_without_placeholders_is_rejected() -> None:
    with pytest.raises(WebError):
        render_web("<html></html>", ROADMAP, NOW)


def _fake_repo(tmp_path: Path) -> Path:
    """Un repo con las imágenes del README (vacías: solo cuenta que existan)."""
    for source in README_IMAGES:
        target = tmp_path / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"")
    return tmp_path


def test_cli_build_with_web_puts_progress_in_subfolder(tmp_path: Path) -> None:
    repo = _fake_repo(tmp_path / "repo")
    out = tmp_path / "site"
    args = ["build", "--offline", "--out", str(out), "--repo-dir", str(repo), "--web", str(WEB_DIR)]
    assert main(args) == 0
    names = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    assert {
        "index.html",
        "estilo.css",
        "favicon.svg",
        "estado.json",
        "estado.md",
        "progreso/index.html",
        "progreso/style.css",
        "progreso/favicon.svg",
    } <= names
    assert set(README_IMAGES.values()) <= names
    index = (out / "index.html").read_text(encoding="utf-8")
    assert "Tu ordenador, con una IA que no sale de casa." in index
    # Todo lo que la web carga o enlaza dentro del propio sitio existe.
    collector, links = ResourceCollector(), Links()
    collector.feed(index)
    links.feed(index)
    for url in collector.resources + links.hrefs:
        if re.match(r"^(https?:|#)", url):
            continue
        assert (out / url).exists(), f"enlace roto en la web: {url}"


def test_cli_build_fails_if_a_web_image_is_missing(tmp_path: Path) -> None:
    out = tmp_path / "site"
    args = [
        "build",
        "--offline",
        "--out",
        str(out),
        "--repo-dir",
        str(tmp_path),
        "--web",
        str(WEB_DIR),
    ]
    assert main(args) == 1
