"""Pruebas de las protecciones de publicación y del historial de progreso."""

from __future__ import annotations

import datetime as dt

from conftest import make_yaml, phase

from soia_progress.history import percent_at, progress_history
from soia_progress.safety import clean_text, find_secrets
from soia_progress.sources import RoadmapSnapshot, parse_jobs, parse_log

T0 = dt.datetime(2026, 12, 1, tzinfo=dt.UTC)


def test_clean_text_removes_trailers_and_emails() -> None:
    text = "Arreglo.\n\nVer a juan@ejemplo.es\nCo-Authored-By: X <x@y.z>\nSigned-off-by: Y <y@z.w>"
    assert clean_text(text) == "Arreglo.\n\nVer a [correo]"


def test_find_secrets_detects_tokens_and_keys() -> None:
    assert find_secrets("nada raro aquí") == []
    assert "token de GitHub" in find_secrets("x ghp_" + "a" * 36)
    assert "token de GitHub" in find_secrets("github_pat_" + "B" * 30)
    assert "clave privada" in find_secrets("-----BEGIN OPENSSH PRIVATE KEY-----")
    assert "clave privada" in find_secrets("-----BEGIN ENCRYPTED SIGSTORE PRIVATE KEY-----")
    assert find_secrets("valor-secreto-123", ["valor-secreto-123"])


def test_progress_history_skips_invalid_and_unchanged_versions() -> None:
    v1 = make_yaml(phase("a", 100, ["a1:pendiente", "a2:pendiente"]))
    v2 = make_yaml(phase("a", 100, ["a1:hecho", "a2:pendiente"]))
    snaps = [
        RoadmapSnapshot("1", T0, v1),
        RoadmapSnapshot("2", T0 + dt.timedelta(days=1), "fases: [roto"),
        RoadmapSnapshot("3", T0 + dt.timedelta(days=2), v1),  # mismo porcentaje: se omite
        RoadmapSnapshot("4", T0 + dt.timedelta(days=3), v2),
    ]
    points = progress_history(snaps)
    assert [(p.sha, p.percent) for p in points] == [("1", 0.0), ("4", 50.0)]
    assert percent_at(points, T0 - dt.timedelta(days=1)) == 0.0
    assert percent_at(points, T0 + dt.timedelta(days=5)) == 50.0


def test_progress_history_starts_again_with_a_new_stage() -> None:
    first = phase("a", 100, ["a1:hecho"])
    second = phase("b", 100, ["b1:pendiente", "b2:pendiente"], stage=2)
    snaps = [
        RoadmapSnapshot("1", T0, make_yaml(first)),
        RoadmapSnapshot("2", T0 + dt.timedelta(days=1), make_yaml(first + second)),
        RoadmapSnapshot(
            "3",
            T0 + dt.timedelta(days=2),
            make_yaml(first + second.replace("estado: pendiente", "estado: en_curso")),
        ),
    ]
    assert [(p.sha, p.percent) for p in progress_history(snaps)] == [("2", 0.0), ("3", 50.0)]


def test_parse_log_with_bodies() -> None:
    out = (
        "aaa\x1f2026-12-16T10:00:00+01:00\x1fimagen: algo\x1fCuerpo\nlínea 2\n\x1e\n"
        "bbb\x1f2026-12-15T10:00:00+01:00\x1fdocs: otra\x1f\x1e\n"
    )
    commits = parse_log(out)
    assert [c.sha for c in commits] == ["aaa", "bbb"]
    assert commits[0].body == "Cuerpo\nlínea 2"
    assert commits[1].body == ""


def test_parse_jobs() -> None:
    payload = {
        "jobs": [
            {"name": "Lint", "status": "completed", "conclusion": "success",
             "html_url": "https://x/1", "started_at": "2026-12-16T10:00:00Z",
             "completed_at": "2026-12-16T10:00:06Z"},
            {"name": "ISO", "status": "in_progress", "conclusion": None, "html_url": "https://x/2",
             "started_at": "2026-12-16T10:01:00Z", "completed_at": None},
            {"sin": "nombre"},
        ]
    }  # fmt: skip
    jobs = parse_jobs(payload)
    assert [j.name for j in jobs] == ["Lint", "ISO"]
    assert jobs[1].conclusion is None and jobs[1].completed is None
    assert parse_jobs(None) == ()
