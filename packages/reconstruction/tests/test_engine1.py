"""Engine 1's fold and the invariants it checks on its own output (FR-017, FR-043, FR-045).

Each planted breach refuses the whole result: `engine1` returns nothing to publish.
"""

from __future__ import annotations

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
    StockCheckpointPayload,
    UnitQueuedPayload,
    UnitsCommandedPayload,
)
from aoe2stats_knowledge import snapshot
from aoe2stats_reconstruction import engine1 as module
from aoe2stats_reconstruction.invariants import Invariant, InvariantBreach, check_invariants
from aoe2stats_reconstruction.proofs import Proofs
from aoe2stats_reconstruction.seen import Seen, UnitSeen
from aoe2stats_reconstruction.state import ProvenState, Settlement

_BUILD = 188329


def _start() -> CanonicalEvent:
    participants = tuple(ParticipantEntry(slot=s, civilisation=2, team=None) for s in (1, 2))
    payload = MatchStartedPayload(build=_BUILD, map_name=None, participants=participants)
    return CanonicalEvent(0, EventKind.MATCH_STARTED, payload=payload)


def _age(clock: int, age: str, slot: int = 1) -> CanonicalEvent:
    return CanonicalEvent(clock, EventKind.AGE_REACHED, slot, AgeReachedPayload(age=age))


def _stock(clock: int, total: int, slot: int = 1) -> CanonicalEvent:
    return CanonicalEvent(clock, EventKind.STOCK_CHECKPOINT, slot, StockCheckpointPayload(total))


def _commanded(clock: int, *units: int) -> CanonicalEvent:
    payload = UnitsCommandedPayload(command_class="move", unit_objects=units)
    return CanonicalEvent(clock, EventKind.UNITS_COMMANDED, 1, payload)


def _resign(clock: int, slot: int = 1) -> CanonicalEvent:
    return CanonicalEvent(clock, EventKind.PARTICIPANT_RESIGNED, slot)


def test_each_datum_is_read_from_its_own_events() -> None:
    order = CanonicalEvent(40, EventKind.UNIT_QUEUED, 1, UnitQueuedPayload(83, 109, 500, 1, (500,)))
    result = module.engine1(
        [
            _start(),
            _commanded(10, 7),
            _age(20, "feudal"),
            _stock(25, 650),
            _age(30, "castle", slot=2),
            order,
            _stock(50, 0),
        ]
    )

    assert result.ages_reached == {1: {"2": 20}, 2: {"3": 30}}
    assert result.stock_totals == {1: {"25": 650, "50": 0}}
    assert [unit.object for unit in result.seen[1].units_seen] == [7]
    assert [b.object for b in result.seen[1].producing_buildings_seen] == [500]
    assert result.seen[2] == Seen((), ())
    assert {(s.state, s.entity) for s in result.proven} == {("building", 109)}


def test_a_snapshot_without_a_prerequisites_table_proves_no_age() -> None:
    order = CanonicalEvent(40, EventKind.UNIT_QUEUED, 1, UnitQueuedPayload(4, 87, 500, 1, (500,)))
    stream = [_start(), order]

    def ages(directory: str) -> list[int]:
        (chosen,) = (s for s in snapshot.load_all_snapshots() if s.directory == directory)
        with snapshot.pinned_snapshot(chosen):
            return [s.entity for s in module.engine1(stream).proven if s.state == "age"]

    assert ages("aoe2techtree-188329-prerequisites") == [2]
    assert ages("aoe2techtree-188329-civilisations-56") == []


def test_a_stream_with_nothing_to_state_states_nothing() -> None:
    result = module.engine1([_start()])

    assert result.ages_reached == {}
    assert result.stock_totals == {}
    assert result.proven == ()


def _proven(state: str, entity: int, value: int) -> ProvenState:
    settlement = Settlement(
        condition="age",
        at_ms=value,
        by="proof",
        rule="P1",
        orders=(0,),
        facts={"order_kind": "unit", "order_entity": 4, "order_clock_ms": value},
    )
    return ProvenState(
        participant=1,
        state=state,
        entity=entity,
        value=value,
        settled_by=(settlement,),
        effects=(),
    )


def _breach(
    monkeypatch: pytest.MonkeyPatch,
    events: list[CanonicalEvent],
    *,
    proven: tuple[ProvenState, ...] = (),
    units: tuple[UnitSeen, ...] = (),
) -> Invariant:
    monkeypatch.setattr(module, "read_proofs", lambda _events: Proofs(proven, ()))
    monkeypatch.setattr(module, "seen", lambda _events: {1: Seen(units, ())})
    with pytest.raises(InvariantBreach) as raised:
        module.engine1(events)
    return raised.value.invariant


def test_an_age_proven_before_its_announcement_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events = [_start(), _age(1_000, "feudal")]

    broken = _breach(monkeypatch, events, proven=(_proven("age", 2, 999),))

    assert broken is Invariant.PROOF_NOT_CONTRADICTED


def test_an_age_proven_at_or_after_its_announcement_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proofs = Proofs((_proven("age", 2, 1_000),), ())
    monkeypatch.setattr(module, "read_proofs", lambda _events: proofs)

    assert module.engine1([_start(), _age(1_000, "feudal")]).proven


def test_a_state_proven_after_a_resignation_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [_start(), _resign(500)]

    broken = _breach(monkeypatch, events, proven=(_proven("building", 12, 501),))

    assert broken is Invariant.NOTHING_AFTER_EXIT


def test_a_unit_seen_after_a_resignation_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    events = [_start(), _resign(500)]

    broken = _breach(monkeypatch, events, units=(UnitSeen(7, 1, 501, None),))

    assert broken is Invariant.NOTHING_AFTER_EXIT


def test_an_interval_that_ends_before_it_starts_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    broken = _breach(monkeypatch, [_start()], units=(UnitSeen(7, 2, 1, None),))

    assert broken is Invariant.INTERVAL_ORDERED


@pytest.mark.parametrize(
    "events",
    [
        [_age(10, "feudal"), _age(20, "feudal")],
        [_stock(10, 1), _stock(10, 2)],
    ],
    ids=["age", "checkpoint"],
)
def test_two_instances_under_one_key_are_refused(events: list[CanonicalEvent]) -> None:
    with pytest.raises(InvariantBreach) as raised:
        module.engine1([_start(), *events])

    assert raised.value.invariant is Invariant.ONE_INSTANCE_PER_KEY


@pytest.mark.parametrize("state", [("age", 2), ("building", 12)], ids=["age", "building"])
def test_one_state_proven_twice_is_refused(
    state: tuple[Any, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    proven = (_proven(state[0], state[1], 10), _proven(state[0], state[1], 20))

    assert _breach(monkeypatch, [_start()], proven=proven) is Invariant.ONE_INSTANCE_PER_KEY


def test_an_age_proven_before_a_lower_ages_announcement_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events = [_start(), _age(1_000, "feudal")]

    broken = _breach(monkeypatch, events, proven=(_proven("age", 3, 999),))

    assert broken is Invariant.PROOF_NOT_CONTRADICTED


def test_the_records_of_other_invariants_do_not_trip_the_new_ones() -> None:
    check_invariants([{"kind": "spend", "participant": 1, "resource": "wood", "amount": 0}])


# --- What a game mode or a majority reading could make untrue ------------------------------------

_SICILIANS, _BULGARIANS, _GOTHS, _HUNS, _MAYANS, _FRANKS = 37, 32, 3, 17, 16, 2


def _of(civilisation: int, *events: CanonicalEvent, build: int = _BUILD) -> Any:
    participants = (ParticipantEntry(slot=1, civilisation=civilisation, team=None),)
    payload = MatchStartedPayload(build=build, map_name=None, participants=participants)
    return module.engine1(
        [CanonicalEvent(0, EventKind.MATCH_STARTED, payload=payload), *events]
    ).proven


def _researched(clock: int, technology: int, building_object: int = 600) -> CanonicalEvent:
    payload = ResearchQueuedPayload(technology_id=technology, building_object=building_object)
    return CanonicalEvent(clock, EventKind.RESEARCH_QUEUED, 1, payload)


def _trained(clock: int, building_type: int, objects: tuple[int, ...] = (600,)) -> CanonicalEvent:
    payload = UnitQueuedPayload(83, building_type, objects[0], 1, objects)
    return CanonicalEvent(clock, EventKind.UNIT_QUEUED, 1, payload)


def _placed(clock: int, building: int) -> CanonicalEvent:
    payload = BuildingPlacedPayload(building_id=building, position=(1.0, 1.0))
    return CanonicalEvent(clock, EventKind.BUILDING_PLACED, 1, payload)


def _by_rule(proven: Any, rule: str) -> set[tuple[str, int]]:
    return {(s.state, s.entity) for s in proven if s.settled_by[0].rule == rule}


@pytest.mark.parametrize("build", [180059, 185872, 188329])
@pytest.mark.parametrize(
    ("civilisation", "technology"),
    [
        pytest.param(_SICILIANS, 197, id="sicilians-pikeman"),
        pytest.param(_SICILIANS, 429, id="sicilians-halberdier"),
        pytest.param(_SICILIANS, 753, id="sicilians-753"),
        pytest.param(_BULGARIANS, 678, id="bulgarians-678"),
        pytest.param(_GOTHS, 365, id="goths-365"),
        pytest.param(_HUNS, 2, id="huns-2"),
    ],
)
def test_a_research_a_tree_places_at_two_buildings_proves_neither(
    build: int, civilisation: int, technology: int
) -> None:
    proven = _of(civilisation, _researched(10, technology), build=build)

    assert _by_rule(proven, "P7") == set()


def test_a_research_a_tree_places_at_one_building_still_proves_it() -> None:
    assert ("building", 562) in _by_rule(_of(_MAYANS, _researched(10, 202)), "P7")


@pytest.mark.parametrize("objects", [(600,), (599, 600)])
def test_what_the_recording_states_of_the_object_silences_the_research_from_it(
    objects: tuple[int, ...],
) -> None:
    contradicted = _of(_MAYANS, _trained(5, 87, objects), _researched(10, 202))
    agreed = _of(_MAYANS, _trained(5, 562, objects), _researched(10, 202))
    elsewhere = _of(_MAYANS, _trained(5, 87, (599,)), _researched(10, 202))

    assert _by_rule(contradicted, "P7") == set()
    # The agreeing order proves the building first, by the type it states.
    assert ("building", 562) in _by_rule(agreed, "P2")
    assert ("building", 562) in _by_rule(elsewhere, "P7")


@pytest.mark.parametrize("announced", [False, True])
def test_a_town_center_placed_at_once_proves_no_age(announced: bool) -> None:
    events = [_placed(20_000, 621)]
    if announced:
        events.append(_age(900_000, "castle"))

    proven = _of(_FRANKS, *events)

    assert [s for s in proven if s.state == "age"] == []


def test_another_order_of_the_castle_age_still_proves_it() -> None:
    proven = _of(_FRANKS, _placed(20_000, 82))

    assert [s.entity for s in proven if s.state == "age"] == [3]


@pytest.mark.parametrize("stated", [-1, 0, 65535])
def test_a_type_that_is_no_building_proves_nothing(stated: int) -> None:
    assert _by_rule(_of(_FRANKS, _trained(10, stated)), "P2") == set()
