"""The two seen data of FR-027 and FR-030 (contracts/estimates.md, data-model section 12).

The entry point is `seen(events)` in `aoe2stats_reconstruction.seen`, which T967 writes. It reads
the canonical stream once and returns a mapping from each listed participant's slot to a frozen
record of `units_seen` and `producing_buildings_seen`, whose entries carry the contract's fields.
Both lists are ordered by ascending object id.

Readings fixed here where the contract's words leave room, each the one that claims least:

- An object id that any order in the stream is issued from is a building for the whole stream and
  for every participant: FR-030's "from which no order is issued as a building" is unqualified, and
  an object id names one object in a match. That holds for an order issued after a resignation or
  by an unlisted slot too: such an order is attributed to nobody, but the id is not claimed as a
  unit.
- `later_named_by` names the other participant whose first naming of the unit is the earliest one
  strictly after this participant's first naming. Two first namings at one clock are not "later"
  than each other. Two candidates at one clock are settled by the lowest slot.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest
from test_starting_state import _RECORDINGS, _load

from aoe2stats_core.replay.events import (
    BuildingPlacedPayload,
    CanonicalEvent,
    EventKind,
    MatchEndedPayload,
    MatchStartedPayload,
    ObjectDeletedPayload,
    ParticipantEntry,
    Payload,
    Position,
    ResearchQueuedPayload,
    ResearchRepeatedPayload,
    UnitQueuedPayload,
    UnitsCommandedPayload,
    UnitUnqueuedPayload,
)

_ONE, _TWO, _THREE = 1, 2, 3
_UNLISTED = 7


def _start(*slots: int) -> CanonicalEvent:
    return CanonicalEvent(
        0,
        EventKind.MATCH_STARTED,
        payload=MatchStartedPayload(
            build=99999,
            map_name=None,
            participants=tuple(ParticipantEntry(slot=s, civilisation=1, team=None) for s in slots),
        ),
    )


def _command(
    clock: int,
    slot: int,
    *objects: int,
    command_class: str = "move",
    target: int | Position | None = None,
) -> CanonicalEvent:
    return CanonicalEvent(
        clock,
        EventKind.UNITS_COMMANDED,
        slot,
        UnitsCommandedPayload(command_class, objects, target),
    )


def _train(clock: int, slot: int, *buildings: int) -> CanonicalEvent:
    payload = UnitQueuedPayload(
        unit_id=83,
        building_type=109,
        building_object=buildings[0],
        count=1,
        building_objects=buildings,
    )
    return CanonicalEvent(clock, EventKind.UNIT_QUEUED, slot, payload)


def _research(clock: int, slot: int, building: int) -> CanonicalEvent:
    return CanonicalEvent(
        clock, EventKind.RESEARCH_QUEUED, slot, ResearchQueuedPayload(202, building)
    )


def _event(
    clock: int, kind: EventKind, slot: int, payload: Payload | None = None
) -> CanonicalEvent:
    return CanonicalEvent(clock, kind, slot, payload)


def _resign(clock: int, slot: int) -> CanonicalEvent:
    return _event(clock, EventKind.PARTICIPANT_RESIGNED, slot)


def _seen(events: Iterable[CanonicalEvent]) -> Any:
    from aoe2stats_reconstruction.seen import seen

    # A one-shot iterator: the fold reads the stream once.
    return seen(iter(events))


def _plain(result: Any) -> dict[int, dict[str, list[dict[str, Any]]]]:
    return {
        slot: {
            "units_seen": [asdict(u) for u in record.units_seen],
            "producing_buildings_seen": [asdict(b) for b in record.producing_buildings_seen],
        }
        for slot, record in result.items()
    }


def _unit(
    obj: int, first: int, last: int, later: tuple[int, int] | None = None
) -> dict[str, object]:
    return {
        "object": obj,
        "first_named_ms": first,
        "last_named_ms": last,
        "later_named_by": None if later is None else {"participant": later[0], "from_ms": later[1]},
    }


def _building(obj: int, first: int, last: int) -> dict[str, int]:
    return {"object": obj, "first_order_ms": first, "last_order_ms": last}


def _of(
    units: Iterable[dict[str, object]] = (), buildings: Iterable[dict[str, int]] = ()
) -> dict[str, list[Any]]:
    return {"units_seen": list(units), "producing_buildings_seen": list(buildings)}


def test_a_unit_is_seen_from_its_first_naming_to_its_last() -> None:
    """US6 scenario 1: first named at minute 9, last at minute 14."""
    result = _seen(
        [
            _start(_ONE),
            _command(540_000, _ONE, 40),
            _command(700_000, _ONE, 40, command_class="interact"),
            _command(840_000, _ONE, 40, command_class="order"),
            CanonicalEvent(1_200_000, EventKind.MATCH_ENDED, payload=MatchEndedPayload(1_200_000)),
        ]
    )

    assert _plain(result) == {_ONE: _of([_unit(40, 540_000, 840_000)])}


def test_a_unit_named_once_is_first_and_last_seen_at_that_clock() -> None:
    result = _seen([_start(_ONE), _command(1000, _ONE, 40)])

    assert _plain(result) == {_ONE: _of([_unit(40, 1000, 1000)])}


def test_every_unit_of_a_command_is_seen_once() -> None:
    result = _seen([_start(_ONE), _command(1000, _ONE, 42, 40, 41, 40)])

    assert _plain(result) == {
        _ONE: _of([_unit(40, 1000, 1000), _unit(41, 1000, 1000), _unit(42, 1000, 1000)])
    }


def test_both_lists_are_ordered_by_object_id_not_by_clock() -> None:
    result = _seen(
        [
            _start(_ONE),
            _command(1000, _ONE, 90),
            _train(2000, _ONE, 800),
            _command(3000, _ONE, 10),
            _train(4000, _ONE, 300),
        ]
    )

    assert _plain(result) == {
        _ONE: _of(
            [_unit(10, 3000, 3000), _unit(90, 1000, 1000)],
            [_building(300, 4000, 4000), _building(800, 2000, 2000)],
        )
    }


@pytest.mark.parametrize("order_first", [True, False])
def test_an_id_an_order_is_issued_from_is_a_building_and_never_a_unit(order_first: bool) -> None:
    order = _train(2000, _ONE, 500)
    naming = [_command(1000, _ONE, 500, 40, command_class="order")]
    events = [order, *naming] if order_first else [*naming, order]

    result = _seen([_start(_ONE), *events, _command(9000, _ONE, 500, command_class="interact")])

    # The unit lists extend neither end of the building's interval: only orders do.
    assert _plain(result) == {_ONE: _of([_unit(40, 1000, 1000)], [_building(500, 2000, 2000)])}


@pytest.mark.parametrize("order_first", [True, False])
def test_another_participants_order_makes_the_id_a_building_too(order_first: bool) -> None:
    order = _train(2000, _TWO, 500)
    naming = _command(1000, _ONE, 500)
    events = [order, naming] if order_first else [naming, order]

    result = _seen([_start(_ONE, _TWO), *events])

    assert _plain(result) == {_ONE: _of(), _TWO: _of(buildings=[_building(500, 2000, 2000)])}


def test_every_building_a_command_names_is_seen_at_that_order() -> None:
    result = _seen(
        [
            _start(_ONE),
            _train(1000, _ONE, 502, 500, 501),
            _train(5000, _ONE, 501),
        ]
    )

    assert _plain(result) == {
        _ONE: _of(
            buildings=[
                _building(500, 1000, 1000),
                _building(501, 1000, 5000),
                _building(502, 1000, 1000),
            ]
        )
    }


def test_a_research_order_sees_its_building_as_a_unit_order_does() -> None:
    result = _seen(
        [
            _start(_ONE),
            _research(1000, _ONE, 500),
            _train(2000, _ONE, 500),
            _research(3000, _ONE, 500),
            _research(4000, _ONE, 600),
        ]
    )

    assert _plain(result) == {
        _ONE: _of(buildings=[_building(500, 1000, 3000), _building(600, 4000, 4000)])
    }


def test_each_participant_has_its_own_interval_on_a_building() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _train(1000, _ONE, 500),
            _train(2000, _TWO, 500),
            _train(3000, _ONE, 500),
        ]
    )

    assert _plain(result) == {
        _ONE: _of(buildings=[_building(500, 1000, 3000)]),
        _TWO: _of(buildings=[_building(500, 2000, 2000)]),
    }


def test_commands_with_no_unit_list_and_targets_see_nothing() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40),
            _command(2000, _ONE, command_class="stance"),
            _command(3000, _TWO, command_class="move", target=Position(1.0, 2.0)),
            _command(4000, _TWO, command_class="interact", target=40),
            _command(5000, _TWO, command_class="interact", target=77),
            _command(6000, _ONE, command_class="interact", target=40),
        ]
    )

    assert _plain(result) == {_ONE: _of([_unit(40, 1000, 1000)]), _TWO: _of()}


def test_a_deletion_only_widens_a_unit_its_participant_lists() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40),
            _train(1500, _ONE, 500),
            _event(2000, EventKind.OBJECT_DELETED, _ONE, ObjectDeletedPayload(40)),
            _event(2000, EventKind.OBJECT_DELETED, _ONE, ObjectDeletedPayload(500)),
            _event(3000, EventKind.OBJECT_DELETED, _TWO, ObjectDeletedPayload(40)),
            _event(4000, EventKind.OBJECT_DELETED, _ONE, ObjectDeletedPayload(41)),
            _event(
                5000,
                EventKind.BUILDING_PLACED,
                _ONE,
                BuildingPlacedPayload(70, Position(1.0, 2.0)),
            ),
            _event(6000, EventKind.UNIT_UNQUEUED, _ONE, UnitUnqueuedPayload(83, 1)),
        ]
    )

    assert _plain(result) == {
        _ONE: _of([_unit(40, 1000, 2000)], [_building(500, 1500, 1500)]),
        _TWO: _of(),
    }


def test_a_unit_another_participant_names_afterwards_says_who_and_from_when() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40),
            _command(2000, _ONE, 40),
            _command(5000, _TWO, 40),
            _command(8000, _TWO, 40),
        ]
    )

    assert _plain(result) == {
        _ONE: _of([_unit(40, 1000, 2000, later=(_TWO, 5000))]),
        _TWO: _of([_unit(40, 5000, 8000)]),
    }


def test_the_first_owner_naming_it_again_keeps_both_facts() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40),
            _command(2000, _TWO, 40),
            _command(3000, _ONE, 40),
            _command(4000, _TWO, 40),
        ]
    )

    assert _plain(result) == {
        _ONE: _of([_unit(40, 1000, 3000, later=(_TWO, 2000))]),
        _TWO: _of([_unit(40, 2000, 4000)]),
    }


def test_with_three_participants_each_points_to_the_next_to_name_it() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO, _THREE),
            _command(1000, _THREE, 40),
            _command(2000, _ONE, 40),
            _command(3000, _TWO, 40),
            _command(4000, _THREE, 40),
        ]
    )

    assert _plain(result) == {
        _ONE: _of([_unit(40, 2000, 2000, later=(_TWO, 3000))]),
        _TWO: _of([_unit(40, 3000, 3000)]),
        _THREE: _of([_unit(40, 1000, 4000, later=(_ONE, 2000))]),
    }


def test_first_namings_at_one_clock_are_not_later_than_each_other() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _TWO, 40),
            _command(1000, _ONE, 40),
        ]
    )

    assert _plain(result) == {
        _ONE: _of([_unit(40, 1000, 1000)]),
        _TWO: _of([_unit(40, 1000, 1000)]),
    }


def test_two_later_namings_at_one_clock_are_settled_by_the_lowest_slot() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO, _THREE),
            _command(1000, _ONE, 40),
            _command(2000, _THREE, 40),
            _command(2000, _TWO, 40),
        ]
    )

    assert _plain(result)[_ONE] == _of([_unit(40, 1000, 1000, later=(_TWO, 2000))])


def test_nothing_is_seen_after_a_resignation() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40),
            _train(1500, _ONE, 500),
            _resign(2000, _ONE),
            # Same clock, later in the stream: still after the resignation.
            _command(2000, _ONE, 41),
            _command(3000, _ONE, 40),
            _train(4000, _ONE, 500, 501),
            _research(5000, _ONE, 600),
        ]
    )

    assert _plain(result) == {
        _ONE: _of([_unit(40, 1000, 1000)], [_building(500, 1500, 1500)]),
        _TWO: _of(),
    }


def test_a_resigned_participant_is_not_a_later_namer() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _resign(1000, _TWO),
            _command(2000, _ONE, 40),
            _command(3000, _TWO, 40),
        ]
    )

    assert _plain(result) == {_ONE: _of([_unit(40, 2000, 2000)]), _TWO: _of()}


def test_another_participant_still_names_a_resigned_participants_unit() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40),
            _resign(2000, _ONE),
            _command(3000, _TWO, 40),
        ]
    )

    assert _plain(result) == {
        _ONE: _of([_unit(40, 1000, 1000, later=(_TWO, 3000))]),
        _TWO: _of([_unit(40, 3000, 3000)]),
    }


def test_an_order_after_a_resignation_still_keeps_its_id_out_of_the_units() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 500),
            _resign(2000, _TWO),
            _train(3000, _TWO, 500),
        ]
    )

    assert _plain(result) == {_ONE: _of(), _TWO: _of()}


def test_a_slot_the_match_start_does_not_list_has_no_entry_and_counts_for_nobody() -> None:
    result = _seen(
        [
            _start(_ONE),
            _command(1000, _ONE, 40, 500),
            _command(2000, _UNLISTED, 40, 41),
            _train(3000, _UNLISTED, 500),
        ]
    )

    assert _plain(result) == {_ONE: _of([_unit(40, 1000, 1000)])}


def test_every_listed_participant_has_an_entry_and_no_other() -> None:
    assert _plain(_seen([_start(_ONE, _TWO)])) == {_ONE: _of(), _TWO: _of()}
    assert _plain(_seen([_start(), _command(1000, _ONE, 40)])) == {}


def test_the_records_are_frozen() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40),
            _train(1000, _ONE, 500),
            _command(2000, _TWO, 40),
        ]
    )
    record = result[_ONE]
    (unit,), (building,) = record.units_seen, record.producing_buildings_seen

    for target, name in (
        (record, "units_seen"),
        (unit, "last_named_ms"),
        (unit.later_named_by, "from_ms"),
        (building, "last_order_ms"),
    ):
        with pytest.raises(AttributeError):
            setattr(target, name, 0)


@pytest.mark.parametrize(
    "events",
    [
        [_command(1000, _ONE, 40)],
        [_train(1000, _ONE, 500), _start(_ONE)],
        [_research(1000, _ONE, 500)],
    ],
)
def test_an_object_named_before_any_match_start_is_refused(events: list[CanonicalEvent]) -> None:
    with pytest.raises(ValueError, match="match start"):
        _seen(events)


def test_a_stream_that_names_nothing_needs_no_match_start() -> None:
    assert _seen([]) == {}
    assert _seen([_command(1000, _ONE), _resign(2000, _ONE)]) == {}


def _golden_event(record: dict[str, Any]) -> CanonicalEvent:
    """A golden record as an event, with the payloads of the kinds the fold reads."""
    kind = EventKind(record["kind"])
    raw = record["payload"]
    payload: Payload | None = None
    if kind is EventKind.MATCH_STARTED:
        entries = tuple(ParticipantEntry(**p) for p in raw["participants"])
        payload = MatchStartedPayload(**{**raw, "participants": entries})
    elif kind is EventKind.UNITS_COMMANDED:
        payload = UnitsCommandedPayload(
            raw["command_class"], tuple(raw["unit_objects"]), raw["target"]
        )
    elif kind is EventKind.UNIT_QUEUED:
        payload = UnitQueuedPayload(**{**raw, "building_objects": tuple(raw["building_objects"])})
    elif kind is EventKind.RESEARCH_QUEUED:
        payload = ResearchQueuedPayload(**raw)
    return CanonicalEvent(record["clock_ms"], kind, record["participant"], payload)


@pytest.mark.parametrize("path", _RECORDINGS, ids=lambda p: p.name)
def test_the_invariants_hold_on_each_committed_recording(path: Path) -> None:
    events = [_golden_event(record) for record in _load(path)["events"]]
    result = _seen(events)

    (started,) = (e.payload for e in events if e.kind is EventKind.MATCH_STARTED)
    assert isinstance(started, MatchStartedPayload)
    assert set(result) == {p.slot for p in started.participants}

    units = {u.object for record in result.values() for u in record.units_seen}
    buildings = {b.object for record in result.values() for b in record.producing_buildings_seen}
    assert units and buildings
    assert not units & buildings

    resigned = {
        e.participant: e.clock_ms for e in events if e.kind is EventKind.PARTICIPANT_RESIGNED
    }
    for slot, record in result.items():
        intervals = [(u.first_named_ms, u.last_named_ms) for u in record.units_seen]
        intervals += [(b.first_order_ms, b.last_order_ms) for b in record.producing_buildings_seen]
        for first, last in intervals:
            assert first <= last
            assert slot not in resigned or last <= resigned[slot]


def _raw_command(clock: int, participant: int, payload: UnitsCommandedPayload) -> CanonicalEvent:
    return _event(clock, EventKind.UNITS_COMMANDED, participant, payload)


def test_an_ungarrison_command_widens_a_listed_unit_and_lists_none() -> None:
    released = UnitsCommandedPayload("release", container_objects=(40, 41))
    result = _seen(
        [
            _start(_ONE, _TWO),
            _raw_command(500, _ONE, released),
            _command(1000, _ONE, 40),
            _raw_command(2000, _ONE, released),
        ]
    )
    assert _plain(result) == {_ONE: _of([_unit(40, 500, 2000)]), _TWO: _of()}


def test_what_only_takes_a_gather_point_is_neither_a_unit_nor_a_producer() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _command(1000, _ONE, 40, 500),
            _raw_command(2000, _ONE, UnitsCommandedPayload("gatherpoint", building_objects=(500,))),
        ]
    )
    assert _plain(result) == {_ONE: _of([_unit(40, 1000, 1000)]), _TWO: _of()}


def test_builders_are_units_and_a_repeated_research_is_an_order() -> None:
    result = _seen(
        [
            _start(_ONE, _TWO),
            _event(
                1000,
                EventKind.BUILDING_PLACED,
                _ONE,
                BuildingPlacedPayload(70, Position(1.0, 2.0), (40,)),
            ),
            _event(
                2000,
                EventKind.RESEARCH_REPEATED,
                _ONE,
                ResearchRepeatedPayload(22, 500, (500, 501)),
            ),
        ]
    )
    assert _plain(result) == {
        _ONE: _of(
            [_unit(40, 1000, 1000)],
            [_building(500, 2000, 2000), _building(501, 2000, 2000)],
        ),
        _TWO: _of(),
    }
