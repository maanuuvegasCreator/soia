"""Datos que se obtienen durante el build: historial de git y estado del CI en GitHub.

Todo esto se ejecuta en GitHub Actions (o en local) al generar la página. El navegador
del visitante nunca contacta con GitHub ni con nadie: recibe HTML ya resuelto.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

COMMIT_MARKER = "\x00"
DONE_LINE = re.compile(r"\{\s*id:\s*([a-z0-9][a-z0-9-]*)\s*,.*\bestado:\s*hecho\b")
GITHUB_REMOTE = re.compile(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$")


@dataclass(frozen=True)
class Commit:
    sha: str
    date: dt.datetime
    subject: str
    body: str = ""


@dataclass(frozen=True)
class VmReport:
    """Un informe de pruebas de docs/pruebas/ (AAAA-MM-DD-...informe....md)."""

    date: dt.date
    title: str
    summary: str
    path: str  # relativo a la raíz del repositorio, con «/»


@dataclass(frozen=True)
class RoadmapSnapshot:
    """Una versión de roadmap.yml tal como quedó en un commit."""

    sha: str
    date: dt.datetime
    text: str


@dataclass(frozen=True)
class Job:
    name: str
    status: str
    conclusion: str | None
    url: str
    started: dt.datetime | None
    completed: dt.datetime | None


@dataclass(frozen=True)
class RunSummary:
    """La última ejecución de un workflow en main, con sus jobs."""

    workflow_name: str
    status: str
    conclusion: str | None
    url: str
    date: dt.datetime
    sha: str
    event: str
    jobs: tuple[Job, ...]


@dataclass(frozen=True)
class WorkflowRun:
    workflow_name: str
    status: str  # queued | in_progress | completed | ...
    conclusion: str | None  # success | failure | cancelled | ... (None si no ha terminado)
    url: str
    date: dt.datetime
    sha: str


@dataclass(frozen=True)
class RepoInfo:
    """Repositorio de GitHub, para construir enlaces."""

    server: str  # https://github.com
    slug: str  # propietario/nombre

    @property
    def url(self) -> str:
        return f"{self.server}/{self.slug}"

    def commit_url(self, sha: str) -> str:
        return f"{self.url}/commit/{sha}"

    def pr_url(self, number: int) -> str:
        return f"{self.url}/pull/{number}"


def _git(repo_dir: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_dir), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout


# --- Repositorio ------------------------------------------------------------------


def parse_remote_url(url: str) -> str | None:
    """Extrae «propietario/nombre» de una URL remota de GitHub (https o ssh)."""
    match = GITHUB_REMOTE.search(url.strip())
    return f"{match.group(1)}/{match.group(2)}" if match else None


def detect_repo(repo_dir: Path, explicit: str | None = None) -> RepoInfo | None:
    """En GitHub Actions usa GITHUB_REPOSITORY; en local, el remoto «origin»."""
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    slug = explicit or os.environ.get("GITHUB_REPOSITORY")
    if not slug:
        remote = _git(repo_dir, "remote", "get-url", "origin")
        slug = parse_remote_url(remote) if remote else None
    return RepoInfo(server=server, slug=slug) if slug else None


# --- Informes de pruebas ------------------------------------------------------------

REPORT_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-.*informe.*\.md$")
REPORT_RESULT = re.compile(r"^\*\*Resultado:\*\*\s*(.+)$", re.MULTILINE)


def load_vm_reports(repo_dir: Path) -> list[VmReport]:
    """Informes de docs/pruebas/, del más reciente al más antiguo.

    Título: la primera línea «# ...». Resumen: la línea «**Resultado:** ...».
    """
    folder = repo_dir / "docs" / "pruebas"
    if not folder.is_dir():
        return []
    reports: list[VmReport] = []
    for file in folder.glob("*.md"):
        match = REPORT_NAME.match(file.name)
        if not match:
            continue
        try:
            date = dt.date.fromisoformat(match.group(1))
            text = file.read_text(encoding="utf-8")
        except (ValueError, OSError):
            continue
        title = next(
            (line[2:].strip() for line in text.splitlines() if line.startswith("# ")), file.stem
        )
        result = REPORT_RESULT.search(text)
        summary = result.group(1).replace("**", "").strip() if result else ""
        reports.append(VmReport(date, title, summary, f"docs/pruebas/{file.name}"))
    return sorted(reports, key=lambda r: (r.date, r.path), reverse=True)


# --- Historial ----------------------------------------------------------------------


def parse_log(out: str) -> list[Commit]:
    """Interpreta la salida de `git log --format=%H%x1f%cI%x1f%s%x1f%b%x1e`."""
    commits: list[Commit] = []
    for record in out.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) != 4:
            continue
        sha, date, subject, body = parts
        commits.append(
            Commit(
                sha=sha.strip(),
                date=dt.datetime.fromisoformat(date),
                subject=subject,
                body=body.strip(),
            )
        )
    return commits


def recent_commits(repo_dir: Path, limit: int = 20) -> list[Commit]:
    """Últimos commits de HEAD (en CI, main), con su cuerpo. Vacío si no hay historial."""
    out = _git(repo_dir, "log", f"-{limit}", "--format=%H%x1f%cI%x1f%s%x1f%b%x1e")
    return parse_log(out) if out else []


def roadmap_snapshots(repo_dir: Path, roadmap_path: Path) -> list[RoadmapSnapshot]:
    """Cada versión de roadmap.yml en el historial, de la más antigua a la más nueva."""
    try:
        relative = roadmap_path.resolve().relative_to(repo_dir.resolve()).as_posix()
    except ValueError:
        return []
    out = _git(repo_dir, "log", "--format=%H%x1f%cI", "--", relative)
    if not out:
        return []
    snapshots: list[RoadmapSnapshot] = []
    for line in out.splitlines():
        parts = line.split("\x1f")
        if len(parts) != 2:
            continue
        sha, date = parts
        text = _git(repo_dir, "show", f"{sha}:{relative}")
        if text is not None:
            snapshots.append(RoadmapSnapshot(sha, dt.datetime.fromisoformat(date), text))
    return list(reversed(snapshots))


def parse_completion_log(log_text: str) -> dict[str, str]:
    """Dado `git log -p` de roadmap.yml (del más nuevo al más antiguo), devuelve
    {id de tarea: sha del commit más reciente que la pasó a «hecho»}.

    Un commit «pasa a hecho» una tarea si añade una línea de esa tarea con `estado: hecho`
    y no elimina ninguna que ya lo estuviera (así, editar el título de una tarea ya hecha
    no cambia su commit).
    """
    result: dict[str, str] = {}
    for chunk in log_text.split(COMMIT_MARKER):
        lines = chunk.splitlines()
        if not lines or not lines[0].strip():
            continue
        sha = lines[0].strip()
        added: set[str] = set()
        removed: set[str] = set()
        for line in lines[1:]:
            if line.startswith(("+++", "---")):
                continue
            if line.startswith(("+", "-")):
                match = DONE_LINE.search(line)
                if match:
                    (added if line[0] == "+" else removed).add(match.group(1))
        for task_id in added - removed:
            result.setdefault(task_id, sha)
    return result


def completion_commits(repo_dir: Path, roadmap_path: Path) -> dict[str, str]:
    try:
        relative = roadmap_path.resolve().relative_to(repo_dir.resolve())
    except ValueError:
        return {}
    out = _git(
        repo_dir,
        "log",
        "--format=%x00%H",  # git escribe un NUL (COMMIT_MARKER) antes de cada commit
        "-p",
        "-U0",
        "--no-color",
        "--no-ext-diff",
        "--",
        relative.as_posix(),
    )
    return parse_completion_log(out) if out else {}


# --- Estado del CI ------------------------------------------------------------------

FAILED = {"failure", "cancelled", "timed_out", "startup_failure"}
MAX_RUNS = 10


def _parse_time(value: object) -> dt.datetime:
    return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _as_run(item: dict[str, object], name: str) -> WorkflowRun:
    """Ejecución o job de la API → WorkflowRun. KeyError/ValueError si falta algo."""
    return WorkflowRun(
        workflow_name=name,
        status=str(item["status"]),
        conclusion=str(item["conclusion"]) if item.get("conclusion") else None,
        url=str(item["html_url"]),
        date=_parse_time(
            item.get("run_started_at") or item.get("started_at") or item["created_at"]
        ),
        sha=str(item.get("head_sha") or ""),
    )


def candidate_runs(payload: object) -> list[dict[str, object]]:
    """Ejecuciones de GET .../workflows/{archivo}/runs sin las de PRs (más nueva primero)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("workflow_runs"), list):
        return []
    return [
        r
        for r in payload["workflow_runs"]
        if isinstance(r, dict) and r.get("event") != "pull_request"
    ][:MAX_RUNS]


def pick_latest_run(payload: object) -> WorkflowRun | None:
    """La ejecución más reciente (sin contar PRs) del workflow."""
    for run in candidate_runs(payload):
        try:
            return _as_run(run, str(run.get("name") or ""))
        except (KeyError, ValueError):
            continue
    return None


def pick_job(
    runs_payload: object, jobs_of: Callable[[dict[str, object]], object], job_name: str
) -> WorkflowRun | None:
    """El resultado más reciente del job `job_name` (p. ej. «ISO pública»).

    - Se saltan las ejecuciones en las que el job no existía o se omitió a propósito
      (p. ej. la reconstrucción diaria, que no genera ISO).
    - Pero si se omitió porque falló un paso anterior (la imagen no se construyó), se
      devuelve ese fallo: no se esconde detrás de una ISO antigua que sí salió bien.
    """
    for run in candidate_runs(runs_payload):
        jobs_payload = jobs_of(run)
        jobs = jobs_payload.get("jobs") if isinstance(jobs_payload, dict) else None
        if not isinstance(jobs, list):
            continue
        job = next((j for j in jobs if isinstance(j, dict) and j.get("name") == job_name), None)
        if job is None:
            continue
        run_name = str(run.get("name") or "")
        try:
            if job.get("conclusion") == "skipped":
                if run.get("status") == "completed" and run.get("conclusion") in FAILED:
                    failed = _as_run(run, f"{run_name} (la ISO no llegó a construirse)")
                    return failed
                continue
            return _as_run(job, f"{run_name} · {job_name}")
        except (KeyError, ValueError):
            continue
    return None


def _optional_time(value: object) -> dt.datetime | None:
    return _parse_time(value) if isinstance(value, str) and value else None


def parse_jobs(payload: object) -> tuple[Job, ...]:
    """Jobs de GET .../actions/runs/{id}/jobs."""
    jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(jobs, list):
        return ()
    result: list[Job] = []
    for job in jobs:
        if not isinstance(job, dict) or not job.get("name"):
            continue
        result.append(
            Job(
                name=str(job["name"]),
                status=str(job.get("status") or ""),
                conclusion=str(job["conclusion"]) if job.get("conclusion") else None,
                url=str(job.get("html_url") or ""),
                started=_optional_time(job.get("started_at")),
                completed=_optional_time(job.get("completed_at")),
            )
        )
    return tuple(result)


def _get_json(url: str, token: str | None) -> object:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "soia-progress"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def latest_build(
    repo: RepoInfo,
    workflow_file: str,
    job_name: str | None,
    token: str | None,
    branch: str = "produccion",
) -> tuple[WorkflowRun | None, str | None]:
    """Consulta la API de GitHub. Devuelve (resultado, None) o (None, motivo).

    Con `job_name`, el resultado es el de ese job dentro del workflow; sin él, el del
    workflow completo. Nunca lanza: si GitHub falla, la página se publica igual y lo dice.
    """
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    query = urllib.parse.urlencode({"branch": branch, "per_page": MAX_RUNS})
    workflow = urllib.parse.quote(workflow_file, safe="")
    url = f"{api}/repos/{repo.slug}/actions/workflows/{workflow}/runs?{query}"

    def jobs_of(run: dict[str, object]) -> object:
        jobs_url = run.get("jobs_url")
        if not isinstance(jobs_url, str) or not jobs_url.startswith(api + "/"):
            return None
        return _get_json(f"{jobs_url}?per_page=100", token)

    try:
        payload = _get_json(url, token)
        if job_name:
            result = pick_job(payload, jobs_of, job_name)
            missing = f"No hay ninguna ejecución reciente del job «{job_name}» en {branch}."
        else:
            result = pick_latest_run(payload)
            missing = f"Todavía no hay ninguna ejecución en {branch}."
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None, f"No existe el workflow «{workflow_file}» en {repo.slug}."
        return None, f"GitHub respondió con el error {exc.code}."
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return None, f"No se pudo consultar GitHub ({exc.__class__.__name__})."
    if result is None:
        return None, missing
    return result, None


def latest_run_summary(
    repo: RepoInfo, workflow_file: str, token: str | None, branch: str = "produccion"
) -> tuple[RunSummary | None, str | None]:
    """La ejecución más reciente del workflow en `branch`, con el estado de cada job."""
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    query = urllib.parse.urlencode({"branch": branch, "per_page": MAX_RUNS})
    workflow = urllib.parse.quote(workflow_file, safe="")
    try:
        payload = _get_json(
            f"{api}/repos/{repo.slug}/actions/workflows/{workflow}/runs?{query}", token
        )
        runs = candidate_runs(payload)
        if not runs:
            return None, f"Todavía no hay ninguna ejecución en {branch}."
        run = runs[0]
        jobs_url = run.get("jobs_url")
        jobs: tuple[Job, ...] = ()
        if isinstance(jobs_url, str) and jobs_url.startswith(api + "/"):
            jobs = parse_jobs(_get_json(f"{jobs_url}?per_page=100", token))
        base = _as_run(run, str(run.get("name") or ""))
    except urllib.error.HTTPError as exc:
        return None, f"GitHub respondió con el error {exc.code}."
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError) as exc:
        return None, f"No se pudo consultar GitHub ({exc.__class__.__name__})."
    return (
        RunSummary(
            workflow_name=base.workflow_name,
            status=base.status,
            conclusion=base.conclusion,
            url=base.url,
            date=base.date,
            sha=base.sha,
            event=str(run.get("event") or ""),
            jobs=jobs,
        ),
        None,
    )
