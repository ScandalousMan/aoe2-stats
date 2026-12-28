"""T910: 008's research R3 as a permanent test.

No order requires an age its participant has not yet clicked.

The rule (008's P1, FR-006's first proof): the game's interface offers no command for an entity
whose age has not been reached, so an order naming an entity that needs age N proves the
participant had reached N. Read the other way round it is a free cross-check of
`query.age_requirement`: the participant's own age-up click for N must not come after an order the
knowledge base says needs N.

Over every committed canonical golden, for every order (a unit queued, a building placed, a
technology researched) the knowledge base answers `age_requirement` for, the participant's click
of the age-up that reaches that age (technology 101, 102, 103 for ages 2, 3, 4) must be at or
before the order. An entity that needs the first age needs no click. Nothing here restates a
measurement: the goldens and the knowledge base are read, and the assertion is the rule.

**The one exemption.** On builds 180059, 185872 and 188329 the knowledge base withdraws the
`age_requirement` of the Sicilian unit 1658 (the value in force was contradicted by a committed
recording; the right one is 006's task T851), so it answers a gap, and a gap proves nothing. The
scan skips that one entity's gap, by name. A gap on any other entity fails, and so does an answer
for that entity on those builds: the exemption goes when T851 states the value.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import pytest

from aoe2stats_knowledge import effects, gaps, query, snapshot

_FIXTURES: Final[Path] = Path(__file__).resolve().parents[3] / "tests/fixtures/replays"

#: The age-up technologies, keyed by the age they reach (the pack's own age number, 1 Dark to 4).
_AGE_UP_TECHNOLOGY: Final[dict[int, int]] = {2: 101, 3: 102, 4: 103}

#: Canonical event kind -> (entity kind, payload field naming the entity).
_ORDERS: Final[dict[str, tuple[str, str]]] = {
    "unit-queued": ("unit", "unit_id"),
    "building-placed": ("building", "building_id"),
    "research-queued": ("technology", "technology_id"),
}


@dataclass(frozen=True, slots=True)
class _Order:
    clock_ms: int
    entity: query.EntityRef
    required_age: int


#: The one entity whose age is withdrawn, and the builds it is withdrawn on.
_WITHDRAWN: Final[tuple[str, str]] = ("unit", "1658")
_WITHDRAWN_BUILDS: Final[tuple[int, ...]] = (180059, 185872, 188329)


_GOLDENS: Final[tuple[Path, ...]] = tuple(sorted(_FIXTURES.glob("*.canonical.json")))


def _load(golden: Path) -> dict[str, Any]:
    return json.loads(golden.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def _participants(golden: Path) -> list[tuple[str, int]]:
    events = _load(golden)["events"]
    started = events[0]["payload"]
    return [(golden.name, p["slot"]) for p in started["participants"]]


def _cases() -> list[Any]:
    return [
        pytest.param(name, slot, id=f"{name}-p{slot}")
        for g in _GOLDENS
        for name, slot in _participants(g)
    ]


def _scan(golden: Path, participant: int) -> tuple[list[_Order], list[_Order]]:
    """(violations, every order needing an age above the first) of one participant."""
    document = _load(golden)
    events = document["events"]
    started = events[0]["payload"]
    build = started["build"]
    resolved = snapshot.snapshot_for(build)
    assert not isinstance(resolved, gaps.KnowledgeGap), f"no snapshot for build {build}"
    names = effects.civilisation_id_names(resolved.directory)

    seated = {p["slot"]: p for p in started["participants"]}
    own = seated[participant]
    civilisation = names[own["civilisation"]]
    context = effects.Context(
        team=frozenset(
            names[p["civilisation"]] for p in seated.values() if p["team"] == own["team"]
        )
    )

    clicks: dict[int, int] = {}
    for event in events:
        if event["participant"] != participant or event["kind"] != "research-queued":
            continue
        for age, technology in _AGE_UP_TECHNOLOGY.items():
            if event["payload"]["technology_id"] == technology:
                clicks.setdefault(age, event["clock_ms"])

    found: list[_Order] = []
    demanding: list[_Order] = []
    for event in events:
        shape = _ORDERS.get(event["kind"])
        if shape is None or event["participant"] != participant:
            continue
        kind, field_name = shape
        entity = query.EntityRef(kind=kind, id=str(event["payload"][field_name]), build=build)
        answer = query.age_requirement(entity, civilisation=civilisation, context=context)
        withdrawn = build in _WITHDRAWN_BUILDS and (kind, entity.id) == _WITHDRAWN
        if isinstance(answer, gaps.KnowledgeGap):
            assert withdrawn, (
                f"{golden.name}: age_requirement of {kind} {entity.id} for {civilisation} is a gap "
                f"({answer.cause}); the rule cannot be checked on an order it has no answer for"
            )
            continue
        assert not withdrawn, f"{kind} {entity.id} has an age again: remove its exemption"
        needed = answer.value
        if needed <= 1:
            continue
        demanding.append(_Order(event["clock_ms"], entity, needed))
        clicked_at = clicks.get(needed)
        if clicked_at is None or event["clock_ms"] < clicked_at:
            found.append(_Order(event["clock_ms"], entity, needed))
    return found, demanding


def _violations(golden: Path, participant: int) -> list[_Order]:
    """Every order of `participant` that needs an age the participant had not yet clicked."""
    return _scan(golden, participant)[0]


def _demanding_ages(golden: Path) -> list[int]:
    """The age every order above the first needs, over all participants."""
    return [
        order.required_age for _, slot in _participants(golden) for order in _scan(golden, slot)[1]
    ]


def test_goldens_are_present() -> None:
    # A glob that finds nothing would make every test below vacuously absent, not green.
    assert _GOLDENS, f"no canonical golden under {_FIXTURES}"


@pytest.mark.parametrize("golden", _GOLDENS, ids=lambda g: g.name)
def test_some_order_needs_an_age_above_dark(golden: Path) -> None:
    """Guard against a vacuous pass: `age_requirement` answering Dark Age for everything."""
    assert any(age >= 2 for age in _demanding_ages(golden)), (
        f"{golden.name}: no order needs age 2 (Feudal) or later; the age proof would hold vacuously"
    )


def test_some_order_needs_age_three_or_later_across_goldens() -> None:
    assert any(age >= 3 for g in _GOLDENS for age in _demanding_ages(g)), (
        "no golden order needs age 3 (Castle) or later"
    )


@pytest.mark.parametrize(("golden_name", "participant"), _cases())
def test_no_order_requires_an_age_not_yet_clicked(golden_name: str, participant: int) -> None:
    violations = _violations(_FIXTURES / golden_name, participant)
    assert not violations, (
        f"{golden_name} participant {participant}: orders needing an unclicked age: {violations}"
    )


@pytest.mark.parametrize("build", _WITHDRAWN_BUILDS)
def test_the_exempted_age_is_still_a_gap(build: int) -> None:
    """Fails when the gap is closed, whether or not a golden orders the unit on this build."""
    kind, entity_id = _WITHDRAWN
    entity = query.EntityRef(kind=kind, id=entity_id, build=build)
    answer = query.age_requirement(entity, civilisation="Sicilians")
    assert isinstance(answer, gaps.KnowledgeGap), "an age is stated again: remove the exemption"
    assert answer.cause == "field-absent"
