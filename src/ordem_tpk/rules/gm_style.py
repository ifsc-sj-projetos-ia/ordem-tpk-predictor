"""How mercifully the GM plays the threats (docs/adr/0019): the target utility, never the rules.

``mercy`` (0 to 1) blends the threats' target utility from today's focus fire, minus the
target's HP, toward what a GM who is not playing to kill does at a real table:

- spread: an agent no threat attacked this round is worth ``SPREAD_WEIGHT``;
- spare: an agent already hurt (half its HP or less, rulebook p. 311) costs ``SPARE_WEIGHT``;
- grudge: an agent that hurt this threat is worth ``GRUDGE_WEIGHT`` times its damage on it
  over the damage of the agent that hurt it most.

Each term is in units of the largest max HP among the candidates, so it weighs the same as
the focus term at any NEX. The utility is ``(1 - mercy) * focus + mercy * (terms)``; the
precision λ (rules.policy) still decides how sharply the GM follows it. An action's several
attacks (Garra x2) still go at one target: splitting them was measured to raise the TPK.

``mercy == 0`` seats no style at all: the simulator plays exactly as before, same dice.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ordem_tpk.rules.being import Being

SPREAD_WEIGHT = 1.0
SPARE_WEIGHT = 1.0
GRUDGE_WEIGHT = 0.5


@dataclass
class GmStyle:
    """The GM's mercy and what the GM remembers during one combat, shared by every threat.

    >>> GmStyle(0.5).mercy
    0.5
    """

    mercy: float
    # Agents some threat already attacked this round, by identity.
    attacked: set[int] = field(default_factory=set)
    # (threat id, agent id) -> HP the agent took off the threat this combat.
    hurt_by: dict[tuple[int, int], int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0 < self.mercy <= 1:
            raise ValueError(f"mercy must be a float in (0, 1], got {self.mercy!r}")

    def start_round(self) -> None:
        self.attacked.clear()

    def remember_hits(
        self, agent: "Being", threats: Sequence["Being"], before: Sequence[int]
    ) -> None:
        """Credit ``agent`` with the HP each threat lost on its turn (``before`` its turn)."""
        for threat, hit_points in zip(threats, before, strict=True):
            lost = hit_points - threat.hit_points
            if lost > 0:
                key = (id(threat), id(agent))
                self.hurt_by[key] = self.hurt_by.get(key, 0) + lost

    def choose_target(self, attacker: "Being", candidates: Sequence["Being"]) -> "Being":
        """The candidate ``attacker`` attacks, by the attacker's policy over
        ``target_utility``; remembered as attacked this round. The argmax breaks ties toward
        the healthier candidate.

        ``GmStyle(1.0).choose_target(ghoul, [frail, tank])`` -> ``tank``.
        """
        utility = self.target_utility(attacker, candidates)
        if attacker.policy.optimal:
            chosen = max(candidates, key=lambda c: (utility[id(c)], c.hit_points))
        else:
            chosen = attacker.policy.sample(candidates, lambda c: utility[id(c)])
        self.attacked.add(id(chosen))
        return chosen

    def target_utility(self, attacker: "Being", candidates: Sequence["Being"]) -> dict[int, float]:
        """Each candidate's utility by identity, in HP; higher is the likelier target.

        ``GmStyle(1.0).target_utility(ghoul, [frail, tank])`` favours the unhurt ``tank``.
        """
        unit = max(candidate.max_hit_points for candidate in candidates)
        grudges = {id(c): self.hurt_by.get((id(attacker), id(c)), 0) for c in candidates}
        most = max(grudges.values()) or 1
        return {
            id(c): (1 - self.mercy) * -c.hit_points
            + self.mercy * unit * self._mercy_terms(c, grudges[id(c)] / most)
            for c in candidates
        }

    def _mercy_terms(self, candidate: "Being", grudge_share: float) -> float:
        spread = SPREAD_WEIGHT * (id(candidate) not in self.attacked)
        spare = SPARE_WEIGHT * (candidate.hit_points * 2 <= candidate.max_hit_points)
        return spread - spare + GRUDGE_WEIGHT * grudge_share
