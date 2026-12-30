"""A recording that lacks one age announcement (008 FR-042): the adapter and engine 1 together.

The clocks are the recording's word and the ages are read from the clicks, so the stream goes
through the real adapter, from synthetic operations.
"""

from __future__ import annotations

import dataclasses
import json
import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from aoe2stats_analyzer.extract import build_document
from aoe2stats_core.replay.events import StreamReport
from aoe2stats_knowledge import query, trees
from aoe2stats_reconstruction.engine1 import Engine1, engine1
from aoe2stats_replay_engine.aoe2rec import Aoe2RecExtractor
from aoe2stats_replay_engine.canonical import Accounting, canonical_events

_RECORDING = (
    Path(__file__).resolve().parents[3] / "tests/fixtures/replays/AgeIIDE_Replay_500546441.zip"
)
_FRANKS, _AXE, _FEUDAL, _CASTLE, _IMPERIAL = 2, 202, 101, 102, 103


def _at(*timed: tuple[int, dict[str, Any]]) -> tuple[Engine1, Accounting]:
    """Engine 1 over the adapter's events for two Franks, each operation at its clock."""
    operations: list[dict[str, Any]] = []
    clock = 0
    for at, operation in timed:
        operations.append({"Sync": {"time_increment": at - clock, "next": 0, "checksum": None}})
        operations.append(operation)
        clock = at
    players = [{"player_number": n, "civ_id": _FRANKS, "resolved_team_id": n + 1} for n in (1, 2)]
    settings = {
        "resolved_map_id": 9,
        "starting_resources_id": 0,
        "starting_age_id": 2,
        "population_limit": 200,
        "map_size": 120,
        "players": players,
    }
    accounting = Accounting()
    parsed = {"zheader": {"build": 188329, "game_settings": settings}, "operations": operations}
    return engine1(list(canonical_events(parsed, accounting))), accounting


def _research(player: int, technology: int) -> dict[str, Any]:
    payload = {
        "player_id": player,
        "action_length": 0,
        "building_id": 600 + player,
        "technology_type": technology,
    }
    return {"Action": {"length": 0, "world_time": 0, "action_data": {"Research": payload}}}


def _announce(player: int) -> dict[str, Any]:
    body = {
        "player": player,
        "channel": 0,
        "message": "m",
        "messageAGP": f"@#{player}<player_id,{player},0>",
    }
    return {"Chat": {"padding": (255, 255, 255, 255), "text": json.dumps(body)}}


def _proven(result: Engine1, player: int) -> set[tuple[str, int, int]]:
    return {(s.state, s.entity, s.value) for s in result.proven if s.participant == player}


# Player 1's Feudal announcement is missing.
_MISSING = (
    (480_000, _research(1, _FEUDAL)),
    (600_000, _research(2, _FEUDAL)),
    (730_000, _research(1, _AXE)),
    (860_000, _announce(2)),
    (861_000, _research(2, _AXE)),
    (1_101_000, _research(1, _CASTLE)),
    (1_261_000, _announce(1)),
)


def test_a_missing_announcement_makes_no_false_age_and_contradicts_nothing() -> None:
    result, accounting = _at(*_MISSING)

    assert result.ages_reached == {2: {"2": 860_000}}
    assert result.contradicted == ()
    assert accounting.unlabelled_ages == 1
    assert ("age", 2, 730_000) in _proven(result, 1)
    assert ("age", 2, 861_000) in _proven(result, 2)
    assert ("building", 562, 861_000) in _proven(result, 2)


def test_nothing_more_is_labelled_after_an_unlabelled_announcement() -> None:
    result, accounting = _at(
        *_MISSING, (1_500_000, _research(1, _IMPERIAL)), (1_700_000, _announce(1))
    )

    assert result.ages_reached == {2: {"2": 860_000}}
    assert result.contradicted == ()
    assert accounting.unlabelled_ages == 2


def test_each_announcement_of_a_whole_sequence_keeps_its_label() -> None:
    result, accounting = _at(
        (480_000, _research(1, _FEUDAL)),
        (600_000, _research(2, _FEUDAL)),
        (610_000, _announce(1)),
        (730_000, _research(1, _AXE)),
        (860_000, _announce(2)),
        (861_000, _research(2, _AXE)),
        (1_101_000, _research(1, _CASTLE)),
        (1_261_000, _announce(1)),
        (1_500_000, _research(1, _IMPERIAL)),
        (1_700_000, _announce(1)),
    )

    assert result.ages_reached == {
        1: {"2": 610_000, "3": 1_261_000, "4": 1_700_000},
        2: {"2": 860_000},
    }
    assert result.contradicted == ()
    assert accounting.unlabelled_ages == 0
    assert ("age", 2, 861_000) in _proven(result, 2)


def test_a_wrong_row_is_still_withdrawn_when_the_labels_are_sound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stated, tree = query.age_requirement, trees.reading

    def age(entity: query.EntityRef, **asked: Any) -> Any:
        answer = stated(entity, **asked)
        if (entity.kind, entity.id) == ("technology", str(_AXE)):
            return dataclasses.replace(answer, value=3)
        return answer

    def reading(entity: query.EntityRef, **asked: Any) -> Any:
        answer = tree(entity, **asked)
        if (entity.kind, entity.id) == ("technology", str(_AXE)):
            return dataclasses.replace(answer, age=3)
        return answer

    monkeypatch.setattr(query, "age_requirement", age)
    monkeypatch.setattr(trees, "reading", reading)

    result, _ = _at(
        (480_000, _research(1, _FEUDAL)),
        (610_000, _announce(1)),
        (730_000, _research(1, _AXE)),
        (1_101_000, _research(1, _CASTLE)),
        (1_261_000, _announce(1)),
    )

    assert [(c.entity, c.claimed_age, c.announced_age) for c in result.contradicted] == [
        (_AXE, 3, 3)
    ]
    assert ("building", 562, 730_000) not in _proven(result, 1)


class _Unread:
    """The real adapter, reporting announcements it could not label."""

    def __init__(self, count: int) -> None:
        self._real = Aoe2RecExtractor(max_raw_bytes=25_165_824)
        self._count = count

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def events(self, zip_bytes: bytes, report: StreamReport | None = None) -> Iterator[Any]:
        yield from self._real.events(zip_bytes, report)
        assert report is not None
        report.unlabelled_ages = self._count


@pytest.mark.parametrize("count", [0, 2])
def test_unread_announcements_are_warned_of_once_and_stay_out_of_the_document(
    count: int, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Migrations run by other tests disable existing loggers, which would empty `caplog`.
    monkeypatch.setattr(logging.getLogger("aoe2stats_analyzer"), "disabled", False)

    with caplog.at_level(logging.WARNING, logger="aoe2stats_analyzer"):
        document = build_document(
            _Unread(count),
            _RECORDING.read_bytes(),
            game_id=500546441,
            object_key="retained-recordings/500546441/196240.zip",
            zip_sha256="ab" * 32,
            extracted_at=datetime(2026, 12, 30, 12, 0, tzinfo=UTC),
        )

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    expected = ["age announcements left unread: build 180059, count 2"]
    assert warnings == (expected if count else [])
    assert not [key for key in document if "unlabelled" in key or "unread" in key]
