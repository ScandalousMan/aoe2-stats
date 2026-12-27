"""The decoder of the game's per-player state checkpoints (008 FR-045, R19).

It reads the recording's own bytes and never the engine's output. What the recording holds is
stated in `docs/data-sources.md` §2: some sync operations carry, after their time increment, a
zero marker, one lane of eleven words per lobby slot, and the world time. Only the total of the
four stocks is read; the other words are not published.

A block that does not fit that layout stops the reading for the rest of the recording: a truncated
one, a lane whose player id is not its slot or whose reserved word is written, a world time that is
not the match clock at its sync, a seated participant still playing whose lane is empty, or bytes
before it that this walk cannot step over. The checkpoints are an optional datum, so that is a
record of where they stopped and never a refusal of the recording. Nothing is raised or logged: the
only candidates to quote would be the recording's bytes.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Iterable, Iterator
from typing import Final

_LANES: Final = 8
_WORDS: Final = 11
# Word positions within a lane.
_TOTAL, _RESERVED, _PLAYER_ID = 1, 5, 8

_U32 = struct.Struct("<I")
_CHAPTER = struct.Struct("<II")  # header end, next chapter (0 when there is none)
_BLOCK = struct.Struct(f"<{_LANES * _WORDS + 1}I")  # the lanes, then the world time

# Operation codes, and the sizes of the fixed-width ones after their code.
_COMMAND, _SYNC, _VIEW, _CHAT, _PREGAME_OR_TRIGGER = 1, 2, 3, 4, 5
_VIEW_BYTES, _PREGAME_BYTES, _TRIGGER_BYTES = 12, 28, 8


def _walk(recording: bytes) -> Iterator[tuple[int, ...] | None]:
    """One item per sync of the first chapter, in order: its checkpoint block, or `None`.

    Ends where the walk can go no further: the end of the chapter, a truncated operation or an
    operation code it does not know. Reads in place, one operation at a time.
    """
    try:
        position, next_chapter = _CHAPTER.unpack_from(recording, 0)
        end = len(recording) if next_chapter == 0 else min(next_chapter, len(recording))
        first = True
        while position + _U32.size <= end:
            (code,) = _U32.unpack_from(recording, position)
            position += _U32.size
            if code == _SYNC:
                position += _U32.size  # the time increment: the caller holds the clock
                if position > end:
                    return
                block = None
                if position + _U32.size <= end and _U32.unpack_from(recording, position)[0] == 0:
                    position += _U32.size
                    if position + _BLOCK.size > end:
                        return
                    block = _BLOCK.unpack_from(recording, position)
                    position += _BLOCK.size
                yield block
            elif code == _COMMAND:
                (length,) = _U32.unpack_from(recording, position)
                position += _U32.size + length + _U32.size  # the packet, then its world time
            elif code == _CHAT:
                (length,) = _U32.unpack_from(recording, position + _U32.size)
                position += 2 * _U32.size + length
            elif code == _VIEW:
                position += _VIEW_BYTES
            elif code == _PREGAME_OR_TRIGGER:
                position += _PREGAME_BYTES if first else _TRIGGER_BYTES
            else:
                return
            first = False
    except struct.error:
        return


class CheckpointReader:
    """The checkpoints of one recording, read in step with its sync operations."""

    def __init__(self, recording: bytes, seated: Iterable[int]) -> None:
        self._syncs = _walk(recording)
        self._seated = tuple(sorted(seated))
        #: The match clock at the sync where the reading stopped, or `None` while it has not.
        self.stopped_at_ms: int | None = None

    def at_sync(
        self, clock_ms: int, has_resigned: Callable[[int], bool]
    ) -> tuple[tuple[int, int], ...]:
        """Call once per sync operation, with the clock right after it.

        Returns `(participant, total of the four stocks)` for each seated participant still
        playing, in slot order, when that sync carries a checkpoint; otherwise nothing.
        """
        if self.stopped_at_ms is not None:
            return ()
        try:
            block = next(self._syncs)
        except StopIteration:
            self.stopped_at_ms = clock_ms
            return ()
        if block is None:
            return ()
        playing = tuple(slot for slot in self._seated if not has_resigned(slot))
        totals = _totals(block, clock_ms, playing)
        if totals is None:
            self.stopped_at_ms = clock_ms
            return ()
        return tuple((slot, totals[slot]) for slot in playing)


def _totals(
    block: tuple[int, ...], clock_ms: int, playing: tuple[int, ...]
) -> dict[int, int] | None:
    """The total of every written lane by player id, or `None` when the block does not fit."""
    if block[-1] != clock_ms:
        return None
    totals: dict[int, int] = {}
    for index in range(_LANES):
        lane = block[index * _WORDS : (index + 1) * _WORDS]
        if not any(lane):
            continue
        if lane[_PLAYER_ID] != index + 1 or lane[_RESERVED] != 0:
            return None
        totals[index + 1] = lane[_TOTAL]
    if any(slot not in totals for slot in playing):
        return None
    return totals
