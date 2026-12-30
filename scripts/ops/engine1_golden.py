"""Deterministic serialisation of engine 1's part of an analysis, and the one way to regenerate its
goldens (FR-018).

**Not shipped**, for the reasons `canonical_golden.py` states. Regenerate with

    uv run python scripts/ops/engine1_golden.py

and read and explain every diff (see the fixtures README). The document is built by
`build_document`, the analyzer's own entry point.

Format: one JSON object holding the five kinds of datum engine 1 publishes, their provenance and,
when the document carries one, each of its two reports: the checkpoints stopped, knowledge
contradicted. One instance per line, so a diff names what moved. Participants are slot numbers and
every object is an id: no name can reach the file.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from aoe2stats_analyzer.extract import build_document
from aoe2stats_replay_engine.aoe2rec import Aoe2RecExtractor

FIXTURES = Path(__file__).resolve().parents[2] / "tests/fixtures/replays"

# A tool-local ceiling, as `canonical_golden.py` has one.
_FIXTURE_MAX_RAW_BYTES = 50_000_000
_PARTICIPANT_DATA = (
    "starting_resources",
    "ages_reached",
    "stock_totals",
    "units_seen",
    "producing_buildings_seen",
)
_DATA_PREFIXES = (
    "participant.starting_resources",
    "participant.age_reached",
    "participant.stock_total",
    "participant.units_seen.",
    "participant.producing_buildings_seen.",
    "reconstruction.proven_state",
)
_REPORTS = ("stock_checkpoints_stopped_at_ms", "contradicted_knowledge")


def _line(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), sort_keys=True)


def _block(value: object, indent: str = "") -> str:
    """A list, or a mapping keyed by numbers (in numeric order), with one entry per line; anything
    else on one line."""
    if isinstance(value, dict) and value and all(key.isdigit() for key in value):
        body = ",\n".join(f'{indent} "{key}":{_line(value[key])}' for key in sorted(value, key=int))
        return f"{{\n{body}\n{indent}}}"
    if not isinstance(value, list) or not value:
        return _line(value)
    body = ",\n".join(f"{indent} {_line(item)}" for item in value)
    return f"[\n{body}\n{indent}]"


def _object(members: Mapping[str, str], indent: str = "") -> str:
    body = ",\n".join(f"{indent} {json.dumps(k)}:{v}" for k, v in members.items())
    return f"{{\n{body}\n{indent}}}"


def serialise(recording: str, document: Mapping[str, Any]) -> str:
    participants = []
    for participant in document["participants"]:
        members = {"player_number": _line(participant["player_number"])}
        for name in _PARTICIPANT_DATA:
            if name in participant:
                members[name] = _block(participant[name], "  ")
        participants.append(_object(members, "  "))
    top = {
        "recording": _line(recording),
        "participants": "[\n  " + ",\n  ".join(participants) + "\n ]",
        "reconstructed": _object(
            {k: _block(v, "  ") for k, v in document["reconstructed"].items()}, " "
        ),
        "provenance": _object(
            {
                datum: _line(entry)
                for datum, entry in sorted(document["provenance"].items())
                if datum.startswith(_DATA_PREFIXES)
            },
            " ",
        ),
    }
    for report in _REPORTS:
        if report in document:
            top[report] = _block(document[report], " ")
    return _object(top) + "\n"


def live_document(zip_path: Path) -> dict[str, Any]:
    """The analysis of one committed recording. The arguments that name a stored row are fixed:
    none of them reaches what `serialise` keeps."""
    return build_document(
        Aoe2RecExtractor(max_raw_bytes=_FIXTURE_MAX_RAW_BYTES),
        zip_path.read_bytes(),
        game_id=0,
        object_key="retained-recordings/golden.zip",
        zip_sha256="0" * 64,
        extracted_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def golden_path(zip_path: Path) -> Path:
    return FIXTURES / f"{zip_path.stem}.engine1.json"


def recordings() -> list[Path]:
    return sorted(FIXTURES.glob("AgeIIDE_Replay_*.zip"))


def main() -> None:
    for zip_path in recordings():
        target = golden_path(zip_path)
        target.write_text(serialise(zip_path.stem, live_document(zip_path)), encoding="utf-8")
        print(f"wrote {target}")


if __name__ == "__main__":
    main()
