"""The closed canonical event vocabulary and the source protocol (FR-015 to FR-020).

Everything above the replay-engine adapter imports this module and nothing else. Nothing external
is imported here, and no payload field is named, shaped or offset after an engine's output
(FR-017). ``chat`` carries a channel and no text: the text is personal data this feature has no
use for, so it is absent from the vocabulary rather than filtered downstream.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol, runtime_checkable

from aoe2stats_core.truth.tiers import Tier


class EventKind(Enum):
    """The closed set of event kinds. Values are the contract's kebab-case names."""

    MATCH_STARTED = "match-started"
    BUILDING_PLACED = "building-placed"
    UNIT_QUEUED = "unit-queued"
    UNIT_UNQUEUED = "unit-unqueued"
    RESEARCH_QUEUED = "research-queued"
    RESEARCH_REPEATED = "research-repeated"
    UNITS_COMMANDED = "units-commanded"
    MARKET_TRANSACTION = "market-transaction"
    OBJECT_DELETED = "object-deleted"
    CHAT = "chat"
    AGE_REACHED = "age-reached"
    STOCK_CHECKPOINT = "stock-checkpoint"
    PARTICIPANT_RESIGNED = "participant-resigned"
    MATCH_ENDED = "match-ended"
    UNDECODED = "undecoded"
    STARTING_ATTRIBUTES = "starting-attributes"
    STARTING_OBJECT = "starting-object"


# Tier is per kind and fixed. ``building-placed`` is decoded: its building identifier comes from a
# payload this repository decodes, and the event takes its weakest input's tier.
KIND_TIER: Mapping[EventKind, Tier] = {
    EventKind.MATCH_STARTED: Tier.OBSERVED,
    EventKind.BUILDING_PLACED: Tier.DECODED,
    EventKind.UNIT_QUEUED: Tier.OBSERVED,
    EventKind.UNIT_UNQUEUED: Tier.OBSERVED,
    EventKind.RESEARCH_QUEUED: Tier.OBSERVED,
    EventKind.RESEARCH_REPEATED: Tier.OBSERVED,
    EventKind.UNITS_COMMANDED: Tier.OBSERVED,
    EventKind.MARKET_TRANSACTION: Tier.DECODED,
    EventKind.OBJECT_DELETED: Tier.DECODED,
    EventKind.CHAT: Tier.DECODED,
    EventKind.AGE_REACHED: Tier.OBSERVED,
    EventKind.STOCK_CHECKPOINT: Tier.DECODED,
    EventKind.PARTICIPANT_RESIGNED: Tier.OBSERVED,
    EventKind.MATCH_ENDED: Tier.OBSERVED,
    EventKind.UNDECODED: Tier.OBSERVED,
    EventKind.STARTING_ATTRIBUTES: Tier.DECODED,
    EventKind.STARTING_OBJECT: Tier.DECODED,
}

# The two kinds whose subject is the match, not a player: only they may carry no participant.
MATCH_LEVEL_KINDS: frozenset[EventKind] = frozenset(
    {EventKind.MATCH_STARTED, EventKind.MATCH_ENDED}
)

# Declared with no producer (FR-020): the day the decoder lands, no type changes.
DECLARED_ONLY_KINDS: frozenset[EventKind] = frozenset({EventKind.STARTING_OBJECT})


@dataclass(frozen=True, slots=True)
class Position:
    """A map position in tiles."""

    x: float
    y: float


@dataclass(frozen=True, slots=True)
class ParticipantEntry:
    """One participant in ``match-started``. Observers and empty slots never appear."""

    slot: int
    # The game's integer civilisation identifier, never a name: naming is the knowledge base's
    # job, not the adapter's (T629a).
    civilisation: int
    # T652v: the recording's header carries each player's team as ``resolved_team_id`` — the
    # DE lobby's own sentinel, ``1``, means "no team" (free-for-all, or a locked 1v1/every-
    # player-their-own-team lobby), never a real, shared team number. The adapter translates
    # that sentinel to ``None`` here, so "no team" is its own value and never collides with a
    # real team id shared by two strangers ("team 0"): two participants both carrying ``None``
    # are never treated as allies of one another by anything that reads this field — each is a
    # team of one. A real team is the pack's own integer, unchanged, and two participants
    # sharing it are genuine allies.
    team: int | None


@dataclass(frozen=True, slots=True)
class MatchStartedPayload:
    build: int | None
    map_name: str | None
    lobby_presets: Mapping[str, str] = field(default_factory=dict)
    participants: tuple[ParticipantEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class BuildingPlacedPayload:
    building_id: int
    position: Position
    # The units the command orders to build; empty when its list could not be read.
    builder_objects: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class UnitQueuedPayload:
    unit_id: int
    # The game's building *type* (a Town Center is 109), not an object: it names what kind of
    # building trains the unit, which the per-object id cannot.
    building_type: int
    building_object: int
    count: int
    # Every producing building the command names, in the engine's order; never empty, and the
    # first one is `building_object`.
    building_objects: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class UnitUnqueuedPayload:
    """A cancellation of queued units: the counterpart of ``unit-queued``, netted against it."""

    unit_id: int
    count: int


@dataclass(frozen=True, slots=True)
class ResearchQueuedPayload:
    technology_id: int
    building_object: int
    # Every building the command names, in the engine's order; ``building_object`` is one of them.
    building_objects: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class ResearchRepeatedPayload:
    """A later research order of a technology the same participant already ordered. Its own type,
    so that no reader of researches takes it for one."""

    technology_id: int
    building_object: int
    building_objects: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class UnitsCommandedPayload:
    command_class: str
    # The units the command is given to. Empty when the command lists none, or when its payload
    # does not fit its layout: never a guessed list.
    unit_objects: tuple[int, ...] = ()
    target: int | Position | None = None
    # Objects named by a command only a building takes (gather point, back to work).
    building_objects: tuple[int, ...] = ()
    # Objects an ungarrison command names: a building or a unit, the command cannot tell.
    container_objects: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class MarketTransactionPayload:
    direction: str  # "buy" or "sell"
    resource: str
    # The payload's own count of market steps (one click is 1, one shift-click is 5). The step's
    # size in resource units is the game's fixed constant, not carried by any recording, so it is
    # not multiplied in here (FR-014, FR-012): that belongs to 008's reconstruction layer, behind
    # a versioned constant that can gap.
    steps: int


@dataclass(frozen=True, slots=True)
class ObjectDeletedPayload:
    object_id: int


@dataclass(frozen=True, slots=True)
class ChatPayload:
    """The channel only. The message text is never carried."""

    channel: str


@dataclass(frozen=True, slots=True)
class AgeReachedPayload:
    """The game's own announcement that the participant reached an age."""

    age: str  # "feudal", "castle" or "imperial"


@dataclass(frozen=True, slots=True)
class StockCheckpointPayload:
    """The participant's four stocks, summed, as one of the game's own checkpoints holds them."""

    total: int


@dataclass(frozen=True, slots=True)
class MatchEndedPayload:
    final_clock_ms: int


@dataclass(frozen=True, slots=True)
class UndecodedPayload:
    operation: str
    payload_length: int


@dataclass(frozen=True, slots=True)
class StartingAttributesPayload:
    """Per-participant starting attribute values.

    Decoded by the replay engine's starting-attributes decoder.
    """

    values: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class StartingObjectPayload:
    """Declared only (FR-020): one object present at the start."""

    object_id: int
    object_class: str
    position: Position
    owner: int


Payload = (
    MatchStartedPayload
    | BuildingPlacedPayload
    | UnitQueuedPayload
    | UnitUnqueuedPayload
    | ResearchQueuedPayload
    | ResearchRepeatedPayload
    | UnitsCommandedPayload
    | MarketTransactionPayload
    | ObjectDeletedPayload
    | ChatPayload
    | AgeReachedPayload
    | StockCheckpointPayload
    | MatchEndedPayload
    | UndecodedPayload
    | StartingAttributesPayload
    | StartingObjectPayload
)


@dataclass(frozen=True, slots=True)
class CanonicalEvent:
    """One engine-independent occurrence.

    ``clock_ms`` is the accumulated match clock, never wall time. ``tier`` is derived from the kind.
    """

    clock_ms: int
    kind: EventKind
    participant: int | None = None
    payload: Payload | None = None

    def __post_init__(self) -> None:
        if self.participant is None and self.kind not in MATCH_LEVEL_KINDS:
            raise ValueError(f"{self.kind.value} event requires a participant")

    @property
    def tier(self) -> Tier:
        return KIND_TIER[self.kind]


@dataclass(slots=True)
class StreamReport:
    """What a source found about a recording that no event says. Filled as the stream is read, so
    it is complete once the stream is exhausted."""

    # The clock from which the stock checkpoints could not be read, or `None` when none failed.
    checkpoints_stopped_at_ms: int | None = None
    # Age announcements read in the stream whose age cannot be told (008 FR-042).
    unlabelled_ages: int = 0


@runtime_checkable
class CanonicalEventSource(Protocol):
    """What everything above the adapter depends on."""

    engine_name: str
    engine_version: str
    engine_dependencies: Mapping[str, str]  # non-empty (FR-044)

    def events(
        self, zip_bytes: bytes, report: StreamReport | None = None
    ) -> Iterator[CanonicalEvent]: ...
