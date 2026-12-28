"""Tests for the canonical event vocabulary (T624).

Names T623 uses (the contract fixes the kinds and tiers, not the Python names):

- ``EventKind``: enum whose values are the contract's kebab-case kind names.
- ``KIND_TIER``: mapping ``EventKind -> Tier`` covering every kind (tier is per kind, fixed).
- ``MATCH_LEVEL_KINDS``: the kinds that may carry no participant: ``match-started`` and
  ``match-ended`` (the two whose subject is the match, not a player).
- ``CanonicalEvent(clock_ms, kind, participant=None, payload=None)``: frozen record; ``tier`` is
  derived from the kind, never passed. Construction raises ``ValueError`` when ``participant``
  is None and the kind is not match-level.
- ``StartingAttributesPayload``, ``StartingObjectPayload`` and ``ChatPayload``: payload
  dataclasses; the first two are the starting kinds (only ``starting-object`` has no producer,
  FR-020), and ``ChatPayload`` carries a channel and no text.
"""

from __future__ import annotations

import pytest

CONTRACT_TIERS = {
    "match-started": "OBSERVED",
    "building-placed": "DECODED",
    "unit-queued": "OBSERVED",
    "unit-unqueued": "OBSERVED",
    "research-queued": "OBSERVED",
    "research-repeated": "OBSERVED",
    "units-commanded": "OBSERVED",
    "market-transaction": "DECODED",
    "object-deleted": "DECODED",
    "chat": "DECODED",
    "age-reached": "OBSERVED",
    "stock-checkpoint": "DECODED",
    "participant-resigned": "OBSERVED",
    "match-ended": "OBSERVED",
    "undecoded": "OBSERVED",
    "starting-attributes": "DECODED",
    "starting-object": "DECODED",
}
MATCH_LEVEL = {"match-started", "match-ended"}
STARTING_KINDS = {"starting-attributes", "starting-object"}


def test_vocabulary_is_closed_and_matches_the_contract() -> None:
    from aoe2stats_core.replay.events import EventKind

    assert {k.value for k in EventKind} == set(CONTRACT_TIERS)
    assert len(EventKind) == 17


def test_every_kind_has_the_contract_tier() -> None:
    from aoe2stats_core.replay.events import KIND_TIER, EventKind

    assert set(KIND_TIER) == set(EventKind)
    for kind in EventKind:
        assert KIND_TIER[kind].name == CONTRACT_TIERS[kind.value]


def test_event_tier_is_derived_from_its_kind() -> None:
    from aoe2stats_core.replay.events import KIND_TIER, CanonicalEvent, EventKind

    for kind in EventKind:
        event = CanonicalEvent(clock_ms=0, kind=kind, participant=1)
        assert event.tier is KIND_TIER[kind]


def test_building_placed_takes_the_weaker_decoded_tier() -> None:
    from aoe2stats_core.replay.events import CanonicalEvent, EventKind
    from aoe2stats_core.truth.tiers import Tier

    event = CanonicalEvent(clock_ms=5, kind=EventKind("building-placed"), participant=2)
    assert event.tier is Tier.DECODED


def test_match_level_kinds_are_exactly_the_two_match_subject_kinds() -> None:
    from aoe2stats_core.replay.events import MATCH_LEVEL_KINDS

    assert {k.value for k in MATCH_LEVEL_KINDS} == MATCH_LEVEL


def test_participantless_event_is_constructible_only_for_match_level_kinds() -> None:
    from aoe2stats_core.replay.events import CanonicalEvent, EventKind

    for kind in EventKind:
        if kind.value in MATCH_LEVEL:
            assert CanonicalEvent(clock_ms=0, kind=kind).participant is None
        else:
            with pytest.raises(ValueError):
                CanonicalEvent(clock_ms=0, kind=kind)
            with pytest.raises(ValueError):
                CanonicalEvent(clock_ms=0, kind=kind, participant=None)


def test_match_level_kinds_may_still_carry_a_participant() -> None:
    from aoe2stats_core.replay.events import CanonicalEvent, EventKind

    event = CanonicalEvent(clock_ms=0, kind=EventKind("match-ended"), participant=3)
    assert event.participant == 3


def test_declared_only_kinds_exist_as_types() -> None:
    from aoe2stats_core.replay.events import (
        KIND_TIER,
        EventKind,
        StartingAttributesPayload,
        StartingObjectPayload,
    )
    from aoe2stats_core.truth.tiers import Tier

    assert isinstance(StartingAttributesPayload, type)
    assert isinstance(StartingObjectPayload, type)
    for value in STARTING_KINDS:
        assert KIND_TIER[EventKind(value)] is Tier.DECODED


def test_chat_payload_carries_no_text() -> None:
    from dataclasses import fields, is_dataclass

    from aoe2stats_core.replay import events

    payload_type = getattr(events, "ChatPayload", None)
    assert payload_type is not None and is_dataclass(payload_type)
    names = {f.name for f in fields(payload_type)}
    assert "channel" in names
    assert not names & {"text", "message", "content", "body"}


def test_age_reached_payload_carries_the_age_and_nothing_else() -> None:
    from dataclasses import fields

    from aoe2stats_core.replay.events import AgeReachedPayload

    assert [f.name for f in fields(AgeReachedPayload)] == ["age"]


def test_stock_checkpoint_payload_carries_the_total_and_nothing_else() -> None:
    from dataclasses import fields

    from aoe2stats_core.replay.events import StockCheckpointPayload

    assert [f.name for f in fields(StockCheckpointPayload)] == ["total"]


def test_unit_queued_carries_every_producing_building_in_the_engines_order() -> None:
    from dataclasses import fields

    from aoe2stats_core.replay.events import UnitQueuedPayload

    names = {f.name for f in fields(UnitQueuedPayload)}
    assert "building_objects" in names
    assert "building_object" in names
    payload = UnitQueuedPayload(
        unit_id=83,
        building_type=109,
        building_object=500,
        building_objects=(500, 501, 499),
        count=1,
    )
    assert payload.building_objects == (500, 501, 499)
    assert payload.building_objects
    assert payload.building_objects[0] == payload.building_object
