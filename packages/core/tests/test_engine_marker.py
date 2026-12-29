"""The engine a datum's values come from (FR-047): a register field, repeated in the document's
provenance, and refused by the validator when the two differ."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from aoe2stats_core.truth.register import REGISTER, RegisterError, load_register_text
from aoe2stats_core.truth.tiers import Tier
from aoe2stats_core.truth.validate import DocumentInvalid, identity_digest, validate


@dataclass(frozen=True)
class Entry:
    path: str | None
    tier: Tier = Tier.DECODED
    status: str = "published"
    non_claim: str | None = None
    requires_knowledge: tuple[str, ...] = ()
    engine: int | None = None


_REGISTER = {
    "match.game_id": Entry("game_id"),
    "participant.starting_resources": Entry("participants[].starting_resources.*", engine=1),
}


def _document(**markers: object) -> dict[str, Any]:
    identity: dict[str, Any] = {
        "parser_dependencies": {"aoe2rec-py": "1.0"},
        "reconstruction_engine": "not-applicable",
    }
    identity["digest"] = identity_digest(identity)
    provenance: dict[str, Any] = {
        datum: {"tier": "decoded", "method": "m@1", "inputs": []} for datum in _REGISTER
    }
    provenance["participant.starting_resources"]["engine"] = 1
    for datum, marker in markers.items():
        entry = provenance[datum.replace("__", ".")]
        if marker is None:
            entry.pop("engine", None)
        else:
            entry["engine"] = marker
    return {
        "game_id": 1,
        "participants": [{"starting_resources": {"food": 0, "wood": 0}}],
        "identity": identity,
        "provenance": provenance,
    }


def test_the_marker_the_register_states_is_accepted() -> None:
    validate(_document(), _REGISTER)


@pytest.mark.parametrize(
    "markers",
    [
        {"participant__starting_resources": None},
        {"participant__starting_resources": 2},
        {"participant__starting_resources": True},
        {"match__game_id": 1},
    ],
    ids=["missing", "other-engine", "boolean", "on-a-datum-with-none"],
)
def test_a_marker_that_differs_from_the_register_is_refused(markers: dict[str, Any]) -> None:
    with pytest.raises(DocumentInvalid) as raised:
        validate(_document(**markers), _REGISTER)
    assert raised.value.rules == {3}


_ENGINE_1_DATA = {
    "participant.starting_resources",
    "participant.age_reached",
    "participant.stock_total",
    "reconstruction.proven_state",
    "participant.units_seen.object",
    "participant.units_seen.first_named_ms",
    "participant.units_seen.last_named_ms",
    "participant.units_seen.later_named_by.participant",
    "participant.units_seen.later_named_by.from_ms",
    "participant.producing_buildings_seen.object",
    "participant.producing_buildings_seen.first_order_ms",
    "participant.producing_buildings_seen.last_order_ms",
}


def test_the_packaged_register_names_engine_1_for_its_published_data_only() -> None:
    marked = {entry.id for entry in REGISTER if entry.engine is not None}
    assert marked == _ENGINE_1_DATA
    assert all(REGISTER[datum].engine == 1 for datum in _ENGINE_1_DATA)
    assert all(REGISTER[datum].status == "published" for datum in _ENGINE_1_DATA)
    assert REGISTER["participant.starting_attributes"].status == "planned"


@pytest.mark.parametrize("value", ["2", "true", '"1"'])
def test_the_loader_refuses_an_engine_that_is_not_1(value: str) -> None:
    text = (
        '[datum."participant.civ_id"]\nclassification = "observed"\nstatus = "planned"\n'
        'source = "s"\nmethod = "m"\nvalidation = "v"\nevidence = "e"\n'
        f"requires_knowledge = []\ndepends_on = []\nengine = {value}\n"
    )
    with pytest.raises(RegisterError, match="engine"):
        load_register_text(text)
