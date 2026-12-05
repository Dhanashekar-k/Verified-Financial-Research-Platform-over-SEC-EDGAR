"""Static checks on `infra/terraform/modules/ingest` that need no terraform binary: the handlers the
module names exist, the state machine template is valid ASL JSON that only uses defined states and
placeholders, and the default SEC rates respect Hard rule 9. (The variable validation itself is
exercised by `terraform test`, see tests/rates.tftest.hcl in the module.)"""

from __future__ import annotations

import importlib
import json
import re
from pathlib import Path

MODULE = Path(__file__).resolve().parents[3] / "infra" / "terraform" / "modules" / "ingest"
MAIN = (MODULE / "main.tf").read_text()
VARIABLES = (MODULE / "variables.tf").read_text()


def test_every_handler_named_in_the_module_is_a_function_of_the_handlers_module() -> None:
    handlers = importlib.import_module("pipelines.ingest.handlers")
    named = re.findall(r'handler = "([\w.]+)"', MAIN)

    assert len(named) == 6
    for dotted in named:
        module, _, func = dotted.rpartition(".")
        assert module == "pipelines.ingest.handlers"
        assert callable(getattr(handlers, func)), dotted


def test_the_state_machine_template_is_valid_asl_with_every_target_defined() -> None:
    text = (MODULE / "state_machine.asl.json.tftpl").read_text()
    placeholders = set(re.findall(r"\$\{(\w+)\}", text))
    assert placeholders == {"discover_arn", "drain_arn", "merge_arn", "companyfacts_arn"}
    machine = json.loads(re.sub(r"\$\{(\w+)\}", r"arn:\1", text))

    def check(states: dict[str, dict[str, object]], start: str) -> None:
        assert start in states
        for name, state in states.items():
            nexts = [state.get("Next"), state.get("Default")]
            nexts += [c["Next"] for c in state.get("Choices", [])]  # type: ignore[attr-defined]
            for target in filter(None, nexts):
                assert target in states, f"{name} -> {target}"
            if state["Type"] not in ("Choice", "Succeed", "Fail"):
                assert state.get("Next") or state.get("End"), name
            if state["Type"] == "Map":
                inner = state["ItemProcessor"]  # type: ignore[index]
                check(inner["States"], inner["StartAt"])  # type: ignore[index]

    check(machine["States"], machine["StartAt"])
    assert machine["TimeoutSeconds"] > 0  # a stuck drain loop fails instead of waiting forever
    each = machine["States"]["EachDay"]
    assert each["MaxConcurrency"] == 1  # days are processed one after the other
    loop = each["ItemProcessor"]["States"]
    assert loop["WaitForWorkers"]["Next"] == "CheckDrain"  # Wait -> Choice -> Wait loop


def test_the_default_sec_rates_stay_within_eight_requests_a_second() -> None:
    block = re.search(r"default = \{\s*(.*?)\}", VARIABLES, re.S)
    assert block
    values = {k: float(v) for k, v in re.findall(r"(\w+)\s*=\s*([\d.]+)", block.group(1))}

    worst = (
        values["workers_concurrency"] * values["workers_rate"]
        + values["phase_rate"]
        + values["probe_rate"]
    )  # workers, one phase function (discover or companyfacts) and the probe at the same time

    assert values["workers_concurrency"] == 2 and values["workers_rate"] <= 4
    assert worst <= 8


def test_lambdas_are_outside_a_vpc_and_the_queues_have_the_specified_redrive() -> None:
    assert "vpc_config" not in MAIN
    assert "maxReceiveCount     = 3" in MAIN
    assert re.search(r"batch_size\s*=\s*1\b", MAIN)
    assert "retention_in_days = var.log_retention_days" in MAIN
    assert re.search(r"log_retention_days\".*?default\s*=\s*7", VARIABLES, re.S)


# -- the image the module's functions run --------------------------------------------------------

REPO = MODULE.parents[3]
DOCKERFILE = (REPO / "infra" / "ingest" / "Dockerfile").read_text()


def test_the_image_is_arm64_pinned_by_digest_and_holds_the_model() -> None:
    assert re.search(
        r"^FROM public\.ecr\.aws/lambda/python:3\.12-arm64@sha256:[0-9a-f]{64}$", DOCKERFILE, re.M
    )
    assert "COPY model/ /opt/model/" in DOCKERFILE
    assert 'architectures = ["arm64"]' in MAIN
    assert "EDGARQA_INGEST_EMBED_MODEL_DIR=/opt/model" in DOCKERFILE


def test_every_pin_in_requirements_ingest_equals_the_installed_lock_version() -> None:
    from importlib import metadata

    path = REPO / "infra" / "ingest" / "requirements-ingest.txt"
    lines = [ln for ln in path.read_text().splitlines() if ln and not ln.startswith("#")]

    assert {"pyiceberg", "pyiceberg-core", "fastembed", "selectolax", "httpx"} <= {
        ln.split("==")[0] for ln in lines
    }
    for line in lines:
        name, version = line.split("==")
        assert metadata.version(name) == version, f"{name} drifted; rerun make_requirements.py"


def test_the_image_script_pushes_only_with_yes_and_never_a_dirty_tree() -> None:
    script = (REPO / "scripts" / "ingest_image.sh").read_text()

    assert script.index('"${YES:-}" != "1"') < script.index("docker push")  # dry run exits first
    assert "refusing to push a dirty tree" in script
    assert "--provenance=false" in script


def _default(variable: str, text: str = VARIABLES) -> str:
    block = re.search(rf'variable "{variable}" \{{(.*?)\n\}}', text, re.S)
    assert block, variable
    found = re.search(r'default\s*=\s*"([^"]*)"', block.group(1))
    assert found, variable
    return found.group(1)


def test_the_daily_schedule_is_enabled_from_the_first_apply_at_a_fixed_early_utc_hour() -> None:
    """ADR-084: ENABLED in the module and in the dev environment, 06:00 UTC, the hourly probe
    still on. The run processes the day before the scheduled time, so a fixed morning hour is the
    previous day's index."""
    env = (MODULE.parents[1] / "envs" / "dev" / "variables.tf").read_text()
    assert _default("schedule_state") == "ENABLED"
    assert _default("ingest_schedule_state", env) == "ENABLED"
    assert _default("probe_schedule_state") == "ENABLED"
    assert _default("schedule_expression") == "cron(0 6 * * ? *)"
    assert "schedule_expression = var.schedule_expression" in MAIN
    assert 'schedule_expression = "rate(1 hour)"' in MAIN  # the probe
