"""ADR-012: the engine's writer default is haiku; the baseline's recorded runs used sonnet."""

from __future__ import annotations

import pytest

from eval.run import COMPOSERS, default_composer
from eval.systems import SYSTEMS


def test_the_engine_defaults_to_the_writer_adr_012_picked() -> None:
    assert COMPOSERS[default_composer("engine")] == "claude-haiku-5-5"


# The engine, its ablation arms and the fair baselines share one writer, so a comparison changes
# one thing (ADR-053, ADR-056). The recorded baseline and the long-context system keep Sonnet.
HAIKU = {"engine", "engine_nosql", "engine_nocalc", "engine_nowide", "engine_noscope", "b0", "b1"}


@pytest.mark.parametrize("system", sorted(HAIKU))
def test_the_engine_arms_and_fair_baselines_use_the_engines_writer(system: str) -> None:
    assert COMPOSERS[default_composer(system)] == "claude-haiku-5-5"


@pytest.mark.parametrize("system", sorted(set(SYSTEMS) - HAIKU))
def test_every_other_system_keeps_sonnet(system: str) -> None:
    assert COMPOSERS[default_composer(system)] == "claude-sonnet-5-5"
