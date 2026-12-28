"""Which objects each participant's commands name, and when (FR-030, data-model section 12).

A seen interval is the first and the last match clock at which a participant's commands name an
object: for a unit, among the units a command is given to, builders included; for a building, as a
producer of a unit or research order, repeated research orders included.
It is a fact about commands. It is not a birth, a completion or a death.

A deletion or an ungarrison command names an object that may be either: it widens the interval of a
unit its participant's other commands list, and never makes one. A command that lists no object
names none, and a command's target is not one of the objects it is given to.

An id any such order is issued from, or that a gather point or back to work command names, is a
building for the whole stream and for every participant,
whoever issued the order and even after a resignation; it is never listed as a unit. Otherwise,
nothing is attributed to a participant after its resignation, nor to a slot the match start does
not list. A stream that names objects before any match start is refused: no participant is listed
to attribute them to.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from aoe2stats_core.replay.events import (
    BuildingPlacedPayload,
    CanonicalEvent,
    EventKind,
    MatchStartedPayload,
    ObjectDeletedPayload,
    ResearchQueuedPayload,
    ResearchRepeatedPayload,
    UnitQueuedPayload,
    UnitsCommandedPayload,
)

# First and last clock per object id: what one participant's fold holds, one entry per object.
_Intervals = dict[int, tuple[int, int]]


@dataclass(frozen=True, slots=True)
class LaterNaming:
    """The other participant whose commands name a unit afterwards, and from when."""

    participant: int
    from_ms: int


@dataclass(frozen=True, slots=True)
class UnitSeen:
    object: int
    first_named_ms: int
    last_named_ms: int
    later_named_by: LaterNaming | None


@dataclass(frozen=True, slots=True)
class BuildingSeen:
    object: int
    first_order_ms: int
    last_order_ms: int


@dataclass(frozen=True, slots=True)
class Seen:
    """One participant's seen data, both lists by ascending object id."""

    units_seen: tuple[UnitSeen, ...]
    producing_buildings_seen: tuple[BuildingSeen, ...]


def _extend(intervals: _Intervals, object_id: int, clock_ms: int) -> None:
    first, _ = intervals.get(object_id, (clock_ms, clock_ms))
    intervals[object_id] = (first, clock_ms)


def _later_naming(
    slot: int, object_id: int, first_ms: int, units: dict[int, _Intervals]
) -> LaterNaming | None:
    later = [
        (named[object_id][0], other)
        for other, named in units.items()
        if other != slot and object_id in named and named[object_id][0] > first_ms
    ]
    if not later:
        return None
    from_ms, participant = min(later)
    return LaterNaming(participant, from_ms)


def seen(events: Iterable[CanonicalEvent]) -> dict[int, Seen]:
    """Fold a canonical stream, in a single pass, into each listed participant's seen data."""
    units: dict[int, _Intervals] = {}
    buildings: dict[int, _Intervals] = {}
    extras: dict[int, dict[int, list[int]]] = {}
    not_units: set[int] = set()
    resigned: set[int] = set()
    listed: frozenset[int] | None = None

    for event in events:
        payload = event.payload
        named: tuple[int, ...] = ()
        ordered: tuple[int, ...] = ()
        buildings_only: tuple[int, ...] = ()
        either: tuple[int, ...] = ()
        if event.kind is EventKind.MATCH_STARTED and isinstance(payload, MatchStartedPayload):
            listed = frozenset(p.slot for p in payload.participants)
            for slot in listed:
                units.setdefault(slot, {})
                buildings.setdefault(slot, {})
            continue
        if event.kind is EventKind.UNITS_COMMANDED and isinstance(payload, UnitsCommandedPayload):
            named = payload.unit_objects
            buildings_only = payload.building_objects
            either = payload.container_objects
        elif event.kind is EventKind.BUILDING_PLACED and isinstance(payload, BuildingPlacedPayload):
            named = payload.builder_objects
        elif event.kind is EventKind.OBJECT_DELETED and isinstance(payload, ObjectDeletedPayload):
            either = (payload.object_id,)
        elif (
            event.kind is EventKind.UNIT_QUEUED and isinstance(payload, UnitQueuedPayload)
        ) or isinstance(payload, (ResearchQueuedPayload, ResearchRepeatedPayload)):
            ordered = payload.building_objects or (payload.building_object,)
        elif event.kind is EventKind.PARTICIPANT_RESIGNED and event.participant is not None:
            resigned.add(event.participant)

        if not (named or ordered or buildings_only or either):
            continue
        if listed is None:
            raise ValueError("the stream names an object before any match start lists participants")
        # Before the attribution rules: an order nobody is credited with still marks a building.
        not_units.update(ordered, buildings_only)
        actor = event.participant
        if actor is None or actor not in listed or actor in resigned:
            continue
        for object_id in named:
            _extend(units[actor], object_id, event.clock_ms)
        for object_id in ordered:
            _extend(buildings[actor], object_id, event.clock_ms)
        for object_id in either:
            extras.setdefault(actor, {}).setdefault(object_id, []).append(event.clock_ms)

    # A unit may be deleted or released before or after the commands that list it.
    for slot, objects in extras.items():
        for object_id, clocks in objects.items():
            if object_id in units[slot]:
                first, last = units[slot][object_id]
                units[slot][object_id] = (min(first, *clocks), max(last, *clocks))

    # An id may be named before the first order from it, so units are filtered only now.
    return {
        slot: Seen(
            tuple(
                UnitSeen(object_id, first, last, _later_naming(slot, object_id, first, units))
                for object_id, (first, last) in sorted(units[slot].items())
                if object_id not in not_units
            ),
            tuple(
                BuildingSeen(object_id, first, last)
                for object_id, (first, last) in sorted(buildings[slot].items())
            ),
        )
        for slot in sorted(units)
    }
