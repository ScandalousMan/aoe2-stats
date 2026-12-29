"""The `stock-checkpoint` event: the game's own state checkpoints (008 T988, FR-045).

`contracts/canonical-events-amendment.md`, "`stock-checkpoint` reads the game's checkpoints". The
committed recordings are checked against the values feature 009 recorded and against its research
reader as an independent oracle; the refusals are checked on fabricated and on tampered bytes.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import logging
import struct
import sys
import zlib
from collections.abc import Iterable, Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any, cast

import pytest

from aoe2stats_core.replay.events import CanonicalEvent, EventKind
from aoe2stats_core.truth.tiers import Tier
from aoe2stats_knowledge import coverage as knowledge_coverage
from aoe2stats_reconstruction.orders import fold_orders
from aoe2stats_replay_engine import aoe2rec
from aoe2stats_replay_engine.aoe2rec import Aoe2RecExtractor, _parse_or_raise, _read_member_bytes
from aoe2stats_replay_engine.canonical import Accounting, canonical_events
from aoe2stats_replay_engine.silence import compute_group_silence_episodes

_ROOT = Path(__file__).resolve().parents[3]
_RECORDINGS = sorted((_ROOT / "tests/fixtures/replays").glob("AgeIIDE_Replay_*.zip"))
_MAX_RAW_BYTES = 50_000_000

# Feature 009's values: per player id, the first and last (world time, total) and the count.
_FEATURE_009: dict[str, dict[str, Any]] = {
    "AgeIIDE_Replay_500546441": {
        "count": 473,
        "first": {1: (8_684, 500), 2: (8_684, 508)},
        "last": {1: (3_206_734, 655), 2: (3_206_734, 1_420)},
    },
    "AgeIIDE_Replay_504695319": {
        "count": 226,
        "first": {1: (9_349, 450), 2: (9_349, 500), 3: (9_349, 450), 4: (9_349, 450)},
        "last": {
            1: (3_106_358, 2_742),
            2: (3_106_358, 4_772),
            3: (3_106_358, 4_090),
            4: (3_106_358, 8_695),
        },
    },
    "AgeIIDE_Replay_511523321": {
        "count": 344,
        "first": {1: (8_684, 550), 2: (8_684, 650)},
        "last": {1: (2_238_184, 1_980), 2: (2_238_184, 2_706)},
    },
}


def _oracle_module() -> Any:
    path = _ROOT / "scripts/research/009-native-simulation/checkpoints.py"
    spec = importlib.util.spec_from_file_location("research_checkpoints", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@dataclasses.dataclass(frozen=True)
class _Recording:
    raw: bytes
    parsed: Mapping[str, object]
    events: list[CanonicalEvent]
    accounting: Accounting


@cache
def _recording(path: Path) -> _Recording:
    _, raw = _read_member_bytes(path.read_bytes())
    parsed = _parse_or_raise(raw)
    accounting = Accounting()
    events = list(canonical_events(parsed, accounting, recording=raw))
    return _Recording(raw, parsed, events, accounting)


@pytest.fixture(params=_RECORDINGS, ids=lambda p: p.stem)
def path(request: pytest.FixtureRequest) -> Path:
    return cast(Path, request.param)


def _is_checkpoint(event: CanonicalEvent) -> bool:
    return event.kind.value == "stock-checkpoint"


def _checkpoints(events: Iterable[CanonicalEvent]) -> list[tuple[int, int, int]]:
    """(clock, participant, total) of the checkpoint events, in stream order."""
    return [
        (e.clock_ms, cast(int, e.participant), cast(Any, e.payload).total)
        for e in events
        if _is_checkpoint(e)
    ]


def _others(events: Iterable[CanonicalEvent]) -> list[CanonicalEvent]:
    return [e for e in events if not _is_checkpoint(e)]


@cache
def _oracle(path: Path) -> tuple[tuple[int, int, int], ...]:
    """(world time, player id, total) of every lane of every checkpoint, by the research reader."""
    reading = _oracle_module().read(path)
    return tuple(
        sorted(
            (c.world_time_ms, c.player_id, c.resource_sum)
            for series in reading.players.values()
            for c in series
        )
    )


# --- the vocabulary -----------------------------------------------------------------------------


def test_stock_checkpoint_is_a_decoded_kind_with_one_total() -> None:
    from aoe2stats_core.replay.events import KIND_TIER, StockCheckpointPayload

    kind = EventKind["STOCK_CHECKPOINT"]

    assert (kind.value, KIND_TIER[kind]) == ("stock-checkpoint", Tier.DECODED)
    assert [f.name for f in dataclasses.fields(StockCheckpointPayload)] == ["total"]
    with pytest.raises(ValueError, match="participant"):
        CanonicalEvent(clock_ms=0, kind=kind, payload=StockCheckpointPayload(total=1))


# --- the committed recordings -------------------------------------------------------------------


def test_the_decoder_reads_the_values_feature_009_recorded(path: Path) -> None:
    from aoe2stats_replay_engine.checkpoints import CheckpointReader

    recording = _recording(path)
    expected = _FEATURE_009[path.stem]
    reader = CheckpointReader(recording.raw, expected["first"])
    clock = 0
    series: dict[int, list[tuple[int, int]]] = {}
    for operation in cast(Sequence[Mapping[str, Any]], recording.parsed["operations"]):
        if "Sync" in operation:
            clock += operation["Sync"]["time_increment"]
            for participant, total in reader.at_sync(clock, lambda _: False):
                series.setdefault(participant, []).append((clock, total))

    assert reader.stopped_at_ms is None
    assert {p: len(s) for p, s in series.items()} == dict.fromkeys(
        expected["first"], expected["count"]
    )
    assert {p: s[0] for p, s in series.items()} == expected["first"]
    assert {p: s[-1] for p, s in series.items()} == expected["last"]


def test_the_stream_holds_every_checkpoint_of_the_oracle_up_to_each_resignation(
    path: Path,
) -> None:
    recording = _recording(path)
    resigned = {
        e.participant: e.clock_ms
        for e in recording.events
        if e.kind is EventKind.PARTICIPANT_RESIGNED
    }

    expected = [
        (time, player, total)
        for time, player, total in _oracle(path)
        if time <= resigned.get(player, time)
    ]

    assert _checkpoints(recording.events) == expected
    assert recording.accounting.checkpoints_stopped_at_ms is None


def test_the_clock_of_the_stream_never_goes_back(path: Path) -> None:
    clocks = [e.clock_ms for e in _recording(path).events]

    assert clocks == sorted(clocks)


def test_every_other_event_and_count_is_the_same_without_the_recording(path: Path) -> None:
    recording = _recording(path)
    accounting = Accounting()

    without = list(canonical_events(recording.parsed, accounting))

    assert _checkpoints(without) == []
    assert without == [
        e for e in _others(recording.events) if e.kind is not EventKind.STARTING_ATTRIBUTES
    ]
    assert accounting == recording.accounting
    assert accounting.checkpoints_stopped_at_ms is None


def _block_offset(path: Path, raw: bytes, index: int) -> tuple[int, int]:
    """(byte offset, world time) of the `index`-th checkpoint block of a recording."""
    oracle = _oracle_module()
    seen = 0
    for kind, _clock, payload in oracle.operations(raw):
        if kind != "checkpoint":
            continue
        if seen == index:
            words = payload[0]
            block = struct.pack(f"<{len(words)}I", *words)
            offset = raw.index(block)
            assert raw.find(block, offset + 1) < 0
            return offset, words[-1]
        seen += 1
    raise AssertionError(f"{path.stem} holds no checkpoint {index}")


@pytest.mark.parametrize("damage", ["truncated", "player-id"])
def test_a_damaged_block_in_the_middle_stops_the_checkpoints_and_nothing_else(
    path: Path, damage: str
) -> None:
    recording = _recording(path)
    offset, world_time = _block_offset(path, recording.raw, _FEATURE_009[path.stem]["count"] // 2)
    if damage == "truncated":
        raw = recording.raw[: offset + 100]
    else:
        # Word 8 of the first lane.
        raw = recording.raw[: offset + 32] + struct.pack("<I", 7) + recording.raw[offset + 36 :]
    accounting = Accounting()

    events = list(canonical_events(recording.parsed, accounting, recording=raw))

    assert _checkpoints(events) == [c for c in _checkpoints(recording.events) if c[0] < world_time]
    assert _checkpoints(events) != []
    assert _others(events) == _others(recording.events)
    assert accounting.checkpoints_stopped_at_ms == world_time
    assert accounting == recording.accounting


# --- the consumers of the stream ----------------------------------------------------------------


def test_silence_coverage_and_orders_ignore_the_checkpoints(path: Path) -> None:
    events = _recording(path).events
    without = _others(events)
    assert len(without) < len(events)

    assert compute_group_silence_episodes(events) == compute_group_silence_episodes(without)
    assert knowledge_coverage.coverage(events) == knowledge_coverage.coverage(without)

    with_orders, without_orders = fold_orders(events), fold_orders(without)
    assert [dataclasses.replace(o, source_event=0) for o in with_orders] == [
        dataclasses.replace(o, source_event=0) for o in without_orders
    ]
    assert [events[o.source_event] for o in with_orders] == [
        without[o.source_event] for o in without_orders
    ]


def test_the_timeline_ignores_the_checkpoints(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    recording = _recording(path)
    extractor = Aoe2RecExtractor(max_raw_bytes=_MAX_RAW_BYTES)
    published = extractor.extract(path.read_bytes())

    def with_checkpoints(parsed: Any, accounting: Any = None) -> Any:
        return canonical_events(parsed, accounting, recording=recording.raw)

    monkeypatch.setattr(aoe2rec, "canonical_events", with_checkpoints)

    assert extractor.extract(path.read_bytes()) == published


# --- fabricated recordings ----------------------------------------------------------------------

_LANES, _WORDS = 8, 11


def _lane(player: int, total: int) -> list[int]:
    return [0, total, 0, 0, 0, 0, 0, 0, player, 0, 0]


def _block(world_time: int, lanes: Mapping[int, list[int]]) -> bytes:
    words: list[int] = []
    for index in range(_LANES):
        words += lanes.get(index, [0] * _WORDS)
    return struct.pack(f"<{len(words) + 1}I", *words, world_time)


def _op_sync(dt: int, block: bytes | None = None) -> bytes:
    return struct.pack("<II", 2, dt) + (b"" if block is None else b"\0\0\0\0" + block)


_OP_PREGAME = struct.pack("<8I", 5, 500, 0, 0, 0, 0, 0, 0)
_OP_ACTION = struct.pack("<II", 1, 3) + b"abc" + struct.pack("<I", 0)
_OP_VIEW = struct.pack("<I", 3) + bytes(12)
_OP_CHAT = struct.pack("<III", 4, 0, 5) + b"SECRE"
_OP_END = struct.pack("<I", 6)


def _raw(*operations: bytes) -> bytes:
    deflater = zlib.compressobj(wbits=-15)
    header = deflater.compress(b"SECRET-HEADER") + deflater.flush()
    return struct.pack("<II", 8 + len(header), 0) + header + b"".join(operations)


def _sync(dt: int = 100) -> dict[str, object]:
    return {"Sync": {"time_increment": dt}}


def _resign(player: int) -> dict[str, object]:
    return {
        "Action": {
            "action_length": 4,
            "world_time": 0,
            "action_data": {"Resign": {"player_id": player}},
        }
    }


def _parsed(*operations: dict[str, object], players: tuple[int, ...] = (1, 2)) -> dict[str, object]:
    return {
        "zheader": {
            "build": 1,
            "game_settings": {
                "resolved_map_id": 1,
                "starting_resources_id": 0,
                "starting_age_id": 0,
                "map_size": 1,
                "population_limit": 200,
                "players": [
                    {"player_number": n, "civ_id": 1, "resolved_team_id": n + 1} for n in players
                ],
            },
        },
        "operations": list(operations),
    }


_BOTH = {0: _lane(1, 500), 1: _lane(2, 650)}


def _run(raw: bytes, parsed: dict[str, object]) -> tuple[list[CanonicalEvent], int | None]:
    accounting = Accounting()
    events = list(canonical_events(parsed, accounting, recording=raw))
    return events, accounting.checkpoints_stopped_at_ms


def _three_syncs(second: bytes, *, players: tuple[int, ...] = (1, 2)) -> tuple[bytes, Any]:
    """A good checkpoint, then `second` as the second sync's operation, then a good one."""
    raw = _raw(
        _OP_PREGAME,
        _op_sync(100, _block(100, _BOTH)),
        second,
        _op_sync(100, _block(300, _BOTH)),
        _OP_END,
    )
    return raw, _parsed(_sync(), _sync(), _sync(), players=players)


def test_the_blocks_are_read_past_every_other_operation() -> None:
    raw = _raw(
        _OP_PREGAME,
        _OP_ACTION,
        _op_sync(100),
        _OP_VIEW,
        _OP_CHAT,
        _op_sync(100, _block(200, _BOTH)),
        _OP_END,
    )

    events, stopped = _run(raw, _parsed(_sync(), _sync()))

    assert _checkpoints(events) == [(200, 1, 500), (200, 2, 650)]
    assert stopped is None


def test_a_checkpoint_comes_right_after_its_sync_in_slot_order() -> None:
    raw = _raw(_OP_PREGAME, _op_sync(100, _block(100, _BOTH)), _OP_ACTION, _OP_END)

    events, _ = _run(raw, _parsed(_sync(), _resign(1), players=(2, 1)))

    assert [(e.kind.value, e.participant, e.clock_ms) for e in events[1:]] == [
        ("stock-checkpoint", 1, 100),
        ("stock-checkpoint", 2, 100),
        ("participant-resigned", 1, 100),
    ]


def test_a_recording_with_no_checkpoint_is_not_a_failure() -> None:
    raw = _raw(_OP_PREGAME, _op_sync(100), _OP_END)

    events, stopped = _run(raw, _parsed(_sync()))

    assert (_checkpoints(events), stopped) == ([], None)


def test_without_the_recording_there_is_no_checkpoint() -> None:
    accounting = Accounting()

    events = list(canonical_events(_parsed(_sync()), accounting))

    assert (_checkpoints(events), accounting.checkpoints_stopped_at_ms) == ([], None)


_MISFITS = {
    "a player id that is not the lane's": _op_sync(100, _block(200, {**_BOTH, 1: _lane(3, 1)})),
    "a written reserved word": _op_sync(
        100, _block(200, {**_BOTH, 1: [0, 1, 0, 0, 0, 9, 0, 0, 2, 0, 0]})
    ),
    "a world time off the clock": _op_sync(100, _block(201, _BOTH)),
    "a seated participant with an empty lane": _op_sync(100, _block(200, {0: _lane(1, 500)})),
    "an unseated lane with a wrong player id": _op_sync(
        100, _block(200, {**_BOTH, 5: _lane(1, 1)})
    ),
    "an unknown operation": struct.pack("<I", 99) + _op_sync(100),
}


@pytest.mark.parametrize("misfit", sorted(_MISFITS))
def test_nothing_is_read_from_the_first_misfit_on(misfit: str) -> None:
    raw, parsed = _three_syncs(_MISFITS[misfit])

    events, stopped = _run(raw, parsed)

    assert _checkpoints(events) == [(100, 1, 500), (100, 2, 650)]
    assert stopped == 200


@pytest.mark.parametrize(
    "cut",
    [
        _op_sync(100, _block(200, _BOTH))[:-1],
        _op_sync(100, _block(200, _BOTH))[:14],
        _op_sync(100)[:6],
        struct.pack("<I", 1),
        b"",
    ],
    ids=["block", "marker", "sync", "command", "end"],
)
def test_a_truncated_recording_stops_the_checkpoints(cut: bytes) -> None:
    raw = _raw(_OP_PREGAME, _op_sync(100, _block(100, _BOTH)), cut)

    events, stopped = _run(raw, _parsed(_sync(), _sync()))

    assert _checkpoints(events) == [(100, 1, 500), (100, 2, 650)]
    assert stopped == 200


@pytest.mark.parametrize("raw", [b"", b"\x01\x02\x03", struct.pack("<II", 10**9, 0)])
def test_bytes_that_hold_no_operations_stop_at_the_first_sync(raw: bytes) -> None:
    events, stopped = _run(raw, _parsed(_sync()))

    assert (_checkpoints(events), stopped) == ([], 100)


def test_nothing_is_read_for_a_participant_who_has_resigned() -> None:
    raw = _raw(
        _OP_PREGAME,
        _op_sync(100, _block(100, _BOTH)),
        _OP_ACTION,
        _op_sync(100, _block(200, _BOTH)),
        # A resigned participant's empty lane is no misfit: nothing was to be read from it.
        _op_sync(100, _block(300, {1: _lane(2, 650)})),
        _OP_END,
    )

    events, stopped = _run(raw, _parsed(_sync(), _resign(1), _sync(), _sync()))

    assert _checkpoints(events) == [(100, 1, 500), (100, 2, 650), (200, 2, 650), (300, 2, 650)]
    assert stopped is None


def test_an_unseated_lane_yields_nothing_and_is_no_misfit() -> None:
    raw = _raw(_OP_PREGAME, _op_sync(100, _block(100, _BOTH)), _OP_END)

    events, stopped = _run(raw, _parsed(_sync(), players=(2,)))

    assert _checkpoints(events) == [(100, 2, 650)]
    assert stopped is None


def test_a_misfit_is_silent(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    with caplog.at_level(logging.DEBUG):
        for misfit in _MISFITS.values():
            _run(*_three_syncs(misfit))
        _run(_raw(_OP_PREGAME, _OP_CHAT[:-1]), _parsed(_sync()))

    assert caplog.records == []
    assert capsys.readouterr() == ("", "")
