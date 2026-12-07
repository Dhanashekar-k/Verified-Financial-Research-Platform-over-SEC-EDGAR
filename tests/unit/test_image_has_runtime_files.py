"""Every file ``app/`` reads at run time must be in the API image (Track L, ADR-102).

v0.2.0 and v0.2.1 shipped without ``eval/gen/numeric_metrics_verified.txt``: ``.dockerignore``
excluded ``eval/gen`` and the Dockerfile never copied it, so a calc fallback raised
``FileNotFoundError`` (HTTP 500). Two things must both hold for a file: ``.dockerignore`` must not
exclude it, and the Dockerfile must COPY it (or a directory holding it). ``data/`` is not baked
in (``deploy.sh`` mounts it read-only at ``/app/data``); the one file taken from it, the company
list, is copied elsewhere in the image and named by ``EDGARQA_TRACKED_CIKS_PATH`` (ADR-108).
"""

from __future__ import annotations

import fnmatch
from pathlib import Path

import pytest

from app.api import db, main
from app.engine.entities import resolve_company
from app.engine.plan import catalog, fiscal_labels, planner

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_FILES = {
    "VERIFIED_PATH": catalog.VERIFIED_PATH,
    "CATALOG_PATH": catalog.CATALOG_PATH,
    "FEWSHOTS_PATH": planner.FEWSHOTS_PATH,
    "ALIASES_PATH": resolve_company.ALIASES_PATH,
    "SHIFT_FILE": fiscal_labels.SHIFT_FILE,
    "MIGRATION": db.MIGRATION,
    "TRACKED_CIKS_PATH": ROOT / "data/targets/tracked_ciks.csv",
}


def _ignored(rel: str, rules: list[str]) -> bool:
    """``.dockerignore`` semantics: in order, the last match wins, ``!`` re-includes."""
    ignored = False
    for rule in rules:
        negate = rule.startswith("!")
        pat = rule.lstrip("!").strip("/")
        hit = rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatch(rel, pat)
        if hit:
            ignored = not negate
    return ignored


def _rules() -> list[str]:
    lines = (ROOT / ".dockerignore").read_text().splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.startswith("#")]


def _copied(rel: str) -> bool:
    for line in (ROOT / "deploy" / "Dockerfile").read_text().splitlines():
        parts = line.split()
        if parts[:1] == ["COPY"] and not any(p.startswith("--from") for p in parts):
            for src in parts[1:-1]:
                src = src.strip("./").rstrip("/")
                if src and (rel == src or rel.startswith(src + "/")):
                    return True
    return False


@pytest.mark.parametrize("name", sorted(RUNTIME_FILES))
def test_a_runtime_file_is_not_excluded_by_dockerignore(name: str) -> None:
    path = RUNTIME_FILES[name]
    assert path.is_file(), f"{name} does not exist: {path}"
    rel = path.relative_to(ROOT).as_posix()
    assert not _ignored(rel, _rules()), f"{name} ({rel}) is excluded by .dockerignore"


@pytest.mark.parametrize("name", sorted(RUNTIME_FILES))
def test_a_runtime_file_is_copied_into_the_image(name: str) -> None:
    rel = RUNTIME_FILES[name].relative_to(ROOT).as_posix()
    assert _copied(rel), f"{name} ({rel}) is not COPYed by deploy/Dockerfile"


def test_the_ui_directory_is_in_the_image() -> None:
    assert _copied(main.UI_DIR.relative_to(ROOT).as_posix() + "/index.html")


def test_the_matcher_would_have_caught_the_old_dockerignore() -> None:
    old = [r for r in _rules() if not r.startswith("!")]
    assert "eval/gen" in old
    assert _ignored("eval/gen/numeric_metrics_verified.txt", old)
    assert not _ignored(
        "eval/gen/numeric_metrics_verified.txt", [*old, "!eval/gen/numeric_metrics_verified.txt"]
    )


def test_the_company_list_is_read_from_where_the_image_puts_it() -> None:
    """The mount over ``/app/data`` would hide a copy left under it."""
    docker = (ROOT / "deploy" / "Dockerfile").read_text()
    (line,) = [ln for ln in docker.splitlines() if ln.startswith("COPY data/targets/")]
    destination = "/app/" + line.split()[-1].removeprefix("./")
    assert f"ENV EDGARQA_TRACKED_CIKS_PATH={destination}" in docker
    assert not destination.startswith("/app/data/")
