"""`participants[].starting_resources` in the published document (T984 by T993, FR-009, FR-026).

Built by the real adapter from the three committed recordings and checked against their canonical
goldens. The other tests change the event stream of one recording.
"""

from __future__ import annotations

import copy
import dataclasses
import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from aoe2stats_analyzer.extract import build_document, validate_document
from aoe2stats_core.replay.events import (
    CanonicalEvent,
    EventKind,
    MatchStartedPayload,
    StartingAttributesPayload,
)
from aoe2stats_core.truth.register import REGISTER
from aoe2stats_core.truth.validate import DocumentInvalid
from aoe2stats_reconstruction.invariants import Invariant, InvariantBreach
from aoe2stats_replay_engine.aoe2rec import Aoe2RecExtractor

_REPLAYS = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "replays"
_RECORDINGS = tuple(sorted(_REPLAYS.glob("AgeIIDE_Replay_*.zip")))
_RESOURCES = ("food", "wood", "stone", "gold")
_DATUM = "participant.starting_resources"

Change = Callable[[CanonicalEvent], "CanonicalEvent | None"]


class _Changed:
    """The real extractor, with each canonical event passed through `change`."""

    def __init__(self, inner: Aoe2RecExtractor, change: Change) -> None:
        self._inner = inner
        self._change = change
        self.engine_name = inner.engine_name
        self.engine_version = inner.engine_version
        self.engine_dependencies = inner.engine_dependencies

    def extract(self, zip_bytes: bytes) -> Any:
        return self._inner.extract(zip_bytes)

    def events(self, zip_bytes: bytes, report: Any = None) -> Iterator[CanonicalEvent]:
        for event in self._inner.events(zip_bytes, report):
            changed = self._change(event)
            if changed is not None:
                yield changed


def _build(extractor: Any, recording: Path) -> dict[str, Any]:
    game_id = int(recording.stem.rsplit("_", 1)[1])
    return build_document(
        extractor,
        recording.read_bytes(),
        game_id=game_id,
        object_key=f"retained-recordings/{game_id}/196240.zip",
        zip_sha256="ab" * 32,
        extracted_at=datetime(2026, 12, 27, 12, 0, tzinfo=UTC),
    )


def _golden_resources(recording: Path) -> dict[int, dict[str, int]]:
    golden = json.loads(recording.with_suffix(".canonical.json").read_text(encoding="utf-8"))
    return {
        event["participant"]: {name: event["payload"]["values"][name] for name in _RESOURCES}
        for event in golden["events"]
        if event["kind"] == "starting-attributes"
    }


def _published(document: dict[str, Any]) -> dict[int, dict[str, int]]:
    return {
        participant["player_number"]: participant["starting_resources"]
        for participant in document["participants"]
        if "starting_resources" in participant
    }


@pytest.fixture(scope="module")
def extractor() -> Aoe2RecExtractor:
    return Aoe2RecExtractor(max_raw_bytes=25_165_824)


@pytest.fixture(scope="module")
def document(extractor: Aoe2RecExtractor) -> dict[str, Any]:
    return _build(extractor, _RECORDINGS[0])


@pytest.mark.parametrize("recording", _RECORDINGS, ids=lambda path: path.stem)
def test_each_participant_publishes_the_resources_of_the_golden(
    recording: Path, extractor: Aoe2RecExtractor
) -> None:
    document = _build(extractor, recording)

    golden = _golden_resources(recording)
    assert golden
    assert _published(document) == golden
    assert document["provenance"][_DATUM] == {
        "tier": "decoded",
        "method": "starting-state.read@1",
        "inputs": ["participant.starting_attributes"],
        "engine": 1,
    }
    validate_document(document)


def test_only_engine_1_data_carry_the_engine_marker(document: dict[str, Any]) -> None:
    provenance = document["provenance"]
    marked = {datum for datum, entry in provenance.items() if "engine" in entry}
    assert _DATUM in marked
    assert marked == {datum for datum in provenance if REGISTER[datum].engine == 1}


@pytest.mark.parametrize("marker", [None, 2, True, "1"])
def test_a_wrong_or_missing_engine_marker_is_refused(
    marker: object, document: dict[str, Any]
) -> None:
    planted = copy.deepcopy(document)
    if marker is None:
        del planted["provenance"][_DATUM]["engine"]
    else:
        planted["provenance"][_DATUM]["engine"] = marker

    with pytest.raises(DocumentInvalid, match=_DATUM):
        validate_document(planted)


def test_a_participant_without_the_event_publishes_no_resources(
    extractor: Aoe2RecExtractor,
) -> None:
    recording = _RECORDINGS[0]
    golden = _golden_resources(recording)
    dropped = min(golden)

    def change(event: CanonicalEvent) -> CanonicalEvent | None:
        if event.kind is EventKind.STARTING_ATTRIBUTES and event.participant == dropped:
            return None
        return event

    document = _build(_Changed(extractor, change), recording)

    assert _published(document) == {slot: v for slot, v in golden.items() if slot != dropped}
    assert len(document["participants"]) == len(golden)
    validate_document(document)


def test_a_stream_with_no_event_publishes_no_resources_and_no_provenance(
    extractor: Aoe2RecExtractor,
) -> None:
    def change(event: CanonicalEvent) -> CanonicalEvent | None:
        return None if event.kind is EventKind.STARTING_ATTRIBUTES else event

    document = _build(_Changed(extractor, change), _RECORDINGS[0])

    assert _published(document) == {}
    assert _DATUM not in document["provenance"]
    validate_document(document)


def test_a_zero_stockpile_is_published_as_zero(extractor: Aoe2RecExtractor) -> None:
    def change(event: CanonicalEvent) -> CanonicalEvent | None:
        if event.kind is not EventKind.STARTING_ATTRIBUTES:
            return event
        payload = StartingAttributesPayload(values=dict.fromkeys(_RESOURCES, 0))
        return dataclasses.replace(event, payload=payload)

    document = _build(_Changed(extractor, change), _RECORDINGS[0])

    published = _published(document)
    assert published
    assert all(value == dict.fromkeys(_RESOURCES, 0) for value in published.values())
    validate_document(document)


def test_a_build_without_a_snapshot_still_publishes_the_resources(
    extractor: Aoe2RecExtractor,
) -> None:
    def change(event: CanonicalEvent) -> CanonicalEvent | None:
        if not isinstance(event.payload, MatchStartedPayload):
            return event
        return dataclasses.replace(event, payload=dataclasses.replace(event.payload, build=1))

    document = _build(_Changed(extractor, change), _RECORDINGS[0])

    assert "absent" in document["identity"]["knowledge"]
    assert _published(document) == _golden_resources(_RECORDINGS[0])
    validate_document(document)


def test_a_breach_of_the_starting_resources_invariant_builds_no_document(
    extractor: Aoe2RecExtractor, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The knowledge base states no stockpile today, so the real check compares nothing: a planted
    # record shows only that the analysis runs the check on what it is given.
    record = {
        "kind": "starting",
        "participant": 1,
        "resource": "food",
        "decoded": 1,
        "derived": 2,
    }
    monkeypatch.setattr(
        "aoe2stats_analyzer.extract.starting_resource_records", lambda _canonical: [record]
    )

    with pytest.raises(InvariantBreach) as raised:
        _build(extractor, _RECORDINGS[0])
    assert raised.value.invariant is Invariant.STARTING_RESOURCES_AGREE
