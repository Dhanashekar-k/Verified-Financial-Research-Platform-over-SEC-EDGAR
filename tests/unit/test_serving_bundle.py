"""The serving bundle (scripts/serving_deploy.sh) must carry every project module the incremental
loader imports; the first deploy (2026-12-06) lacked pipelines/ingest/ingest_log.py, so each
message was applied and then returned to the queue."""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(".")
ENTRY = "serving.load.incremental"
PROJECT = ("serving", "pipelines", "app")


def module_file(name: str) -> Path | None:
    base = ROOT / name.replace(".", "/")
    for cand in (base.with_suffix(".py"), base / "__init__.py"):
        if cand.is_file():
            return cand
    return None


def closure(entry: str) -> set[Path]:
    seen: set[str] = set()
    files: set[Path] = set()
    todo = [entry]
    while todo:
        name = todo.pop()
        if name in seen or (path := module_file(name)) is None:
            continue
        seen.add(name)
        files.add(path)
        parts = name.split(".")
        todo += [".".join(parts[:i]) for i in range(1, len(parts))]  # the parent packages
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                todo += [a.name for a in node.names if a.name.split(".")[0] in PROJECT]
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in PROJECT:
                    todo.append(node.module)
                    todo += [f"{node.module}.{a.name}" for a in node.names]
    return files


def bundled_paths() -> list[str]:
    text = Path("scripts/serving_deploy.sh").read_text()
    block = re.search(r'tar [^\n]*"\$bundle" \\\n((?:.*\\\n)*.*)', text)
    assert block, "the tar command moved: update this test"
    words = re.sub(r"#[^\n]*", "", block.group(1)).replace("\\", " ").split()
    return [w for w in words if not w.startswith("-")]


def test_the_bundle_has_every_module_the_loader_imports() -> None:
    bundled = bundled_paths()
    missing = [
        str(f)
        for f in sorted(closure(ENTRY))
        if not any(str(f) == b or str(f).startswith(b.rstrip("/") + "/") for b in bundled)
    ]
    assert not missing, f"not in the serving bundle: {missing}"
