"""La guía para crear una herramienta enseña el código que lleva el sistema, no una copia vieja."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
GUIDE = (ROOT / "docs/crear-una-herramienta.md").read_text(encoding="utf-8")
BLOCK = re.compile(r"<!-- (tools/\S+) -->\n```\w+\n(.*?)\n```", re.DOTALL)


def test_the_code_of_the_guide_is_the_real_one() -> None:
    blocks = BLOCK.findall(GUIDE)
    assert {Path(file).name for file, _ in blocks} == {"manifest.toml", "tool.py", "test_tool.py"}
    for file, code in blocks:
        assert code in (ROOT / file).read_text(encoding="utf-8"), f"{file} ha cambiado:\n{code}"


def test_its_links_exist() -> None:
    for link in re.findall(r"\]\(([^)#]+)\)", GUIDE):
        assert link.startswith("https://") or (ROOT / "docs" / link).exists(), link


def test_its_example_is_in_the_evaluation() -> None:
    cases = (ROOT / "tools/evaluacion.toml").read_text(encoding="utf-8")
    [example] = re.findall(r"```toml\n(\[\[caso\]\]\n.*?)\n```", GUIDE, re.DOTALL)
    assert example in cases
