"""The object ids of the commands the pinned wheel returns as raw bytes (008 FR-030).

The layouts are those of aoc-mgz's DE action reader, except where a recording says otherwise
(`Release` carries one byte more), and each consumes every occurrence in the committed recordings
exactly. A payload is read only when its length is the header plus four bytes per counted id; any
other yields no id. The count is checked against the length before anything is read, so the cost
is bounded by the payload's own size.
"""

from __future__ import annotations

import struct
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

_U32: Final = struct.Struct("<I")
_I16: Final = struct.Struct("<h")
# The id a command carries when it names no object.
_NO_OBJECT: Final = 0xFFFFFFFF


@dataclass(frozen=True, slots=True)
class _Layout:
    count: struct.Struct | None  # at offset 0; `None` for a payload that is one id
    ids_at: int


_LAYOUTS: Mapping[str, _Layout] = {
    "Formation": _Layout(_U32, 8),  # count, formation
    "Stance": _Layout(_U32, 8),  # count, stance
    "Stop": _Layout(_U32, 4),
    "Autoscout": _Layout(_U32, 4),
    "Unknown44": _Layout(_U32, 4),
    "Follow": _Layout(_U32, 8),  # count, target
    "Repair": _Layout(_U32, 12),  # count, target, 4 bytes
    "AttackGround": _Layout(_U32, 16),  # count, x, y, 4 bytes
    "Wall": _Layout(_U32, 24),  # count, two ends, type, 8 bytes
    "Patrol": _Layout(_U32, 88),  # count, 4 bytes, ten x, ten y
    "DeAttackMove": _Layout(_U32, 88),
    "Release": _Layout(_U32, 21),  # count, x, y, target, 5 bytes
    "Build": _Layout(_I16, 28),  # count, 2, x, y, type, 12 bytes
    "Gatherpoint": _Layout(_I16, 21),  # count, 2, x, y, target, target type, 1
    "BackToWork": _Layout(None, 0),
}

# Whose objects are buildings, and whose may be a building or a unit.
BUILDING_LABELS: Final = frozenset({"Gatherpoint", "BackToWork"})
CONTAINER_LABELS: Final = frozenset({"Release"})


def raw_payload(payload: Mapping[str, object]) -> bytes:
    """The action's raw bytes, empty when it carries none that are bytes."""
    data = payload.get("data")
    if not isinstance(data, (bytes, bytearray, list, tuple)):
        return b""
    try:
        return bytes(data)
    except (TypeError, ValueError):
        return b""


def object_list(label: str, data: bytes) -> tuple[int, ...]:
    """The ids the command names, or none when the payload does not fit the label's layout."""
    layout = _LAYOUTS.get(label)
    if layout is None:
        return ()
    if layout.count is None:
        count = 1
    elif len(data) >= layout.ids_at:
        (count,) = layout.count.unpack_from(data, 0)
    else:
        return ()
    if count < 0 or len(data) != layout.ids_at + _U32.size * count:
        return ()
    ids = struct.unpack_from(f"<{count}I", data, layout.ids_at)
    return tuple(object_id for object_id in ids if object_id != _NO_OBJECT)
