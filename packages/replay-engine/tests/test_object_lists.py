"""One hand-built payload per decoded layout, and every way a payload can fail to fit (008)."""

from __future__ import annotations

import random
import struct

import pytest

from aoe2stats_core.replay.events import (
    BuildingPlacedPayload,
    EventKind,
    UndecodedPayload,
    UnitsCommandedPayload,
)
from aoe2stats_replay_engine.canonical import canonical_events
from aoe2stats_replay_engine.object_lists import object_list, raw_payload

IDS = (4213, 4215)

# label -> (struct format of the count, offset of the ids)
LAYOUTS = {
    "Formation": ("<I", 8),
    "Stance": ("<I", 8),
    "Stop": ("<I", 4),
    "Autoscout": ("<I", 4),
    "Unknown44": ("<I", 4),
    "Follow": ("<I", 8),
    "Repair": ("<I", 12),
    "AttackGround": ("<I", 16),
    "Wall": ("<I", 24),
    "Patrol": ("<I", 88),
    "DeAttackMove": ("<I", 88),
    "Release": ("<I", 21),
    "Build": ("<h", 28),
    "Gatherpoint": ("<h", 21),
}


def _payload(label: str, ids: tuple[int, ...], count: int | None = None) -> bytes:
    fmt, ids_at = LAYOUTS[label]
    head = struct.pack(fmt, len(ids) if count is None else count)
    return head.ljust(ids_at, b"\x00") + struct.pack(f"<{len(ids)}I", *ids)


@pytest.mark.parametrize("label", LAYOUTS)
def test_the_listed_ids_are_read(label: str) -> None:
    assert object_list(label, _payload(label, IDS)) == IDS


@pytest.mark.parametrize("label", LAYOUTS)
def test_a_truncated_or_overlong_payload_names_none(label: str) -> None:
    whole = _payload(label, IDS)
    for size in range(len(whole)):
        assert object_list(label, whole[:size]) == ()
    assert object_list(label, whole + b"\x00") == ()


@pytest.mark.parametrize("label", LAYOUTS)
def test_a_count_that_disagrees_with_the_length_names_none(label: str) -> None:
    for count in (0, 1, 3, 32767) + (() if LAYOUTS[label][0] == "<h" else (0xFFFFFFFF,)):
        assert object_list(label, _payload(label, IDS, count)) == ()
    if LAYOUTS[label][0] == "<h":
        assert object_list(label, _payload(label, IDS, -1)) == ()


def test_the_sentinel_id_names_no_object() -> None:
    assert object_list("Release", _payload("Release", (0xFFFFFFFF,))) == ()


def test_back_to_work_is_one_id_and_only_that() -> None:
    assert object_list("BackToWork", struct.pack("<I", 4191)) == (4191,)
    for data in (b"", b"\x01\x00\x00", bytes(5), bytes(8)):
        assert object_list("BackToWork", data) == ()


@pytest.mark.parametrize("label", ["Transform", "TownBell", "ToggleGate", "Unknown45", "nothing"])
def test_a_kind_with_no_layout_names_none(label: str) -> None:
    assert object_list(label, struct.pack("<II", 1, 4213)) == ()


def test_random_bytes_never_raise_and_never_read_past_the_payload() -> None:
    rng = random.Random(8)
    labels = [*LAYOUTS, "BackToWork", "Transform"]
    for _ in range(20_000):
        data = rng.randbytes(rng.randrange(0, 140))
        if len(data) >= 4 and rng.random() < 0.5:
            data = struct.pack("<I", rng.randrange(0, 8)) + data[4:]
        ids = object_list(rng.choice(labels), data)
        assert len(ids) * 4 <= len(data)


def test_data_that_is_not_bytes_is_no_data() -> None:
    for data in (None, 7, "text", [256], [-1], ["a"]):
        assert raw_payload({"data": data}) == b""
    assert raw_payload({}) == b""


def _events(label: str, data: bytes) -> list[object]:
    parsed = {
        "zheader": {
            "build": 1,
            "game_settings": {
                "resolved_map_id": 9,
                "starting_resources_id": 0,
                "starting_age_id": 0,
                "map_size": 0,
                "population_limit": 200,
                "players": [{"player_number": 1, "civ_id": 1, "resolved_team_id": 1}],
            },
        },
        "operations": [
            {
                "Action": {
                    "action_data": {
                        label: {"player_id": 1, "action_length": len(data), "data": list(data)}
                    }
                }
            }
        ],
    }
    return list(canonical_events(parsed))[1:]


@pytest.mark.parametrize(
    ("label", "field"),
    [
        ("Formation", "unit_objects"),
        ("Gatherpoint", "building_objects"),
        ("Release", "container_objects"),
    ],
)
def test_each_kind_of_object_has_its_own_field(label: str, field: str) -> None:
    (event,) = _events(label, _payload(label, IDS))
    payload = event.payload  # type: ignore[attr-defined]
    assert isinstance(payload, UnitsCommandedPayload)
    named = {
        name: getattr(payload, name)
        for name in ("unit_objects", "building_objects", "container_objects")
    }
    assert named == {
        "unit_objects": (),
        "building_objects": (),
        "container_objects": (),
        field: IDS,
    }


@pytest.mark.parametrize("label", ["Formation", "Gatherpoint", "Release", "Stop"])
def test_an_unreadable_list_stays_an_empty_command(label: str) -> None:
    (event,) = _events(label, b"\x07")
    payload = event.payload  # type: ignore[attr-defined]
    assert isinstance(payload, UnitsCommandedPayload)
    assert (payload.unit_objects, payload.building_objects, payload.container_objects) == (
        (),
        (),
        (),
    )


def test_a_build_names_its_builders_and_a_short_one_is_undecoded() -> None:
    (event,) = _events("Build", _payload("Build", IDS))
    assert isinstance(event.payload, BuildingPlacedPayload)  # type: ignore[attr-defined]
    assert event.payload.builder_objects == IDS  # type: ignore[attr-defined]
    for size in (0, 1, 12, 15):
        (event,) = _events("Build", bytes(size))
        assert event.kind is EventKind.UNDECODED  # type: ignore[attr-defined]
        assert isinstance(event.payload, UndecodedPayload)  # type: ignore[attr-defined]
    (event,) = _events("Build", _payload("Build", IDS)[:-1])
    assert event.payload.builder_objects == ()  # type: ignore[attr-defined]
