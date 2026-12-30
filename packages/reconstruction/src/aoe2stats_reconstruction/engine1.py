"""Engine 1's data for one match: what the recording states and what its orders prove (FR-042,
FR-043, FR-045, FR-030), checked against the invariants before anything is returned (FR-017).

The proofs withdraw first what an age announcement contradicts, and say what they withdrew.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from aoe2stats_core.replay.events import (
    AgeReachedPayload,
    CanonicalEvent,
    EventKind,
    StockCheckpointPayload,
)
from aoe2stats_reconstruction.invariants import check_invariants
from aoe2stats_reconstruction.proofs import AGE_NUMBERS, Contradicted, read_proofs
from aoe2stats_reconstruction.seen import Seen, seen
from aoe2stats_reconstruction.state import ProvenState

__all__ = ["Engine1", "engine1"]

# (slot, key, value) of one published mapping entry
_Instance = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class Engine1:
    """By participant slot. A slot with no age or no checkpoint has no entry in its mapping."""

    ages_reached: dict[int, dict[str, int]]
    stock_totals: dict[int, dict[str, int]]
    seen: dict[int, Seen]
    proven: tuple[ProvenState, ...]
    #: Knowledge rows withdrawn from `proven` because an announcement contradicts them.
    contradicted: tuple[Contradicted, ...]


def engine1(events: Sequence[CanonicalEvent]) -> Engine1:
    """Fold the stream, then check the result; a breach raises `InvariantBreach` (SC-007)."""
    ages: list[_Instance] = []
    totals: list[_Instance] = []
    exits: dict[int, int] = {}
    for event in events:
        payload = event.payload
        slot = event.participant
        if slot is None:
            continue
        if isinstance(payload, AgeReachedPayload):
            ages.append((slot, AGE_NUMBERS[payload.age], event.clock_ms))
        elif isinstance(payload, StockCheckpointPayload):
            totals.append((slot, event.clock_ms, payload.total))
        elif event.kind is EventKind.PARTICIPANT_RESIGNED:
            exits.setdefault(slot, event.clock_ms)

    objects = seen(events)
    proofs = read_proofs(events)
    check_invariants(_records(ages, totals, exits, objects, proofs.states))
    return Engine1(_by_slot(ages), _by_slot(totals), objects, proofs.states, proofs.contradicted)


def _by_slot(instances: list[_Instance]) -> dict[int, dict[str, int]]:
    mapped: dict[int, dict[str, int]] = {}
    for slot, key, value in instances:
        mapped.setdefault(slot, {})[str(key)] = value
    return mapped


def _records(
    ages: list[_Instance],
    totals: list[_Instance],
    exits: dict[int, int],
    objects: dict[int, Seen],
    proven: tuple[ProvenState, ...],
) -> list[dict[str, object]]:
    """The result as the plain records the invariant checks read."""
    records: list[dict[str, object]] = []

    def stated(slot: int, datum: str, key: object) -> None:
        records.append({"kind": "stated", "participant": slot, "datum": datum, "key": key})

    def commanded(slot: int, datum: str, clock_ms: int) -> None:
        records.append(
            {"kind": "commanded", "participant": slot, "datum": datum, "clock_ms": clock_ms}
        )

    for slot, clock_ms in exits.items():
        records.append({"kind": "exit", "participant": slot, "clock_ms": clock_ms})
    for slot, age, clock_ms in ages:
        stated(slot, "ages_reached", age)
        records.append({"kind": "announced", "participant": slot, "age": age, "clock_ms": clock_ms})
    for slot, clock_ms, _ in totals:
        stated(slot, "stock_totals", clock_ms)

    for slot, record in objects.items():
        intervals = [
            ("units_seen", u.object, u.first_named_ms, u.last_named_ms) for u in record.units_seen
        ] + [
            ("producing_buildings_seen", b.object, b.first_order_ms, b.last_order_ms)
            for b in record.producing_buildings_seen
        ]
        for datum, object_id, first, last in intervals:
            stated(slot, datum, object_id)
            commanded(slot, datum, last)
            records.append(
                {
                    "kind": "interval",
                    "participant": slot,
                    "datum": f"{datum} {object_id}",
                    "first": first,
                    "last": last,
                }
            )

    for state in proven:
        stated(state.participant, "proven_state", (state.state, state.entity))
        commanded(state.participant, "proven_state", state.value)
        if state.state == "age":
            records.append(
                {
                    "kind": "age-proof",
                    "participant": state.participant,
                    "age": state.entity,
                    "clock_ms": state.value,
                }
            )
    return records
