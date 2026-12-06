"""scripts/ingest_image.sh against fake `aws`, `docker` and `uv` (in a throwaway git repo).

What this proves: the ECR login and the push use credentials exported once from the profile
(`aws configure export-credentials`), never `--profile` on the ECR calls, because the org SCP denies
`ecr:GetAuthorizationToken` on the `--profile` path (found in Sprint C part 2a); a dry run touches
no AWS API at all; a dirty tree is refused. It proves nothing about real Docker or ECR.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]

FAKE_AWS = r"""#!/usr/bin/env bash
echo "aws $* | key=${AWS_ACCESS_KEY_ID:-none} profile=${AWS_PROFILE:-none}" >> "$STATE/calls"
case "$*" in
  *"configure export-credentials"*)
    echo "export AWS_ACCESS_KEY_ID=AKIAFAKE"; echo "export AWS_SECRET_ACCESS_KEY=secret"
    echo "export AWS_SESSION_TOKEN=token" ;;
  *"sts get-caller-identity"*) echo 123456789012 ;;
  *"ecr get-login-password"*) echo token ;;
  *) echo "fake aws: unhandled $*" >&2; exit 2 ;;
esac
"""
FAKE_DOCKER = r"""#!/usr/bin/env bash
echo "docker $*" >> "$STATE/calls"
case "$*" in *--password-stdin*) cat >/dev/null ;; esac
case "$1 $2" in "image inspect") echo 1234 ;; esac
exit 0
"""
FAKE_UV = r"""#!/usr/bin/env bash
# `uv run python -m scripts.stage_model download --dest <dir>`: make the model directory.
dest=""; while [ $# -gt 0 ]; do [ "$1" = "--dest" ] && dest="$2"; shift; done
[ -n "$dest" ] && mkdir -p "$dest"
exit 0
"""


def make_repo(tmp: Path) -> tuple[Path, Path, dict[str, str]]:
    repo = tmp / "repo"
    (repo / "scripts").mkdir(parents=True)
    shutil.copy(REPO / "scripts" / "ingest_image.sh", repo / "scripts" / "ingest_image.sh")
    (repo / "infra" / "ingest").mkdir(parents=True)
    (repo / "infra" / "ingest" / "Dockerfile").write_text("FROM scratch\n")
    (repo / "infra" / "ingest" / "requirements-ingest.txt").write_text("\n")
    for pkg in ("common", "fetch", "parsing", "ingest"):
        (repo / "pipelines" / pkg).mkdir(parents=True)
        (repo / "pipelines" / pkg / "__init__.py").write_text("")
    (repo / "pipelines" / "__init__.py").write_text("")
    git = ["git", "-C", str(repo)]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run(
        [*git, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], check=True
    )
    bin_dir, state = tmp / "bin", tmp / "state"
    bin_dir.mkdir()
    state.mkdir()
    for name, body in (("aws", FAKE_AWS), ("docker", FAKE_DOCKER), ("uv", FAKE_UV)):
        p = bin_dir / name
        p.write_text(body)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
    env = {
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "HOME": str(tmp),
        "STATE": str(state),
        "GIT_CONFIG_GLOBAL": "/dev/null",
    }
    return repo, state, env


def run(repo: Path, env: dict[str, str], **extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "scripts/ingest_image.sh"],
        cwd=repo, env={**env, **extra}, capture_output=True, text=True, check=False,
    )  # fmt: skip


def calls(state: Path) -> list[str]:
    f = state / "calls"
    return f.read_text().splitlines() if f.exists() else []


def test_a_dry_run_builds_and_touches_no_aws_api(tmp_path: Path) -> None:
    repo, state, env = make_repo(tmp_path)
    r = run(repo, env)
    assert r.returncode == 0, r.stderr
    assert not any(c.startswith("aws ") for c in calls(state))
    assert not any(c.startswith("docker push") for c in calls(state))
    assert "dry run (nothing pushed)" in r.stdout


def test_the_push_logs_in_with_exported_credentials_not_a_profile(tmp_path: Path) -> None:
    repo, state, env = make_repo(tmp_path)
    r = run(repo, env, YES="1", AWS_PROFILE="edgarqa")
    assert r.returncode == 0, r.stderr
    aws = [c for c in calls(state) if c.startswith("aws ")]
    export = [c for c in aws if "configure export-credentials" in c]
    assert len(export) == 1 and "--profile edgarqa" in export[0]
    others = [c for c in aws if "configure export-credentials" not in c]
    assert others, "the login and the identity lookup must run"
    for c in others:
        assert "--profile" not in c, c
        assert "key=AKIAFAKE" in c and "profile=none" in c, c
    pushed = [c for c in calls(state) if c.startswith("docker push")]
    assert (
        len(pushed) == 1
        and "123456789012.dkr.ecr.us-east-2.amazonaws.com/edgarqa-ingest:" in pushed[0]
    )


def test_a_dirty_tree_is_not_pushed(tmp_path: Path) -> None:
    repo, state, env = make_repo(tmp_path)
    (repo / "pipelines" / "ingest" / "__init__.py").write_text("# changed\n")
    r = run(repo, env, YES="1")
    assert r.returncode == 1 and "refusing to push a dirty tree" in r.stderr
    assert not any(c.startswith("docker push") for c in calls(state))


@pytest.mark.parametrize("region", ["us-east-2", "us-west-2"])
def test_the_region_follows_aws_region(tmp_path: Path, region: str) -> None:
    repo, state, env = make_repo(tmp_path)
    r = run(repo, env, YES="1", AWS_REGION=region)
    assert r.returncode == 0, r.stderr
    pushed = [c for c in calls(state) if c.startswith("docker push")]
    assert f".dkr.ecr.{region}.amazonaws.com/edgarqa-ingest:" in pushed[0]
