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
    assert "<strong>Manu</strong>" in html and "<strong>Jorge</strong>" in html
    assert '<details class="phase card"' in html  # fases desplegables, usables con teclado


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
    names = {p.name for p in out.iterdir()}
    assert names == {"index.html", "style.css", "favicon.svg", "estado.json", "estado.md"}


def test_cli_check_fails_on_invalid_roadmap(tmp_path: Path) -> None:
    bad = tmp_path / "roadmap.yml"
    bad.write_text(make_yaml(phase("a", 99, ["a1:hecho"])), encoding="utf-8")
    assert main(["--roadmap", str(bad), "check"]) == 1
    assert main(["--roadmap", str(bad), "build", "--offline", "--out", str(tmp_path / "s")]) == 1
    assert not (tmp_path / "s").exists()  # nunca se genera una página a partir de datos rotos


# --- Rediseño: novedades, gráficos, CI y seguridad ---------------------------------

from soia_progress.history import HistoryPoint  # noqa: E402
from soia_progress.render import daily_counts, render_body, split_area  # noqa: E402
from soia_progress.sources import Job, RunSummary  # noqa: E402


def rich_page() -> str:
    roadmap = parse_roadmap(
        make_yaml(phase("f0", 40, ["t1:hecho", "t2:en_curso"]) + phase("f1", 60, ["t3:pendiente"]))
    )
    body = (
        "Explicación del cambio con un correo persona@example.com dentro.\n\n"
        "- primer punto\n- segundo punto\n\n"
        "Co-Authored-By: Alguien <alguien@example.com>"
    )
    commits = [
        Commit("c" * 40, NOW, "imagen: desactivar countme", body),
        Commit("d" * 40, NOW - dt.timedelta(days=1), "ci: algo de ayer", ""),
        Commit("e" * 40, NOW - dt.timedelta(days=3), "sin prefijo", ""),
    ]
    ci = RunSummary(
        "Construir imagen", "completed", "failure", "https://x/run", NOW, "abcdef1234", "push",
        (
            Job("Lint", "completed", "success", "https://x/j1", NOW, NOW + dt.timedelta(seconds=6)),
            Job("ISO pública", "completed", "failure", "https://x/j2", NOW, NOW),
        ),
    )  # fmt: skip
    history = [
        HistoryPoint(NOW - dt.timedelta(days=10), "a" * 40, 5.0),
        HistoryPoint(NOW - dt.timedelta(days=2), "b" * 40, 30.0),
    ]
    data = PageData(
        roadmap=roadmap, generated_at=NOW, repo=REPO, commits=commits, history=history, ci=ci
    )
    return render_page(data)


def test_no_email_addresses_are_published() -> None:
    html = rich_page()
    assert "@example.com" not in html
    assert "Co-Authored-By" not in html
    assert "[correo]" in html


def test_news_are_grouped_by_day_with_full_explanation() -> None:
    html = rich_page()
    assert "Hoy · miércoles, 16 de diciembre de 2026" in html
    assert "Ayer · martes, 15 de diciembre de 2026" in html
    assert "<li>primer punto</li><li>segundo punto</li>" in html
    assert '<span class="area">Imagen</span>' in html
    assert '<span class="area">Otros</span>' in html
    assert "Tareas terminadas" in html  # t1 está hecha el 16/12


def test_summary_shows_weekly_delta_and_charts() -> None:
    html = rich_page()
    # Hace 7 días el progreso era 5 %; ahora 30 % → +25 puntos.
    assert "+25,0 puntos en 7 días" in html
    assert 'aria-labelledby="evo-t evo-d"' in html
    assert 'aria-labelledby="act-t act-d"' in html
    assert html.count("Ver los datos como tabla") == 2


def test_ci_jobs_are_listed_with_status_and_duration() -> None:
    html = rich_page()
    assert 'href="https://x/j2">ISO pública</a>' in html
    assert "Fallido" in html and "6 s" in html


def test_split_area_and_body_rendering() -> None:
    assert split_area("docs: algo") == ("Documentación", "algo")
    assert split_area("desconocido: algo") == ("Otros", "desconocido: algo")
    assert render_body("Uno\ndos.\n\n- a\n  sigue\n- b") == (
        "<p>Uno dos.</p><ul><li>a sigue</li><li>b</li></ul>"
    )


def test_daily_counts_window() -> None:
    commits = [
        Commit("a", NOW, "x"),
        Commit("b", NOW, "y"),
        Commit("c", NOW - dt.timedelta(days=40), "z"),
    ]
    series = daily_counts(commits, dt.date(2026, 12, 16), 30)
    assert len(series) == 30
    assert series[-1] == (dt.date(2026, 12, 16), 2)
    assert sum(n for _, n in series) == 2


def test_cli_refuses_to_publish_secrets(tmp_path: Path, monkeypatch: object) -> None:
    import soia_progress.__main__ as cli

    def fake_render(_: PageData) -> str:
        return "<html>ghp_" + "A" * 36 + "</html>"

    mp = monkeypatch  # pytest.MonkeyPatch
    mp.setattr(cli, "render_page", fake_render)  # type: ignore[attr-defined]
    out = tmp_path / "site"
    assert main(["build", "--offline", "--out", str(out), "--repo-dir", str(tmp_path)]) == 1
    assert not out.exists()


def test_reports_card() -> None:
    from soia_progress.sources import VmReport

    roadmap = parse_roadmap(make_yaml(phase("f0", 100, ["t1:pendiente"])))
    empty = render_page(PageData(roadmap=roadmap, generated_at=NOW, repo=REPO))
    assert "Todavía no hay informes de pruebas." in empty
    report = VmReport(dt.date(2026, 12, 16), "Prueba VM", "30 ✅", "docs/pruebas/x-informe.md")
    html = render_page(PageData(roadmap=roadmap, generated_at=NOW, repo=REPO, reports=[report]))
    assert (
        'href="https://github.com/manu/soia/blob/main/docs/pruebas/x-informe.md">Prueba VM</a>'
        in html
    )
    assert "30 ✅" in html


def test_pending_of_current_phase_not_hidden_by_phase_awaiting_test() -> None:
    # f0 al 100 % sin validar y f1 con trabajo: lo pendiente que se muestra es el de f1.
    roadmap = parse_roadmap(
        make_yaml(
            phase("f0", 40, ["t1:hecho", "t2:hecho"])
            + phase("f1", 60, ["t3:en_curso", "t4:pendiente"])
        )
    )
    page = render_page(PageData(roadmap=roadmap, generated_at=NOW, repo=REPO))
    pending = page.split("Pendiente en la fase actual", 1)[1].split("</div>", 1)[0]
    assert "Tarea t4" in pending
    assert "Nada pendiente sin empezar" not in pending
    assert 'href="#fase-f1"' in page.split("Fase actual", 1)[1].split("</div>", 1)[0]
