"""008 T989: `withdrawals.toml`, a value of `rules.json` a snapshot no longer answers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from aoe2stats_knowledge import gaps, query, snapshot
from aoe2stats_knowledge.snapshot import (
    SnapshotError,
    compute_digest,
    load_snapshot,
    parse_withdrawals,
)

_SNAPSHOTS = Path(__file__).resolve().parents[1] / "snapshots"

_RULES: dict[str, Any] = {"entities": {"unit": {"1658": {}}}}

_ROW = """[[withdrawal]]
kind = "unit"
id = "1658"
field = "age_requirement"
reason = "r"
owner_task = "006 T851"
withdrawn_on = "2026-12-27"
"""

_PAIRS = [
    ("aoe2techtree-185872-age-withdrawal", "aoe2techtree-185872-owner-readings"),
    ("aoe2techtree-188329-age-withdrawal", "aoe2techtree-188329-starting-objects"),
]


def test_a_well_formed_row_loads() -> None:
    (row,) = parse_withdrawals(_ROW, _RULES)
    assert (row.kind, row.id, row.field) == ("unit", "1658", "age_requirement")


@pytest.mark.parametrize(
    "text",
    [
        "not toml [",
        "",
        "[other]\nx = 1\n",
        _ROW + "stray = 1\n",
        _ROW.replace('reason = "r"\n', ""),
        _ROW.replace('reason = "r"', 'reason = " "'),
        _ROW.replace("age_requirement", "cost"),
        _ROW.replace('"1658"', '"9"'),
        _ROW.replace('kind = "unit"', 'kind = "relic"'),
        _ROW + _ROW,
    ],
)
def test_a_malformed_table_is_refused(text: str) -> None:
    with pytest.raises(SnapshotError):
        parse_withdrawals(text, _RULES)


def test_the_digest_covers_the_file_when_present_and_not_otherwise() -> None:
    assert compute_digest(b"{}", b"e", None, None, None) == compute_digest(b"{}", b"e")
    assert compute_digest(b"{}", b"e", None, None, b"a") != compute_digest(b"{}", b"e")
    assert compute_digest(b"{}", b"e", None, None, b"a") != compute_digest(
        b"{}", b"e", None, b"a", None
    )


@pytest.mark.parametrize(("new", "old"), _PAIRS)
def test_the_snapshot_adds_the_withdrawal_and_copies_the_rest(new: str, old: str) -> None:
    loaded, previous = load_snapshot(new), load_snapshot(old)
    assert loaded.supersedes == previous.identity.digest
    assert [(row.id, row.owner_task) for row in loaded.withdrawals] == [("1658", "006 T851")]
    carried = sorted(f.name for f in (_SNAPSHOTS / old).iterdir() if f.name != "snapshot.toml")
    for name in carried:
        assert (_SNAPSHOTS / new / name).read_bytes() == (_SNAPSHOTS / old / name).read_bytes()


def test_build_180059_withdraws_it_beside_its_prerequisites() -> None:
    """No age-withdrawal snapshot of its own: the prerequisites snapshot carries the row."""
    loaded = load_snapshot("aoe2techtree-180059-prerequisites")
    assert [(row.id, row.owner_task) for row in loaded.withdrawals] == [("1658", "006 T851")]
    assert not load_snapshot("aoe2techtree-180059-owner-readings").withdrawals


@pytest.mark.parametrize("build", [180059, 185872, 188329])
def test_the_withdrawn_age_is_a_gap_for_every_modelled_civilisation(build: int) -> None:
    resolved = snapshot.snapshot_for(build)
    assert isinstance(resolved, snapshot.Snapshot)
    entity = query.EntityRef(kind="unit", id="1658", build=build)
    civilisations = query._civilisations_modelled(resolved.directory)
    assert civilisations
    for civilisation in civilisations:
        answer = query.age_requirement(entity, civilisation=civilisation)
        assert isinstance(answer, gaps.KnowledgeGap), civilisation
        assert answer.cause == "field-absent"
        assert answer.detail is not None and "006 T851" in answer.detail
    # Only the named field is withdrawn.
    other = query.available_to(entity, civilisation="Sicilians")
    assert not isinstance(other, gaps.KnowledgeGap)
