"""The analyzer refuses to publish a document that breaks the contract (T661, US3).

Every test was ``xfail(strict=True)`` until its seam landed, and each imports the seam **inside its
own body**, so a missing symbol is a per-test expected failure and not a collection error. T655
defined ``validate_document`` and took the marker off every case that injects its own register; the
one case that reads the packaged register stays ``xfail`` until T656 promotes its datum. When a seam
lands the marker must come off in the same change: ``strict`` turns an unexpected pass into a
failure, which is how this file is kept honest.

**The seam this file assumes**, for whoever lands T655 and T656 (``contracts/analysis-document.md``
names the validator, ``aoe2stats_core.truth.validate``, which already exists, but not the analyzer
function that runs it before the object is written):

- ``aoe2stats_analyzer.extract.validate_document(document, register=None) -> None``. It is the one
  gate ``run.py`` calls **before** writing the object (T656). ``register`` defaults to the packaged
  ``aoe2stats_core.truth.register.REGISTER`` entries (a mapping of datum id to entry); a test passes
  a small one so each case isolates a single rule. It delegates to
  ``aoe2stats_core.truth.validate.validate`` and lets its ``DocumentInvalid`` propagate unchanged
  (``rules``: the contract rule numbers broken; the message names each violation), so 003's failure
  path records the validator's own message.

Which contract rule answers each case, as ``aoe2stats_core.truth.validate`` reports it today:

- empty dependency record: rule 9 (SC-011, FR-044);
- a datum whose ``requires_knowledge`` meets a gap, whatever its labels (T666k: rule 8 reads the
  gap's field, ``prevents`` and whole-build shape, not its ``severity``): rule 8 (FR-037). The
  injected
  register's ``requires_knowledge`` is bare field names (``("cost",)``), as ``register.toml``
  writes them, and a gap's ``prevents`` names data. Since T666a the case is also run **on the
  packaged register** with the gaps the real coverage pass produces (the last section below);
  until then it passed only against an injected register in a format the real one never uses;
- a value with no tier: rule 3 when its provenance entry lacks the tier, rule 2 when it has no
  provenance entry at all (SC-002, FR-007);
- an inferred datum whose register status is not ``published``: rule 1, message
  ``inferred datum '<id>' is not a published register datum``. T656 promotes
  ``participant.group_silence_episodes`` for exactly this reason.
"""

from __future__ import annotations

import copy
import dataclasses
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from tests.paused_register import before_the_pause

from aoe2stats_core.truth.tiers import Tier
from aoe2stats_core.truth.validate import identity_digest


@dataclass(frozen=True)
class Entry:
    """The duck-typed register entry the validator reads."""

    path: str | None
    tier: Tier
    status: str = "published"
    non_claim: str | None = None
    requires_knowledge: tuple[str, ...] = ()
    engine: int | None = None


def _register(*, silence_status: str = "published") -> dict[str, Entry]:
    return {
        "document.schema_version": Entry("schema_version", Tier.OBSERVED),
        "participant.civ_id": Entry("participants[].civ_id", Tier.OBSERVED),
        "participant.army_cost": Entry(
            "participants[].army_cost", Tier.DERIVED, requires_knowledge=("cost",)
        ),
        "participant.group_silence_episodes": Entry(
            None,
            Tier.INFERRED,
            status=silence_status,
            non_claim="not a casualty count",
        ),
    }


def _identity(parser_dependencies: dict[str, str] | None = None) -> dict[str, Any]:
    identity: dict[str, Any] = {
        "recording": {"object_key": "k", "sha256": "ab"},
        "parser": {"name": "aoe2rec-py", "version": "1.0"},
        "parser_dependencies": (
            {"aoe2rec-py": "1.0"} if parser_dependencies is None else parser_dependencies
        ),
        "knowledge": {"source": "s", "source_version": "1", "describes_build": 1, "digest": "d"},
        "reconstruction_engine": "not-applicable",
        "analytics": "a1",
    }
    # Recomputed, so a case that empties the dependency record trips rule 9 and nothing else.
    identity["digest"] = identity_digest(identity)
    return identity


def _document() -> dict[str, Any]:
    """A complete document: non-empty dependency record, every value tiered, no gap."""
    return {
        "schema_version": 2,
        "envelope": {"extracted_at": "2026-01-01T00:00:00Z"},
        "extracted_at": "2026-01-01T00:00:00Z",
        "participants": [{"civ_id": 3, "army_cost": 120}],
        "identity": _identity(),
        "provenance": {
            "document.schema_version": {"tier": "observed", "method": "write@1", "inputs": []},
            "participant.civ_id": {"tier": "observed", "method": "decode@1", "inputs": []},
            "participant.army_cost": {
                "tier": "derived",
                "method": "army-cost@1",
                "inputs": ["participant.civ_id"],
            },
            "participant.group_silence_episodes": {
                "tier": "inferred",
                "method": "group-silence.banding@1",
                "inputs": [],
            },
        },
        "inferred": {
            "participant.group_silence_episodes": [
                {
                    "participant": 1,
                    "from_ms": 0,
                    "units": 2,
                    "confidence": {"level": "medium", "basis": "silence lasted 200 s"},
                    "non_claim": "not a casualty count",
                }
            ]
        },
        "knowledge_gaps": [],
    }


def _gap(
    severity: str,
    *,
    field: str = "cost",
    prevents: tuple[str, ...] = ("participant.army_cost",),
) -> dict[str, Any]:
    return {
        "entity": {"kind": "unit", "id": 0},
        "field": field,
        "build": 1,
        "civilisation": 0,
        "cause": "civilisation-not-modelled",
        "prevents": list(prevents) if severity == "blocking" else [],
        "severity": severity,
    }


def _rejected(
    document: dict[str, Any], register: dict[str, Entry], *rules: int, exact: bool = True
) -> Any:  # DocumentInvalid, imported in the body
    from aoe2stats_analyzer.extract import validate_document
    from aoe2stats_core.truth.validate import DocumentInvalid

    with pytest.raises(DocumentInvalid) as info:
        validate_document(document, register=register)
    if exact:
        assert info.value.rules == frozenset(rules)
    else:
        assert frozenset(rules) <= info.value.rules
    assert str(info.value)
    return info.value


def _accepted(document: dict[str, Any], register: dict[str, Entry]) -> None:
    from aoe2stats_analyzer.extract import validate_document

    validate_document(document, register=register)


# --- the contrast case that fixes the boundary --------------------------------------------------


def test_a_complete_document_is_accepted() -> None:
    _accepted(_document(), _register())


# --- SC-011: an empty dependency record ---------------------------------------------------------


def test_a_document_whose_dependency_record_is_empty_is_rejected() -> None:
    document = _document()
    document["identity"] = _identity(parser_dependencies={})

    error = _rejected(document, _register(), 9)

    assert "parser_dependencies" in str(error)


# --- FR-037: a blocking gap withholds every dependent value -------------------------------------


def test_a_datum_whose_knowledge_meets_a_blocking_gap_is_rejected() -> None:
    document = _document()
    document["knowledge_gaps"] = [_gap("blocking")]

    error = _rejected(document, _register(), 8)

    assert "participant.army_cost" in str(error)


def test_a_datum_whose_knowledge_meets_a_gap_labelled_informational_is_still_rejected() -> None:
    """T666k reversed this case. Rule 8 does not read severity: informational means no published
    value depends on the field (FR-037), and a present datum is published, so such a label is a
    builder fault the second lock must not honour."""
    document = _document()
    document["knowledge_gaps"] = [_gap("informational")]

    error = _rejected(document, _register(), 8)

    assert "participant.army_cost" in str(error)


def test_an_informational_gap_on_knowledge_no_datum_needs_withholds_nothing() -> None:
    document = _document()
    document["knowledge_gaps"] = [_gap("informational", field="production_time")]

    _accepted(document, _register())


def test_a_blocking_gap_on_knowledge_no_datum_needs_withholds_nothing() -> None:
    document = _document()
    document["knowledge_gaps"] = [
        _gap("blocking", field="production_time", prevents=("participant.something_else",))
    ]

    _accepted(document, _register())


# --- SC-002: no value without its tier ----------------------------------------------------------


def test_a_value_whose_provenance_carries_no_tier_is_rejected() -> None:
    document = _document()
    del document["provenance"]["participant.civ_id"]["tier"]

    error = _rejected(document, _register(), 3)

    assert "participant.civ_id" in str(error)


def test_a_value_with_no_provenance_entry_at_all_is_rejected() -> None:
    document = _document()
    del document["provenance"]["participant.civ_id"]

    error = _rejected(document, _register(), 2)

    assert "participant.civ_id" in str(error)


def test_an_inferred_value_with_no_tier_is_rejected() -> None:
    document = _document()
    del document["provenance"]["participant.group_silence_episodes"]["tier"]

    _rejected(document, _register(), 3)


# --- the register status gate, and why T656 promotes group_silence_episodes ---------------------


def test_an_inferred_datum_whose_register_status_is_not_published_is_rejected() -> None:
    document = _document()

    # Rule 2 follows from rule 1: the unpublished datum is not counted as present, so its
    # provenance entry names something "not in the document". Only rule 1 is the cause.
    error = _rejected(document, _register(silence_status="planned"), 1, exact=False)

    assert "participant.group_silence_episodes" in str(error)
    assert "not a published register datum" in str(error)


def test_the_packaged_register_publishes_the_one_inferred_datum_this_feature_ships() -> None:
    """Against the real register, not an injected one: the entry is published (T656), so a document
    carrying ``participant.group_silence_episodes`` passes, and ``schema_version`` — a published
    datum — owes its provenance entry like any other (FR-007)."""
    from aoe2stats_analyzer.extract import validate_document

    document = {
        "schema_version": 2,
        "identity": _identity(),
        "provenance": {
            "document.schema_version": copy.deepcopy(
                _document()["provenance"]["document.schema_version"]
            ),
            "participant.group_silence_episodes": copy.deepcopy(
                _document()["provenance"]["participant.group_silence_episodes"]
            ),
        },
        "inferred": copy.deepcopy(_document()["inferred"]),
        "knowledge_gaps": [],
    }

    validate_document(document)


# --- the two locks, on the packaged register (T666a) ---------------------------------------------
#
# Everything above injects a register of its own, which is how rule 8 passed its test while it could
# never fire against the real one. These cases read the packaged register and the gaps the real
# coverage pass produces from the committed recordings. No entry of the packaged register is both
# published and knowledge-dependent yet, so the one datum a later feature will publish first,
# ``reconstruction.resources_spent`` (``requires_knowledge = ["cost"]``), is flipped to published at
# a path: the register's own entry, in its own format, in the state it will have on that day.

_RECORDINGS = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "replays"
#: The recording with a blocking `cost` gap: the build 185872 one, whose Slavs' Detinets (building
#: 82) the sixth snapshot of that build refuses because it states no wood amount. This was the build
#: 180059 recording 504695319 until T773, whose snapshot closed its two blocking gaps (buildings 490
#: and 673) with aliases; and since T772 no current snapshot keeps a blocking gap on any committed
#: recording (the seventh snapshot of build 185872 models Detinets from the owner's reading), so the
#: fixture below pins the sixth snapshot by identity (SC-005), as the reproduction tests do, to get
#: the gap the real coverage pass still produces under it.
_WITH_COST_GAPS = _RECORDINGS / "AgeIIDE_Replay_511523321.zip"
_SIXTH_185872_DIRECTORY = "aoe2techtree-185872-civilisations-56"
_WITHOUT = _RECORDINGS / "AgeIIDE_Replay_500546441.zip"
_KNOWLEDGE_DATUM = "reconstruction.resources_spent"
_ALWAYS_THERE = "participant.civ_id"


def _extractor() -> Any:
    from aoe2stats_replay_engine.aoe2rec import Aoe2RecExtractor

    return Aoe2RecExtractor(max_raw_bytes=25_165_824)


def _real_document(recording: Path) -> dict[str, Any]:
    """The real document, its gaps' severity computed against the register before the owner's pause
    of 2026-12-27 (`tests/paused_register.py`): the cases below are about real blocking gaps and
    their absence, and today's register makes no per-field gap blocking."""
    from aoe2stats_analyzer import extract

    real_coverage = extract.coverage
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(
            extract,
            "coverage",
            lambda events: tuple(before_the_pause(gap) for gap in real_coverage(events)),
        )
        return extract.build_document(
            _extractor(),
            recording.read_bytes(),
            game_id=1,
            object_key="retained-recordings/1/1.zip",
            zip_sha256="ab" * 32,
            extracted_at=datetime(2026, 10, 3, 12, 0, tzinfo=UTC),
        )


@pytest.fixture(scope="module")
def cost_gap_document() -> dict[str, Any]:
    from aoe2stats_knowledge import snapshot

    (sixth,) = (
        loaded
        for loaded in snapshot.load_all_snapshots()
        if loaded.directory == _SIXTH_185872_DIRECTORY
    )
    with snapshot.pinned_snapshot(sixth):
        return _real_document(_WITH_COST_GAPS)


@pytest.fixture(scope="module")
def other_document() -> dict[str, Any]:
    return _real_document(_WITHOUT)


def _packaged_with_a_published_knowledge_datum(path: str | None = None) -> dict[str, Any]:
    """The packaged register with ``reconstruction.resources_spent`` flipped to published. Its own
    entry has no path (a reconstructed datum lives inside the ``reconstructed`` block, rule 11);
    ``path`` is only for the test that plants it at an observed path to see it refused."""
    from aoe2stats_analyzer.extract import _packaged_register
    from aoe2stats_core.truth.register import REGISTER

    register = dict(_packaged_register())
    entry = REGISTER[_KNOWLEDGE_DATUM]
    assert entry.requires_knowledge == ("cost",)  # the register's own, bare format
    assert entry.path is None
    register[_KNOWLEDGE_DATUM] = dataclasses.replace(entry, status="published", path=path)
    return register


def _validate(document: dict[str, Any], register: dict[str, Any] | None = None) -> None:
    """The core validator with the packaged rules registry and no engine check, so the cases below
    can name a synthetic engine. ``validate_document`` itself is tested at the end of this file."""
    from aoe2stats_analyzer.extract import _packaged_register
    from aoe2stats_core.truth.validate import validate
    from aoe2stats_reconstruction.rules import RULES

    validate(document, _packaged_register() if register is None else register, rules=RULES.entries)


def _publishing_the_knowledge_datum(document: dict[str, Any]) -> dict[str, Any]:
    """Publish ``reconstruction.resources_spent`` the way contracts/reconstruction-document.md
    requires: inside ``reconstructed``, in the shape rule 13 declares, settled by a rule the
    registry holds as adopted, with the engine named (rule 14)."""
    from aoe2stats_core.truth.validate import identity_digest

    planted = copy.deepcopy(document)
    # The plant replaces the block, so what it held leaves the provenance with it.
    for datum in planted["reconstructed"]:
        del planted["provenance"][datum]
    planted["reconstructed"] = {
        _KNOWLEDGE_DATUM: [
            {
                "participant": 1,
                "resource": "wood",
                "value": 10,
                "settled_by": [
                    {
                        "condition": "age",
                        "at_ms": 0,
                        "by": "rule",
                        "rule": "D-WIN-1",
                        "orders": [0],
                        "facts": {"computed_arrival_ms": 0},
                    }
                ],
                "effects": [],
            }
        ]
    }
    planted["provenance"][_KNOWLEDGE_DATUM] = {
        "tier": "reconstructed",
        "method": "resources-spent@1",
        "inputs": [],
    }
    planted["identity"]["reconstruction_engine"] = "aoe2stats-reconstruction@1+rules:sha256:abc"
    planted["identity"]["digest"] = identity_digest(planted["identity"])
    return planted


def test_a_reconstructed_datum_at_an_observed_path_is_refused_by_rule_11(
    other_document: dict[str, Any],
) -> None:
    """The behaviour change: this plant used to be how rule 8 was exercised; a reconstructed value
    outside the ``reconstructed`` block is now refused (FR-015)."""
    from aoe2stats_core.truth.validate import DocumentInvalid

    planted = copy.deepcopy(other_document)
    planted["participants"][0]["resources_spent"] = 10
    planted["provenance"][_KNOWLEDGE_DATUM] = {
        "tier": "reconstructed",
        "method": "resources-spent@1",
        "inputs": [],
    }
    register = _packaged_with_a_published_knowledge_datum("participants[].resources_spent")

    with pytest.raises(DocumentInvalid) as info:
        _validate(planted, register)

    assert 11 in info.value.rules


def _blocking(document: dict[str, Any]) -> list[dict[str, Any]]:
    return [gap for gap in document["knowledge_gaps"] if gap["severity"] == "blocking"]


def _whole_build_gaps() -> list[dict[str, Any]]:
    """What the coverage pass returns for the committed recording once its build is one no snapshot
    describes: the single whole-build gap, naming no entity and no field."""
    from aoe2stats_analyzer.extract import _gap_record
    from aoe2stats_core.replay.events import EventKind, MatchStartedPayload
    from aoe2stats_knowledge.coverage import coverage

    events = []
    for event in _extractor().events(_WITHOUT.read_bytes()):
        if event.kind is EventKind.MATCH_STARTED and isinstance(event.payload, MatchStartedPayload):
            event = dataclasses.replace(event, payload=dataclasses.replace(event.payload, build=1))
        events.append(event)
    gaps = [_gap_record(gap) for gap in coverage(events)]
    assert [gap["cause"] for gap in gaps] == ["no-snapshot-for-build"]
    assert gaps[0]["entity"] is None
    assert gaps[0]["field"] is None
    return gaps


def test_a_real_blocking_gap_refuses_the_datum_whose_knowledge_it_prevents(
    cost_gap_document: dict[str, Any],
) -> None:
    from aoe2stats_core.truth.validate import DocumentInvalid

    blocking = _blocking(cost_gap_document)
    assert any(_KNOWLEDGE_DATUM in gap["prevents"] for gap in blocking), blocking
    register = _packaged_with_a_published_knowledge_datum()

    with pytest.raises(DocumentInvalid) as info:
        _validate(_publishing_the_knowledge_datum(cost_gap_document), register)

    assert info.value.rules == frozenset({8})
    assert _KNOWLEDGE_DATUM in str(info.value)


def test_the_same_gaps_leave_a_datum_that_needs_no_knowledge_alone(
    cost_gap_document: dict[str, Any],
) -> None:

    assert _blocking(cost_gap_document)
    register = _packaged_with_a_published_knowledge_datum()
    assert register[_ALWAYS_THERE].requires_knowledge == ()
    assert _ALWAYS_THERE in cost_gap_document["provenance"]

    _validate(cost_gap_document, register)  # the datum is simply not in the document


def test_a_real_informational_gap_blocks_nothing(
    cost_gap_document: dict[str, Any], other_document: dict[str, Any]
) -> None:

    informational = [
        g for g in other_document["knowledge_gaps"] if g["severity"] == "informational"
    ]
    assert informational
    assert not _blocking(other_document)
    register = _packaged_with_a_published_knowledge_datum()
    planted = _publishing_the_knowledge_datum(other_document)

    _validate(planted, register)

    only_informational = copy.deepcopy(cost_gap_document)
    only_informational["knowledge_gaps"] = [
        g for g in only_informational["knowledge_gaps"] if g["severity"] == "informational"
    ]
    _validate(_publishing_the_knowledge_datum(only_informational), register)


def test_a_whole_build_gap_blocks_every_knowledge_dependent_datum(
    other_document: dict[str, Any],
) -> None:
    from aoe2stats_core.truth.validate import DocumentInvalid

    register = _packaged_with_a_published_knowledge_datum()
    gaps = _whole_build_gaps()

    planted = _publishing_the_knowledge_datum(other_document)
    planted["knowledge_gaps"] = gaps
    with pytest.raises(DocumentInvalid) as info:
        _validate(planted, register)
    assert info.value.rules == frozenset({8})
    assert _KNOWLEDGE_DATUM in str(info.value)

    # The contrast: the same gap, a document whose every datum needs no knowledge.
    plain = copy.deepcopy(other_document)
    plain["knowledge_gaps"] = gaps
    _validate(plain, register)


def test_a_whole_build_gap_blocks_even_when_its_prevents_list_is_empty(
    other_document: dict[str, Any],
) -> None:
    from aoe2stats_core.truth.validate import DocumentInvalid

    planted = _publishing_the_knowledge_datum(other_document)
    planted["knowledge_gaps"] = [{**_whole_build_gaps()[0], "prevents": []}]

    with pytest.raises(DocumentInvalid) as info:
        _validate(planted, _packaged_with_a_published_knowledge_datum())

    assert info.value.rules == frozenset({8})


def _relabelled(
    document: dict[str, Any], *, severity: str | None = None, prevents: list[str] | None = None
) -> dict[str, Any]:
    """The real gaps with the two computed fields overwritten, as a builder fault leaves them."""
    planted = copy.deepcopy(document)
    for gap in planted["knowledge_gaps"]:
        if severity is not None:
            gap["severity"] = severity
        if prevents is not None:
            gap["prevents"] = list(prevents)
    return planted


def test_real_gaps_mislabelled_informational_still_refuse_the_datum_they_are_about(
    cost_gap_document: dict[str, Any],
) -> None:
    """The validator does not trust the gap's own labels: ``resources_spent`` requires ``cost``,
    and a real gap on ``cost`` is on the document, so the datum is refused whatever the gap says."""
    from aoe2stats_core.truth.validate import DocumentInvalid

    assert any(gap["field"] == "cost" for gap in cost_gap_document["knowledge_gaps"])
    planted = _publishing_the_knowledge_datum(
        _relabelled(cost_gap_document, severity="informational", prevents=[])
    )

    with pytest.raises(DocumentInvalid) as info:
        _validate(planted, _packaged_with_a_published_knowledge_datum())

    assert info.value.rules == frozenset({8})
    assert _KNOWLEDGE_DATUM in str(info.value)


def test_real_blocking_gaps_with_an_empty_prevents_still_refuse_the_datum_they_are_about(
    cost_gap_document: dict[str, Any],
) -> None:
    from aoe2stats_core.truth.validate import DocumentInvalid

    planted = _publishing_the_knowledge_datum(_relabelled(cost_gap_document, prevents=[]))
    assert _blocking(planted)

    with pytest.raises(DocumentInvalid) as info:
        _validate(planted, _packaged_with_a_published_knowledge_datum())

    assert info.value.rules == frozenset({8})


def test_gaps_on_other_fields_leave_the_datum_alone_whatever_they_say(
    cost_gap_document: dict[str, Any],
) -> None:

    planted = copy.deepcopy(cost_gap_document)
    # The real recording keeps one blocking gap, about `cost`; the same gaps re-labelled as about a
    # field the datum does not need (the recording that carried blocking gaps on other fields, build
    # 180059's 504695319, has none since T773) are blocking gaps none of which is about cost.
    planted["knowledge_gaps"] = [
        {**gap, "field": "produced_at", "prevents": []} for gap in _blocking(cost_gap_document)
    ]
    assert _blocking(planted)  # blocking gaps, none of them about cost

    _validate(
        _publishing_the_knowledge_datum(planted), _packaged_with_a_published_knowledge_datum()
    )


# FR-011, SC-003: the wildcard data of the real register take one key and one scalar.


def test_a_real_dependency_name_with_dots_is_accepted(other_document: dict[str, Any]) -> None:
    from aoe2stats_analyzer.extract import validate_document

    document = copy.deepcopy(other_document)
    document["engine"]["deps"]["zope.interface"] = "7.0"

    validate_document(document)


@pytest.mark.parametrize(
    "path, key, value",
    [
        (("engine", "deps"), "verdict", {"player_1": "lost the fight"}),
        (("engine", "deps"), "zope.interface", {"7.0": "ok"}),
        (("engine", "deps"), "verdict", 7),  # a version is a string
        (("participants", 0, "age_up_commands"), "coaching_note", "should have walled earlier"),
        (("participants", 0, "age_up_commands"), "101", {"at": 1}),
        (("participants", 0, "age_up_commands"), "101", ["walled"]),
    ],
)
def test_a_value_the_wildcards_do_not_take_is_refused_on_the_real_register(
    other_document: dict[str, Any], path: tuple[str | int, ...], key: str, value: Any
) -> None:
    from aoe2stats_analyzer.extract import validate_document
    from aoe2stats_core.truth.validate import DocumentInvalid

    document = copy.deepcopy(other_document)
    target: Any = document
    for step in path:
        target = target[step]
    target[key] = value

    with pytest.raises(DocumentInvalid) as info:
        validate_document(document)

    assert 1 in info.value.rules
    assert key in str(info.value)


# --- T931: validate_document hands the validator the real rules registry -----------------------


def _settled_by(document: dict[str, Any], by: str, rule: str) -> dict[str, Any]:
    """The reconstructed-datum plant, settled by ``rule``, naming the installed engine."""
    from aoe2stats_core.truth.validate import identity_digest
    from aoe2stats_reconstruction.document import reconstruction_engine

    planted = _publishing_the_knowledge_datum(document)
    planted["reconstructed"][_KNOWLEDGE_DATUM][0]["settled_by"][0].update(by=by, rule=rule)
    planted["identity"]["reconstruction_engine"] = reconstruction_engine()
    planted["identity"]["digest"] = identity_digest(planted["identity"])
    return planted


def test_validate_document_receives_the_packaged_rules_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from aoe2stats_analyzer import extract
    from aoe2stats_reconstruction.rules import RULES

    seen: dict[str, Any] = {}

    def spy(document: Any, register: Any, *, rules: Any = None) -> None:
        seen["rules"] = rules

    monkeypatch.setattr(extract, "validate", spy)
    extract.validate_document(_document())

    assert seen["rules"] is RULES.entries
    assert "P0" in seen["rules"]


def test_a_settled_value_is_accepted_when_the_real_registry_adopts_its_rule(
    other_document: dict[str, Any],
) -> None:
    from aoe2stats_analyzer.extract import validate_document

    planted = _settled_by(other_document, "proof", "P0")
    register = _packaged_with_a_published_knowledge_datum()

    validate_document(planted, register)


def test_the_absence_of_the_registry_refuses_the_same_settled_value(
    other_document: dict[str, Any],
) -> None:
    """The plant: the call the analyzer made before T931, with no ``rules``."""
    from aoe2stats_core.truth.validate import DocumentInvalid, validate

    planted = _settled_by(other_document, "proof", "P0")
    register = _packaged_with_a_published_knowledge_datum()

    with pytest.raises(DocumentInvalid) as info:
        validate(planted, register)

    assert 12 in info.value.rules


def test_validate_document_refuses_a_settlement_by_a_rule_the_real_registry_does_not_adopt(
    other_document: dict[str, Any],
) -> None:
    from aoe2stats_analyzer.extract import validate_document
    from aoe2stats_core.truth.validate import DocumentInvalid
    from aoe2stats_reconstruction.rules import RULES

    assert RULES["D-AGE-1"].status != "adopted"
    planted = _settled_by(other_document, "rule", "D-AGE-1")
    register = _packaged_with_a_published_knowledge_datum()

    with pytest.raises(DocumentInvalid) as info:
        validate_document(planted, register)

    assert 12 in info.value.rules


def test_validate_document_refuses_an_identity_naming_another_reconstruction_engine(
    other_document: dict[str, Any],
) -> None:
    from aoe2stats_analyzer.extract import validate_document
    from aoe2stats_core.truth.validate import DocumentInvalid, identity_digest

    planted = _settled_by(other_document, "proof", "P0")
    planted["identity"]["reconstruction_engine"] = "aoe2stats-reconstruction@0.0.0+rules:sha256:ab"
    planted["identity"]["digest"] = identity_digest(planted["identity"])

    with pytest.raises(DocumentInvalid) as info:
        validate_document(planted, _packaged_with_a_published_knowledge_datum())

    assert 14 in info.value.rules
