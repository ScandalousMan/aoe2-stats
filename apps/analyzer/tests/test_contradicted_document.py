"""A contradicted knowledge row in the published document (008 T998).

Built by the real adapter from a committed recording, with one order injected into its stream and a
wrong age planted in what the knowledge base answers.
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

from aoe2stats_analyzer.canonical import canonical_bytes
from aoe2stats_analyzer.extract import build_document, validate_document
from aoe2stats_core.replay.events import (
    CanonicalEvent,
    EventKind,
    StreamReport,
    UnitQueuedPayload,
)
from aoe2stats_knowledge import query, trees
from aoe2stats_reconstruction.invariants import InvariantBreach
from aoe2stats_replay_engine.aoe2rec import Aoe2RecExtractor

_RECORDING = (
    Path(__file__).resolve().parents[3] / "tests/fixtures/replays/AgeIIDE_Replay_500546441.zip"
)
_PROVEN = "reconstruction.proven_state"
# The Militia, a first-age unit nobody has queued that early, stated here as needing a later age.
_ENTITY = 74
_CLOCK = 20_000


class _Injecting:
    """The real adapter, with one unit order by participant 1 added to its stream."""

    def __init__(self) -> None:
        self._real = Aoe2RecExtractor(max_raw_bytes=25_165_824)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def events(self, zip_bytes: bytes, report: StreamReport | None = None) -> Iterator[Any]:
        injected = CanonicalEvent(
            _CLOCK, EventKind.UNIT_QUEUED, 1, UnitQueuedPayload(_ENTITY, 0, 1, 1, (1,))
        )
        for event in self._real.events(zip_bytes, report):
            yield event
            if event.kind is EventKind.MATCH_STARTED:
                yield injected


def _plant(monkeypatch: pytest.MonkeyPatch) -> None:
    stated, tree = query.age_requirement, trees.reading

    def age(entity: query.EntityRef, **asked: Any) -> Any:
        answer = stated(entity, **asked)
        if (entity.kind, entity.id) == ("unit", str(_ENTITY)) and isinstance(answer, query.Answer):
            return dataclasses.replace(answer, value=3)
        return answer

    def reading(entity: query.EntityRef, **asked: Any) -> Any:
        answer = tree(entity, **asked)
        if (entity.kind, entity.id) == ("unit", str(_ENTITY)) and isinstance(
            answer, trees.TreeReading
        ):
            return dataclasses.replace(answer, age=3)
        return answer

    monkeypatch.setattr(query, "age_requirement", age)
    monkeypatch.setattr(trees, "reading", reading)


def _build() -> dict[str, Any]:
    return build_document(
        _Injecting(),
        _RECORDING.read_bytes(),
        game_id=500546441,
        object_key="retained-recordings/500546441/196240.zip",
        zip_sha256="ab" * 32,
        extracted_at=datetime(2026, 12, 28, 12, 0, tzinfo=UTC),
    )


def test_the_match_is_published_without_the_false_proof_and_says_why(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _plant(monkeypatch)
    # Migrations run by other tests disable existing loggers, which would empty `caplog`.
    monkeypatch.setattr(logging.getLogger("aoe2stats_analyzer"), "disabled", False)

    with caplog.at_level(logging.WARNING, logger="aoe2stats_analyzer"):
        document = _build()

    validate_document(document)
    (entry,) = document["contradicted_knowledge"]
    (first,) = (p for p in document["participants"] if p["player_number"] == 1)
    assert entry == {
        "entity_kind": "unit",
        "entity": _ENTITY,
        "claimed_age": 3,
        "participant": 1,
        "order_clock_ms": _CLOCK,
        "announced_age": 2,
        "announced_at_ms": first["ages_reached"]["2"],
    }
    for state in document["reconstructed"][_PROVEN]:
        assert state["settled_by"][0]["facts"]["order_entity"] != _ENTITY
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert warnings == [
        "knowledge row to check, its proofs withdrawn: build 180059, unit 74, claimed age 3, "
        "announced age 2"
    ]


def test_the_recorded_data_do_not_move_with_the_wrong_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sound = _build()
    _plant(monkeypatch)
    wrong = _build()

    assert "contradicted_knowledge" not in sound
    for before, after in zip(sound["participants"], wrong["participants"], strict=True):
        for datum in (
            "ages_reached",
            "stock_totals",
            "units_seen",
            "producing_buildings_seen",
            "starting_resources",
        ):
            assert before.get(datum) == after.get(datum), datum
    assert canonical_bytes(wrong) == canonical_bytes(_build())


def test_without_the_withdrawal_the_match_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from aoe2stats_reconstruction import proofs

    _plant(monkeypatch)
    monkeypatch.setattr(proofs, "_contradiction", lambda *_: None)

    with pytest.raises(InvariantBreach):
        _build()


@pytest.mark.parametrize(
    "recording", sorted(_RECORDING.parent.glob("AgeIIDE_Replay_*.zip")), ids=lambda p: p.stem
)
def test_the_committed_recordings_contradict_nothing(recording: Path) -> None:
    golden = json.loads(recording.with_suffix(".engine1.json").read_text(encoding="utf-8"))

    assert "contradicted_knowledge" not in golden
