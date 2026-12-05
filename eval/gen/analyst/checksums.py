"""CHECKSUMS for an analyst_v2 directory: ``<sha256>  <file name>``, sorted, family files and
``splits.json``. ``python -m eval.gen.analyst.checksums --verify eval/sets/analyst_v2`` (CI and
Sprint C/D). The top-level ``eval.check_gold`` does not look inside ``eval/sets/analyst_v2/``."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

from eval.schemas import ANALYST_SET_FILES

COVERED = (*ANALYST_SET_FILES.values(), "splits.json")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compute(directory: Path) -> str:
    names = sorted(n for n in COVERED if (directory / n).is_file())
    return "".join(f"{digest(directory / n)}  {n}\n" for n in names)


def verify(directory: Path) -> list[str]:
    """Problems (empty = the directory matches its CHECKSUMS)."""
    path = directory / "CHECKSUMS"
    if not path.is_file():
        return [f"{path} is missing"]
    expected: dict[str, str] = {}
    for line in path.read_text().splitlines():
        h, sep, name = line.partition("  ")
        if not sep or len(h) != 64:
            return [f"malformed CHECKSUMS line {line!r}"]
        expected[name] = h
    problems = []
    for name in sorted(set(expected) | {n for n in COVERED if (directory / n).is_file()}):
        if name not in expected:
            problems.append(f"{name}: not listed in CHECKSUMS")
        elif not (directory / name).is_file():
            problems.append(f"{name}: listed but missing")
        elif digest(directory / name) != expected[name]:
            problems.append(f"{name}: content differs from CHECKSUMS")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("directory", type=Path)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    if args.verify:
        problems = verify(args.directory)
        for p in problems:
            print(f"checksums: {p}", file=sys.stderr)
        print("checksums: ok" if not problems else "checksums: FAILED")
        return 1 if problems else 0
    print(compute(args.directory), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
