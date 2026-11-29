"""The order the presenter reveals things in, and the Anterior/Próximo navigation over it.

Each scripted encounter is revealed in ``ENCOUNTER_STAGES`` order; one closing step with the
metrics follows the last encounter.
"""

from dataclasses import dataclass

ENCOUNTER_STAGES = ("party", "rulebook", "model", "simulation", "why", "limits")
CLOSING_STAGE = "closing"
# Stages that show the live Monte Carlo result, so it must have run by then.
SIMULATED_STAGES = frozenset({"simulation", "why", "limits"})

STAGE_TITLES = {
    "party": "Agentes e ameaças",
    "rulebook": "O livro diz",
    "model": "O modelo treinado estima",
    "simulation": "O simulador confirma",
    "why": "Por quê",
    "limits": "O que o simulador não vê",
    CLOSING_STAGE: "Modelo treinado contra a regra do livro",
}


@dataclass(frozen=True)
class Step:
    """One screen: a stage of encounter ``encounter`` (0-based), or the closing (None)."""

    encounter: int | None
    stage: str

    @property
    def title(self) -> str:
        """The stage heading shown on screen.

        >>> Step(0, "rulebook").title
        'O livro diz'
        """
        return STAGE_TITLES[self.stage]


def simulation_due(stage: str) -> bool:
    """Whether ``stage`` shows the Monte Carlo result, so the page must have run it.

    >>> simulation_due("model"), simulation_due("why")
    (False, True)
    """
    return stage in SIMULATED_STAGES


def build_steps(encounter_count: int) -> tuple[Step, ...]:
    """Every screen of the presentation, in order.

    >>> len(build_steps(3))
    19
    """
    if encounter_count < 1:
        raise ValueError(f"encounter_count must be an int >= 1, got {encounter_count!r}")
    stages = [
        Step(encounter, stage) for encounter in range(encounter_count) for stage in ENCOUNTER_STAGES
    ]
    return (*stages, Step(None, CLOSING_STAGE))


def clamp_step(index: int, total: int) -> int:
    """Keep a step index inside ``[0, total)``, e.g. after a reload with fewer encounters.

    >>> clamp_step(25, 19), clamp_step(-1, 19)
    (18, 0)
    """
    if total < 1:
        raise ValueError(f"total must be an int >= 1, got {total!r}")
    return min(max(index, 0), total - 1)


def step_counter(index: int, total: int) -> str:
    """The "Passo x de y" label, 1-based for the audience.

    >>> step_counter(0, 19)
    'Passo 1 de 19'
    """
    return f"Passo {clamp_step(index, total) + 1} de {total}"


def stages_revealed(steps: tuple[Step, ...], index: int) -> tuple[str, ...]:
    """Stages of the current encounter already shown, including the current one.

    Drives the summary strip, which repeats earlier answers while the next one is revealed.
    >>> stages_revealed(build_steps(2), 8)
    ('party', 'rulebook', 'model')
    """
    current = steps[clamp_step(index, len(steps))]
    return tuple(
        step.stage
        for step in steps[: clamp_step(index, len(steps)) + 1]
        if step.encounter == current.encounter
    )
