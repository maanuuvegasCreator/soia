"""Pruebas de la página generada, incluida la promesa de privacidad:
la página no puede cargar nada externo."""

from __future__ import annotations

import datetime as dt
import re
from html.parser import HTMLParser
from pathlib import Path

from conftest import make_yaml, phase

from soia_progress.__main__ import main
from soia_progress.model import parse_roadmap
from soia_progress.render import BuildStatus, PageData, render_page
from soia_progress.sources import Commit, RepoInfo, WorkflowRun

STATIC_CSS = Path(__file__).resolve().parents[1] / "soia_progress" / "static" / "style.css"
NOW = dt.datetime(2026, 12, 16, 16, 30, tzinfo=dt.UTC)
REPO = RepoInfo("https://github.com", "manu/soia")


class ResourceCollector(HTMLParser):
    """Recoge todo lo que el navegador cargaría por sí solo (no los enlaces <a>)."""

    def __init__(self) -> None:
        super().__init__()
        self.resources: list[str] = []
        self.scripts = 0
        self.inline_styles = 0
        self.csp: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "script":
            self.scripts += 1
        if "style" in a:
            self.inline_styles += 1
        if tag == "meta" and (a.get("http-equiv") or "").lower() == "content-security-policy":
            self.csp = a.get("content")
        if tag != "a":
            for key in ("src", "href", "srcset", "poster", "data", "action"):
                if a.get(key):
                    self.resources.append(str(a[key]))


def sample_page(build: BuildStatus | None = None) -> str:
    roadmap = parse_roadmap(
        make_yaml(
            phase("f0", 40, ["t1:hecho", "t2:en_curso"])
            + phase("f1", 60, ["t3:pendiente", "t4:pendiente"])
        )
    )
    data = PageData(
        roadmap=roadmap,
        generated_at=NOW,
        repo=REPO,
        commits=[Commit("a" * 40, NOW, "imagen: <script>alert(1)</script> & cosas")],
        completion={"t1": "b" * 40},
        build=build,
    )
    return render_page(data)


def test_page_loads_nothing_external() -> None:
    collector = ResourceCollector()
    collector.feed(sample_page())
    assert collector.scripts == 0
    assert collector.inline_styles == 0
    assert collector.resources, "debería haber al menos la hoja de estilos"
    for url in collector.resources:
        assert not re.match(r"^(https?:)?//", url), f"recurso externo: {url}"


def test_page_has_strict_csp() -> None:
    collector = ResourceCollector()
    collector.feed(sample_page())
    assert collector.csp is not None
    assert "default-src 'none'" in collector.csp
    assert "script-src" not in collector.csp  # sin scripts: hereda 'none'
    assert "unsafe" not in collector.csp


def test_css_loads_nothing_external() -> None:
    css = STATIC_CSS.read_text(encoding="utf-8")
    assert "@import" not in css
    assert "url(" not in css


def test_page_escapes_commit_messages() -> None:
    html = sample_page()
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; cosas" in html


def test_page_content() -> None:
    html = sample_page()
    assert "S.O.I.A. — Sistema Operativo con IA local" in html
    # f0: (100+50)/2 = 75 % con peso 40 → total 30 %
    assert 'aria-label="Progreso total del proyecto">30 %</progress>' in html
    assert "Fase actual" in html
    assert 'href="https://github.com/manu/soia/commit/' + "b" * 40 + '"' in html
    # El texto visible va en hora de Madrid (CET en diciembre); el atributo datetime, en UTC.
    assert ">16 de diciembre de 2026, 17:30 (hora de Madrid)</time>" in html
    assert "Manu (responsable) y Jorge" in html
    assert "<details>" in html  # tareas desplegables, usables con teclado


def test_build_status_success_and_failure() -> None:
    ok = WorkflowRun("Construir ISO", "completed", "success", "https://x/1", NOW, "abc1234def")
    fail = WorkflowRun("Construir ISO", "completed", "failure", "https://x/2", NOW, "abc1234def")
    assert "Correcto" in sample_page(BuildStatus("Último build de la ISO", ok))
    html = sample_page(BuildStatus("Último build de la ISO", fail))
    assert "Fallido" in html and 'href="https://x/2"' in html


def test_build_status_skipped_and_running() -> None:
    skipped = WorkflowRun("Construir ISO", "completed", "skipped", "https://x/3", NOW, "")
    running = WorkflowRun("Construir ISO", "in_progress", None, "https://x/4", NOW, "")
    assert "No se ejecutó" in sample_page(BuildStatus("Último build de la ISO", skipped))
    assert "En ejecución" in sample_page(BuildStatus("Último build de la ISO", running))


def test_build_status_unavailable_shows_reason() -> None:
    html = sample_page(BuildStatus("Último build de la ISO", None, "No existe el workflow."))
    assert "Sin datos" in html and "No existe el workflow." in html


def test_cli_build_writes_site(tmp_path: Path) -> None:
    out = tmp_path / "site"
    assert main(["build", "--offline", "--out", str(out), "--repo-dir", str(tmp_path)]) == 0
    assert {p.name for p in out.iterdir()} == {"index.html", "style.css", "favicon.svg"}


def test_cli_check_fails_on_invalid_roadmap(tmp_path: Path) -> None:
    bad = tmp_path / "roadmap.yml"
    bad.write_text(make_yaml(phase("a", 99, ["a1:hecho"])), encoding="utf-8")
    assert main(["--roadmap", str(bad), "check"]) == 1
    assert main(["--roadmap", str(bad), "build", "--offline", "--out", str(tmp_path / "s")]) == 1
    assert not (tmp_path / "s").exists()  # nunca se genera una página a partir de datos rotos
