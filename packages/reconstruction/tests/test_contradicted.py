"""A knowledge row the game's own announcement contradicts is withdrawn, not refused (FR-017 as
amended; contracts/reconstruction-document.md, "Contradicted knowledge").

A wrong row is planted by replacing what the knowledge base answers, never in a snapshot.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from aoe2stats_core.replay.events import (
    AgeReachedPayload,
    BuildingPlacedPayload,
    CanonicalEvent,
    EventKind,
    MatchStartedPayload,
    ParticipantEntry,
    ResearchQueuedPayload,
    UnitQueuedPayload,
)
from aoe2stats_knowledge import query, trees
from aoe2stats_reconstruction import engine1 as module
from aoe2stats_reconstruction import proofs
from aoe2stats_reconstruction.invariants import Invariant, InvariantBreach

_ARCHER, _SKIRMISHER, _AXE, _BOMBARD_TOWER = 4, 7, 202, 236
_RANGE, _CAMP = 87, 562
#: The Stable, and an id the snapshot aliases to it.
_STABLE, _STABLE_ALIAS = 101, 86


def plant(monkeypatch: pytest.MonkeyPatch, wrong: dict[tuple[str, int], int]) -> None:
    """Make the knowledge base state `wrong`'s age for each entity, its tree agreeing."""
    stated, tree = query.age_requirement, trees.reading

    def age(entity: query.EntityRef, **asked: Any) -> Any:
        answer = stated(entity, **asked)
        value = wrong.get((entity.kind, int(entity.id)))
        if value is None or not isinstance(answer, query.Answer):
            return answer
        return dataclasses.replace(answer, value=value)

    def reading(entity: query.EntityRef, **asked: Any) -> Any:
        answer = tree(entity, **asked)
        value = wrong.get((entity.kind, int(entity.id)))
        if value is None or not isinstance(answer, trees.TreeReading):
            return answer
        return dataclasses.replace(answer, age=value)

    monkeypatch.setattr(query, "age_requirement", age)
    monkeypatch.setattr(trees, "reading", reading)


_FRANKS, _TEUTONS = 2, 4


def _start(civilisation: int = _FRANKS) -> CanonicalEvent:
    participants = tuple(
        ParticipantEntry(slot=s, civilisation=civilisation, team=None) for s in (1, 2)
    )
    payload = MatchStartedPayload(build=188329, map_name=None, participants=participants)
    return CanonicalEvent(0, EventKind.MATCH_STARTED, payload=payload)


def _age(clock: int, age: str, slot: int = 1) -> CanonicalEvent:
    return CanonicalEvent(clock, EventKind.AGE_REACHED, slot, AgeReachedPayload(age=age))


def _train(clock: int, unit: int, slot: int = 1, building: int = 0) -> CanonicalEvent:
    payload = UnitQueuedPayload(unit, building, 500, 1, (500,))
    return CanonicalEvent(clock, EventKind.UNIT_QUEUED, slot, payload)


def _research(clock: int, technology: int, slot: int = 1) -> CanonicalEvent:
    payload = ResearchQueuedPayload(technology_id=technology, building_object=600)
    return CanonicalEvent(clock, EventKind.RESEARCH_QUEUED, slot, payload)


def _place(clock: int, building: int, slot: int = 1) -> CanonicalEvent:
    payload = BuildingPlacedPayload(building_id=building, position=(1.0, 1.0))
    return CanonicalEvent(clock, EventKind.BUILDING_PLACED, slot, payload)


def _states(result: module.Engine1) -> list[tuple[int, str, int, str, int]]:
    return [
        (s.participant, s.state, s.entity, s.settled_by[0].rule, s.value) for s in result.proven
    ]


def _entries(result: module.Engine1) -> list[dict[str, Any]]:
    return [dataclasses.asdict(entry) for entry in result.contradicted]


def _entry(kind: str, entity: int, claimed: int, **rest: int) -> dict[str, Any]:
    return {"entity_kind": kind, "entity": entity, "claimed_age": claimed, **rest}


def test_a_contradicted_age_is_withdrawn_and_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1([_start(), _train(20_000, _ARCHER), _age(600_000, "castle")])

    assert _states(result) == []
    assert _entries(result) == [
        _entry(
            "unit",
            _ARCHER,
            3,
            participant=1,
            order_clock_ms=20_000,
            announced_age=3,
            announced_at_ms=600_000,
        )
    ]


@pytest.mark.parametrize("slot_and_clock", [(2, 700_000), (1, 700_000), (2, 10_000)])
def test_the_entity_proves_nothing_for_anyone_in_the_whole_match(
    slot_and_clock: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3, ("technology", _AXE): 3})
    slot, clock = slot_and_clock
    events = [
        _start(),
        _train(20_000, _ARCHER),
        _research(30_000, _AXE),
        _age(600_000, "castle"),
        _train(clock, _ARCHER, slot),
        _research(clock, _AXE, slot),
    ]

    result = module.engine1(sorted(events, key=lambda e: e.clock_ms))

    assert [s for s in _states(result) if s[3] in ("P1", "P5", "P6", "P7")] == []


def test_prerequisites_are_withdrawn_with_the_age() -> None:
    events = [_start(_TEUTONS), _place(20_000, _BOMBARD_TOWER), _age(900_000, "imperial")]

    result = module.engine1(events)

    assert _states(result) == []
    assert [(e["entity_kind"], e["entity"]) for e in _entries(result)] == [
        ("building", _BOMBARD_TOWER)
    ]


def test_what_the_order_itself_states_stays(monkeypatch: pytest.MonkeyPatch) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1(
        [_start(), _train(20_000, _ARCHER, building=_RANGE), _age(600_000, "castle")]
    )

    assert _states(result) == [(1, "building", _RANGE, "P2", 20_000)]


def test_another_entitys_order_still_proves_the_state(monkeypatch: pytest.MonkeyPatch) -> None:
    # The Archer and the Archery Range's own placement both prove the Barracks' age; the Archer
    # alone is wrong.
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1(
        [_start(), _train(20_000, _ARCHER), _age(600_000, "castle"), _place(700_000, _RANGE)]
    )

    (state,) = (s for s in result.proven if s.state == "age")
    assert (state.entity, state.value) == (2, 700_000)
    assert state.settled_by[0].facts["order_entity"] == _RANGE


def test_a_lower_ages_announcement_contradicts(monkeypatch: pytest.MonkeyPatch) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1([_start(), _train(20_000, _ARCHER), _age(600_000, "feudal")])

    assert _states(result) == []
    (entry,) = _entries(result)
    assert (entry["claimed_age"], entry["announced_age"]) == (3, 2)


def test_the_earliest_contradicting_announcement_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1(
        [_start(), _train(20_000, _ARCHER), _age(600_000, "feudal"), _age(900_000, "castle")]
    )

    (entry,) = _entries(result)
    assert (entry["announced_age"], entry["announced_at_ms"]) == (2, 600_000)


def test_one_entry_per_entity_from_its_earliest_order_in_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3, ("technology", _AXE): 3})

    result = module.engine1(
        [
            _start(),
            _train(20_000, _ARCHER, slot=2),
            _train(30_000, _ARCHER),
            _research(40_000, _AXE),
            _age(600_000, "castle"),
            _age(600_000, "castle", slot=2),
        ]
    )

    assert [
        (e["entity_kind"], e["entity"], e["participant"], e["order_clock_ms"])
        for e in _entries(result)
    ] == [("technology", _AXE, 1, 40_000), ("unit", _ARCHER, 2, 20_000)]


def test_an_aliased_id_and_its_target_are_one_entity(monkeypatch: pytest.MonkeyPatch) -> None:
    plant(monkeypatch, {("building", _STABLE): 3, ("building", _STABLE_ALIAS): 3})

    result = module.engine1(
        [
            _start(),
            _place(20_000, _STABLE_ALIAS),
            _age(600_000, "castle"),
            _place(700_000, _STABLE, slot=2),
        ]
    )

    assert _states(result) == []
    assert [(e["entity_kind"], e["entity"]) for e in _entries(result)] == [("building", _STABLE)]


def test_without_an_announcement_nothing_is_detected(monkeypatch: pytest.MonkeyPatch) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1([_start(), _train(20_000, _ARCHER)])

    assert (1, "age", 3, "P1", 20_000) in _states(result)
    assert result.contradicted == ()


def test_another_participants_announcement_contradicts_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1([_start(), _train(20_000, _ARCHER), _age(600_000, "castle", slot=2)])

    assert result.contradicted == ()


def test_an_order_at_the_announcements_clock_is_not_contradicted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})

    result = module.engine1([_start(), _age(20_000, "castle"), _train(20_000, _ARCHER)])

    assert (1, "age", 3, "P1", 20_000) in _states(result)
    assert result.contradicted == ()


def test_the_invariant_still_refuses_when_detection_is_bypassed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3})
    monkeypatch.setattr(proofs, "_contradiction", lambda *_: None)

    with pytest.raises(InvariantBreach) as raised:
        module.engine1([_start(), _train(20_000, _ARCHER), _age(600_000, "feudal")])

    assert raised.value.invariant is Invariant.PROOF_NOT_CONTRADICTED


def test_identical_input_gives_identical_output(monkeypatch: pytest.MonkeyPatch) -> None:
    plant(monkeypatch, {("unit", _ARCHER): 3, ("technology", _AXE): 3})
    events = [_start(), _train(20_000, _ARCHER), _research(20_000, _AXE), _age(600_000, "castle")]

    assert module.engine1(events) == module.engine1(events)
