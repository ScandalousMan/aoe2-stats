"""The proven states of US7 (FR-005, FR-006, FR-043, FR-044, SC-018, SC-019).

The entry point is `proven_states(events)` in `aoe2stats_reconstruction.proofs`.
It reads the canonical stream once and returns a tuple of `ProvenState`, ordered by
`(participant, state, value, entity)`, at most one per `(participant, state, entity)`. Each dumps
to `participant`, `state` (`age`, `building` or `technology`), `entity`, `value` (the clock by
which it was there at the latest), `settled_by` (one proof settlement) and `effects` (empty).

The rules:

- P1 (`age`): an order whose age requirement, for the participant's civilisation and team, is
  N > 1 proves age N, and N only: no order names a lower age.
- P2 (`controlled`): a unit order proves a building of the type the order itself states.
- P5 (`present`): each building `prerequisites` answers for the ordered thing.
- P6 (`researched`): each technology `prerequisites` answers for the ordered thing.
- P7 (`present`): the building a research was ordered from, only when `produced_at` answers exactly
  one, `available_to` answers True for it and no context is required.

Readings fixed here where the words leave room, each the one that claims least:

- One order proving one state by two rules is published under P2, then P7, then P5: the type the
  order states itself is the most direct evidence, then where its own research is made, then what
  the thing ordered requires. The precedence is inside one order only: between two orders the
  earlier clock wins, and at one clock the order first in the stream.
- A teammate whose civilisation the snapshot cannot name leaves the team undecided, so the ally's
  age requirement proves nothing. A participant with no team is a team of one.
- `facts.order_entity` and a proven entity are the knowledge base's own id, an alias followed, as
  the contract says; an id the knowledge base does not know is published as the order states it.

The synthetic streams name a build with a committed snapshot and read it through the real queries.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from importlib import resources
from typing import Any

import pytest
from test_starting_state import _RECORDINGS, _load

from aoe2stats_core.replay.events import (
    AgeReachedPayload,
    BuildingPlacedPayload,
    CanonicalEvent,
    EventKind,
    MatchStartedPayload,
    ObjectDeletedPayload,
    ParticipantEntry,
    Payload,
    Position,
    ResearchQueuedPayload,
    UnitQueuedPayload,
    UnitsCommandedPayload,
    UnitUnqueuedPayload,
)
from aoe2stats_knowledge import effects, query, snapshot

_BUILD = 188329
_NO_SNAPSHOT_BUILD = 99999

# The game's civilisation numbers, as `effects.civilisation_id_names` reads them.
_ROMANS_NAME = "Romans"
_FRANKS, _TEUTONS, _INCAS, _KHMER, _MALAY, _CUMANS, _GOTHS, _SICILIANS = (
    2,
    4,
    21,
    28,
    29,
    34,
    3,
    37,
)
_POLES = 38
_UNKNOWN_CIVILISATION = 999

# Units.
_ARCHER, _MILITIA, _VILLAGER, _PETARD, _SERJEANT, _LEGIONARY_ALIAS, _LEGIONARY = (
    4,
    74,
    83,
    440,
    1658,
    1,
    1793,
)
# Buildings.
_BARRACKS, _BARRACKS_ALIAS, _MARKET, _HOUSE, _CASTLE, _ARCHERY_RANGE, _STABLE = (
    12,
    20,
    84,
    70,
    82,
    87,
    101,
)
_BLACKSMITH_ALIAS, _BLACKSMITH, _TOWN_CENTER, _BOMBARD_TOWER, _LUMBER_CAMP, _CUMAN_TC = (
    18,
    103,
    109,
    236,
    562,
    621,
)
# Technologies.
_CROP_ROTATION, _LOOM, _WAR_GALLEY, _CHEMISTRY, _BOMBARD_TOWER_TECH = 12, 22, 34, 47, 64
_FEUDAL_AGE, _CASTLE_AGE, _DOUBLE_BIT_AXE = 101, 102, 202

_AGE_UP_TECHNOLOGY = {2: 101, 3: 102, 4: 103}
_AGE_NAMES = {"feudal": 2, "castle": 3, "imperial": 4}
_KEYS = {"participant", "state", "entity", "value", "settled_by", "effects"}
_SETTLEMENT_KEYS = {"condition", "at_ms", "by", "rule", "orders", "facts"}
_FACT_KEYS = {"order_kind", "order_entity", "order_clock_ms"}
_SETTLES = {"P1": "age", "P2": "controlled", "P5": "present", "P6": "researched", "P7": "present"}
_ORDER_EVENTS = {
    EventKind.UNIT_QUEUED: ("unit", "unit", "unit_id"),
    EventKind.RESEARCH_QUEUED: ("research", "technology", "technology_id"),
    EventKind.BUILDING_PLACED: ("placement", "building", "building_id"),
}

# (participant, state, entity, value, rule, position of the proving order)
_Row = tuple[int, str, int, int, str, int]


def _start(*players: int | tuple[int, int | None], build: int = _BUILD) -> CanonicalEvent:
    """One participant per entry, slots from 1: a civilisation, or a civilisation and a team."""
    entries = []
    for slot, player in enumerate(players, start=1):
        civilisation, team = player if isinstance(player, tuple) else (player, None)
        entries.append(ParticipantEntry(slot=slot, civilisation=civilisation, team=team))
    payload = MatchStartedPayload(build=build, map_name=None, participants=tuple(entries))
    return CanonicalEvent(0, EventKind.MATCH_STARTED, payload=payload)


def _train(
    clock: int, unit: int, building_type: int, slot: int = 1, *, buildings: tuple[int, ...] = (500,)
) -> CanonicalEvent:
    payload = UnitQueuedPayload(unit, building_type, buildings[0], 1, buildings)
    return CanonicalEvent(clock, EventKind.UNIT_QUEUED, slot, payload)


def _research(clock: int, technology: int, slot: int = 1) -> CanonicalEvent:
    payload = ResearchQueuedPayload(technology, 600)
    return CanonicalEvent(clock, EventKind.RESEARCH_QUEUED, slot, payload)


def _place(clock: int, building: int, slot: int = 1) -> CanonicalEvent:
    payload = BuildingPlacedPayload(building, Position(1.0, 2.0))
    return CanonicalEvent(clock, EventKind.BUILDING_PLACED, slot, payload)


def _event(
    clock: int, kind: EventKind, slot: int, payload: Payload | None = None
) -> CanonicalEvent:
    return CanonicalEvent(clock, kind, slot, payload)


def _proofs(events: Iterable[CanonicalEvent]) -> tuple[Any, ...]:
    from aoe2stats_reconstruction.proofs import proven_states

    # A one-shot iterator: the fold reads the stream once.
    result = proven_states(iter(events))
    assert isinstance(result, tuple)
    return result


def _dumps(events: Iterable[CanonicalEvent]) -> list[dict[str, Any]]:
    return [state.model_dump(mode="json") for state in _proofs(events)]


def _rows(events: Iterable[CanonicalEvent]) -> list[_Row]:
    rows = []
    for state in _dumps(events):
        (settlement,) = state["settled_by"]
        (position,) = settlement["orders"]
        rows.append(
            (
                state["participant"],
                state["state"],
                state["entity"],
                state["value"],
                settlement["rule"],
                position,
            )
        )
    return rows


def _keys_of(value: object) -> Iterator[str]:
    if isinstance(value, dict):
        for key, nested in value.items():
            yield str(key)
            yield from _keys_of(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _keys_of(nested)


def _entity_id(kind: str, identifier: int, build: int) -> int:
    """The knowledge base's own id: the alias target when the query followed one."""
    answer = query.name(query.EntityRef(kind, str(identifier), build))
    alias = getattr(answer, "alias", None)
    return identifier if alias is None else int(alias.target)


def _assert_reaches_its_order(state: dict[str, Any], events: list[CanonicalEvent]) -> None:
    """SC-019: the settlement's position and facts agree with the event at that position."""
    started = next(e.payload for e in events if e.kind is EventKind.MATCH_STARTED)
    assert isinstance(started, MatchStartedPayload) and started.build is not None
    assert set(state) == _KEYS
    assert state["state"] in {"age", "building", "technology"}
    assert state["effects"] == []
    (settlement,) = state["settled_by"]
    assert set(settlement) == _SETTLEMENT_KEYS
    assert settlement["by"] == "proof"
    assert settlement["condition"] == _SETTLES[settlement["rule"]]
    (position,) = settlement["orders"]
    order = events[position]
    assert order.participant == state["participant"]
    order_kind, entity_kind, field = _ORDER_EVENTS[order.kind]
    facts = settlement["facts"]
    assert set(facts) == _FACT_KEYS
    assert facts["order_kind"] == order_kind
    assert facts["order_entity"] == _entity_id(
        entity_kind, getattr(order.payload, field), started.build
    )
    assert type(facts["order_entity"]) is int
    assert type(facts["order_clock_ms"]) is int
    assert facts["order_clock_ms"] == state["value"] == settlement["at_ms"] == order.clock_ms


# US7's scenarios


def test_an_archer_proves_the_feudal_age_and_an_archery_range_by_its_order() -> None:
    events = [_start(_FRANKS), _train(720_000, _ARCHER, _ARCHERY_RANGE)]

    assert _rows(events) == [
        (1, "age", 2, 720_000, "P1", 1),
        (1, "building", _ARCHERY_RANGE, 720_000, "P2", 1),
    ]
    for state in _dumps(events):
        _assert_reaches_its_order(state, events)
        assert state["settled_by"][0]["facts"] == {
            "order_kind": "unit",
            "order_entity": _ARCHER,
            "order_clock_ms": 720_000,
        }


def test_a_placed_building_that_nothing_proves_is_absent() -> None:
    from aoe2stats_reconstruction.proofs import ProvenState

    assert _rows([_start(_FRANKS), _place(1000, _HOUSE)]) == []

    events = [_start(_FRANKS), _place(1000, _HOUSE), _train(2000, _ARCHER, _ARCHERY_RANGE)]
    assert [r[2] for r in _rows(events) if r[1] == "building"] == [_ARCHERY_RANGE]
    # There is no way to say "not built": no field and no state for it.
    assert set(ProvenState.model_fields) == _KEYS


def test_a_placed_archery_range_proves_a_barracks_and_an_age_and_not_itself() -> None:
    events = [_start(_FRANKS), _place(1000, _ARCHERY_RANGE)]

    assert _rows(events) == [
        (1, "age", 2, 1000, "P1", 1),
        (1, "building", _BARRACKS, 1000, "P5", 1),
    ]
    for state in _dumps(events):
        _assert_reaches_its_order(state, events)


def test_a_bombard_tower_proves_both_its_technologies() -> None:
    events = [_start(_TEUTONS), _place(1000, _BOMBARD_TOWER)]

    assert _rows(events) == [
        (1, "age", 4, 1000, "P1", 1),
        (1, "technology", _CHEMISTRY, 1000, "P6", 1),
        (1, "technology", _BOMBARD_TOWER_TECH, 1000, "P6", 1),
    ]
    for state in _dumps(events):
        _assert_reaches_its_order(state, events)


# What is never proven


def test_a_proof_is_not_transitive_and_names_only_the_age_required() -> None:
    # An Archery Range may have been converted: an Archer proves no Barracks.
    assert [r[2] for r in _rows([_start(_FRANKS), _train(1000, _ARCHER, _ARCHERY_RANGE)])] == [
        2,
        _ARCHERY_RANGE,
    ]
    # A Castle Age order proves age 3 and publishes no age 2.
    assert _rows([_start(_GOTHS), _train(1000, _PETARD, _CASTLE)]) == [
        (1, "age", 3, 1000, "P1", 1),
        (1, "building", _CASTLE, 1000, "P2", 1),
    ]


def test_a_stated_empty_row_proves_no_building_and_still_an_age() -> None:
    events = [_start(_KHMER), _place(1000, _ARCHERY_RANGE), _place(2000, _STABLE)]
    events.append(_place(3000, _MARKET))

    assert _rows(events) == [(1, "age", 2, 1000, "P1", 1)]


@pytest.mark.parametrize("building", [_ARCHERY_RANGE, _STABLE])
def test_an_open_row_proves_no_building(building: int) -> None:
    assert _rows([_start(_SICILIANS), _place(1000, building)]) == [(1, "age", 2, 1000, "P1", 1)]


def test_a_missing_row_proves_nothing_beyond_what_the_order_states() -> None:
    # No row states what a Villager requires, and it needs no age.
    assert _rows([_start(_FRANKS), _train(1000, _VILLAGER, _TOWN_CENTER)]) == [
        (1, "building", _TOWN_CENTER, 1000, "P2", 1)
    ]


def test_a_withdrawn_age_is_a_gap_and_proves_no_age() -> None:
    assert _rows([_start(_SICILIANS), _train(1000, _SERJEANT, _CASTLE)]) == [
        (1, "building", _CASTLE, 1000, "P2", 1)
    ]


def test_an_age_that_depends_on_the_match_state_proves_nothing() -> None:
    # The additional Cuman Town Center's age depends on how many are controlled.
    assert _rows([_start(_CUMANS), _place(1000, _CUMAN_TC)]) == []


def test_an_undecided_team_proves_no_age() -> None:
    orders = [_train(1000, _ARCHER, _ARCHERY_RANGE), _place(2000, _ARCHERY_RANGE)]
    decided = _rows([_start((_FRANKS, 2), (_TEUTONS, 2)), *orders])
    assert (1, "age", 2, 1000, "P1", 1) in decided

    undecided = _rows([_start((_FRANKS, 2), (_UNKNOWN_CIVILISATION, 2)), *orders])
    assert undecided == [
        (1, "building", _ARCHERY_RANGE, 1000, "P2", 1),
        (1, "building", _BARRACKS, 2000, "P5", 2),
    ]
    # No team is a team of one: a stranger the snapshot cannot name changes nothing.
    assert _rows([_start(_FRANKS, _UNKNOWN_CIVILISATION), *orders]) == decided


def test_a_civilisation_the_snapshot_cannot_name_keeps_only_the_stated_building() -> None:
    events = [_start(_UNKNOWN_CIVILISATION), _train(1000, _ARCHER, _ARCHERY_RANGE)]
    events += [_place(2000, _BOMBARD_TOWER), _research(3000, _LOOM)]

    assert _rows(events) == [(1, "building", _ARCHERY_RANGE, 1000, "P2", 1)]


def test_a_build_with_no_snapshot_still_proves_the_building_an_order_states() -> None:
    events = [
        _start(_FRANKS, build=_NO_SNAPSHOT_BUILD),
        _train(1000, _ARCHER, _ARCHERY_RANGE),
        _place(2000, _BOMBARD_TOWER),
        _research(3000, _DOUBLE_BIT_AXE),
    ]

    assert _rows(events) == [(1, "building", _ARCHERY_RANGE, 1000, "P2", 1)]
    (state,) = _dumps(events)
    assert state["settled_by"][0]["facts"]["order_entity"] == _ARCHER


def test_an_id_the_knowledge_base_does_not_know_is_published_as_the_order_states_it() -> None:
    events = [_start(_FRANKS), _train(1000, 999_999, 888_888)]

    assert _rows(events) == [(1, "building", 888_888, 1000, "P2", 1)]
    assert _dumps(events)[0]["settled_by"][0]["facts"]["order_entity"] == 999_999


def test_cancellations_deletions_and_commands_prove_nothing() -> None:
    events = [
        _start(_FRANKS),
        _event(1000, EventKind.UNIT_UNQUEUED, 1, UnitUnqueuedPayload(_ARCHER, 1)),
        _event(2000, EventKind.OBJECT_DELETED, 1, ObjectDeletedPayload(500)),
        _event(3000, EventKind.UNITS_COMMANDED, 1, UnitsCommandedPayload("move", (40,), None)),
    ]

    assert _rows(events) == []
    assert _rows([]) == []


def test_nothing_is_proven_after_a_resignation_or_for_an_unlisted_slot() -> None:
    events = [
        _start(_FRANKS),
        _train(1000, _ARCHER, _ARCHERY_RANGE, slot=7),
        _event(2000, EventKind.PARTICIPANT_RESIGNED, 1),
        _train(2000, _ARCHER, _ARCHERY_RANGE),
        _place(3000, _BOMBARD_TOWER),
    ]

    assert _rows(events) == []


# P7: the building a research was ordered from


def test_a_research_proves_the_one_building_it_is_made_at_and_not_itself() -> None:
    events = [_start(_FRANKS), _research(1000, _DOUBLE_BIT_AXE)]

    assert _rows(events) == [
        (1, "age", 2, 1000, "P1", 1),
        (1, "building", _LUMBER_CAMP, 1000, "P7", 1),
    ]
    for state in _dumps(events):
        _assert_reaches_its_order(state, events)
        assert state["settled_by"][0]["facts"]["order_kind"] == "research"


def test_an_age_up_order_proves_the_age_before_it_and_not_the_one_ordered() -> None:
    assert _rows([_start(_FRANKS), _research(1000, _FEUDAL_AGE)]) == [
        (1, "building", _TOWN_CENTER, 1000, "P7", 1)
    ]
    assert _rows([_start(_FRANKS), _research(1000, _CASTLE_AGE)]) == [
        (1, "age", 2, 1000, "P1", 1),
        (1, "building", _TOWN_CENTER, 1000, "P7", 1),
    ]


def test_a_building_the_civilisation_does_not_have_is_not_proven() -> None:
    # Crop Rotation is made at the Mill, which the Incas do not build.
    assert _rows([_start(_INCAS), _research(1000, _CROP_ROTATION)]) == [
        (1, "age", 4, 1000, "P1", 1)
    ]


def test_a_building_whose_availability_needs_context_is_not_proven() -> None:
    # Whether the Malay have the Dock of War Galley is decided by match state.
    assert _rows([_start(_MALAY), _research(1000, _WAR_GALLEY)]) == [(1, "age", 3, 1000, "P1", 1)]


def test_a_producing_building_that_needs_context_is_not_proven(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = effects.apply

    def apply(*args: Any, **kwargs: Any) -> Any:
        if kwargs["field"] == "produced_at":
            raise effects.ContextRequired("planted")
        return real(*args, **kwargs)

    monkeypatch.setattr(effects, "apply", apply)

    assert _rows([_start(_FRANKS), _research(1000, _DOUBLE_BIT_AXE)]) == [
        (1, "age", 2, 1000, "P1", 1)
    ]


@pytest.mark.parametrize("answer", [(), ("562", "109")], ids=["none", "two"])
def test_a_research_made_at_other_than_one_building_proves_none(
    monkeypatch: pytest.MonkeyPatch, answer: tuple[str, ...]
) -> None:
    real = effects.apply

    def apply(*args: Any, **kwargs: Any) -> Any:
        if kwargs["field"] == "produced_at":
            return answer, ()
        return real(*args, **kwargs)

    monkeypatch.setattr(effects, "apply", apply)

    assert _rows([_start(_FRANKS), _research(1000, _DOUBLE_BIT_AXE)]) == [
        (1, "age", 2, 1000, "P1", 1)
    ]


# Aliases


def test_an_aliased_placement_is_published_under_the_knowledge_bases_own_id() -> None:
    events = [_start(_FRANKS), _place(1000, _BLACKSMITH_ALIAS)]

    assert _rows(events) == [(1, "age", 2, 1000, "P1", 1)]
    assert _dumps(events)[0]["settled_by"][0]["facts"]["order_entity"] == _BLACKSMITH


def test_an_aliased_unit_and_building_type_are_published_under_their_targets() -> None:
    romans = effects.civilisation_id_names(snapshot.snapshot_for(_BUILD).directory)  # type: ignore[union-attr]
    civilisation = next(number for number, name in romans.items() if name == _ROMANS_NAME)
    events = [
        _start(civilisation),
        _train(1000, _LEGIONARY_ALIAS, _BARRACKS_ALIAS),
        _train(2000, _MILITIA, _BARRACKS),
    ]

    assert _rows(events) == [
        (1, "age", 4, 1000, "P1", 1),
        (1, "building", _BARRACKS, 1000, "P2", 1),
    ]
    for state in _dumps(events):
        assert state["settled_by"][0]["facts"]["order_entity"] == _LEGIONARY


# Which order is named


def test_the_same_order_repeated_names_the_first() -> None:
    order = [_train(t, _ARCHER, _ARCHERY_RANGE) for t in (1000, 2000, 3000)]

    assert _rows([_start(_FRANKS), *order]) == [
        (1, "age", 2, 1000, "P1", 1),
        (1, "building", _ARCHERY_RANGE, 1000, "P2", 1),
    ]


def test_the_earliest_order_wins_whichever_rule_it_proves_by() -> None:
    placed_first = [_start(_FRANKS), _place(1000, _ARCHERY_RANGE)]
    placed_first.append(_train(2000, _MILITIA, _BARRACKS))
    assert (1, "building", _BARRACKS, 1000, "P5", 1) in _rows(placed_first)

    trained_first = [_start(_FRANKS), _train(1000, _MILITIA, _BARRACKS)]
    trained_first.append(_place(2000, _ARCHERY_RANGE))
    assert (1, "building", _BARRACKS, 1000, "P2", 1) in _rows(trained_first)


def test_at_one_clock_the_order_first_in_the_stream_is_named() -> None:
    train, place = _train(1000, _MILITIA, _BARRACKS), _place(1000, _ARCHERY_RANGE)

    assert (1, "building", _BARRACKS, 1000, "P2", 1) in _rows([_start(_FRANKS), train, place])
    assert (1, "building", _BARRACKS, 1000, "P5", 1) in _rows([_start(_FRANKS), place, train])


def _plant_requires_town_center(monkeypatch: pytest.MonkeyPatch) -> None:
    """A row no snapshot holds: the Villager and Loom require a Town Center, so that one order
    can prove one state by two rules."""
    real = snapshot.Snapshot.prerequisite_for
    planted = {("unit", str(_VILLAGER)), ("technology", str(_LOOM))}

    def prerequisite_for(self: Any, kind: str, entity_id: str, civilisation: str) -> Any:
        if (kind, entity_id) in planted:
            return snapshot.Prerequisite(
                kind, entity_id, (civilisation,), (("building", str(_TOWN_CENTER)),), ()
            )
        return real(self, kind, entity_id, civilisation)

    monkeypatch.setattr(snapshot.Snapshot, "prerequisite_for", prerequisite_for)


def test_one_order_proving_by_two_rules_names_the_most_direct(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """P2, then P7, then P5: what the order states itself, then where its own research is made,
    then what the ordered thing requires. P2 and P7 never meet: an order is one kind."""
    _plant_requires_town_center(monkeypatch)

    assert _rows([_start(_FRANKS), _train(1000, _VILLAGER, _TOWN_CENTER)]) == [
        (1, "building", _TOWN_CENTER, 1000, "P2", 1)
    ]
    assert _rows([_start(_FRANKS), _research(1000, _LOOM)]) == [
        (1, "building", _TOWN_CENTER, 1000, "P7", 1)
    ]
    # The planted row is read: from another building the requirement is its own proof.
    assert (1, "building", _TOWN_CENTER, 1000, "P5", 1) in _rows(
        [_start(_FRANKS), _train(1000, _VILLAGER, _BARRACKS)]
    )


def test_one_command_naming_several_buildings_proves_the_type_once() -> None:
    events = [_start(_FRANKS), _train(1000, _ARCHER, _ARCHERY_RANGE, buildings=(5, 6, 7))]

    assert [r for r in _rows(events) if r[1] == "building"] == [
        (1, "building", _ARCHERY_RANGE, 1000, "P2", 1)
    ]


def test_each_participant_has_its_own_proofs() -> None:
    events = [
        _start(_FRANKS, _FRANKS),
        _train(1000, _ARCHER, _ARCHERY_RANGE, slot=2),
        _train(2000, _ARCHER, _ARCHERY_RANGE, slot=1),
    ]

    assert _rows(events) == [
        (1, "age", 2, 2000, "P1", 2),
        (1, "building", _ARCHERY_RANGE, 2000, "P2", 2),
        (2, "age", 2, 1000, "P1", 1),
        (2, "building", _ARCHERY_RANGE, 1000, "P2", 1),
    ]


def test_states_are_ordered_by_participant_state_value_and_entity() -> None:
    events = [
        _start(_TEUTONS, _FRANKS),
        _train(1000, _ARCHER, _ARCHERY_RANGE, slot=2),
        _train(2000, _VILLAGER, _TOWN_CENTER),
        _train(3000, _MILITIA, _BARRACKS),
        _place(4000, _BOMBARD_TOWER),
        _train(5000, _ARCHER, _ARCHERY_RANGE),
    ]
    order = [(s["participant"], s["state"], s["value"], s["entity"]) for s in _dumps(events)]

    assert len(order) == 9
    assert order == sorted(order)
    assert _proofs(events) == _proofs(events)


# Refused orders, spending, and the silence about later


def test_a_refused_duplicate_proves_its_prerequisites_once_and_no_spending() -> None:
    # One technology twice within a second: the game can have accepted only one (research R2).
    events = [
        _start(_TEUTONS),
        _research(1000, _DOUBLE_BIT_AXE),
        _research(1200, _DOUBLE_BIT_AXE),
        _train(2000, _ARCHER, _ARCHERY_RANGE),
        _train(2200, _ARCHER, _ARCHERY_RANGE),
        _place(3000, _BOMBARD_TOWER),
        _place(3200, _BOMBARD_TOWER),
    ]

    assert _rows(events) == [
        (1, "age", 2, 1000, "P1", 1),
        (1, "age", 4, 3000, "P1", 5),
        (1, "building", _LUMBER_CAMP, 1000, "P7", 1),
        (1, "building", _ARCHERY_RANGE, 2000, "P2", 3),
        (1, "technology", _CHEMISTRY, 3000, "P6", 5),
        (1, "technology", _BOMBARD_TOWER_TECH, 3000, "P6", 5),
    ]
    words = ("spent", "spend", "cost", "resource", "food", "wood", "gold", "stone")
    assert not [k for k in _keys_of(_dumps(events)) if any(w in k for w in words)]


def test_a_proof_is_one_clock_and_says_nothing_of_later() -> None:
    proving = [_start(_FRANKS), _train(1000, _ARCHER, _ARCHERY_RANGE)]
    later = [
        _event(5000, EventKind.OBJECT_DELETED, 1, ObjectDeletedPayload(500)),
        _event(6000, EventKind.UNIT_UNQUEUED, 1, UnitUnqueuedPayload(_ARCHER, 1)),
        _event(7000, EventKind.PARTICIPANT_RESIGNED, 1),
    ]

    assert _dumps([*proving, *later]) == _dumps(proving)
    for state in _dumps(proving):
        assert set(_keys_of(state)) == _KEYS | _SETTLEMENT_KEYS | _FACT_KEYS
        assert type(state["value"]) is int


# The registry


def test_every_published_rule_is_an_adopted_proof_rule_of_the_packaged_registry() -> None:
    from aoe2stats_reconstruction.rules import RULES
    from aoe2stats_reconstruction.settle import resolve_rule

    events = [
        _start(_TEUTONS),
        _train(1000, _ARCHER, _ARCHERY_RANGE),
        _place(2000, _ARCHERY_RANGE),
        _research(3000, _DOUBLE_BIT_AXE),
        _place(4000, _BOMBARD_TOWER),
    ]
    settlements = [s for state in _proofs(events) for s in state.settled_by]

    assert {s.rule for s in settlements} == set(_SETTLES)
    for settlement in settlements:
        rule = resolve_rule(settlement, RULES)
        assert (rule.family, rule.status) == ("proof", "adopted")
        assert rule.settles == settlement.condition == _SETTLES[rule.id]
        assert rule.evidence
    assert RULES["P5"].applies == "a building an ordered thing requires"
    assert RULES["P6"].applies == "a technology an ordered thing requires"
    assert RULES["P7"].applies == "the building a research was ordered from"
    assert RULES["D-TECH-1"].status == "adopted"


def _replaced_research_buildings() -> list[tuple[int, int]]:
    """(civilisation number, building) for each building researches are made at that one of the
    civilisation's own availability rows turns off: its tree replaces it."""
    resolved = snapshot.snapshot_for(_BUILD)
    assert isinstance(resolved, snapshot.Snapshot)
    numbers = {n: i for i, n in effects.civilisation_id_names(resolved.directory).items()}
    rules = query._rules(resolved.directory)
    made_at = {
        technology["produced_at"]["id"]
        for technology in rules["entities"]["technology"].values()
        if technology.get("produced_at")
    }
    return sorted(
        {
            (numbers[effect.civilisation], int(entry.id))
            for effect in effects._effects(resolved.directory)
            if effect.field == "available_to" and effect.operand is False
            for entry in effect.selector
            if entry.kind == "building" and entry.id in made_at
        }
    )


def test_no_research_proves_a_building_the_civilisation_can_replace() -> None:
    pairs = _replaced_research_buildings()
    # The Dock a researched technology turns into a Harbor, and the Mill a Folwark replaces.
    assert {(_MALAY, 45), (_POLES, 68)} <= set(pairs)
    rules = query._rules(snapshot.snapshot_for(_BUILD).directory)  # type: ignore[union-attr]

    for civilisation, building in pairs:
        orders = [
            _research(1000, int(identifier))
            for identifier, technology in rules["entities"]["technology"].items()
            if (technology.get("produced_at") or {}).get("id") == str(building)
        ]
        assert orders
        proven = _rows([_start(civilisation), *orders])
        assert not [r for r in proven if r[4] == "P7" and r[2] == building]


def test_d_tech_1_is_named_by_no_module_of_the_package() -> None:
    sources = sorted(resources.files("aoe2stats_reconstruction").joinpath("").glob("**/*.py"))  # type: ignore[attr-defined]

    assert any(path.name == "proofs.py" for path in sources)
    assert not [path.name for path in sources if "D-TECH-1" in path.read_text("utf-8")]


# The committed recordings: invariants only


def _golden_event(record: dict[str, Any]) -> CanonicalEvent:
    """A golden record as an event, with the payloads of the kinds read here."""
    kind = EventKind(record["kind"])
    raw = record["payload"]
    payload: Payload | None = None
    if kind is EventKind.MATCH_STARTED:
        entries = tuple(ParticipantEntry(**p) for p in raw["participants"])
        payload = MatchStartedPayload(**{**raw, "participants": entries})
    elif kind is EventKind.UNIT_QUEUED:
        payload = UnitQueuedPayload(**{**raw, "building_objects": tuple(raw["building_objects"])})
    elif kind is EventKind.RESEARCH_QUEUED:
        payload = ResearchQueuedPayload(**raw)
    elif kind is EventKind.BUILDING_PLACED:
        payload = BuildingPlacedPayload(raw["building_id"], Position(**raw["position"]))
    elif kind is EventKind.UNIT_UNQUEUED:
        payload = UnitUnqueuedPayload(**raw)
    elif kind is EventKind.OBJECT_DELETED:
        payload = ObjectDeletedPayload(**raw)
    elif kind is EventKind.AGE_REACHED:
        payload = AgeReachedPayload(**raw)
    return CanonicalEvent(record["clock_ms"], kind, record["participant"], payload)


@pytest.mark.parametrize("path", _RECORDINGS, ids=lambda p: p.name)
def test_the_invariants_hold_on_each_committed_recording(path: Any) -> None:
    events = [_golden_event(record) for record in _load(path)["events"]]
    result = _dumps(events)
    assert result

    for state in result:
        _assert_reaches_its_order(state, events)

    keys = [(s["participant"], s["state"], s["entity"]) for s in result]
    assert len(keys) == len(set(keys))
    order = [(s["participant"], s["state"], s["value"], s["entity"]) for s in result]
    assert order == sorted(order)

    reached: dict[tuple[int | None, int], int] = {}
    clicked: dict[tuple[int | None, int], int] = {}
    for event in events:
        if isinstance(event.payload, AgeReachedPayload):
            reached.setdefault((event.participant, _AGE_NAMES[event.payload.age]), event.clock_ms)
        if isinstance(event.payload, ResearchQueuedPayload):
            for age, technology in _AGE_UP_TECHNOLOGY.items():
                if event.payload.technology_id == technology:
                    clicked.setdefault((event.participant, age), event.clock_ms)

    ages = [s for s in result if s["state"] == "age"]
    assert ages
    for state in ages:
        key = (state["participant"], state["entity"])
        assert key in clicked and clicked[key] <= state["value"], f"never clicked: {state}"
        if key in reached:
            assert reached[key] <= state["value"], f"proven before announced: {state}"

    with_units = {e.participant for e in events if e.kind is EventKind.UNIT_QUEUED}
    assert with_units
    proven_by_a_unit = {
        s["participant"]
        for s in result
        if s["state"] == "building" and s["settled_by"][0]["rule"] == "P2"
    }
    assert with_units <= proven_by_a_unit
