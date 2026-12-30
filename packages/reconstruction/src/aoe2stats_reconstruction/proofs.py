"""The proven states of a match: what each order shows was there by its time (FR-043, US7).

One pass over the canonical stream. An order proves, for the participant who gave it:

- P1: the age the ordered thing requires, when it is above 1 and the civilisation's own tree
  reaches it;
- P2: the building type a unit order states it was issued from, when the snapshot names it;
- P5 and P6: each building and technology the ordered thing requires;
- P7: the building a research was ordered from, when the civilisation's tree places it at that
  one building and no earlier unit order states another type for the object ordered from.

P1 is read only from a snapshot that carries a prerequisites table. Those without one are older
ones, whose age requirements no recording check covers; one states a requirement that a
recording contradicts.

An announcement's clock is the recording's word, and outranks the knowledge base. An order whose
P1 reading is an age is contradicted when it comes before its participant's announcement of that age
or of a lower one. Its entity then proves nothing by P1, P5, P6 or P7, for anyone, in the whole
match, and is reported. P2 stays: the order states that building itself.

A proof holds at its order's clock and says nothing later. A question the knowledge base cannot
answer without the match state, or answers with a gap, proves nothing. One state is published
once per participant, with its earliest order.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Literal

from aoe2stats_core.replay.events import (
    AgeReachedPayload,
    BuildingPlacedPayload,
    CanonicalEvent,
    EventKind,
    MatchStartedPayload,
    ResearchQueuedPayload,
    UnitQueuedPayload,
)
from aoe2stats_knowledge import effects, query, snapshot, trees
from aoe2stats_reconstruction.orders import attributed
from aoe2stats_reconstruction.rules import RULES
from aoe2stats_reconstruction.state import ProvenState, Settlement

__all__ = ["AGE_NUMBERS", "Contradicted", "Proofs", "proven_states", "read_proofs"]

AGE_NUMBERS = {"feudal": 2, "castle": 3, "imperial": 4}

_State = Literal["age", "building", "technology"]
_Proof = tuple[_State, int, str]  # state, entity, rule id
# clock, then the rank among the proofs read (the earlier one wins a tie), rule id, order kind,
# ordered entity, position of the order
_First = tuple[int, int, str, str, int, int]
_Entity = tuple[str, int]  # kind, the knowledge base's id


@dataclass(frozen=True, slots=True)
class Contradicted:
    """A knowledge row an announcement contradicts, told by its earliest such order."""

    entity_kind: str
    entity: int
    claimed_age: int
    participant: int
    order_clock_ms: int
    announced_age: int
    announced_at_ms: int


@dataclass(frozen=True, slots=True)
class Proofs:
    states: tuple[ProvenState, ...]
    #: Ordered by entity kind, then id.
    contradicted: tuple[Contradicted, ...]


# (participant, claimed age, order clock): an order read by P1, kept until every announcement is in.
_AgeReading = tuple[int, int, int]


def _contradiction(
    announcements: Sequence[tuple[int, int]], claimed: int, clock_ms: int
) -> tuple[int, int] | None:
    """The earliest announcement, as (clock, age), that comes after an order claiming `claimed`
    and names that age or a lower one."""
    return min(
        ((at, age) for age, at in announcements if age <= claimed and clock_ms < at), default=None
    )


class _Match:
    """The knowledge base as one match asks it, each question asked once."""

    def __init__(self, started: MatchStartedPayload | None) -> None:
        self.build = None if started is None else started.build
        self._states_ages = False
        self._civilisation: dict[int, str | None] = {}
        self._team: dict[int, frozenset[str] | None] = {}
        self._ids: dict[tuple[str, int], int] = {}
        self._proofs: dict[tuple[str, int, str, frozenset[str] | None], tuple[_Proof, ...]] = {}
        if started is None or self.build is None:
            return
        resolved = snapshot.snapshot_for(self.build)
        if not isinstance(resolved, snapshot.Snapshot):
            return
        self._states_ages = bool(resolved.prerequisites)
        names = effects.civilisation_id_names(resolved.directory)
        for entry in started.participants:
            self._civilisation[entry.slot] = names.get(entry.civilisation)
            allies = [
                names.get(other.civilisation)
                for other in started.participants
                if other.slot == entry.slot or (entry.team is not None and other.team == entry.team)
            ]
            known = frozenset(name for name in allies if name is not None)
            # One ally the snapshot cannot name leaves the team undecided.
            self._team[entry.slot] = None if None in allies else known

    def identifier(self, kind: str, stated: int) -> int:
        """The knowledge base's own id, an alias followed; an unknown id is kept as stated."""
        if self.build is None:
            return stated
        found = self._ids.get((kind, stated))
        if found is None:
            answer = query.name(query.EntityRef(kind, str(stated), self.build))
            alias = answer.alias if isinstance(answer, query.Answer) else None
            found = self._ids[(kind, stated)] = stated if alias is None else int(alias.target)
        return found

    def is_building(self, stated: int) -> bool:
        """Whether the match's snapshot names a building of this type."""
        if self.build is None:
            return False
        answer = query.name(query.EntityRef("building", str(stated), self.build))
        return isinstance(answer, query.Answer) and answer.source != query.UNRESOLVED_SOURCE

    def proofs(self, kind: str, stated: int, slot: int) -> tuple[_Proof, ...]:
        """What an order of this thing proves beyond what the order states, P7 before P5."""
        civilisation = self._civilisation.get(slot)
        if civilisation is None or self.build is None:
            return ()
        team = self._team[slot]
        key = (kind, stated, civilisation, team)
        if key not in self._proofs:
            entity = query.EntityRef(kind, str(stated), self.build)
            made_at = self._made_at(entity, civilisation) if kind == "technology" else ()
            self._proofs[key] = (
                *made_at,
                *self._age(entity, civilisation, team),
                *self._required(entity, civilisation),
            )
        return self._proofs[key]

    def _age(
        self, entity: query.EntityRef, civilisation: str, team: frozenset[str] | None
    ) -> tuple[_Proof, ...]:
        if team is None or not self._states_ages:
            return ()
        try:
            answer = query.age_requirement(
                entity, civilisation=civilisation, context=effects.Context(team=team)
            )
        except effects.ContextRequired:
            return ()
        if not isinstance(answer, query.Answer) or not isinstance(answer.value, int):
            return ()
        # The stated age is the commonest across civilisations: this one's tree must reach it.
        tree = trees.reading(entity, civilisation=civilisation)
        if not isinstance(tree, trees.TreeReading) or not 1 < answer.value <= tree.age:
            return ()
        return (("age", answer.value, "P1"),)

    def _required(self, entity: query.EntityRef, civilisation: str) -> tuple[_Proof, ...]:
        answer = query.prerequisites(entity, civilisation=civilisation)
        if not isinstance(answer, query.Answer):
            return ()
        proofs: list[_Proof] = []
        for required in answer.value:
            identifier = self.identifier(required.kind, int(required.id))
            if required.kind == "building":
                proofs.append(("building", identifier, "P5"))
            elif required.kind == "technology":
                proofs.append(("technology", identifier, "P6"))
        return tuple(proofs)

    def _made_at(self, technology: query.EntityRef, civilisation: str) -> tuple[_Proof, ...]:
        # No context: a building the match state can move or replace is not proven.
        try:
            places = query.produced_at(technology, civilisation=civilisation)
            if not isinstance(places, query.Answer) or len(places.value) != 1:
                return ()
            (building,) = places.value
            has = query.available_to(building, civilisation=civilisation)
        except effects.ContextRequired:
            return ()
        if not isinstance(has, query.Answer) or has.value is not True:
            return ()
        tree = trees.reading(technology, civilisation=civilisation)
        if not isinstance(tree, trees.TreeReading) or tree.places != {building.id}:
            return ()
        return (("building", self.identifier("building", int(building.id)), "P7"),)


def proven_states(events: Iterable[CanonicalEvent]) -> tuple[ProvenState, ...]:
    """Every proven state of the stream, ordered by participant, state, value and entity."""
    return read_proofs(events).states


def read_proofs(events: Iterable[CanonicalEvent]) -> Proofs:
    """The proven states, and the knowledge rows the announcements contradict, in one pass."""
    match = _Match(None)
    # By state, then by the ordered entity whose knowledge row gave the proof; `None` is P2,
    # which rests on no such row.
    first: dict[tuple[int, _State, int], dict[_Entity | None, _First]] = {}
    announced: dict[int, list[tuple[int, int]]] = {}
    ages: dict[_Entity, list[tuple[_AgeReading, int]]] = {}
    rank = 0

    def noting() -> Iterator[CanonicalEvent]:
        for event in events:
            if isinstance(event.payload, AgeReachedPayload) and event.participant is not None:
                said = (AGE_NUMBERS[event.payload.age], event.clock_ms)
                announced.setdefault(event.participant, []).append(said)
            yield event

    stated_types: dict[tuple[int, int], set[int]] = {}
    for position, event in attributed(noting()):
        payload = event.payload
        if event.kind is EventKind.MATCH_STARTED and isinstance(payload, MatchStartedPayload):
            match = _Match(payload)
            continue
        slot = event.participant
        assert slot is not None
        stated_from: int | None = None
        if event.kind is EventKind.UNIT_QUEUED and isinstance(payload, UnitQueuedPayload):
            order_kind, kind, stated = "unit", "unit", payload.unit_id
            stated_from = payload.building_type
        elif event.kind is EventKind.RESEARCH_QUEUED and isinstance(payload, ResearchQueuedPayload):
            order_kind, kind, stated = "research", "technology", payload.technology_id
        elif event.kind is EventKind.BUILDING_PLACED and isinstance(payload, BuildingPlacedPayload):
            order_kind, kind, stated = "placement", "building", payload.building_id
        else:
            continue
        ordered = match.identifier(kind, stated)
        proofs = match.proofs(kind, stated, slot)
        if isinstance(payload, ResearchQueuedPayload):
            # What the recording states of this very object outranks what the knowledge base says.
            types = stated_types.get((slot, payload.building_object), set())
            proofs = tuple(p for p in proofs if p[2] != "P7" or not types - {p[1]})
        if stated_from is not None and isinstance(payload, UnitQueuedPayload):
            building = match.identifier("building", stated_from)
            for queued in (payload.building_object, *payload.building_objects):
                stated_types.setdefault((slot, queued), set()).add(building)
            if match.is_building(stated_from):
                # P2 first: at one order, the type it states is the most direct evidence.
                proofs = (("building", building, "P2"), *proofs)
        source = (kind, ordered)
        for state, entity, rule in proofs:
            if rule == "P1":
                ages.setdefault(source, []).append(((slot, entity, event.clock_ms), position))
            rank += 1
            held = first.setdefault((slot, state, entity), {})
            row = None if rule == "P2" else source
            found = (event.clock_ms, rank, rule, order_kind, ordered, position)
            held[row] = min(held.get(row, found), found)

    contradicted: list[Contradicted] = []
    for source, readings in ages.items():
        against: list[tuple[int, int, int, int, int, int]] = []
        for (slot, claimed, clock_ms), position in readings:
            said = _contradiction(announced.get(slot, ()), claimed, clock_ms)
            if said is not None:
                against.append((clock_ms, position, slot, claimed, said[1], said[0]))
        if against:
            clock_ms, _, slot, claimed, age, at = min(against)
            contradicted.append(Contradicted(*source, claimed, slot, clock_ms, age, at))
    contradicted.sort(key=lambda c: (c.entity_kind, c.entity))
    withdrawn = {(c.entity_kind, c.entity) for c in contradicted}

    states: list[ProvenState] = []
    for key, sources in first.items():
        standing = [found for row, found in sources.items() if row not in withdrawn]
        if standing:
            states.append(_state(key, min(standing)))
    states.sort(key=lambda s: (s.participant, s.state, s.value, s.entity))
    return Proofs(tuple(states), tuple(contradicted))


def _state(key: tuple[int, _State, int], held: _First) -> ProvenState:
    participant, state, entity = key
    clock_ms, _, rule, order_kind, order_entity, position = held
    settlement = Settlement(
        condition=RULES[rule].settles,
        at_ms=clock_ms,
        by="proof",
        rule=rule,
        orders=(position,),
        facts={
            "order_kind": order_kind,
            "order_entity": order_entity,
            "order_clock_ms": clock_ms,
        },
    )
    return ProvenState(
        participant=participant,
        state=state,
        entity=entity,
        value=clock_ms,
        settled_by=(settlement,),
        effects=(),
    )
