"""Engine 1 in the published document (T994; FR-018, FR-041 to FR-047, SC-008, SC-016 to SC-019).

Built by the real adapter from the committed recordings, and checked against their canonical
goldens, their engine 1 goldens and the document's own lists.
"""

from __future__ import annotations

import dataclasses
import json
import sys
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tests.analysis_time import analyse_today, assert_within_bound, compare_analysis_time

import aoe2stats_analyzer.extract as extract_module
from aoe2stats_analyzer.extract import build_document, validate_document
from aoe2stats_core.replay.events import CanonicalEvent, StreamReport
from aoe2stats_core.truth.register import REGISTER
from aoe2stats_reconstruction.engine1 import Engine1
from aoe2stats_replay_engine import canonical
from aoe2stats_replay_engine.aoe2rec import Aoe2RecExtractor

_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_ROOT / "scripts" / "ops"))
import engine1_golden  # noqa: E402

_REPLAYS = _ROOT / "tests" / "fixtures" / "replays"
_RECORDINGS = tuple(sorted(_REPLAYS.glob("AgeIIDE_Replay_*.zip")))
_AGES = {"feudal": "2", "castle": "3", "imperial": "4"}
_PROVEN = "reconstruction.proven_state"


@pytest.fixture(scope="module")
def extractor() -> Aoe2RecExtractor:
    return Aoe2RecExtractor(max_raw_bytes=25_165_824)


def _build(extractor: Any, recording: Path) -> dict[str, Any]:
    game_id = int(recording.stem.rsplit("_", 1)[1])
    return build_document(
        extractor,
        recording.read_bytes(),
        game_id=game_id,
        object_key=f"retained-recordings/{game_id}/196240.zip",
        zip_sha256="ab" * 32,
        extracted_at=datetime(2026, 12, 28, 12, 0, tzinfo=UTC),
    )


@pytest.fixture(scope="module")
def documents(extractor: Aoe2RecExtractor) -> dict[str, dict[str, Any]]:
    return {recording.stem: _build(extractor, recording) for recording in _RECORDINGS}


def _canonical(recording: Path, kind: str) -> list[dict[str, Any]]:
    golden = json.loads(recording.with_suffix(".canonical.json").read_text(encoding="utf-8"))
    return [event for event in golden["events"] if event["kind"] == kind]


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_the_document_passes_the_validator(
    recording: Path, documents: dict[str, dict[str, Any]]
) -> None:
    validate_document(documents[recording.stem])


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_every_announced_age_is_published_with_the_announcements_clock(
    recording: Path, documents: dict[str, dict[str, Any]]
) -> None:
    announced: dict[int, dict[str, int]] = {}
    for event in _canonical(recording, "age-reached"):
        ages = announced.setdefault(event["participant"], {})
        ages[_AGES[event["payload"]["age"]]] = event["clock_ms"]

    published = {
        p["player_number"]: p["ages_reached"]
        for p in documents[recording.stem]["participants"]
        if "ages_reached" in p
    }

    assert announced
    assert published == announced


def test_every_age_up_of_the_recordings_has_an_arrival(
    documents: dict[str, dict[str, Any]],
) -> None:
    clicked = arrived = 0
    for document in documents.values():
        for participant in document["participants"]:
            clicked += len(participant["age_up_commands"])
            arrived += len(participant.get("ages_reached", {}))

    assert clicked == arrived == 22


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_each_checkpoint_total_is_published(
    recording: Path, documents: dict[str, dict[str, Any]]
) -> None:
    golden: dict[int, dict[str, int]] = {}
    for event in _canonical(recording, "stock-checkpoint"):
        totals = golden.setdefault(event["participant"], {})
        totals[str(event["clock_ms"])] = event["payload"]["total"]

    published = {
        p["player_number"]: p["stock_totals"]
        for p in documents[recording.stem]["participants"]
        if "stock_totals" in p
    }

    assert published == golden
    assert "stock_checkpoints_stopped_at_ms" not in documents[recording.stem]


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_every_participant_carries_both_seen_lists(
    recording: Path, documents: dict[str, dict[str, Any]]
) -> None:
    for participant in documents[recording.stem]["participants"]:
        assert participant["units_seen"]
        assert participant["producing_buildings_seen"]
        for unit in participant["units_seen"]:
            assert set(unit) - {"later_named_by"} == {"object", "first_named_ms", "last_named_ms"}


def _settlements(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield from node.get("settled_by", [])
        for value in node.values():
            yield from _settlements(value)
    elif isinstance(node, list):
        for item in node:
            yield from _settlements(item)


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_no_published_value_rests_on_anything_but_a_proof(
    recording: Path, documents: dict[str, dict[str, Any]]
) -> None:
    document = documents[recording.stem]
    settlements = list(_settlements(document))

    assert settlements
    assert [s for s in settlements if s["by"] != "proof" or not s["rule"].startswith("P")] == []
    assert set(document["reconstructed"]) == {_PROVEN}
    assert not [datum for datum in document["inferred"] if "estimated" in datum]
    for datum, provenance in document["provenance"].items():
        assert provenance.get("engine") == REGISTER[datum].engine, datum


def _listed_orders(participant: dict[str, Any], kind: str, clock: int) -> set[int]:
    """The ids the participant's own lists order at `clock`, as a reader has them."""
    if kind == "unit":
        return {e["unit_id"] for e in participant["trainings"] if e["world_time_ms"] == clock}
    if kind == "placement":
        return {e["building_id"] for e in participant["builds"] if e["world_time_ms"] == clock}
    listed = {e["technology_id"] for e in participant["researches"] if e["world_time_ms"] == clock}
    clicks = participant["age_up_commands"].items()
    return listed | {int(technology) for technology, at in clicks if at == clock}


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_a_reader_finds_the_order_that_proves_each_state(
    recording: Path, documents: dict[str, dict[str, Any]]
) -> None:
    document = documents[recording.stem]
    participants = {p["player_number"]: p for p in document["participants"]}
    states = document["reconstructed"][_PROVEN]

    assert states
    for state in states:
        (settlement,) = state["settled_by"]
        facts = settlement["facts"]
        assert facts["order_clock_ms"] == state["value"]
        listed = _listed_orders(
            participants[state["participant"]], facts["order_kind"], state["value"]
        )
        assert facts["order_entity"] in listed, state


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_no_age_is_proven_before_its_announcement(
    recording: Path, documents: dict[str, dict[str, Any]]
) -> None:
    document = documents[recording.stem]
    reached = {p["player_number"]: p.get("ages_reached", {}) for p in document["participants"]}
    compared = 0
    for state in document["reconstructed"][_PROVEN]:
        announced = reached[state["participant"]].get(str(state["entity"]))
        if state["state"] == "age" and announced is not None:
            compared += 1
            assert state["value"] >= announced, state

    assert compared


class _Stopped:
    """The real extractor, reporting that the checkpoints stopped."""

    def __init__(self, inner: Aoe2RecExtractor) -> None:
        self._inner = inner
        self.engine_name = inner.engine_name
        self.engine_version = inner.engine_version
        self.engine_dependencies = inner.engine_dependencies

    def extract(self, zip_bytes: bytes) -> Any:
        return self._inner.extract(zip_bytes)

    def events(
        self, zip_bytes: bytes, report: StreamReport | None = None
    ) -> Iterator[CanonicalEvent]:
        yield from self._inner.events(zip_bytes, report)
        assert report is not None
        report.checkpoints_stopped_at_ms = 12_345


def test_the_analysis_records_that_the_checkpoints_stopped(extractor: Aoe2RecExtractor) -> None:
    document = _build(_Stopped(extractor), _RECORDINGS[0])

    assert document["stock_checkpoints_stopped_at_ms"] == 12_345
    validate_document(document)


def test_the_adapter_reports_where_the_checkpoints_stopped(
    extractor: Aoe2RecExtractor, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Unreadable:
        stopped_at_ms: int | None = None

        def __init__(self, *_args: object) -> None: ...

        def at_sync(self, clock: int, _exited: object) -> tuple[()]:
            if self.stopped_at_ms is None:
                self.stopped_at_ms = clock
            return ()

    monkeypatch.setattr(canonical, "CheckpointReader", _Unreadable)
    report = StreamReport()

    events = list(extractor.events(_RECORDINGS[0].read_bytes(), report))

    assert events
    assert report.checkpoints_stopped_at_ms is not None


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda p: p.stem)
def test_the_golden_document_is_reproduced_byte_for_byte_twice(
    recording: Path, extractor: Aoe2RecExtractor, documents: dict[str, dict[str, Any]]
) -> None:
    golden = engine1_golden.golden_path(recording).read_bytes()

    for document in (documents[recording.stem], _build(extractor, recording)):
        assert engine1_golden.serialise(recording.stem, document).encode("utf-8") == golden


def test_engine_1_keeps_the_analysis_within_twice_its_time() -> None:
    """SC-008. The path without engine 1 has its folds and its checkpoint decoding switched off."""

    class _NoCheckpoints:
        stopped_at_ms = None

        def __init__(self, *_args: object) -> None: ...

        def at_sync(self, *_args: object) -> tuple[()]:
            return ()

    def without(recording: Path) -> object:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(canonical, "CheckpointReader", _NoCheckpoints)
            patch.setattr(extract_module, "_add_starting_resources", lambda *_: None)
            patch.setattr(extract_module, "_add_engine1", lambda *_: Engine1({}, {}, {}, (), ()))
            return analyse_today(recording)

    # CPU time, not wall time: the analysis computes in this process, and another process's load
    # would otherwise decide the ratio.
    assert_within_bound(compare_analysis_time(without, analyse_today, clock=time.process_time))


def test_a_stream_report_starts_with_nothing_stopped() -> None:
    assert dataclasses.asdict(StreamReport()) == {
        "checkpoints_stopped_at_ms": None,
        "unlabelled_ages": 0,
    }
