"""The determinability register as it stood before the owner's pause of 2026-12-27.

A gap's severity is computed from the register (006 research D7): an entry that is `blocked`
prevents nothing. The pause blocked the planned data that required a knowledge field, so against
today's register a gap on such a field is `informational`, and a gate asserting that there is no
blocking gap (006 SC-007a, FR-022b) would pass while checking nothing. Those gates measure the
knowledge base's completeness, which the pause does not change, so they judge severity here, with
the paused entries put back to `planned`.
"""

from __future__ import annotations

import dataclasses
from types import MappingProxyType

from aoe2stats_core.truth.register import REGISTER, Register
from aoe2stats_knowledge.gaps import KnowledgeGap

_PAUSE_MARK = "the owner's pause of 2026-12-27"

PAUSED_DATA: frozenset[str] = frozenset(
    entry.id for entry in REGISTER if _PAUSE_MARK in (entry.blocked_on or "")
)
assert PAUSED_DATA, (
    "no register entry names the pause: the gates below would check today's register"
)

REGISTER_BEFORE_THE_PAUSE = Register(
    MappingProxyType(
        {
            entry.id: dataclasses.replace(entry, status="planned", blocked_on=None)
            if entry.id in PAUSED_DATA
            else entry
            for entry in REGISTER
        }
    )
)


def before_the_pause(gap: KnowledgeGap) -> KnowledgeGap:
    """`gap` with `prevents` and `severity` recomputed against the register before the pause."""
    return dataclasses.replace(gap, register=REGISTER_BEFORE_THE_PAUSE)
