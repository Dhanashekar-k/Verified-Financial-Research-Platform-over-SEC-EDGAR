"""The systemd units the serving box runs: settings that broke a start once stay pinned."""

from __future__ import annotations

from pathlib import Path

UNIT = Path("serving/box/edgarqa-incremental-loader.service")


def settings(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition("=")
            out[key.strip()] = value.strip()
    return out


def test_the_loader_can_see_the_venv_interpreter_under_root() -> None:
    """/opt/edgarqa/venv/bin/python links into /root/.local/share/uv; ProtectHome=true hides /root
    from the service, so it exited 127 on every start."""
    assert settings(UNIT)["ProtectHome"] in ("read-only", "false")


def test_the_loader_runs_the_module_the_runbook_names() -> None:
    assert "serving.load.incremental" in UNIT.read_text()
