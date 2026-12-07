"""The API image carries ``app/`` and no ``eval/`` (ADR-075): nothing under app/ may import it, and
``deploy/Dockerfile`` must not copy it."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _imports_eval(path: Path) -> list[int]:
    hits: list[int] = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            hits += [node.lineno for a in node.names if a.name.split(".")[0] == "eval"]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "eval":
            hits.append(node.lineno)
    return hits


def test_no_module_under_app_imports_eval() -> None:
    bad = {
        str(p.relative_to(ROOT)): lines
        for p in (ROOT / "app").rglob("*.py")
        if (lines := _imports_eval(p))
    }
    assert bad == {}


ALLOWED_EVAL_DATA = (
    "eval/gen/numeric_metrics_verified.txt"  # a reviewed list the app reads (ADR-102)
)


def test_the_api_image_does_not_copy_eval() -> None:
    """No eval code in the image; the one data file under eval/ the app reads is the exception."""
    copies = [
        line
        for line in (ROOT / "deploy" / "Dockerfile").read_text().splitlines()
        if line.startswith(("COPY", "ADD"))
        and any(src.strip("./").split("/")[0] == "eval" for src in line.split()[1:-1])
        and line.split()[1].strip("./") != ALLOWED_EVAL_DATA
    ]
    assert copies == []


def test_the_factory_builds_the_engine_and_each_arm() -> None:
    from app.engine.factory import ENGINE_ARMS, engine_system

    assert engine_system("engine").name == "engine"
    for arm, flags in ENGINE_ARMS.items():
        system = engine_system(arm)
        assert system.name == arm
        for flag, value in flags.items():
            if flag in ("use_sql", "use_calc"):
                assert getattr(system, flag) is value


def test_an_unknown_engine_system_is_refused() -> None:
    import pytest

    from app.engine.factory import engine_system

    with pytest.raises(KeyError, match="unknown engine system"):
        engine_system("typo")
