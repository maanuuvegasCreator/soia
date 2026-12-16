"""Pruebas de la detección de commits y de la lectura del estado del CI."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from soia_progress.sources import (
    completion_commits,
    load_vm_reports,
    parse_completion_log,
    parse_remote_url,
    pick_job,
    pick_latest_run,
    recent_commits,
)

LOG = (
    "\x00ccc333\n"
    "diff --git a/progress/roadmap.yml b/progress/roadmap.yml\n"
    "--- a/progress/roadmap.yml\n"
    "+++ b/progress/roadmap.yml\n"
    "-      - {id: t1, titulo: Viejo, estado: hecho, fecha: 2026-12-16}\n"
    "+      - {id: t1, titulo: Nuevo, estado: hecho, fecha: 2026-12-16}\n"
    "\x00bbb222\n"
    "-      - {id: t1, titulo: Viejo, estado: en_curso}\n"
    "+      - {id: t1, titulo: Viejo, estado: hecho, fecha: 2026-12-16}\n"
    "+      - {id: t2, titulo: Otra, estado: en_curso}\n"
    "\x00aaa111\n"
    "+      - {id: t1, titulo: Viejo, estado: en_curso}\n"
)


def test_completion_is_commit_that_switched_to_done() -> None:
    # ccc333 solo cambia el título de una tarea ya hecha: no cuenta.
    assert parse_completion_log(LOG) == {"t1": "bbb222"}


def test_completion_uses_most_recent_switch() -> None:
    # Si una tarea vuelve a en_curso y luego otra vez a hecho, vale el último paso a hecho.
    log = (
        "\x00new\n+  - {id: t1, titulo: T, estado: hecho, fecha: 2026-12-20}\n"
        "-  - {id: t1, titulo: T, estado: en_curso}\n"
        "\x00mid\n+  - {id: t1, titulo: T, estado: en_curso}\n"
        "-  - {id: t1, titulo: T, estado: hecho, fecha: 2026-12-16}\n"
        "\x00old\n+  - {id: t1, titulo: T, estado: hecho, fecha: 2026-12-16}\n"
    )
    assert parse_completion_log(log) == {"t1": "new"}


def test_completion_does_not_confuse_similar_ids() -> None:
    log = "\x00abc\n+  - {id: f1-cosign-extra, titulo: T, estado: hecho, fecha: 2026-12-20}\n"
    assert parse_completion_log(log) == {"f1-cosign-extra": "abc"}


@pytest.mark.parametrize(
    ("url", "slug"),
    [
        ("https://github.com/manu/soia.git", "manu/soia"),
        ("https://github.com/manu/soia", "manu/soia"),
        ("git@github.com:manu/soia.git", "manu/soia"),
        ("https://gitlab.com/manu/soia.git", None),
    ],
)
def test_parse_remote_url(url: str, slug: str | None) -> None:
    assert parse_remote_url(url) == slug


def test_pick_latest_run_skips_pull_requests() -> None:
    payload = {
        "workflow_runs": [
            {"event": "pull_request", "status": "completed", "conclusion": "failure",
             "html_url": "https://x/pr", "created_at": "2026-12-16T10:00:00Z"},
            {"event": "push", "name": "Construir imagen", "status": "completed",
             "conclusion": "success", "html_url": "https://x/1",
             "run_started_at": "2026-12-16T09:00:00Z", "head_sha": "abcdef1234"},
        ]
    }  # fmt: skip
    run = pick_latest_run(payload)
    assert run is not None
    assert run.conclusion == "success"
    assert run.url == "https://x/1"
    assert run.date.isoformat() == "2026-12-16T09:00:00+00:00"


def test_pick_latest_run_handles_empty_or_broken_payload() -> None:
    assert pick_latest_run({"workflow_runs": []}) is None
    assert pick_latest_run({"mensaje": "nada"}) is None
    assert pick_latest_run(None) is None


# --- Con un repositorio git real -------------------------------------------------

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git no disponible")


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@needs_git
def test_completion_commits_in_real_repo(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.name", "Prueba")
    _git(tmp_path, "config", "user.email", "prueba@example.invalid")
    roadmap = tmp_path / "progress" / "roadmap.yml"
    roadmap.parent.mkdir()

    def commit(content: str, message: str) -> str:
        roadmap.write_text(content, encoding="utf-8")
        _git(tmp_path, "add", ".")
        _git(tmp_path, "commit", "-q", "-m", message)
        out = subprocess.run(
            ["git", "-C", str(tmp_path), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        )  # fmt: skip
        return out.stdout.strip()

    first = commit(
        "  - {id: a, titulo: A, estado: hecho, fecha: 2026-12-16}\n"
        "  - {id: b, titulo: B, estado: pendiente}\n",
        "progreso: primer commit",
    )
    second = commit(
        "  - {id: a, titulo: A, estado: hecho, fecha: 2026-12-16}\n"
        "  - {id: b, titulo: B, estado: hecho, fecha: 2026-12-17}\n",
        "progreso: terminar b",
    )
    commit(
        "  - {id: a, titulo: A con otro título, estado: hecho, fecha: 2026-12-16}\n"
        "  - {id: b, titulo: B, estado: hecho, fecha: 2026-12-17}\n",
        "progreso: retocar título",
    )
    # El commit raíz también cuenta (a se creó ya hecha).
    assert completion_commits(tmp_path, roadmap) == {"a": first, "b": second}

    commits = recent_commits(tmp_path, 20)
    assert [c.subject for c in commits] == [
        "progreso: retocar título",
        "progreso: terminar b",
        "progreso: primer commit",
    ]


def test_no_git_history_gives_empty_results(tmp_path: Path) -> None:
    assert recent_commits(tmp_path) == []
    assert completion_commits(tmp_path, tmp_path / "roadmap.yml") == {}


# --- Job concreto (la ISO va como job dentro del workflow de la imagen) ------------


def _run(rid: int, event: str, status: str, conclusion: str | None) -> dict[str, object]:
    return {
        "id": rid, "name": "Construir imagen", "event": event, "status": status,
        "conclusion": conclusion, "html_url": f"https://x/run/{rid}",
        "run_started_at": "2026-12-16T09:00:00Z", "head_sha": f"{rid}" * 7,
    }  # fmt: skip


def _jobs(iso_conclusion: str | None, status: str = "completed") -> dict[str, object]:
    return {
        "jobs": [
            {"name": "Construir, probar, publicar y firmar", "status": "completed",
             "conclusion": "success", "html_url": "https://x/job/build",
             "started_at": "2026-12-16T09:00:00Z"},
            {"name": "ISO pública", "status": status, "conclusion": iso_conclusion,
             "html_url": "https://x/job/iso", "started_at": "2026-12-16T09:30:00Z"},
        ]
    }  # fmt: skip


def test_pick_job_returns_iso_job_result() -> None:
    runs = {"workflow_runs": [_run(1, "push", "completed", "success")]}
    job = pick_job(runs, lambda r: _jobs("success"), "ISO pública")
    assert job is not None
    assert (job.conclusion, job.url) == ("success", "https://x/job/iso")
    assert job.workflow_name == "Construir imagen · ISO pública"


def test_pick_job_skips_scheduled_runs_without_iso() -> None:
    runs = {
        "workflow_runs": [
            _run(2, "schedule", "completed", "success"),  # reconstrucción diaria: ISO omitida
            _run(1, "push", "completed", "failure"),
        ]
    }
    jobs = {2: _jobs("skipped"), 1: _jobs("failure")}
    job = pick_job(runs, lambda r: jobs[int(str(r["id"]))], "ISO pública")
    assert job is not None and job.conclusion == "failure"


def test_pick_job_does_not_hide_failure_before_iso() -> None:
    # La imagen falló y por eso la ISO se omitió: se informa del fallo, no de una ISO antigua.
    runs = {
        "workflow_runs": [
            _run(2, "push", "completed", "failure"),
            _run(1, "push", "completed", "success"),
        ]
    }
    jobs = {2: _jobs("skipped"), 1: _jobs("success")}
    job = pick_job(runs, lambda r: jobs[int(str(r["id"]))], "ISO pública")
    assert job is not None
    assert job.conclusion == "failure"
    assert job.url == "https://x/run/2"
    assert "no llegó a construirse" in job.workflow_name


def test_pick_job_in_progress_and_missing() -> None:
    runs = {"workflow_runs": [_run(1, "push", "in_progress", None)]}
    job = pick_job(runs, lambda r: _jobs(None, status="in_progress"), "ISO pública")
    assert job is not None and job.status == "in_progress"
    assert pick_job(runs, lambda r: {"jobs": []}, "ISO pública") is None


def test_test_reports_are_read_from_docs(tmp_path: Path) -> None:
    folder = tmp_path / "docs" / "pruebas"
    folder.mkdir(parents=True)
    (folder / "2026-12-16-informe.md").write_text(
        "# Prueba en VirtualBox\n\n**Resultado:** 30 ✅ · 2 ❌\n", encoding="utf-8"
    )
    (folder / "2026-12-10-informe-previo.md").write_text("Sin título\n", encoding="utf-8")
    (folder / "notas.md").write_text("# No es un informe\n", encoding="utf-8")
    reports = load_vm_reports(tmp_path)
    assert [r.path for r in reports] == [
        "docs/pruebas/2026-12-16-informe.md",
        "docs/pruebas/2026-12-10-informe-previo.md",
    ]
    assert reports[0].title == "Prueba en VirtualBox"
    assert reports[0].summary == "30 ✅ · 2 ❌"
    assert reports[1].title == "2026-12-10-informe-previo" and reports[1].summary == ""
    assert load_vm_reports(tmp_path / "no-existe") == []


def test_build_status_reads_produccion_branch_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    # Solo produccion publica la imagen y la ISO: el estado mostrado debe ser el suyo, no el
    # de main (integración). Ver docs/ramas.md.
    import soia_progress.sources as sources

    urls: list[str] = []

    def fake_get(url: str, token: str | None) -> object:
        urls.append(url)
        return {"workflow_runs": []}

    monkeypatch.setattr(sources, "_get_json", fake_get)
    repo = sources.RepoInfo("https://github.com", "manu/soia")
    run, error = sources.latest_build(repo, "build.yml", "ISO pública", None)
    assert run is None
    assert error is not None and "produccion" in error
    sources.latest_run_summary(repo, "build.yml", None, "main")
    assert "branch=produccion" in urls[0]
    assert "branch=main" in urls[1]
