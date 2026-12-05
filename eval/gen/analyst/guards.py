"""The three generator guards (08_fast_finish.md A7; every one fails closed).

1. Pre-registration: ``docs/review/05_eval_design.md`` must hash to the pin in
   ``eval/gen/analyst_v2_prereg.json`` AND the last commit that touched it must be the pinned one.
2. No engine compiler: enforced by a unit test over the import graph (``tests/unit/eval/
   test_analyst_guards.py``); ``forbidden_imports`` is the checker it uses.
3. Output confinement: every path the generator writes is resolved and must sit under the drafts
   root ``eval/sets/drafts/``; gold directories are unreachable from here.
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path

PREREG_PATH = Path("eval/gen/analyst_v2_prereg.json")
DRAFTS_ROOT = Path("eval/sets/drafts")
FORBIDDEN_MODULES = ("app.engine.plan.compiler",)

GitLastCommit = Callable[[str], str]


class GuardError(RuntimeError):
    """A guard refused; the generator must not continue."""


def git_last_commit(path: str) -> str:
    """``git log -1 --format=%H -- <path>``; empty string when git or the path is unknown."""
    try:
        out = subprocess.run(  # noqa: S603 (fixed argv, no shell)
            ["git", "log", "-1", "--format=%H", "--", path],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def check_prereg(
    *,
    root: Path = Path("."),
    prereg: Path = PREREG_PATH,
    git_lookup: GitLastCommit = git_last_commit,
) -> dict[str, str]:
    """Raise ``GuardError`` unless the design file matches its pin; return the pin for the summary.

    ``git_lookup`` is injected so a test can fake it. Any missing piece (pin file, design file,
    git answer) is a refusal, never a pass."""
    try:
        pin = json.loads((root / prereg).read_text())
        design = str(pin["design_file"])
        want_sha = str(pin["content_sha256"])
        want_commit = str(pin["pinned_commit"])
    except (OSError, ValueError, KeyError) as err:
        raise GuardError(f"cannot read the pre-registration pin {prereg}: {err}") from err
    try:
        have_sha = hashlib.sha256((root / design).read_bytes()).hexdigest()
    except OSError as err:
        raise GuardError(f"cannot read the design file {design}: {err}") from err
    if have_sha != want_sha:
        raise GuardError(
            f"{design} changed since it was pre-registered (sha256 {have_sha[:12]} != "
            f"{want_sha[:12]}); refusing to generate"
        )
    last = git_lookup(design)
    if not last:
        raise GuardError(
            f"git could not report the last commit of {design}; refusing (fail closed)"
        )
    if last != want_commit:
        raise GuardError(
            f"the last commit touching {design} is {last[:12]}, the pin says {want_commit[:12]}; "
            "refusing to generate"
        )
    return {"design_file": design, "pinned_commit": want_commit, "content_sha256": want_sha}


def confine_output(path: Path, *, drafts_root: Path = DRAFTS_ROOT) -> Path:
    """The resolved ``path``, which must lie inside ``drafts_root`` (symlinks and ``..`` followed).

    A path equal to the root itself is allowed only as a directory to write into."""
    root = drafts_root.resolve()
    resolved = path.resolve()
    if resolved != root and not resolved.is_relative_to(root):
        raise GuardError(
            f"{path} resolves outside {drafts_root}/; the generator only writes drafts"
        )
    return resolved


def safe_write_text(path: Path, text: str, *, drafts_root: Path = DRAFTS_ROOT) -> Path:
    """Write ``text`` to ``path`` after confining it (creates parent directories)."""
    target = confine_output(path, drafts_root=drafts_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


# --- import-graph check --------------------------------------------------------------------------


def _imports_of(source: str, module: str, is_package: bool) -> set[str]:
    """Absolute module names a source file imports (relative imports resolved from ``module``)."""
    found: set[str] = set()
    base = module.split(".") if is_package else module.split(".")[:-1]
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                prefix = base[: len(base) - node.level + 1]
                target = ".".join([*prefix, *([node.module] if node.module else [])])
            else:
                target = node.module or ""
            found.add(target)
            found |= {f"{target}.{a.name}" for a in node.names if a.name != "*"}
    return found


def _module_file(name: str, root: Path) -> tuple[Path, bool] | None:
    rel = Path(*name.split("."))
    if (root / rel).with_suffix(".py").is_file():
        return (root / rel).with_suffix(".py"), False
    if (root / rel / "__init__.py").is_file():
        return root / rel / "__init__.py", True
    return None


def reachable_modules(entry_modules: Iterable[str], root: Path = Path(".")) -> set[str]:
    """Every first-party module (found under ``root``) transitively imported from the entries.

    Third-party and stdlib names have no file under ``root`` and are skipped; a package import
    pulls in the package's ``__init__`` and every parent package, like the interpreter does."""
    seen: set[str] = set()
    todo = list(entry_modules)
    while todo:
        name = todo.pop()
        parts = name.split(".")
        for i in range(1, len(parts) + 1):
            todo_name = ".".join(parts[:i])
            if todo_name in seen:
                continue
            located = _module_file(todo_name, root)
            if located is None:
                continue
            seen.add(todo_name)
            path, is_pkg = located
            todo.extend(_imports_of(path.read_text(), todo_name, is_pkg))
    return seen


def forbidden_imports(
    entry_modules: Iterable[str],
    *,
    root: Path = Path("."),
    forbidden: Iterable[str] = FORBIDDEN_MODULES,
) -> set[str]:
    """Forbidden modules reachable from the entries (empty set = clean)."""
    reached = reachable_modules(entry_modules, root)
    return {m for m in forbidden if m in reached}
