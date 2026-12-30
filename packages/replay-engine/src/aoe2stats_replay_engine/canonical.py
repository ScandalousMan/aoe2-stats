"""The canonical event stream: the pinned wheel's operations, mapped one pass, no copy (T625).

`canonical_events` is a generator over the `operations` the wheel has already materialised. That
materialisation is where R3's resident memory comes from and nothing here can remove it (FR-021);
what this module guarantees is that it adds no second copy: each operation is read where it sits,
turned into at most one `CanonicalEvent`, and yielded (a sync carrying a checkpoint excepted,
below). The only state carried across operations is the clock, the two small sets that implement the
first-occurrence rules below, and each participant's clicked ages not yet announced — never events.

The clock
---------
Every event's time is one clock, accumulated from the `time_increment` of each `Sync` operation.
Only actions carry a time of their own; chat and the post-game block carry none. Measured against
both committed recordings, the accumulated clock equals every action's own `world_time` and equals
the post-game `WorldTime` exactly (asserted in `tests/test_canonical.py`, since nothing else
verifies it). `Viewlock` operations are camera positions and are excluded because they carry no
intent — not because they feed the clock, which they do not.

Collapse (FR-018)
-----------------
Only the idempotent kinds collapse, each to its first occurrence over the whole match, no window:
research (an age-up is a research of technology 101/102/103, so it is the same rule) and
resignation. A later research order is not `research-queued` again: it is `research-repeated`, so
that what names its buildings is not lost, and no reader of researches sees it. Queueing,
placement and movement never collapse: the first recording's unit-queue commands reduce to a few
dozen distinct tuples, and collapsing them would erase the villager count.

Exit discipline
---------------
Nothing is attributed to a participant after their `participant-resigned`. An action whose
`player_id` names no seated participant yields no event at all — never an event with a silent or
invented participant.

No silent drop (FR-019) and the accounting
------------------------------------------
Every operation is exactly one of: a `Sync` (consumed for the clock), a `Viewlock` (a camera
position, no intent), the `Pregame` that opens a chapter (the recording's framing, no intent; T672),
an operation that yields one event, or an operation deliberately dropped for
one of five named reasons. `Accounting` counts each reason as it happens, so that

    events + syncs + viewlocks + pregames + collapsed + after_exit + unseated + unknown_operation
        + unlabelled_ages == operations

is an equation a test can check rather than an assurance:

- `collapsed`: a repeated research or resignation (FR-018);
- `after_exit`: an action by a participant who has already resigned;
- `unseated`: an action naming a `player_id` that is no seated slot;
- `unlabelled_ages`: an age announcement whose age cannot be told (below);
- `unknown_operation`: a top-level operation kind this module has no case for — a wheel upgrade
  or a patch that adds one, never seen in either committed recording. `undecoded` is not used
  here: it requires a participant (line below), and an operation kind nothing here has a case for
  carries no established shape to read one from. This is the FR-019 outcome for a kind, not a
  command: never an abort, and never a guess at a participant.

Chat (T626b) is an operation like any other: it yields one `chat` event, or one `age-reached`
event in its place (below), or is counted as `after_exit` / `unseated` by the participant its JSON
names, exactly as an action would be.

Age announcements (008 FR-042)
------------------------------
The game announces an age in the chat stream. A chat operation is an announcement when its
`messageAGP` field begins `@#N<player_id,N`, N being the sender and no digit following, and that
participant has an age-up click before it that is not yet announced. A click is an age-up
`research-queued` event this module emitted, so a repeated click of one age counts once. The age is
that of the one click awaiting its announcement; the message text is not read for it. Any other chat
operation stays `chat`, a marked one with no click before it included, except as below.

A player can click an age only after reaching the one before, so an announcement that meets two or
more clicks awaiting theirs says that one announcement is missing or late, and which age this one
names cannot be told. It yields no event, neither `age-reached` nor `chat`, and is counted as
`unlabelled_ages`. Announcements may then still be owed for the clicks it met, so nothing more is
labelled for that participant: every later marked message of theirs is counted the same way,
whatever is clicked afterwards. The arrivals labelled before it stand.

Stock checkpoints (008 FR-045)
------------------------------
When the recording's bytes are given, `checkpoints.CheckpointReader` walks them in step with the
`Sync` operations, and a sync that carries a checkpoint is followed by one `stock-checkpoint` event
per participant still playing, in slot order, at the clock right after that sync. These correspond
to no operation of their own and sit outside the equation above. Where the reading stops, the
clock is recorded as `Accounting.checkpoints_stopped_at_ms` and the rest of the stream is
unchanged.

Chat and the message text
-------------------------
A chat operation is one JSON string holding the sender, the channel and the message. The text
cannot be avoided on the way to the other two, so it is parsed and then discarded here: neither it
nor `messageAGP`, of which only whether it carries the sender's mark is kept, is bound to a name
that outlives `_decode_chat`, and neither appears in an event, an exception message or a log line
(this module logs nothing). A string that is not the expected JSON object is counted as
`unseated` (it names no seated participant, and `undecoded` requires one), never quoted. The
channel is the game's integer, carried as its decimal string; the first two recordings only show
channel 0, the third (build 185872) carries one message on channel 1, and the names of the channels
cannot be established from them, so none is invented.

Every action the adapter does not decode is emitted as `undecoded`, carrying the engine's own label
(for a `Game` command, the wheel's name for the inner command) and the payload length the wheel
reports — never dropped, never guessed at. The object lists of the unit commands are read by
`object_lists` (008 FR-030); a payload that does not fit its layout yields an empty list. Market
and deletion are decoded (T626a) from raw payloads, and fall back to `undecoded` when a payload
does not fit the layout found empirically.
"""

from __future__ import annotations

import json
import struct
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final, cast

from aoe2stats_core.replay.events import (
    AgeReachedPayload,
    BuildingPlacedPayload,
    CanonicalEvent,
    ChatPayload,
    EventKind,
    MarketTransactionPayload,
    MatchEndedPayload,
    MatchStartedPayload,
    ObjectDeletedPayload,
    ParticipantEntry,
    Position,
    ResearchQueuedPayload,
    ResearchRepeatedPayload,
    StartingAttributesPayload,
    StockCheckpointPayload,
    UndecodedPayload,
    UnitQueuedPayload,
    UnitsCommandedPayload,
    UnitUnqueuedPayload,
)
from aoe2stats_core.replay.validation import EngineParseError
from aoe2stats_replay_engine.checkpoints import CheckpointReader
from aoe2stats_replay_engine.object_lists import (
    BUILDING_LABELS,
    CONTAINER_LABELS,
    object_list,
    raw_payload,
)
from aoe2stats_replay_engine.starting import decode_starting_attributes, inflate_header

# `Build.data[4:12]` is the placement position, two little-endian 32-bit floats in tiles. Found
# empirically, like the building identifier at `[12:16]` in `aoe2rec.decode_build_action`: every
# placement in both committed recordings falls inside the map's own dimensions, and the first one
# (12.0, 69.0) lies beside the same player's first movement command (17.8, 73.3). Pinned by
# `tests/test_canonical.py`.
_BUILD_POSITION_OFFSET = 4
_BUILD_POSITION_STRUCT = struct.Struct("<ff")
_BUILD_ID_OFFSET = 12
_BUILD_ID_STRUCT = struct.Struct("<I")

# Market and deletion (T626a, FR-014). The wheel returns Sell, Buy and Delete as raw bytes; the
# layouts below were found by sweeping every byte position of every instance in both committed
# recordings (107 + 115 transactions, 59 deletions), not read from documentation:
#
#   Sell/Buy  8 bytes  `<h resource> <h amount> <I market object id>`
#   Delete    4 bytes  `<I object id>`
#
# What the sweep established, and how:
# - Byte 1 and byte 3 are zero in all 222 transactions; bytes 4..7 are a stable per-market id (five
#   distinct ones in the first recording, three in the second, each used by one player). Two of
#   those ids reappear as `Delete` payloads later, each after the market's last transaction — the
#   same object, so the position is the market's object id. Three more are named by the same
#   player's other commands, the rest by none (a market can go unnamed).
# - Delete has no other bytes. 18 of the 59 ids are named by the same recording's move, interact,
#   order, research or transaction commands *before* the delete and none is named more than two
#   seconds *after* it; no id is deleted twice; all lie inside the range of ids the recording
#   itself uses. That is what an object id does and what a random u32 would not.
# - Direction is the wheel's own action label (Sell / Buy), not a payload field.
# - Resource is only ever 0, 1 or 2 (gold never appears: it is the market's counter-currency), the
#   three tradeable resources in the game's attribute order food, wood, stone. The value set is
#   verified against the recordings; the *names* are the game's own enumeration, which the
#   recordings cannot confirm by themselves (aoc-mgz reads the same layout with the same names).
# - Amount is only ever 1 or 5: one click and one shift-click. It is a count of market steps, not
#   a resource quantity, and is published unmultiplied as `MarketTransactionPayload.steps`: the
#   step's size in resource units (100) is the game's fixed constant, not carried by any
#   recording, so multiplying it is not this decoder's job (FR-014, FR-012). That multiplication
#   belongs to 008's reconstruction layer, behind a versioned constant that can gap.
#
# A payload that does not fit (length, unknown resource code, non-positive step count) is emitted
# as `undecoded`, never decoded from a guess.
_MARKET_STRUCT = struct.Struct("<hhI")
_MARKET_RESOURCES: Mapping[int, str] = {0: "food", 1: "wood", 2: "stone"}
_DELETE_STRUCT = struct.Struct("<I")

_MOVE = "move"
_INTERACT = "interact"
_ORDER = "order"

_Payload = Mapping[str, object]

# The research that is a click for an age, by technology identifier.
_AGE_OF_TECHNOLOGY: Mapping[int, str] = {101: "feudal", 102: "castle", 103: "imperial"}

# Command kinds given to units whose ids are not among the fields the wheel decodes: each becomes
# `units-commanded`, its ids read from the raw payload. Deliberately absent: `Transform` (what its
# object is, is not established), `Sell`/`Buy`/`Delete` (decoded, T626a), `Flare`, `TownBell`,
# `ToggleGate`, `Unknown45` (a gather point set on several buildings), `Game` and anything the
# wheel cannot name, which stay `undecoded`.
_UNIT_COMMANDS: Mapping[str, str] = {
    "Formation": "formation",
    "Stance": "stance",
    "Patrol": "patrol",
    "Stop": "stop",
    "Gatherpoint": "gatherpoint",
    "Release": "release",
    "Wall": "wall",
    "Repair": "repair",
    "BackToWork": "back-to-work",
    "Autoscout": "autoscout",
    "DeAttackMove": "attack-move",
    "AttackGround": "attack-ground",
    "Follow": "follow",
    "Unknown44": "command-44",
}


@dataclass(slots=True)
class Accounting:
    """Counts of the operations that yield no event, by reason. See the module docstring.

    Since a repeated research is an event (008), only a repeated resignation could collapse.
    """

    collapsed: int = 0
    after_exit: int = 0
    unseated: int = 0
    # A top-level operation kind this module has no case for (FR-019): never an abort, and never a
    # guess at a participant for a shape nothing here has established.
    unknown_operation: int = 0
    # Announcements that cannot be labelled: the first of a participant to meet several clicked ages
    # awaiting one, and every later marked message of that participant.
    unlabelled_ages: int = 0
    # Every action operation naming a seated participant, before collapse and before the exit rule.
    # It is a measurement, not a drop reason, so it is left out of equality and of the equation.
    # The timeline's published `actions` figure is this count, which no event stream can supply.
    raw_actions: dict[int, int] = field(default_factory=dict, compare=False)
    # The clock from which the recording's stock checkpoints could not be read, or `None` when
    # they all were, or none was asked for. It drops no operation, so it too stays out.
    checkpoints_stopped_at_ms: int | None = field(default=None, compare=False)


class _Exits:
    """What is carried across operations besides the clock: the two first-occurrence rules, the
    exit rule, the clicked ages awaiting their announcement and who can no longer be labelled."""

    def __init__(self) -> None:
        self._researched: set[tuple[int, int]] = set()
        self._resigned: set[int] = set()
        self._unannounced: dict[int, list[str]] = {}
        self._unlabellable: set[int] = set()

    def clicked_age(self, participant: int, age: str) -> None:
        self._unannounced.setdefault(participant, []).append(age)

    def expects_announcement(self, participant: int) -> bool:
        """Whether a marked message of the participant's is an announcement."""
        return participant in self._unannounced or participant in self._unlabellable

    def take_announced_age(self, participant: int) -> str | None:
        """The age the expected announcement names, or `None` when it cannot be told."""
        pending = self._unannounced.pop(participant, [])
        if participant in self._unlabellable or len(pending) > 1:
            self._unlabellable.add(participant)
            return None
        return pending[0]

    def has_exited(self, participant: int) -> bool:
        return participant in self._resigned

    def first_research(self, participant: int, technology_id: int) -> bool:
        key = (participant, technology_id)
        if key in self._researched:
            return False
        self._researched.add(key)
        return True

    def first_resignation(self, participant: int) -> bool:
        if participant in self._resigned:
            return False
        self._resigned.add(participant)
        return True


def _ints(value: object) -> tuple[int, ...]:
    return tuple(cast(Sequence[int], value))


def _building_placed(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent:
    data = raw_payload(payload)
    if len(data) < _BUILD_ID_OFFSET + _BUILD_ID_STRUCT.size:
        return _undecoded("Build", clock, player, payload)
    x, y = _BUILD_POSITION_STRUCT.unpack_from(data, _BUILD_POSITION_OFFSET)
    (building_id,) = _BUILD_ID_STRUCT.unpack_from(data, _BUILD_ID_OFFSET)
    return CanonicalEvent(
        clock_ms=clock,
        kind=EventKind.BUILDING_PLACED,
        participant=player,
        payload=BuildingPlacedPayload(
            building_id=building_id,
            position=Position(x=x, y=y),
            builder_objects=object_list("Build", data),
        ),
    )


def _unit_queued(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent | None:
    # One command is one event. A command may name several producing buildings: all of them are
    # carried in `building_objects`, in the engine's order, and `building_object` is the first.
    building_objects = _ints(payload["building_ids"])
    if not building_objects:
        # No producing building to name: undecoded rather than dropped (FR-019).
        return _undecoded("DeQueue", clock, player, payload)
    return CanonicalEvent(
        clock_ms=clock,
        kind=EventKind.UNIT_QUEUED,
        participant=player,
        payload=UnitQueuedPayload(
            unit_id=cast(int, payload["unit_id"]),
            building_type=cast(int, payload["building_type"]),
            building_object=building_objects[0],
            count=cast(int, payload["amount"]),
            building_objects=tuple(building_objects),
        ),
    )


def _unit_unqueued(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent:
    # No recording carries a top-level cancellation, so its payload layout is unproven: read the two
    # fields the old timeline extractor read, and only when both are integers. Anything else is
    # `undecoded` rather than a guess.
    unit_id, amount = payload.get("unit_id"), payload.get("amount")
    if not (_is_int(unit_id) and _is_int(amount)):
        return _undecoded("Unqueue", clock, player, payload)
    return CanonicalEvent(
        clock_ms=clock,
        kind=EventKind.UNIT_UNQUEUED,
        participant=player,
        payload=UnitUnqueuedPayload(unit_id=cast(int, unit_id), count=cast(int, amount)),
    )


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _research_queued(clock: int, player: int, payload: _Payload, state: _Exits) -> CanonicalEvent:
    technology_id = cast(int, payload["technology_type"])
    building = cast(int, payload["building_id"])
    buildings = _ints(payload.get("building_ids") or (building,))
    if not state.first_research(player, technology_id):
        return CanonicalEvent(
            clock_ms=clock,
            kind=EventKind.RESEARCH_REPEATED,
            participant=player,
            payload=ResearchRepeatedPayload(technology_id, building, buildings),
        )
    age = _AGE_OF_TECHNOLOGY.get(technology_id)
    if age is not None:
        state.clicked_age(player, age)
    return CanonicalEvent(
        clock_ms=clock,
        kind=EventKind.RESEARCH_QUEUED,
        participant=player,
        payload=ResearchQueuedPayload(technology_id, building, buildings),
    )


def _resigned(clock: int, player: int, _: _Payload, state: _Exits) -> CanonicalEvent | None:
    if not state.first_resignation(player):
        return None
    return CanonicalEvent(clock_ms=clock, kind=EventKind.PARTICIPANT_RESIGNED, participant=player)


def _commanded(
    clock: int, player: int, command_class: str, unit_objects: object, target: int | Position | None
) -> CanonicalEvent:
    return CanonicalEvent(
        clock_ms=clock,
        kind=EventKind.UNITS_COMMANDED,
        participant=player,
        payload=UnitsCommandedPayload(
            command_class=command_class, unit_objects=_ints(unit_objects), target=target
        ),
    )


def _move(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent:
    target = Position(x=cast(float, payload["x"]), y=cast(float, payload["y"]))
    return _commanded(clock, player, _MOVE, payload["unit_ids"], target)


def _interact(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent:
    return _commanded(
        clock, player, _INTERACT, payload["unit_ids"], cast(int, payload["target_id"])
    )


def _order(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent:
    # `building_id` is -1 when the order names no building: no target then, never a stand-in.
    building = cast(int, payload["building_id"])
    return _commanded(
        clock, player, _ORDER, payload["object_ids"], building if building >= 0 else None
    )


def _market(direction: str, label: str) -> _ActionMapper:
    def decode(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent:
        data = bytes(cast(Sequence[int], payload["data"]))
        if len(data) == _MARKET_STRUCT.size:
            resource, steps, _market_object = _MARKET_STRUCT.unpack(data)
            name = _MARKET_RESOURCES.get(resource)
            if name is not None and steps > 0:
                return CanonicalEvent(
                    clock_ms=clock,
                    kind=EventKind.MARKET_TRANSACTION,
                    participant=player,
                    payload=MarketTransactionPayload(
                        direction=direction, resource=name, steps=steps
                    ),
                )
        return _undecoded(label, clock, player, payload)

    return decode


def _deleted(clock: int, player: int, payload: _Payload, _: _Exits) -> CanonicalEvent:
    data = bytes(cast(Sequence[int], payload["data"]))
    if len(data) != _DELETE_STRUCT.size:
        return _undecoded("Delete", clock, player, payload)
    (object_id,) = _DELETE_STRUCT.unpack(data)
    return CanonicalEvent(
        clock_ms=clock,
        kind=EventKind.OBJECT_DELETED,
        participant=player,
        payload=ObjectDeletedPayload(object_id=object_id),
    )


_ActionMapper = Callable[[int, int, _Payload, _Exits], CanonicalEvent | None]

# Keyed by the wheel's own action label. Anything absent goes to `_unmapped_action`.
_ACTION_MAPPERS: Mapping[str, _ActionMapper] = {
    "Build": _building_placed,
    "DeQueue": _unit_queued,
    "Unqueue": _unit_unqueued,
    "FarmUnqueue": _unit_unqueued,
    "FishtrapUnqueue": _unit_unqueued,
    "Research": _research_queued,
    "Resign": _resigned,
    "Move": _move,
    "Interact": _interact,
    "Order": _order,
    "Sell": _market("sell", "Sell"),
    "Buy": _market("buy", "Buy"),
    "Delete": _deleted,
}


def _undecoded(label: str, clock: int, player: int, payload: _Payload) -> CanonicalEvent:
    return CanonicalEvent(
        clock_ms=clock,
        kind=EventKind.UNDECODED,
        participant=player,
        payload=UndecodedPayload(
            operation=label, payload_length=cast(int, payload["action_length"])
        ),
    )


def _unmapped_action(clock: int, player: int, label: str, payload: _Payload) -> CanonicalEvent:
    """Every action the adapter does not decode: never dropped, never guessed at (FR-019)."""
    command_class = _UNIT_COMMANDS.get(label)
    if command_class is not None:
        ids = object_list(label, raw_payload(payload))
        return CanonicalEvent(
            clock_ms=clock,
            kind=EventKind.UNITS_COMMANDED,
            participant=player,
            payload=UnitsCommandedPayload(
                command_class=command_class,
                unit_objects=ids if label not in BUILDING_LABELS | CONTAINER_LABELS else (),
                building_objects=ids if label in BUILDING_LABELS else (),
                container_objects=ids if label in CONTAINER_LABELS else (),
            ),
        )
    if label == "Game":
        # The wheel's own name for the inner command (`FarmAutoqueue`, ...) is the engine's label.
        inner = cast(Mapping[str, object], payload["game_command"])
        label = next(iter(inner), label)
    return _undecoded(label, clock, player, payload)


def _carries_mark(value: object, sender: int) -> bool:
    """Whether `messageAGP` begins with the game's mark naming `sender` (module docstring)."""
    mark = f"@#{sender}<player_id,{sender}"
    return (
        isinstance(value, str)
        and value.startswith(mark)
        and not value[len(mark) : len(mark) + 1].isdigit()
    )


def _decode_chat(body: _Payload) -> tuple[int, str, bool] | None:
    """Parse a chat operation into `(sender, channel, marked)`, discarding both text fields.

    Returns None when the string is not the expected object. No exception raised here quotes the
    text: `json` errors are swallowed and nothing is logged.
    """
    try:
        fields = json.loads(cast(str, body["text"]))
    except ValueError:
        return None
    if not isinstance(fields, dict):
        return None
    sender, channel = fields.get("player"), fields.get("channel")
    for value in (sender, channel):
        if not isinstance(value, int) or isinstance(value, bool):
            return None
    return (
        cast(int, sender),
        str(channel),
        _carries_mark(fields.get("messageAGP"), cast(int, sender)),
    )


def _match_ended(clock: int, operation: _Payload) -> CanonicalEvent:
    blocks = cast(Sequence[Mapping[str, object]], operation["blocks"])
    for block in blocks:
        if "WorldTime" in block:
            world_time = cast(Mapping[str, object], block["WorldTime"])
            return CanonicalEvent(
                clock_ms=clock,
                kind=EventKind.MATCH_ENDED,
                payload=MatchEndedPayload(final_clock_ms=cast(int, world_time["world_time"])),
            )
    raise EngineParseError("PostGame block carries no WorldTime entry")


def _seated(parsed: Mapping[str, object]) -> frozenset[int]:
    """The participants: the slots the wheel lists in the game settings, by `player_number`.

    An action naming any other id belongs to no participant and yields no event.
    """
    zheader = cast(Mapping[str, object], parsed["zheader"])
    settings = cast(Mapping[str, object], zheader["game_settings"])
    players = cast(Sequence[Mapping[str, object]], settings["players"])
    return frozenset(cast(int, player["player_number"]) for player in players)


# The lobby presets research.md D1 found already named in the wheel's own output, beside the
# resolved map (which gets `MatchStartedPayload.map_name`, T629a). Carried as decimal strings, like
# the chat channel above: naming what these integers mean is the knowledge base's job, not this
# adapter's, so nothing here is translated, only read.
_LOBBY_PRESET_FIELDS: tuple[str, ...] = (
    "starting_resources_id",
    "starting_age_id",
    "map_size",
    "population_limit",
)


#: The DE lobby's own sentinel for "no team" (`resolved_team_id`) — measured directly against
#: `mgz` (the secondary parser)'s own `summary/teams.py`, which documents `header.de.players[i].
#: resolved_team_id` as "0: empty slot, 1: no team, n: n - 1 = team number" and reads exactly `1`
#: as "give this player their own team, shared with nobody" (never a shared "team 0"). Measured on
#: both committed recordings: `AgeIIDE_Replay_500546441.zip` (a locked 1v1) carries `2` and `3`, one
#: real team each, not `1` — a 1v1 lobby still assigns each player a distinct real team number here,
#: it does not use the "no team" sentinel; `AgeIIDE_Replay_504695319.zip` (a 2v2) carries `2, 3, 2,
#: 3, `pairing slots 1&3 and slots 2&4. Neither committed recording exercises the sentinel itself
#: (an FFA or "no teams" lobby setting), so `_TEAM_SENTINEL_NO_TEAM`'s translation to `None` is
#: measured against `mgz`'s documented reading, not against a committed fixture — `events.py`'s own
#: `ParticipantEntry.team` docstring records why `None`, not `0` or the raw `1` itself, is this
#: adapter's chosen representation.
_TEAM_SENTINEL_NO_TEAM: Final[int] = 1


def _match_started(parsed: Mapping[str, object]) -> CanonicalEvent:
    """`match-started`: the header's own event, at clock zero, corresponding to no operation.

    Build, the resolved map, the lobby presets and the seated participants are read unchanged from
    the same `zheader`/`game_settings` fields `_seated` already reads (FR-016) — never derived,
    never guessed. Observers and empty slots are absent from `participants`, not present and
    silent: `game_settings["players"]` already excludes both (`_seated`'s own docstring).
    Civilisations are carried as the game's integer identifier, never a name — naming is the
    knowledge base's job.

    **T652v: each participant's team** is read from the same player record's `resolved_team_id` —
    the game's own post-random-assignment team, not `selected_team_id` (what the player picked in
    the lobby before random-team resolution ran; both fields agree on both committed recordings,
    but `resolved_team_id` is what actually held during the match, so it is the one this adapter
    reads). `_TEAM_SENTINEL_NO_TEAM` (`1`, "no team") is translated to `None` here — never carried
    through as the literal integer `1`, and never defaulted to `0` — so two participants who are
    each, individually, on no team at all are never read downstream as sharing a team with one
    another (`events.py`'s own `ParticipantEntry.team` docstring).
    """
    zheader = cast(Mapping[str, object], parsed["zheader"])
    game_settings = cast(Mapping[str, object], zheader["game_settings"])
    raw_players = cast(Sequence[Mapping[str, object]], game_settings["players"])
    participants = tuple(
        ParticipantEntry(
            slot=cast(int, player["player_number"]),
            civilisation=cast(int, player["civ_id"]),
            team=(
                None
                if cast(int, player["resolved_team_id"]) == _TEAM_SENTINEL_NO_TEAM
                else cast(int, player["resolved_team_id"])
            ),
        )
        for player in sorted(raw_players, key=lambda player: cast(int, player["player_number"]))
    )
    lobby_presets = {field: str(game_settings[field]) for field in _LOBBY_PRESET_FIELDS}
    return CanonicalEvent(
        clock_ms=0,
        kind=EventKind.MATCH_STARTED,
        payload=MatchStartedPayload(
            build=cast(int, zheader["build"]),
            map_name=str(cast(int, game_settings["resolved_map_id"])),
            lobby_presets=lobby_presets,
            participants=participants,
        ),
    )


# The engine's `player_type` of a human participant: the only players with a name anchored in the
# header, and the only ones that get a `starting-attributes` event.
_HUMAN_PLAYER_TYPE = 2


def _starting_attributes(
    parsed: Mapping[str, object], recording: bytes
) -> Iterator[CanonicalEvent]:
    """One `starting-attributes` event per human participant, ordered by slot, at clock zero.

    The values come from `decode_starting_attributes` over the inflated header bytes of `recording`,
    not from the engine's output: only the human's name and slot are read from the engine. The
    header is inflated only when a human is seated, so a chapter with none needs no header at all.

    The starting attributes are an optional datum, so an unreadable one is a gap and never a
    refusal of the recording (FR-009, FR-026): a header that does not inflate yields no starting
    events, and a participant whose name anchor is absent or ambiguous, or whose values are not
    finite non-negative whole numbers, yields no event of their own. Every other event of the
    stream is unaffected. Nothing is logged: the only candidates would be the header bytes and the
    player's name.
    """
    zheader = cast(Mapping[str, object], parsed["zheader"])
    game_settings = cast(Mapping[str, object], zheader["game_settings"])
    players = cast(Sequence[Mapping[str, object]], game_settings["players"])
    humans = sorted(
        (player for player in players if player.get("player_type") == _HUMAN_PLAYER_TYPE),
        key=lambda player: cast(int, player["player_number"]),
    )
    if not humans:
        return
    try:
        header = inflate_header(recording)
    except EngineParseError:
        return
    for player in humans:
        try:
            values = decode_starting_attributes(header, cast(str, player["name"]))
        except EngineParseError:
            continue
        yield CanonicalEvent(
            clock_ms=0,
            kind=EventKind.STARTING_ATTRIBUTES,
            participant=cast(int, player["player_number"]),
            payload=StartingAttributesPayload(values=values),
        )


def canonical_events(
    parsed: Mapping[str, object],
    accounting: Accounting | None = None,
    *,
    recording: bytes | None = None,
) -> Iterator[CanonicalEvent]:
    """Yield the canonical events of one parsed replay, in stream order, in one pass.

    Pass an `Accounting` to have every deliberately dropped operation counted by reason.
    `match-started` (T629a) is always first, at clock zero: it comes from the header and
    corresponds to no operation, so it is never counted in `tally`. When the `recording`'s bytes
    are given, the `starting-attributes` events follow it (contracts/canonical-events-amendment.md);
    they correspond to no operation either, and neither do the `stock-checkpoint` events that
    follow their sync. Without them none of either is emitted: `parsed` holds neither.
    """
    yield _match_started(parsed)
    if recording is not None:
        yield from _starting_attributes(parsed, recording)
    tally = accounting if accounting is not None else Accounting()
    seated = _seated(parsed)
    state = _Exits()
    clock = 0
    checkpoints = None if recording is None else CheckpointReader(recording, seated)
    operations = cast(Sequence[Mapping[str, object]], parsed["operations"])
    for position, operation in enumerate(operations):
        kind = next(iter(operation))
        body = cast(_Payload, operation[kind])
        if kind == "Sync":
            clock += cast(int, body["time_increment"])
            if checkpoints is None:
                continue
            for participant, total in checkpoints.at_sync(clock, state.has_exited):
                yield CanonicalEvent(
                    clock_ms=clock,
                    kind=EventKind.STOCK_CHECKPOINT,
                    participant=participant,
                    payload=StockCheckpointPayload(total=total),
                )
            tally.checkpoints_stopped_at_ms = checkpoints.stopped_at_ms
        elif kind == "Viewlock":
            continue
        elif kind == "Pregame":
            # The 0.1.22+ wheel's old `meta` block, as the chapter's first operation (T672). It
            # produces no event, deliberately: nothing in it is intent. Its `rec_owner` is not the
            # point of view either, despite the name (T672a, measured in
            # `tests/fixtures/replays/README.md`), and the point of view is
            # `zheader.replay.rec_player`, read by `aoe2rec._point_of_view_profile_id` for the
            # timeline and carried by no canonical event; the other fields are engine framing
            # (checksum interval, multiplayer, sequence numbers). Emitting an event would also move
            # every committed canonical golden, which the upgrade must not do. Like `Viewlock` it is
            # known and consumed, not a drop reason, so it is not an `unknown_operation`. It opens
            # the chapter exactly once: a second one, or one anywhere but first, is a shape nothing
            # here has measured, and is refused rather than silently counted (T672a).
            if position != 0:
                raise EngineParseError(
                    f"a Pregame operation at position {position}: it must be the chapter's "
                    "first operation, and the only one"
                )
            continue
        elif kind == "PostGame":
            yield _match_ended(clock, body)
        elif kind == "Chat":
            decoded = _decode_chat(body)
            if decoded is None:
                # No sender can be read, so the chat names no seated participant.
                tally.unseated += 1
                continue
            sender, channel, marked = decoded
            if sender not in seated:
                tally.unseated += 1
            elif state.has_exited(sender):
                tally.after_exit += 1
            elif marked and state.expects_announcement(sender):
                age = state.take_announced_age(sender)
                if age is None:
                    tally.unlabelled_ages += 1
                    continue
                yield CanonicalEvent(
                    clock_ms=clock,
                    kind=EventKind.AGE_REACHED,
                    participant=sender,
                    payload=AgeReachedPayload(age=age),
                )
            else:
                yield CanonicalEvent(
                    clock_ms=clock,
                    kind=EventKind.CHAT,
                    participant=sender,
                    payload=ChatPayload(channel=channel),
                )
        elif kind == "Action":
            action_data = cast(Mapping[str, _Payload], body["action_data"])
            label, payload = next(iter(action_data.items()))
            player = cast(int, payload["player_id"])
            if player not in seated:
                tally.unseated += 1
                continue
            tally.raw_actions[player] = tally.raw_actions.get(player, 0) + 1
            if state.has_exited(player):
                tally.after_exit += 1
                continue
            mapper = _ACTION_MAPPERS.get(label)
            event = (
                _unmapped_action(clock, player, label, payload)
                if mapper is None
                else mapper(clock, player, payload, state)
            )
            if event is None:
                tally.collapsed += 1
            else:
                yield event
        else:
            # A top-level kind this module has no case for — a future wheel upgrade or patch, not
            # a malformed operation of a kind already known — is named in the accounting (FR-019)
            # rather than aborting the whole match (docs/risks.md R3). Its shape is unestablished,
            # so no participant is guessed and no `undecoded` event is emitted for it.
            tally.unknown_operation += 1
