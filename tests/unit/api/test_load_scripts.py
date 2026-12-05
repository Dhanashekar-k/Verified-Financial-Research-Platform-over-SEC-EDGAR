"""The k6 scripts parse, and the results parser only copies measured values (Track L runs k6)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from load.parse_k6 import NOT_MEASURED, collect

LOAD = Path(__file__).resolve().parents[3] / "load"


def summary(rate: float, p99: float, achieved: float, err: float = 0.0, dropped: int = 0) -> dict:
    return {
        "test": "T8a", "base_url": "x", "stub": True, "target_rate": rate, "duration_s": 60,
        "requests": 100, "achieved_rps": achieved, "error_rate": err, "check_pass_rate": 1,
        "dropped_iterations": dropped,
        "latency_ms": {"avg": 5, "p50": 4, "p90": 8, "p95": 9, "p99": p99, "max": 99},
    }  # fmt: skip


def test_max_passing_rate_is_the_highest_rate_that_met_every_threshold(tmp_path: Path) -> None:
    runs = [
        summary(50, 40, 50),
        summary(100, 120, 99),  # passes
        summary(200, 140, 150),  # latency fine but the rate was not sustained (150 < 190)
        summary(300, 400, 300),  # p99 too high
        summary(400, 20, 400, err=0.05),  # errors
    ]
    for r in runs:
        (tmp_path / f"T8a_{r['target_rate']}.json").write_text(json.dumps(r))
    out = collect("T8a", tmp_path, p99_ms=150, max_error_rate=0.01, generator="CloudShell")
    assert out["max_passing_rate"] == 100
    assert [r["meets_thresholds"] for r in out["runs"]] == [True, True, False, False, False]
    assert out["thresholds"] == {"p99_ms": 150, "p95_ms": None, "max_error_rate": 0.01}


def test_nothing_passing_or_nothing_run_is_not_measured(tmp_path: Path) -> None:
    (tmp_path / "T8a_50.json").write_text(json.dumps(summary(50, 900, 50)))
    assert collect("T8a", tmp_path, p99_ms=150)["max_passing_rate"] == NOT_MEASURED
    assert collect("T8a", tmp_path / "missing")["runs"] == []


@pytest.mark.parametrize("script", sorted(p.name for p in LOAD.glob("*.js")))
def test_k6_scripts_are_valid_modules(script: str) -> None:
    exe = shutil.which("node")
    assert exe is not None, "node is required for the UI and load script tests"
    source = (LOAD / script).read_text()
    subprocess.run(
        [exe, "--input-type=module", "--check"], input=source, text=True, check=True,
    )  # fmt: skip
