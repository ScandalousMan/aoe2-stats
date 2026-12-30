"""T960: what the committed recordings' commands carry (`docs/data-sources.md` §2).

Each test is the evidence for a sentence of that section. The recordings are named, not globbed: the
numbers are a measurement of these three, and a recording committed later does not change them. The
canonical goldens are read as JSON; `packages/replay-engine/tests/test_canonical_golden.py` is what
ties each golden to its recording. The upgrade facts of the same section are asserted by
`packages/knowledge/tests/test_orders_name_base_unit.py`, which has the upgrade relation.
"""

from __future__ import annotations

import json
from collections import Counter
from functools import cache
from pathlib import Path
from typing import Any

import pytest

_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "replays"
RECORDINGS = ("500546441", "504695319", "511523321")
AGE_UP_TECHNOLOGIES = {101, 102, 103}


@cache
def _events(recording: str) -> list[dict[str, Any]]:
    path = _FIXTURES / f"AgeIIDE_Replay_{recording}.canonical.json"
    return json.loads(path.read_text(encoding="utf-8"))["events"]


def _payloads(recording: str, kind: str) -> list[dict[str, Any]]:
    return [e["payload"] for e in _events(recording) if e["kind"] == kind]


def test_the_recordings_are_of_the_stated_builds() -> None:
    builds = {r: _payloads(r, "match-started")[0]["build"] for r in RECORDINGS}
    assert builds == {"500546441": 180059, "504695319": 180059, "511523321": 185872}


@pytest.mark.parametrize(
    ("recording", "queues", "one_building", "several"),
    [("500546441", 899, 173, 726), ("504695319", 810, 545, 265), ("511523321", 410, 187, 223)],
)
def test_queue_commands_name_one_to_seven_buildings(
    recording: str, queues: int, one_building: int, several: int
) -> None:
    orders = _payloads(recording, "unit-queued")
    named = [len(order["building_objects"]) for order in orders]
    assert len(orders) == queues
    assert sum(n == 1 for n in named) == one_building
    assert sum(2 <= n <= 7 for n in named) == several
    assert all(o["building_object"] == o["building_objects"][0] for o in orders)


def test_a_technology_is_commanded_at_most_twice_and_repeats_are_kept() -> None:
    gaps: dict[tuple[str, int, int], int] = {}
    for recording in RECORDINGS:
        clocks: dict[tuple[int, int], list[int]] = {}
        for event in _events(recording):
            if event["kind"] in ("research-queued", "research-repeated"):
                key = (event["participant"], event["payload"]["technology_id"])
                clocks.setdefault(key, []).append(event["clock_ms"])
        assert max(len(c) for c in clocks.values()) == 2
        gaps |= {(recording, *key): c[1] - c[0] for key, c in clocks.items() if len(c) == 2}

    assert len(gaps) == 32
    assert sum(gap < 1_000 for gap in gaps.values()) == 25
    assert sum(gap > 1_000 for gap in gaps.values()) == 7
    assert sum(key[2] in AGE_UP_TECHNOLOGIES for key in gaps) == 5
    assert max(gaps, key=gaps.__getitem__) == ("500546441", 1, 213)
    widest = [
        round(e["clock_ms"] / 1_000)
        for e in _events("500546441")
        if e["participant"] == 1 and (e["payload"] or {}).get("technology_id") == 213
    ]
    assert widest == [864, 1590]


@pytest.mark.parametrize(
    ("recording", "moves", "empty_moves", "interacts", "empty_interacts"),
    [
        ("500546441", 5272, 3032, 1135, 510),
        ("504695319", 2827, 1985, 1096, 432),
        ("511523321", 2038, 932, 661, 199),
    ],
)
def test_move_and_interact_commands_often_carry_no_object_id(
    recording: str, moves: int, empty_moves: int, interacts: int, empty_interacts: int
) -> None:
    commands = _payloads(recording, "units-commanded")
    for command_class, total, empty in (
        ("move", moves, empty_moves),
        ("interact", interacts, empty_interacts),
    ):
        lists = [c["unit_objects"] for c in commands if c["command_class"] == command_class]
        assert (len(lists), sum(not ids for ids in lists)) == (total, empty)


def test_which_command_classes_carry_ids_in_unit_objects() -> None:
    carries: dict[str, set[bool]] = {}
    for recording in RECORDINGS:
        for command in _payloads(recording, "units-commanded"):
            carries.setdefault(command["command_class"], set()).add(bool(command["unit_objects"]))
    sometimes = {name for name, seen in carries.items() if seen == {True, False}}
    always = {name for name, seen in carries.items() if seen == {True}}

    assert sometimes == {"move", "interact"}
    assert {"order", "formation", "stance", "patrol", "stop"} <= always


@pytest.mark.parametrize(
    ("recording", "with_ids", "several"),
    [("500546441", 3109, 2013), ("504695319", 1556, 910), ("511523321", 1708, 885)],
)
def test_move_interact_and_order_ids_often_name_several_objects(
    recording: str, with_ids: int, several: int
) -> None:
    sizes = [
        len(c["unit_objects"])
        for c in _payloads(recording, "units-commanded")
        if c["command_class"] in ("move", "interact", "order") and c["unit_objects"]
    ]
    assert (len(sizes), sum(n > 1 for n in sizes)) == (with_ids, several)


@pytest.mark.parametrize("recording", RECORDINGS)
def test_an_interact_or_order_list_can_name_only_producing_buildings(recording: str) -> None:
    producing = {
        obj
        for kind in ("unit-queued", "research-queued", "research-repeated")
        for order in _payloads(recording, kind)
        for obj in order["building_objects"]
    }
    commands = _payloads(recording, "units-commanded")
    for command_class in ("interact", "order"):
        assert any(
            c["unit_objects"] and set(c["unit_objects"]) <= producing
            for c in commands
            if c["command_class"] == command_class
        )


@pytest.mark.parametrize(
    ("command_class", "field"),
    [
        ("gatherpoint", "building_objects"),
        ("back-to-work", "building_objects"),
        ("release", "container_objects"),
    ],
)
def test_every_building_or_container_command_names_an_object(
    command_class: str, field: str
) -> None:
    for recording in RECORDINGS:
        lists = [
            c[field]
            for c in _payloads(recording, "units-commanded")
            if c["command_class"] == command_class
        ]
        assert lists
        assert all(lists)


def test_the_recordings_hold_no_unit_cancellation_event() -> None:
    assert [r for r in RECORDINGS if _payloads(r, "unit-unqueued")] == []


def _objects_named(event: dict[str, Any]) -> set[int]:
    """Every object id an event carries, a deletion's own excepted."""
    payload = event["payload"] or {}
    named: set[int] = set()
    for key in ("unit_objects", "building_objects", "container_objects", "builder_objects"):
        named.update(payload.get(key, ()))
    if isinstance(payload.get("target"), int):
        named.add(payload["target"])
    if "building_object" in payload:
        named.add(payload["building_object"])
    return named


def test_most_deletions_name_an_object_no_earlier_command_names() -> None:
    tally: Counter[str] = Counter()
    for recording in RECORDINGS:
        named: set[int] = set()
        interacted: set[tuple[int, int]] = set()
        commanded_or_producing: set[int] = set()
        for event in _events(recording):
            payload = event["payload"] or {}
            who = event["participant"]
            if event["kind"] == "object-deleted":
                target = payload["object_id"]
                tally["total"] += 1
                if target not in named:
                    tally["unnamed"] += 1
                elif (who, target) in interacted:
                    tally["interacted"] += 1
                elif target in commanded_or_producing:
                    tally["commanded or producing"] += 1
                continue
            named |= _objects_named(event)
            commanded_or_producing.update(payload.get("unit_objects", ()))
            if event["kind"] in ("unit-queued", "research-queued", "research-repeated"):
                commanded_or_producing.update(payload["building_objects"])
            if payload.get("command_class") == "interact" and isinstance(payload["target"], int):
                interacted.add((who, payload["target"]))

    assert tally == {"total": 82, "unnamed": 60, "interacted": 20, "commanded or producing": 2}
