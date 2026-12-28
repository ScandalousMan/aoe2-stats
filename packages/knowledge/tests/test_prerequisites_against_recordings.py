"""008 T990 (FR-044, SC-018): no committed recording contradicts a prerequisites row.

Over every committed canonical golden, for every order (a unit queued, a building placed, a
technology researched) and every building or technology `query.prerequisites` says it requires for
the participant's civilisation:

- a required building placed by the participant only after the order is a contradiction, unless the
  order, or an earlier one, was issued from a building of that type (a unit order's
  `building_type`);
- a required technology researched only after the order is a contradiction;
- a building never placed, or a technology never researched, proves nothing against the row. Those
  cases, and the ones excused by the issuing building, are reported: `_REPORTED` names each, so a
  new one fails and has to be looked at.

An order that needs an age (`query.age_requirement`) must not precede the recording's `age-reached`
announcement of that age; without an announcement, the age-up click must be at or before it.

The age of the one unit `test_age_proof_consistency.py` exempts answers a gap and is skipped here;
that file fails if the gap moves. A contradiction is a wrong row or a wrong reading of the
recording: it is never exempted here.

Nothing is restated from a measurement except the reported cases.
"""

from __future__ import annotations

import copy
import functools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import pytest

from aoe2stats_knowledge import effects, gaps, query, snapshot

_FIXTURES: Final[Path] = Path(__file__).resolve().parents[3] / "tests/fixtures/replays"
_GOLDENS: Final[tuple[Path, ...]] = tuple(sorted(_FIXTURES.glob("*.canonical.json")))

#: Canonical order kind -> (entity kind, payload field naming the entity).
_ORDERS: Final[dict[str, tuple[str, str]]] = {
    "unit-queued": ("unit", "unit_id"),
    "building-placed": ("building", "building_id"),
    "research-queued": ("technology", "technology_id"),
}

#: The age an `age-reached` event names -> the pack's age number.
_ANNOUNCED_AGE: Final[dict[str, int]] = {"feudal": 2, "castle": 3, "imperial": 4}
_AGE_UP_TECHNOLOGY: Final[dict[int, str]] = {2: "101", 3: "102", 4: "103"}

_NEVER_PLACED: Final[str] = "never placed"
_NEVER_PLACED_ISSUED: Final[str] = "never placed, ordered from it"
_PLACED_LATER_ISSUED: Final[str] = "placed later, ordered from it"
_NEVER_RESEARCHED: Final[str] = "never researched"

#: Every requirement with no placement or research before the order that is not a contradiction:
#: (recording, participant, required kind, required id, why).
_REPORTED: Final[frozenset[tuple[str, int, str, str, str]]] = frozenset()


@dataclass(frozen=True, slots=True)
class _Finding:
    """One order against one thing it requires. `required_kind` is `"age"` for an age."""

    participant: int
    clock_ms: int
    ordered: tuple[str, str]
    required_kind: str
    required_id: str
    detail: str


@dataclass(frozen=True, slots=True)
class _Scan:
    contradictions: list[_Finding]
    #: Requirements nothing before the order shows, and no contradiction.
    reported: list[_Finding]
    #: Requirements a placement, a research or an announcement before the order satisfies.
    satisfied: list[_Finding]
    #: Orders whose prerequisites the knowledge base answered.
    answered: int


@functools.cache
def _load(golden: str) -> dict[str, Any]:
    return json.loads((_FIXTURES / golden).read_text(encoding="utf-8"))  # type: ignore[no-any-return]


@functools.cache
def _canonical(kind: str, entity_id: str, build: int) -> str:
    """The identifier the query reads for `entity_id`: its alias target, or itself."""
    answer = query.name(query.EntityRef(kind=kind, id=entity_id, build=build))
    assert not isinstance(answer, gaps.KnowledgeGap), f"no snapshot for build {build}"
    return answer.alias.target if answer.alias is not None else entity_id


def _scan(document: dict[str, Any]) -> _Scan:
    events = document["events"]
    started = events[0]["payload"]
    build = started["build"]
    resolved = snapshot.snapshot_for(build)
    assert not isinstance(resolved, gaps.KnowledgeGap), f"no snapshot for build {build}"
    names = effects.civilisation_id_names(resolved.directory)

    result = _Scan(contradictions=[], reported=[], satisfied=[], answered=0)
    answered = 0
    for seat in started["participants"]:
        participant = seat["slot"]
        civilisation = names[seat["civilisation"]]
        context = effects.Context(
            team=frozenset(
                names[p["civilisation"]]
                for p in started["participants"]
                if p["team"] == seat["team"]
            )
        )
        own = [e for e in events if e["participant"] == participant]

        #: First clock of each placement, research, issuing building type and announcement.
        placed: dict[str, int] = {}
        researched: dict[str, int] = {}
        issued_from: dict[str, int] = {}
        announced: dict[int, int] = {}

        def first(clocks: dict[Any, int], key: Any, clock: int) -> None:
            clocks[key] = min(clock, clocks.get(key, clock))

        for event in own:
            payload, clock = event["payload"], event["clock_ms"]
            if event["kind"] == "building-placed":
                first(placed, _canonical("building", str(payload["building_id"]), build), clock)
            elif event["kind"] == "research-queued":
                technology = _canonical("technology", str(payload["technology_id"]), build)
                first(researched, technology, clock)
            elif event["kind"] == "unit-queued":
                building = _canonical("building", str(payload["building_type"]), build)
                first(issued_from, building, clock)
            elif event["kind"] == "age-reached":
                first(announced, _ANNOUNCED_AGE[payload["age"]], clock)

        for event in own:
            if event["kind"] not in _ORDERS:
                continue
            kind, field_name = _ORDERS[event["kind"]]
            clock = event["clock_ms"]
            entity = query.EntityRef(kind=kind, id=str(event["payload"][field_name]), build=build)

            def finding(
                required_kind: str,
                required_id: str,
                detail: str,
                *,
                at: int = clock,
                who: int = participant,
                ordered: tuple[str, str] = (kind, entity.id),
            ) -> _Finding:
                return _Finding(who, at, ordered, required_kind, required_id, detail)

            age = query.age_requirement(entity, civilisation=civilisation, context=context)
            if not isinstance(age, gaps.KnowledgeGap) and age.value > 1:
                needed = age.value
                if needed in announced:
                    proof, detail = announced[needed], f"announced at {announced[needed]}"
                else:
                    click = researched.get(_AGE_UP_TECHNOLOGY[needed])
                    proof, detail = click, f"not announced, clicked at {click}"
                target = (
                    result.satisfied
                    if proof is not None and proof <= clock
                    else result.contradictions
                )
                target.append(finding("age", str(needed), detail))

            answer = query.prerequisites(entity, civilisation=civilisation)
            if isinstance(answer, gaps.KnowledgeGap):
                continue
            answered += 1
            for required in answer.value:
                seen = placed if required.kind == "building" else researched
                required_id = _canonical(required.kind, required.id, build)
                at = seen.get(required_id)
                if at is not None and at <= clock:
                    result.satisfied.append(finding(required.kind, required_id, f"at {at}"))
                    continue
                issued = (
                    required.kind == "building"
                    and required_id in issued_from
                    and issued_from[required_id] <= clock
                )
                detail = f"first at {at}, source {answer.citations}"
                if issued:
                    why = _NEVER_PLACED_ISSUED if at is None else _PLACED_LATER_ISSUED
                elif at is None:
                    why = _NEVER_PLACED if required.kind == "building" else _NEVER_RESEARCHED
                else:
                    result.contradictions.append(finding(required.kind, required_id, detail))
                    continue
                result.reported.append(finding(required.kind, required_id, why))

    return _Scan(result.contradictions, result.reported, result.satisfied, answered)


@functools.cache
def _recorded_scan(golden: str) -> _Scan:
    """The scan of a committed golden as it is; the planted cases scan modified copies."""
    return _scan(_load(golden))


def _reported_cases(golden: str) -> set[tuple[str, int, str, str, str]]:
    return {
        (golden, f.participant, f.required_kind, f.required_id, f.detail)
        for f in _recorded_scan(golden).reported
    }


def test_goldens_are_present() -> None:
    assert _GOLDENS, f"no canonical golden under {_FIXTURES}"


@pytest.mark.parametrize("golden", [g.name for g in _GOLDENS])
def test_each_recording_exercises_the_rows(golden: str) -> None:
    """Guard against a vacuous pass: rows answered, a required building and an age checked."""
    scan = _recorded_scan(golden)
    assert scan.answered
    assert {f.required_kind for f in scan.satisfied} >= {"building", "age"}


def test_a_required_technology_is_exercised() -> None:
    # Few rows require a technology, so not every recording orders something that does.
    assert _goldens_with("technology")


@pytest.mark.parametrize("golden", [g.name for g in _GOLDENS])
def test_no_recording_contradicts_a_row(golden: str) -> None:
    contradictions = _recorded_scan(golden).contradictions
    assert not contradictions, f"{golden}: " + "\n".join(map(str, contradictions))


def test_the_unproven_requirements_are_the_named_ones() -> None:
    found = set().union(*(_reported_cases(g.name) for g in _GOLDENS))
    assert found == _REPORTED, (
        f"new: {sorted(found - _REPORTED)}; gone: {sorted(_REPORTED - found)}"
    )


# ------------------------------------------------------------------------------- planted cases


def _goldens_with(required_kind: str) -> list[str]:
    return [
        g.name
        for g in _GOLDENS
        if any(f.required_kind == required_kind for f in _recorded_scan(g.name).satisfied)
    ]


def _witness(golden: str, required_kind: str) -> _Finding:
    """A satisfied requirement of the kind whose order was not issued from the required building."""
    events = _load(golden)["events"]
    build = events[0]["payload"]["build"]
    issuers = {
        (e["participant"], _canonical("building", str(e["payload"]["building_type"]), build))
        for e in events
        if e["kind"] == "unit-queued"
    }
    return next(
        f
        for f in _recorded_scan(golden).satisfied
        if f.required_kind == required_kind
        and (required_kind != "building" or (f.participant, f.required_id) not in issuers)
    )


def _proves(event: dict[str, Any], witness: _Finding, build: int) -> bool:
    """Whether `event` is what shows the witness's requirement."""
    if event["participant"] != witness.participant:
        return False
    payload, kind = event["payload"], witness.required_kind
    if kind == "age":
        needed = int(witness.required_id)
        if event["kind"] == "age-reached":
            return _ANNOUNCED_AGE[payload["age"]] == needed
        return False
    order, field_name = (
        ("building-placed", "building_id")
        if kind == "building"
        else ("research-queued", "technology_id")
    )
    return bool(
        event["kind"] == order
        and _canonical(kind, str(payload[field_name]), build) == witness.required_id
    )


@pytest.mark.parametrize("required_kind", ["building", "technology", "age"])
def test_a_proof_moved_after_the_order_is_found(required_kind: str) -> None:
    golden = _goldens_with(required_kind)[0]
    witness = _witness(golden, required_kind)
    document = copy.deepcopy(_load(golden))
    build = document["events"][0]["payload"]["build"]
    moved = [e for e in document["events"] if _proves(e, witness, build)]
    assert moved
    for event in moved:
        event["clock_ms"] = witness.clock_ms + 1

    assert any(
        (f.participant, f.clock_ms, f.ordered, f.required_kind, f.required_id)
        == (
            witness.participant,
            witness.clock_ms,
            witness.ordered,
            witness.required_kind,
            witness.required_id,
        )
        for f in _scan(document).contradictions
    )


@pytest.mark.parametrize("golden", [g.name for g in _GOLDENS])
def test_an_age_neither_announced_nor_clicked_is_found(golden: str) -> None:
    witness = _witness(golden, "age")
    document = copy.deepcopy(_load(golden))
    build = document["events"][0]["payload"]["build"]
    click = _AGE_UP_TECHNOLOGY[int(witness.required_id)]
    document["events"] = [
        e
        for e in document["events"]
        if not _proves(e, witness, build)
        and not (
            e["participant"] == witness.participant
            and e["kind"] == "research-queued"
            and str(e["payload"]["technology_id"]) == click
        )
    ]

    assert any(
        (f.participant, f.clock_ms, f.required_id)
        == (witness.participant, witness.clock_ms, witness.required_id)
        for f in _scan(document).contradictions
        if f.required_kind == "age"
    )


@pytest.mark.parametrize(
    ("required_kind", "why"), [("building", _NEVER_PLACED), ("technology", _NEVER_RESEARCHED)]
)
def test_a_removed_proof_is_reported_not_a_contradiction(required_kind: str, why: str) -> None:
    golden = _goldens_with(required_kind)[0]
    witness = _witness(golden, required_kind)
    document = copy.deepcopy(_load(golden))
    build = document["events"][0]["payload"]["build"]
    document["events"] = [e for e in document["events"] if not _proves(e, witness, build)]
    scan = _scan(document)
    case = (witness.participant, witness.required_kind, witness.required_id)

    assert any(
        (f.participant, f.required_kind, f.required_id) == case and f.detail == why
        for f in scan.reported
    )
    assert not any(
        (f.participant, f.required_kind, f.required_id) == case for f in scan.contradictions
    )


@pytest.mark.parametrize(
    ("removed", "why"), [(True, _NEVER_PLACED_ISSUED), (False, _PLACED_LATER_ISSUED)]
)
def test_the_issuing_building_excuses_a_missing_placement(removed: bool, why: str) -> None:
    """P2: an earlier order issued from the required building shows it, placed or not. The
    issuing order is planted: a unit queued at the building just before the order."""
    golden = _goldens_with("building")[0]
    witness = _witness(golden, "building")
    document = copy.deepcopy(_load(golden))
    events = document["events"]
    build = events[0]["payload"]["build"]
    placements = [e for e in events if _proves(e, witness, build)]
    assert placements
    for event in placements:
        if removed:
            events.remove(event)
        else:
            event["clock_ms"] = witness.clock_ms + 1
    issuing = copy.deepcopy(next(e for e in events if e["kind"] == "unit-queued"))
    issuing["participant"] = witness.participant
    issuing["clock_ms"] = witness.clock_ms - 1
    issuing["payload"]["building_type"] = int(witness.required_id)
    events.append(issuing)
    scan = _scan(document)
    case = (witness.participant, witness.clock_ms, witness.ordered, witness.required_id)

    assert any(
        (f.participant, f.clock_ms, f.ordered, f.required_id) == case and f.detail == why
        for f in scan.reported
    )
    assert not any(
        (f.participant, f.clock_ms, f.ordered, f.required_id) == case for f in scan.contradictions
    )
