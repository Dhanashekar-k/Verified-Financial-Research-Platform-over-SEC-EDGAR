"""deploy/deploy.sh and deploy/ssm_run.sh against fake `aws`, `docker`, `curl` and `systemctl`.

What this proves: a release that is healthy becomes `current` (the old one `previous`); a release
that fails its health check is rolled back to the previous image and the script exits 1 (the bad
deploy of docs/runbook.md); a placeholder Anthropic key stops the deploy before anything is
pulled; ssm_run.sh exits 0 only on Success. It proves nothing about real Docker, SSM or ECR.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

DEPLOY = Path(__file__).resolve().parents[3] / "deploy"

FAKE_AWS = r"""#!/usr/bin/env bash
case "$*" in
  *"sts get-caller-identity"*) echo 123456789012 ;;
  *"ssm get-parameter"*"anthropic_api_key"*) cat "$STATE/anthropic" ;;
  *"ssm get-parameter"*) echo "value-$(basename "${*##*--name }" | cut -d' ' -f1)" ;;
  *"ecr get-login-password"*) echo token ;;
  *"s3 sync"*|*"s3 cp"*) : ;;
  *"ssm send-command"*) echo cmd-1 ;;
  *"get-command-invocation"*"--query Status"*) cat "$STATE/ssm_status" ;;
  *"get-command-invocation"*) printf 'output-line\t' ;;
  *) echo "fake aws: unhandled $*" >&2; exit 2 ;;
esac
"""
FAKE_DOCKER = r"""#!/usr/bin/env bash
echo "docker $*" >> "$STATE/calls"
# Like the real `docker login --password-stdin`, read all of stdin. A fake that exits without
# reading made `aws ecr get-login-password | docker login ...` die of SIGPIPE (exit 141 under
# `set -o pipefail`) whenever the writer lost the race: the cause of the old flaky failures.
case "$*" in *--password-stdin*) cat >/dev/null ;; esac
case "$1" in
  run)  # remember the image tag of the api container (the last argument)
    case "$*" in *edgarqa-api*) echo "${@: -1}" | sed 's/.*://' > "$STATE/running" ;; esac ;;
  rm)   case "$*" in *"edgarqa-api"*) rm -f "$STATE/running" ;; esac ;;
  inspect) exit 1 ;;
  images) cat "$STATE/images" 2>/dev/null || true ;;
esac
exit 0
"""
FAKE_CURL = r"""#!/usr/bin/env bash
case "$*" in
  *"api/token"*) echo tok ;;
  *"placement/region"*) echo us-east-2 ;;
  *"/v1/health"*)
    [ -f "$STATE/running" ] || exit 22
    tag=$(cat "$STATE/running")
    grep -qx "$tag" "$STATE/bad_tags" 2>/dev/null && exit 22
    echo '{"status":"ok"}' ;;
esac
"""


def _install(tmp: Path, name: str, body: str) -> None:
    path = tmp / "bin" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def box(tmp_path: Path) -> dict[str, object]:
    state, root = tmp_path / "state", tmp_path / "opt"
    state.mkdir()
    root.mkdir()
    (root / "pgpass").write_text("pw")
    (state / "anthropic").write_text("sk-real\n")
    (state / "bad_tags").write_text("")
    for name, body in (("aws", FAKE_AWS), ("docker", FAKE_DOCKER), ("curl", FAKE_CURL)):
        _install(tmp_path, name, body)
    _install(tmp_path, "systemctl", "#!/usr/bin/env bash\nexit 0\n")
    for tool in ("jq",):
        found = shutil.which(tool)
        if found:
            os.symlink(found, tmp_path / "bin" / tool)
    env = {
        **os.environ,
        "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
        "STATE": str(state),
        "EDGARQA_ROOT": str(root),
        "EDGARQA_SYSTEMD_DIR": str(tmp_path),
        "EDGARQA_HEALTH_SECONDS": "2",
    }
    return {"env": env, "state": state, "root": root}


def run_deploy(box: dict[str, object], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(DEPLOY / "deploy.sh"), *args],
        env=box["env"], capture_output=True, text=True, timeout=60,
    )  # type: ignore[arg-type]  # fmt: skip


def test_a_healthy_release_becomes_current_and_the_old_one_previous(box) -> None:  # type: ignore[no-untyped-def]
    root: Path = box["root"]
    assert run_deploy(box, "aaa").returncode == 0
    assert (root / "current").read_text().strip() == "aaa" and not (root / "previous").exists()
    done = run_deploy(box, "bbb")
    assert done.returncode == 0 and "deployed bbb (previous: aaa)" in done.stdout
    assert (root / "current").read_text().strip() == "bbb"
    assert (root / "previous").read_text().strip() == "aaa"
    env_file = (root / "api.env").read_text()
    assert "EDGARQA_API_ORIGIN_VERIFY=" in env_file and "EDGARQA_API_PEPPER=" in env_file
    assert oct((root / "api.env").stat().st_mode & 0o777) == "0o600"  # root-only


def test_an_unhealthy_release_rolls_back_and_fails_the_deploy(box) -> None:  # type: ignore[no-untyped-def]
    root: Path = box["root"]
    state: Path = box["state"]
    assert run_deploy(box, "good").returncode == 0
    (state / "bad_tags").write_text("good-bad\n")  # the intentional bad deploy
    bad = run_deploy(box, "good-bad")
    assert bad.returncode == 1 and "rolling back to good" in bad.stdout
    assert "rolled back to good" in bad.stdout
    assert (state / "running").read_text().strip() == "good"  # the old image serves again
    assert (root / "current").read_text().strip() == "good"  # the bad release never became current
    assert (
        "previous" not in [p.name for p in root.iterdir()]
        or (root / "previous").read_text() != "good-bad"
    )


def test_the_first_release_with_no_previous_just_fails(box) -> None:  # type: ignore[no-untyped-def]
    (box["state"] / "bad_tags").write_text("first\n")  # type: ignore[index]
    result = run_deploy(box, "first")
    assert result.returncode == 1 and "no previous release to roll back to" in result.stdout


def test_manual_rollback_returns_to_the_previous_release(box) -> None:  # type: ignore[no-untyped-def]
    root: Path = box["root"]
    run_deploy(box, "one")
    run_deploy(box, "two")
    assert run_deploy(box, "--rollback").returncode == 0
    assert (root / "current").read_text().strip() == "one"
    assert (root / "previous").read_text().strip() == "two"


def test_a_placeholder_anthropic_key_stops_the_deploy_before_any_pull(box) -> None:  # type: ignore[no-untyped-def]
    (box["state"] / "anthropic").write_text("REPLACE_ME\n")  # type: ignore[index]
    result = run_deploy(box, "abc")
    assert result.returncode != 0 and "still the placeholder" in result.stdout
    calls = box["state"] / "calls"  # type: ignore[index]
    assert not calls.exists() or "pull" not in calls.read_text()


@pytest.mark.parametrize(("status", "code"), [("Success", 0), ("Failed", 1), ("TimedOut", 1)])
def test_ssm_run_succeeds_only_on_success(box, tmp_path: Path, status: str, code: int) -> None:  # type: ignore[no-untyped-def]
    if shutil.which("jq") is None:
        pytest.fail("jq is required for the deploy script tests", pytrace=False)
    (box["state"] / "ssm_status").write_text(status + "\n")  # type: ignore[index]
    script = tmp_path / "remote.sh"
    script.write_text("echo hello\n")
    env = {**box["env"], "SSM_POLL_SECONDS": "0"}  # type: ignore[dict-item]
    result = subprocess.run(
        ["bash", str(DEPLOY / "ssm_run.sh"), "i-123", str(script), "30"],
        env=env, capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    assert result.returncode == code and f"SSM status: {status}" in result.stdout


def test_redeploying_the_live_release_keeps_the_rollback_target(box) -> None:  # type: ignore[no-untyped-def]
    root: Path = box["root"]
    run_deploy(box, "one")
    run_deploy(box, "two")
    assert run_deploy(box, "two").returncode == 0  # a tuning reload of the same release
    assert (root / "previous").read_text().strip() == "one"
