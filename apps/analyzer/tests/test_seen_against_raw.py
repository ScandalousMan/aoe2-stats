"""The seen intervals against the raw operations (008 FR-030).

Truth is derived here from the pinned engine's operations and this file's own reading of their
payloads, never from the canonical events, over every committed recording.
"""

from __future__ import annotations

import struct
from collections.abc import Iterator, Mapping
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from aoe2stats_reconstruction.seen import Seen, seen
from aoe2stats_replay_engine import aoe2rec

FIXTURES = Path(__file__).resolve().parents[3] / "tests/fixtures/replays"
RECORDINGS = ("500546441", "504695319", "511523321")

# Payload label -> where its unit ids start; the count of ids sits at offset 0.
UNIT_LISTS = {
    "Formation": 8,
    "Stance": 8,
    "Stop": 4,
    "Autoscout": 4,
    "Unknown44": 4,
    "Patrol": 88,
    "DeAttackMove": 88,
    "AttackGround": 16,
    "Repair": 12,
    "Follow": 8,
    "Wall": 24,
    "Build": 28,
}
NO_OBJECT = 0xFFFFFFFF
Truth = dict[int, dict[int, tuple[int, int]]]
Action = tuple[int, str, int, Mapping[str, Any]]


@cache
def _zip(recording: str) -> bytes:
    return (FIXTURES / f"AgeIIDE_Replay_{recording}.zip").read_bytes()


@cache
def _actions(recording: str) -> tuple[Action, ...]:
    _, data = aoe2rec._read_member_bytes(_zip(recording))
    clock, found, resigned = 0, [], set()
    operations: Any = aoe2rec._parse_or_raise(data)["operations"]
    for operation in operations:
        kind, body = next(iter(operation.items()))
        if kind == "Sync":
            clock += body["time_increment"]
        elif kind == "Action":
            label, payload = next(iter(body["action_data"].items()))
            player = payload["player_id"]
            if player not in resigned:
                found.append((clock, label, player, payload))
            if label == "Resign":
                resigned.add(player)
    return tuple(found)


@cache
def _seen(recording: str) -> dict[int, Seen]:
    extractor = aoe2rec.Aoe2RecExtractor(max_raw_bytes=50_000_000)
    return seen(extractor.events(_zip(recording)))


def _listed(data: bytes, start: int) -> tuple[int, ...]:
    count = data[0]  # little-endian, and never above 255 in a committed recording
    assert len(data) == start + 4 * count
    return struct.unpack_from(f"<{count}I", data, start)


def _named(label: str, payload: Mapping[str, Any]) -> Iterator[int]:
    """The ids a command is given to, when they are units or builders."""
    if label in ("Move", "Interact"):
        yield from payload["unit_ids"]
    elif label == "Order":
        yield from payload["object_ids"]
    elif label in UNIT_LISTS:
        yield from _listed(bytes(payload["data"]), UNIT_LISTS[label])


def _buildings(label: str, payload: Mapping[str, Any]) -> tuple[int, ...]:
    """The ids only a building takes."""
    if label in ("DeQueue", "Research"):
        return tuple(payload["building_ids"])
    if label == "Gatherpoint":
        return _listed(bytes(payload["data"]), 21)
    if label == "BackToWork":
        return struct.unpack("<I", bytes(payload["data"]))
    return ()


def _extra(label: str, payload: Mapping[str, Any]) -> tuple[int, ...]:
    """Ids of unknown kind: they widen a unit's interval and never make one."""
    if label == "Delete":
        return struct.unpack("<I", bytes(payload["data"]))
    if label == "Release":
        return _listed(bytes(payload["data"]), 21)
    return ()


def _truth(recording: str) -> Truth:
    actions = _actions(recording)
    buildings = {i for _, label, _, payload in actions for i in _buildings(label, payload)}
    units: Truth = {}
    for _, label, player, payload in actions:
        for object_id in _named(label, payload):
            if object_id not in buildings and object_id != NO_OBJECT:
                units.setdefault(player, {})[object_id] = (-1, -1)
    for clock, label, player, payload in actions:
        for object_id in (*_named(label, payload), *_extra(label, payload)):
            if object_id in units.get(player, {}):
                first, _ = units[player][object_id]
                units[player][object_id] = (clock if first < 0 else first, clock)
    return units


def _published(recording: str) -> Truth:
    return {
        slot: {u.object: (u.first_named_ms, u.last_named_ms) for u in record.units_seen}
        for slot, record in _seen(recording).items()
        if record.units_seen
    }


@pytest.mark.parametrize("recording", RECORDINGS)
def test_every_unit_interval_is_the_one_the_raw_commands_give(recording: str) -> None:
    truth, published = _truth(recording), _published(recording)
    pairs = [(slot, i) for slot in truth for i in truth[slot]]
    early = sum(
        1 for s, i in pairs if i in published.get(s, {}) and truth[s][i][0] < published[s][i][0]
    )
    late = sum(
        1 for s, i in pairs if i in published.get(s, {}) and truth[s][i][1] > published[s][i][1]
    )
    assert (early, late) == (0, 0), f"of {len(pairs)} units: {early} earlier, {late} later"
    assert published == truth


@pytest.mark.parametrize("recording", RECORDINGS)
def test_no_payload_ending_in_own_units_falls_outside_their_interval(recording: str) -> None:
    """Needs no layout: a raw payload whose last words are two or more of the player's own units
    names them."""
    published = _published(recording)
    outside = []
    for clock, label, player, payload in _actions(recording):
        data = bytes(payload.get("data", ()))
        own = published.get(player, {})
        run = []
        for end in range(len(data), 3, -4):
            (word,) = struct.unpack_from("<I", data, end - 4)
            if word not in own:
                break
            run.append(word)
        if len(run) >= 2:
            outside += [(label, clock, i) for i in run if not own[i][0] <= clock <= own[i][1]]
    assert not outside, f"{len(outside)} namings outside the interval, e.g. {outside[:3]}"


@pytest.mark.parametrize(
    ("slot", "object_id", "end", "clock"),
    [(1, 4213, 0, 1352), (1, 4215, 0, 1352), (2, 5358, 1, 842855)],
)
def test_the_reviewers_examples(slot: int, object_id: int, end: int, clock: int) -> None:
    assert _published("500546441")[slot][object_id][end] == clock


def test_a_repeated_research_is_an_order_from_its_building() -> None:
    buildings = {b.object: b for b in _seen("504695319")[4].producing_buildings_seen}
    assert buildings[19899].last_order_ms == 2574233


@pytest.mark.parametrize("recording", RECORDINGS)
def test_every_building_interval_is_the_one_the_orders_give(recording: str) -> None:
    truth: Truth = {}
    for clock, label, player, payload in _actions(recording):
        if label in ("DeQueue", "Research"):
            for object_id in payload["building_ids"]:
                first, _ = truth.setdefault(player, {}).get(object_id, (clock, clock))
                truth[player][object_id] = (first, clock)
    published = {
        slot: {
            b.object: (b.first_order_ms, b.last_order_ms) for b in record.producing_buildings_seen
        }
        for slot, record in _seen(recording).items()
        if record.producing_buildings_seen
    }
    assert published == truth
