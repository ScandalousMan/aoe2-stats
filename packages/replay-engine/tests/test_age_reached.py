"""The `age-reached` event: the game's own announcement of an age (008 T986, FR-042, FR-046).

`contracts/canonical-events-amendment.md`, "`age-reached` reads the game's announcement". A chat
operation is an announcement when its `messageAGP` begins `@#N<player_id,N`, N being the sender,
and that participant has an age-up click before it that is not yet announced. The message text is
never read, and no text leaves the decoder.

The message text of the committed recordings is personal data: the tests on recordings take a path
and keep only clocks, slots and ages, so a failure report never shows any of it.

A test with no marker guards behaviour that already holds and must keep holding.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import cast

import pytest
from test_canonical import (
    _RECORDINGS,
    _act,
    _canonical_stream,
    _drop_match_started,
    _operations,
    _parse,
    _research,
    _stream,
    _sync,
)

from aoe2stats_core.replay.events import CanonicalEvent, EventKind, StreamReport
from aoe2stats_core.truth.tiers import Tier
from aoe2stats_replay_engine import aoe2rec
from aoe2stats_replay_engine.canonical import Accounting, canonical_events

_AGE_REACHED = "age-reached"
_AGE_OF_TECHNOLOGY = {101: "feudal", 102: "castle", 103: "imperial"}
_MARK = re.compile(r"@#(\d+)<player_id,(\d+)(?!\d)")
_SENTINEL = "s3ntinel-do-not-leak"

_Arrival = tuple[int, int, str]  # clock_ms, participant, age

# Measured on the committed recordings (docs/data-sources.md §2).
_EXPECTED: Mapping[str, tuple[_Arrival, ...]] = {
    "AgeIIDE_Replay_500546441": (
        (531661, 1, "feudal"),
        (533481, 2, "feudal"),
        (1075568, 1, "castle"),
        (1328249, 2, "castle"),
        (2232906, 2, "imperial"),
        (2260323, 1, "imperial"),
    ),
    # The recorder's language is German: nothing here translates it.
    "AgeIIDE_Replay_504695319": (
        (601753, 2, "feudal"),
        (636529, 1, "feudal"),
        (654869, 3, "feudal"),
        (694295, 4, "feudal"),
        (905643, 2, "castle"),
        (1007700, 4, "castle"),
        (1101723, 3, "castle"),
        (1139622, 1, "castle"),
        (2073437, 2, "imperial"),
        (2230531, 4, "imperial"),
        (2541781, 3, "imperial"),
        (2640901, 1, "imperial"),
    ),
    "AgeIIDE_Replay_511523321": (
        (530569, 2, "feudal"),
        (533780, 1, "feudal"),
        (1217346, 1, "castle"),
        (1290588, 2, "castle"),
    ),
}

# The message of 511523321 that imitates an announcement: clock, sender (docs/data-sources.md §2).
_IMITATION = (104, 2)


@pytest.fixture(params=_RECORDINGS, ids=lambda p: p.stem)
def recording_path(request: pytest.FixtureRequest) -> Path:
    return cast(Path, request.param)


# --- helpers ------------------------------------------------------------------------------------


def _mark(named: int, sender_prefix: int | None = None) -> str:
    prefix = named if sender_prefix is None else sender_prefix
    return f"@#{prefix}<player_id,{named},0> announcement"


def _message(player: int, *, text: str = "hello", **extra: object) -> dict[str, object]:
    """A chat operation. `messageAGP` is present only when passed, so it can also be missing."""
    body = json.dumps(
        {"player": player, "channel": 0, "message": text, "tauntNumber": 0, **extra},
    )
    return {"Chat": {"padding": (255, 255, 255, 255), "text": body}}


def _announce(player: int, *, text: str = "hello") -> dict[str, object]:
    return _message(player, text=text, messageAGP=_mark(player))


def _run(
    *operations: dict[str, object], accounting: Accounting | None = None
) -> list[CanonicalEvent]:
    return list(_drop_match_started(canonical_events(_stream(*operations), accounting)))


def _payload(event: CanonicalEvent) -> dict[str, object]:
    assert event.payload is not None
    return dataclasses.asdict(event.payload)


def _summary(events: list[CanonicalEvent]) -> list[tuple[str, int | None, int, str | None]]:
    """(kind, participant, clock, age) of the chat and `age-reached` events, in stream order."""
    return [
        (
            e.kind.value,
            e.participant,
            e.clock_ms,
            cast(str, _payload(e).get("age")) if e.kind.value == _AGE_REACHED else None,
        )
        for e in events
        if e.kind.value in (_AGE_REACHED, "chat")
    ]


def _arrivals(events: list[CanonicalEvent]) -> list[_Arrival]:
    return [
        (e.clock_ms, cast(int, e.participant), cast(str, _payload(e)["age"]))
        for e in events
        if e.kind.value == _AGE_REACHED
    ]


def _seated_slots(parsed: Mapping[str, object]) -> set[int]:
    zheader = cast(Mapping[str, Mapping[str, object]], parsed["zheader"])
    players = cast(list[Mapping[str, int]], zheader["game_settings"]["players"])
    return {p["player_number"] for p in players}


def _derive(path: Path) -> tuple[list[_Arrival], int]:
    """From the raw operations alone: the announced arrivals, and the number of chat operations a
    seated participant sent before resigning (each is one `chat` event today). No text is kept."""
    parsed = _parse(path)
    seated = _seated_slots(parsed)
    clock = 0
    chats = 0
    resigned: set[int] = set()
    clicked: set[tuple[int, int]] = set()
    pending: dict[int, list[str]] = {}
    lost: set[int] = set()
    arrivals: list[_Arrival] = []
    for operation in _operations(parsed):
        if "Sync" in operation:
            clock += cast(Mapping[str, int], operation["Sync"])["time_increment"]
        elif "Action" in operation:
            action = cast(Mapping[str, Mapping[str, Mapping[str, int]]], operation["Action"])
            label, payload = next(iter(action["action_data"].items()))
            player = payload["player_id"]
            if label == "Resign":
                resigned.add(player)
            elif label == "Research" and player not in resigned:
                technology = payload["technology_type"]
                if technology in _AGE_OF_TECHNOLOGY and (player, technology) not in clicked:
                    clicked.add((player, technology))
                    pending.setdefault(player, []).append(_AGE_OF_TECHNOLOGY[technology])
        elif "Chat" in operation:
            fields = json.loads(cast(Mapping[str, str], operation["Chat"])["text"])
            sender = fields["player"]
            if sender not in seated or sender in resigned:
                continue
            chats += 1
            mark = _MARK.match(fields.get("messageAGP") or "")
            if mark and {int(mark[1]), int(mark[2])} == {sender} and sender not in lost:
                waiting = pending.pop(sender, [])
                if len(waiting) == 1:
                    arrivals.append((clock, sender, waiting[0]))
                elif waiting:
                    lost.add(sender)
    return arrivals, chats


# --- the vocabulary -----------------------------------------------------------------------------


def test_age_reached_is_an_observed_event_kind() -> None:
    kind = EventKind["AGE_REACHED"]

    assert kind.value == _AGE_REACHED
    assert CanonicalEvent(clock_ms=0, kind=kind, participant=1).tier is Tier.OBSERVED


# --- the committed recordings -------------------------------------------------------------------


def test_the_measured_table_agrees_with_the_raw_operations(recording_path: Path) -> None:
    derived, _ = _derive(recording_path)

    assert derived == list(_EXPECTED[recording_path.stem])


def test_the_table_holds_the_22_announcements() -> None:
    assert sorted(_EXPECTED) == [path.stem for path in _RECORDINGS]
    assert sum(len(arrivals) for arrivals in _EXPECTED.values()) == 22


def test_every_age_up_clicked_is_announced(recording_path: Path) -> None:
    clicked: set[tuple[int, str]] = set()
    for operation in _operations(_parse(recording_path)):
        if "Action" in operation:
            action = cast(Mapping[str, Mapping[str, Mapping[str, int]]], operation["Action"])
            label, payload = next(iter(action["action_data"].items()))
            if label == "Research" and payload["technology_type"] in _AGE_OF_TECHNOLOGY:
                age = _AGE_OF_TECHNOLOGY[payload["technology_type"]]
                clicked.add((payload["player_id"], age))

    assert clicked == {(player, age) for _, player, age in _EXPECTED[recording_path.stem]}


def test_every_announcement_of_a_recording_is_an_arrival_and_nothing_else_is(
    recording_path: Path,
) -> None:
    events = _canonical_stream(recording_path)

    assert _arrivals(events) == list(_EXPECTED[recording_path.stem])
    assert all(
        set(_payload(e)) == {"age"} and e.tier is Tier.OBSERVED
        for e in events
        if e.kind.value == _AGE_REACHED
    )


def test_an_arrival_takes_the_place_of_one_chat_event(recording_path: Path) -> None:
    derived, chats_before = _derive(recording_path)
    kinds = [e.kind.value for e in _canonical_stream(recording_path)]

    assert (kinds.count("chat"), kinds.count(_AGE_REACHED)) == (
        chats_before - len(derived),
        len(_EXPECTED[recording_path.stem]),
    )


def test_conservation_holds_with_an_arrival_counted_in_place_of_a_chat(
    recording_path: Path,
) -> None:
    parsed = _parse(recording_path)
    operations = _operations(parsed)
    accounting = Accounting()
    events = list(canonical_events(parsed, accounting))
    consumed = sum(1 for op in operations if {"Sync", "Viewlock", "Pregame"} & set(op))
    dropped = (
        accounting.collapsed
        + accounting.after_exit
        + accounting.unseated
        + accounting.unknown_operation
        + accounting.unlabelled_ages
    )
    match_started = sum(1 for e in events if e.kind is EventKind.MATCH_STARTED)
    arrivals = sum(1 for e in events if e.kind.value == _AGE_REACHED)
    total = len(events) - match_started + consumed + dropped
    operation_count = len(operations)

    assert (total, arrivals) == (operation_count, len(_EXPECTED[recording_path.stem]))


def test_the_imitation_of_an_announcement_stays_a_chat() -> None:
    (path,) = [p for p in _RECORDINGS if p.stem == "AgeIIDE_Replay_511523321"]
    clock, sender = _IMITATION

    at_that_moment = [
        e.kind.value
        for e in _canonical_stream(path)
        if (e.clock_ms, e.participant) == (clock, sender) and e.kind.value in ("chat", _AGE_REACHED)
    ]

    # The sender has two chat messages at that moment; both stay chat.
    assert at_that_moment == ["chat", "chat"]


def test_no_message_text_of_a_recording_reaches_an_event(recording_path: Path) -> None:
    texts: set[str] = set()
    for operation in _operations(_parse(recording_path)):
        if "Chat" in operation:
            fields = json.loads(cast(Mapping[str, str], operation["Chat"])["text"])
            texts.update(
                value
                for key in ("message", "messageAGP")
                if isinstance(value := fields.get(key), str) and len(value) >= 8
            )
    rendered = "\n".join(repr(e) for e in _canonical_stream(recording_path))
    # Counted, not asserted string by string: a failure report must not quote a message.
    leaks = sum(1 for text in texts if text in rendered)

    assert texts
    assert leaks == 0


# --- synthetic streams: what is an announcement -------------------------------------------------


def test_a_marked_message_after_the_click_is_an_arrival_and_not_a_chat() -> None:
    accounting = Accounting()

    events = _run(_sync(100), _research(1, 101), _sync(130000), _announce(1), accounting=accounting)

    assert _summary(events) == [(_AGE_REACHED, 1, 130100, "feudal")]
    assert _payload(events[-1]) == {"age": "feudal"}
    assert accounting == Accounting()


@pytest.mark.parametrize("clicked", [(101, 102), (102, 101), (101, 102, 103)])
def test_an_announcement_with_two_ages_pending_cannot_be_labelled(
    clicked: tuple[int, ...],
) -> None:
    accounting = Accounting()

    events = _run(
        *(_research(1, technology) for technology in clicked),
        _sync(10),
        _announce(1),
        accounting=accounting,
    )

    # No arrival, and not a chat message of the participant either.
    assert _summary(events) == []
    assert accounting == Accounting(unlabelled_ages=1)


def test_after_an_unlabelled_announcement_nothing_more_is_labelled_for_that_participant() -> None:
    accounting = Accounting()

    events = _run(
        _research(1, 101),
        _announce(1),
        _research(1, 102),
        _research(2, 101),
        _research(1, 103),
        _announce(1),  # two clicks pending
        _announce(1),  # none pending: still an announcement that may be owed, not a chat
        _announce(2),
        accounting=accounting,
    )

    assert _summary(events) == [(_AGE_REACHED, 1, 0, "feudal"), (_AGE_REACHED, 2, 0, "feudal")]
    assert accounting == Accounting(unlabelled_ages=2)


def test_a_later_click_of_that_participant_is_not_labelled_either() -> None:
    accounting = Accounting()

    events = _run(
        _research(1, 101),
        _research(1, 102),
        _announce(1),
        _research(1, 103),
        _announce(1),
        accounting=accounting,
    )

    assert _summary(events) == []
    assert accounting == Accounting(unlabelled_ages=2)


_SUBSETS = [tuple(t for i, t in enumerate((101, 102, 103)) if n >> i & 1) for n in range(8)]


@pytest.mark.parametrize("delayed", _SUBSETS, ids=str)
@pytest.mark.parametrize("missing", _SUBSETS, ids=str)
def test_no_label_is_ever_given_at_another_ages_announcement(
    missing: tuple[int, ...], delayed: tuple[int, ...]
) -> None:
    clicks = {101: 100, 102: 300, 103: 500}
    # A delayed announcement comes just after the next age's click; the last age has no next one.
    said = {
        technology: clicks[technology + 1] + 1
        if technology in delayed and technology < 103
        else clock + 100
        for technology, clock in clicks.items()
        if technology not in missing
    }
    timed = sorted(
        [(clock, _research(1, technology)) for technology, clock in clicks.items()]
        + [(clock, _announce(1)) for clock in said.values()],
        key=lambda entry: entry[0],
    )
    operations: list[dict[str, object]] = []
    previous = 0
    for clock, operation in timed:
        operations += [_sync(clock - previous), operation]
        previous = clock

    for clock, _, age in _arrivals(_run(*operations)):
        (technology,) = (t for t, name in _AGE_OF_TECHNOLOGY.items() if name == age)
        assert said.get(technology) == clock, f"{age} labelled at {clock}"


def test_another_participants_pending_clicks_are_not_cleared() -> None:
    events = _run(
        _research(1, 101),
        _research(1, 102),
        _research(2, 101),
        _announce(1),
        _announce(2),
    )

    assert _summary(events) == [(_AGE_REACHED, 2, 0, "feudal")]


def test_an_age_announced_before_the_next_click_is_labelled_each_time() -> None:
    events = _run(
        _research(1, 101),
        _announce(1),
        _research(1, 102),
        _announce(1),
        _research(1, 103),
        _announce(1),
    )

    assert [age for _, _, _, age in _summary(events)] == ["feudal", "castle", "imperial"]


def test_a_repeated_click_of_the_same_age_is_announced_once() -> None:
    events = _run(_research(1, 101), _research(1, 101), _announce(1), _announce(1))

    assert _summary(events) == [(_AGE_REACHED, 1, 0, "feudal"), ("chat", 1, 0, None)]


def test_a_click_repeated_after_the_announcement_is_not_announced_again() -> None:
    events = _run(_research(1, 101), _announce(1), _research(1, 101), _announce(1))

    assert _summary(events) == [(_AGE_REACHED, 1, 0, "feudal"), ("chat", 1, 0, None)]


def test_a_second_marked_message_after_the_only_click_stays_a_chat() -> None:
    events = _run(_research(1, 101), _announce(1), _announce(1))

    assert _summary(events) == [(_AGE_REACHED, 1, 0, "feudal"), ("chat", 1, 0, None)]


@pytest.mark.parametrize(
    "text",
    ["", "advanced to the Imperial Age", "ist in die Ritterzeit vorgerückt", "帝王の時代"],
    ids=["empty", "claims-another-age", "german", "japanese"],
)
def test_the_text_is_never_read(text: str) -> None:
    events = _run(_research(1, 101), _announce(1, text=text))

    assert _summary(events) == [(_AGE_REACHED, 1, 0, "feudal")]


def test_a_marked_message_with_no_click_before_it_stays_a_chat() -> None:
    events = _run(_announce(1), _research(1, 101))

    assert _summary(events) == [("chat", 1, 0, None)]


def test_another_participants_click_does_not_count() -> None:
    events = _run(_research(2, 101), _announce(1))

    assert _summary(events) == [("chat", 1, 0, None)]


def test_a_research_that_is_no_age_up_does_not_count() -> None:
    events = _run(_research(1, 22), _announce(1))

    assert _summary(events) == [("chat", 1, 0, None)]


@pytest.mark.parametrize(
    "agp",
    [_mark(2), _mark(2, sender_prefix=1), _mark(1, sender_prefix=2)],
    ids=["names-another", "only-the-id-is-another", "only-the-prefix-is-another"],
)
def test_a_mark_naming_another_participant_than_the_sender_stays_a_chat(agp: str) -> None:
    events = _run(_research(1, 101), _research(2, 101), _message(1, messageAGP=agp))

    assert _summary(events) == [("chat", 1, 0, None)]


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"messageAGP": None},
        {"messageAGP": 1},
        {"messageAGP": [_mark(1)]},
        {"messageAGP": ""},
        {"messageAGP": "@#1<player_id"},
        {"messageAGP": "@#1<player_id,12,0> announcement"},
        {"messageAGP": "@#12<player_id,1,0> announcement"},
        {"messageAGP": "@#12<player_id,12,0> announcement"},
        {"messageAGP": "@#11  <platform_icon_steam> somebody: hello"},
        {"messageAGP": " " + _mark(1)},
    ],
    ids=[
        "missing",
        "null",
        "integer",
        "list",
        "empty",
        "truncated",
        "id-12-not-1",
        "prefix-12-not-1",
        "another-slot-12",
        "player-chat-mark",
        "mark-not-at-the-start",
    ],
)
def test_a_message_without_the_senders_own_mark_stays_a_chat(extra: dict[str, object]) -> None:
    events = _run(_research(1, 101), _message(1, text=_mark(1), **extra))

    assert _summary(events) == [("chat", 1, 0, None)]


def test_a_marked_message_of_a_resigned_participant_is_counted_after_exit() -> None:
    accounting = Accounting()

    events = _run(
        _research(1, 101), _act("Resign", 1, data=[0]), _announce(1), accounting=accounting
    )

    assert _summary(events) == []
    assert accounting == Accounting(after_exit=1)


def test_a_marked_message_of_an_unseated_slot_is_counted_unseated() -> None:
    accounting = Accounting()

    events = _run(_announce(7), accounting=accounting)

    assert events == []
    assert accounting == Accounting(unseated=1)


# --- no message text leaves the decoder (FR-046) ------------------------------------------------


def _assert_no_sentinel(
    operations: tuple[dict[str, object], ...],
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> list[CanonicalEvent]:
    caplog.set_level(logging.DEBUG)
    try:
        events = _run(*operations)
    except Exception as error:
        # The message is not repeated: it is what must not travel.
        raised = type(error).__name__
        quoted = _SENTINEL in f"{error}{error!r}"
        pytest.fail(f"{raised} raised, quoting the message: {quoted}", pytrace=False)
    captured = capsys.readouterr()
    logged = caplog.text + "".join(repr(record.__dict__) for record in caplog.records)

    assert _SENTINEL not in "".join(repr(e) for e in events)
    assert _SENTINEL not in logged
    assert _SENTINEL not in captured.out + captured.err
    return events


@pytest.mark.parametrize(
    "operation",
    [
        _message(1, text=_SENTINEL, messageAGP=_SENTINEL),
        _message(1, text=_SENTINEL, messageAGP=f"@#1<player_id,{_SENTINEL}"),
        _message(1, text=_SENTINEL, messageAGP=f"@#{_SENTINEL}<player_id,1,"),
        _message(1, text=_SENTINEL, messageAGP=[_SENTINEL]),
        _message(1, text=_SENTINEL, messageAGP={_SENTINEL: _SENTINEL}),
        {"Chat": {"padding": (255, 255, 255, 255), "text": f"{{{_SENTINEL}"}},
    ],
    ids=["plain", "broken-id", "broken-prefix", "list", "object", "not-json"],
)
def test_no_text_of_a_message_that_is_no_announcement_leaks(
    operation: dict[str, object],
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _assert_no_sentinel((_research(1, 101), operation), caplog, capsys)


def test_no_text_of_an_announcement_leaks(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    announcement = _message(1, text=_SENTINEL, messageAGP=f"{_mark(1)} {_SENTINEL}")

    events = _assert_no_sentinel((_research(1, 101), announcement), caplog, capsys)

    assert _summary(events) == [(_AGE_REACHED, 1, 0, "feudal")]


def test_the_report_carries_the_unlabelled_count(monkeypatch: pytest.MonkeyPatch) -> None:
    def events(parsed: object, accounting: Accounting, **_: object) -> Iterator[CanonicalEvent]:
        accounting.unlabelled_ages = 2
        yield from ()

    monkeypatch.setattr(aoe2rec, "canonical_events", events)
    report = StreamReport()

    assert list(aoe2rec._reported({}, b"", report)) == []
    assert report.unlabelled_ages == 2
