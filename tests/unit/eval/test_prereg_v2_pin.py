"""The V2 pre-registration pin (P1-B00.7), modelled on the analyst_v2 pin test in
``test_analyst_guards.py``: ``planning/v2/PREREG.md`` must hash to ``planning/v2/prereg_pin.json``.
The pin is checked with the same guard the analyst generator uses (``guards.check_prereg``)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from eval.gen.analyst import guards
from eval.gen.analyst.guards import GuardError

REPO = Path(__file__).resolve().parents[3]
PIN = Path("planning/v2/prereg_pin.json")
DESIGN = "planning/v2/PREREG.md"
SECTIONS = [
    "Sets",
    "Scoring rules",
    "Arms",
    "Thresholds",
    "Analysis plan",
    "Regression limits",
    "Stopping rules",
]


def _root(tmp_path: Path, text: str = "the design", *, sha: str | None = None) -> Path:
    (tmp_path / "planning/v2").mkdir(parents=True)
    (tmp_path / DESIGN).write_text(text)
    pin = {
        "design_file": DESIGN,
        "pinned_commit": "c0",
        "content_sha256": sha or hashlib.sha256(text.encode()).hexdigest(),
    }
    (tmp_path / PIN).write_text(json.dumps(pin))
    return tmp_path


def test_the_real_prereg_matches_its_real_pin() -> None:
    pin = json.loads((REPO / PIN).read_text())
    assert pin["design_file"] == DESIGN
    got = guards.check_prereg(root=REPO, prereg=PIN, git_lookup=lambda p: pin["pinned_commit"])
    assert got["content_sha256"] == hashlib.sha256((REPO / DESIGN).read_bytes()).hexdigest()


def test_a_changed_prereg_is_refused_until_it_is_re_pinned(tmp_path: Path) -> None:
    root = _root(tmp_path)
    guards.check_prereg(root=root, prereg=PIN, git_lookup=lambda p: "c0")
    (root / DESIGN).write_text("the design, edited")
    with pytest.raises(GuardError, match="changed since it was pre-registered"):
        guards.check_prereg(root=root, prereg=PIN, git_lookup=lambda p: "c0")


def test_a_missing_pin_or_a_missing_prereg_is_refused(tmp_path: Path) -> None:
    with pytest.raises(GuardError, match="pin"):
        guards.check_prereg(root=tmp_path, prereg=PIN, git_lookup=lambda p: "c0")
    root = _root(tmp_path / "a")
    (root / DESIGN).unlink()
    with pytest.raises(GuardError, match="design file"):
        guards.check_prereg(root=root, prereg=PIN, git_lookup=lambda p: "c0")


def test_the_prereg_has_every_required_section_in_order() -> None:
    headings = [
        line[3:].strip()
        for line in (REPO / DESIGN).read_text().splitlines()
        if line.startswith("## ")
    ]
    assert headings == SECTIONS
