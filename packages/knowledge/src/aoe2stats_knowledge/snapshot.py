"""A knowledge snapshot's identity, its digest and load-time verification (FR-024, FR-025).

Contract: [contracts/knowledge-base.md](../../../../specs/006-replay-analysis-foundations/
contracts/knowledge-base.md), "Identity and immutability". Data model:
[data-model.md](../../../../specs/006-replay-analysis-foundations/data-model.md) §6.

A snapshot's identity is its ``source``, that source's own ``source_version``, the game build it
``describes_build``, and a ``digest`` over its canonical content — ``rules.json`` and
``effects.toml`` (and ``aliases.toml`` when the snapshot has one, T761) — recorded in the
snapshot's ``snapshot.toml``. On load the digest is recomputed from the packaged files and
compared; a mismatch refuses to load rather than serving content that no longer matches what was
recorded (FR-025's "never modified or removed" is asserted here, at every load, not merely at
publish time — publish-time enforcement is the promotion sequence below).

Every snapshot directory is read through :mod:`importlib.resources`, never a bare filesystem path,
so the same code resolves a snapshot identically whether the package is installed from a wheel (a
serverless bundle) or run from an editable checkout (a virtual environment). ``packages/knowledge/
snapshots/`` sits beside ``src/`` rather than inside it, so that it is easy to find and review as
vendored-adjacent, git-tracked data; ``pyproject.toml``'s ``force-include`` maps it into the wheel
at ``aoe2stats_knowledge/snapshots`` for a real build, and ``src/aoe2stats_knowledge/snapshots`` is
a checked-in symlink back to it for the editable/dev case — both resolve to the identical tree
through the identical anchor, ``importlib.resources.files("aoe2stats_knowledge") / "snapshots"``.

**Promotion (FR-034, FR-030)**: `snapshot.toml`'s `[snapshot]` table also carries `promoted`, a
boolean defaulting to `False` when absent, and an optional `[validation]` table recording what was
checked, against what, by whom and when (FR-030's "the validation performed MUST be recorded").
Setting `promoted = true` with no `[validation]` table, or an empty one, is refused at load time
with `SnapshotPromotionError` — FR-034's "MUST NOT promote an unvalidated snapshot" is an invariant
enforced here, not a convention left to whoever writes the next `snapshot.toml`. Only a promoted
snapshot is resolvable by build: `load_resolvable_snapshots` is the set `snapshot_for(build)`
resolves against, distinct from `load_all_snapshots`, which loads every digest-verified snapshot
whether or not it is promoted.

**Carry-forward (T642, research.md D4, FR-030, FR-034)**: a `[validation]` table whose `method` is
`"carry-forward"` carries, inside `ValidationRecord.details["carry_forward"]`, the source's own
last-implemented build, the evidence for that claim, and the ordered list of every build between it
and `describes_build` (inclusive) — `intervening_builds` — each with a matching per-build
attestation in `builds`: the notes consulted, where they were read, the date, and the reading
(`_CARRY_FORWARD_BUILD_FIELDS`). `_check_carry_forward_completeness` enforces this structurally, at
parse time, the same way `parse_promotion` already refuses an empty `[validation]` table regardless
of `promoted` — a carry-forward record naming a build with no attestation, or attesting a build it
never declared, is malformed, not merely unfinished, and raises `SnapshotCarryForwardIncomplete`
(a `SnapshotPromotionError`) or `SnapshotError` rather than loading a record that looks complete but
has a hole a later build could hide behind. What this cannot check is whether `intervening_builds`
itself is true to the game's real build history — that is the transcriber's claim, carried as data
(`source_last_implemented_build_evidence`) and reviewed like any other FR-031 transcription, not a
fact this module has an independent way to verify.

**Build resolution (FR-027, T641)**: `snapshot_for(build)` is an exact match on `describes_build`
among `load_resolvable_snapshots()` — promotion still gates resolvability, so an unpromoted
snapshot never resolves even when its `describes_build` matches. There is no nearest, no latest and
no fallback parameter: the function takes exactly one required parameter, and
`test_snapshot_for_accepts_exactly_one_required_parameter` asserts that structurally, so a later
edit adding a `strategy=`/`allow_nearest=` parameter fails loudly rather than silently reintroducing
the substitution FR-027 forbids. A build with no promoted snapshot returns `NoSnapshotForBuild`
rather than `None` or a raised exception — a gap is data, not a control-flow signal.

**Supersession (T746, FR-025, SC-005)**: a promoted snapshot is never edited, so correcting or
extending one - modelling the civilisations of a build whose first snapshot models none - ships as a
second snapshot of the same build whose `[snapshot].supersedes` names the first's digest.
Resolution by build skips a superseded snapshot (`load_current_snapshots`); the superseded one stays
promoted, loadable and digest-verified, found by `load_all_snapshots` by its full identity, so an
analysis published under it still reproduces its own bytes. `supersedes` is validated where every
snapshot is loaded together (`load_all_snapshots`, through `_superseded_directories`): it must name
exactly one installed, promoted snapshot of the same `describes_build`, the superseding snapshot
must itself be promoted, no snapshot may be superseded twice, and a chain may not close on itself -
a cycle would leave a build with promoted snapshots and none resolvable, which would read as a
`no-snapshot-for-build` gap. What stays checked at resolution, unchanged, is that two *current*
promoted snapshots may not describe one build (`SnapshotError`).

**Aliases (T761, FR-022d)**: a snapshot may carry `aliases.toml`, one `[[alias]]` per identifier an
entity can be recorded under that the pack does not name: `kind`, `id`, `target` (an identifier of
the same kind that `rules.json` names), `source_name` (the referenced source's name for it,
verbatim), `source` and `read_on`. `load_snapshot` refuses, with `SnapshotError`, a target
`rules.json` does not name (so an alias never chains), an alias whose own `id` `rules.json` names
(the pack's own entity is never shadowed), two aliases for one (kind, id), a missing or blank key,
a key outside those six, a kind outside `rules.json`'s three, and any table but `alias`. The digest
covers the file when it is present and is the digest it always was when it is not, so every
snapshot installed before this task verifies unchanged. Following an alias is `query.py`'s: this
module only loads and validates the table.

**Starting objects (T925, FR-026)**: a snapshot may carry `starting_objects.toml`, the units and
buildings a participant starts with, per build (the snapshot's own), civilisation and lobby preset.
Each `[[starting_object]]` is an object a civilisation's bonus adds, transcribed from the pack's
help string with its key and the bullet verbatim; each `[[open]]` is a value no source states, a
request to the owner and never a default. `load_snapshot` refuses a malformed table (see
`parse_starting_objects`); the digest covers the file when present, after `aliases.toml`, and is
the digest it always was when absent. This module only loads and validates the table; whether a
(civilisation, preset) pair is answered or open is `Snapshot.starting_objects_for`'s.

**Withdrawals (008 T989)**: a snapshot may carry `withdrawals.toml`, one `[[withdrawal]]` per value
`rules.json` states that this project no longer answers: `kind`, `id`, `field` (one of
`WITHDRAWABLE_FIELDS`), `reason`, `owner_task` (the task that owns the right value) and
`withdrawn_on`. `rules.json` stays the normaliser's own output; the query gaps instead of reading
the withdrawn value. `load_snapshot` refuses a malformed table (see `parse_withdrawals`); the
digest covers the file when present, after `starting_objects.toml`.

**Prerequisites (008 T989, FR-044)**: a snapshot may carry `prerequisites.toml`. Each
`[[prerequisite]]` states what one entity certainly requires, for the civilisations it lists:
`requires` names every building or technology needed (all of them; an empty list states that none
is), and `sources` the pack help strings, key and sentence verbatim, that say so. Each `[[open]]`
is an entity and civilisations for which no row is stated, with the reason. An entity and
civilisation in neither is just as unstated. `load_snapshot` refuses a malformed table (see
`parse_prerequisites`); the digest covers the file when present, after `withdrawals.toml`.

**Reproduction (FR-043, T658)**: `pinned_snapshot(snapshot)` is the one way a demoted snapshot is
answerable by build, and only for the duration of a block the caller opens on purpose — it names the
snapshot, it never searches for one. `load_all_snapshots` is how a caller finds the snapshot an
identity names.

**T647**: `snapshot_for` returns `gaps.KnowledgeGap` directly — the full FR-035 to FR-037 record —
rather than a second, parallel gap type. `cause="no-snapshot-for-build"` is the literal
contracts/knowledge-base.md, "Resolution by build" already names. This call site has only a build
to offer: no entity, field or civilisation, which is exactly `gaps.py`'s `_WHOLE_BUILD_CAUSES`
case — the gap means *nothing about this build is known*, not that one field of it is missing, so
`gaps.KnowledgeGap`'s severity is computed over every field the register requires, not one, and is
`blocking` today (spec.md's edge case: a build with no snapshot is never informational).
"""

from __future__ import annotations

import contextlib
import contextvars
import functools
import hashlib
import json
import tomllib
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from importlib import resources
from itertools import pairwise
from typing import Any, Final

from aoe2stats_knowledge import effects, normalise
from aoe2stats_knowledge.gaps import KnowledgeGap

#: The package this module's data is anchored to. Never a filesystem path: `importlib.resources`
#: resolves it the same way whether installed from a wheel or run from an editable checkout.
_PACKAGE: Final[str] = "aoe2stats_knowledge"

#: `snapshot.toml`'s own filename, inside each snapshot directory.
IDENTITY_FILENAME: Final[str] = "snapshot.toml"

#: The two files the digest is always computed over, in this fixed order
#: (contracts/knowledge-base.md, "Identity and immutability").
DIGESTED_FILENAMES: Final[tuple[str, str]] = ("rules.json", "effects.toml")

#: The optional third file (T761): covered by the digest when the snapshot has it, absent from it
#: when not, so a snapshot without one keeps the digest it was recorded with.
ALIASES_FILENAME: Final[str] = "aliases.toml"

#: The optional fourth file (T925): covered by the digest, after `aliases.toml`, when present.
STARTING_OBJECTS_FILENAME: Final[str] = "starting_objects.toml"

#: The optional fifth file (008 T989): covered by the digest, after `starting_objects.toml`, when
#: present.
WITHDRAWALS_FILENAME: Final[str] = "withdrawals.toml"

#: The optional sixth file (008 T989): covered by the digest, after `withdrawals.toml`, when
#: present.
PREREQUISITES_FILENAME: Final[str] = "prerequisites.toml"

#: What a prerequisite may be: a building the player placed or a technology the player researched.
REQUIREMENT_KINDS: Final[tuple[str, ...]] = ("building", "technology")

_PREREQUISITE_KEYS: Final[tuple[str, ...]] = (
    "kind",
    "id",
    "requires",
    "civilisations",
    "sources",
    "read_on",
)
_PREREQUISITE_OPEN_KEYS: Final[tuple[str, ...]] = ("kind", "id", "civilisations", "reason")

#: The query-level fields a snapshot may withdraw a value of.
WITHDRAWABLE_FIELDS: Final[tuple[str, ...]] = ("age_requirement",)

#: A `[[withdrawal]]` table's keys, all required and all non-blank strings.
_WITHDRAWAL_KEYS: Final[tuple[str, ...]] = (
    "kind",
    "id",
    "field",
    "reason",
    "owner_task",
    "withdrawn_on",
)

#: `rules.json`'s three entity kinds, which an alias's `kind` must be one of.
ALIAS_KINDS: Final[tuple[str, ...]] = ("unit", "building", "technology")

#: An `[[alias]]` table's six keys, all required and all non-blank strings.
_ALIAS_KEYS: Final[tuple[str, ...]] = (
    "kind",
    "id",
    "target",
    "source_name",
    "source",
    "read_on",
)


class SnapshotError(ValueError):
    """A packaged snapshot could not be loaded: malformed identity or, most importantly, a
    digest that no longer matches its recorded one (FR-025)."""


class SnapshotDigestMismatch(SnapshotError):
    """The digest recomputed from `rules.json` and `effects.toml` disagrees with the digest
    recorded in `snapshot.toml`. Raised in place of returning a `Snapshot` — there is no partial
    or best-effort load, because a mismatch is exactly the condition FR-025 exists to catch."""


class SnapshotPromotionError(SnapshotError):
    """`promoted = true` was set in `snapshot.toml` with no `[validation]` table, or an empty one
    (FR-034: "MUST NOT promote an unvalidated snapshot"). Raised at load time in place of
    constructing a `Snapshot` whose `promoted` flag would be true without the FR-030 record that
    is supposed to justify it — the invariant is enforced where the flag is read, not left to
    whoever writes the next `snapshot.toml` to remember."""


class SnapshotCarryForwardIncomplete(SnapshotPromotionError):
    """A `[validation]` table with `method = "carry-forward"` does not attest every build between
    the source revision's own last-implemented build and `describes_build` (research.md D4: "a
    build with no entry in that list makes the snapshot unpromotable"). Raised, like a missing
    `[validation]` table, regardless of `promoted` — a carry-forward record with a hole is
    malformed for its own declared method, not merely a validation not yet performed."""


#: The FR-030 fields every validation record must carry, regardless of `method`. Anything else a
#: `[validation]` table carries (T642's per-build carry-forward note list, for one) lands in
#: `ValidationRecord.details` instead of a dedicated field, so a new validation method never
#: requires extending this tuple or the dataclass below.
_VALIDATION_REQUIRED_FIELDS: Final[tuple[str, str, str, str]] = (
    "method",
    "checked_against",
    "performed_by",
    "performed_at",
)

#: research.md D4's four per-build attestation fields, inside each
#: `[[validation.carry_forward.builds]]` entry: the notes consulted, where they were read, the
#: date, and the reading (what the notes said — did anything the pack carries change?).
_CARRY_FORWARD_BUILD_FIELDS: Final[tuple[str, str, str, str]] = (
    "notes_consulted",
    "read_at",
    "date_read",
    "reading",
)


@dataclass(frozen=True, slots=True)
class ValidationRecord:
    """FR-030's validation record: what was checked (`method`), against what (`checked_against`
    — "the game" or a named second source), by whom (`performed_by`) and when (`performed_at`).

    `method` is open text on purpose (e.g. `"carry-forward"`, `"second-source"`,
    `"game-comparison"`) — this dataclass encodes only the shell FR-030 requires of every
    validation, not any one method's internal shape. `details` carries every other key the
    `[validation]` table has: T642 is expected to add carry-forward's per-build note list (the
    notes consulted, where, when, and the reading, for every intervening build — research.md D4)
    there, so a new validation method's content never requires redesigning this dataclass or the
    promotion invariant `parse_promotion` enforces.
    """

    method: str
    checked_against: str
    performed_by: str
    performed_at: str
    details: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for field_name, value in (
            ("method", self.method),
            ("checked_against", self.checked_against),
            ("performed_by", self.performed_by),
            ("performed_at", self.performed_at),
        ):
            if not isinstance(value, str) or not value.strip():
                raise SnapshotError(
                    f"[validation].{field_name} must be a non-blank string, got {value!r}"
                )


def _is_digest_shape(value: str) -> bool:
    """The shape of every digest this module records: `sha256:` and 64 characters after it."""
    return value.startswith("sha256:") and len(value) == len("sha256:") + 64


@dataclass(frozen=True, slots=True)
class SnapshotIdentity:
    """FR-024's four-field identity: a knowledge source, that source's own version, the game
    build the snapshot describes, and a digest of its canonical content."""

    source: str
    source_version: str
    describes_build: int
    digest: str

    def __post_init__(self) -> None:
        for field_name, value in (
            ("source", self.source),
            ("source_version", self.source_version),
            ("digest", self.digest),
        ):
            if not isinstance(value, str) or not value.strip():
                raise SnapshotError(f"{field_name} must be a non-blank string, got {value!r}")
        if not isinstance(self.describes_build, int) or isinstance(self.describes_build, bool):
            raise SnapshotError(f"describes_build must be an int, got {self.describes_build!r}")
        if not _is_digest_shape(self.digest):
            raise SnapshotError(
                f"digest must be a 'sha256:'-prefixed 64-character hex digest, got {self.digest!r}"
            )


@dataclass(frozen=True, slots=True)
class Alias:
    """One transcribed alias (FR-022d): `id`, an identifier of `kind` that `rules.json` does not
    name, stands for `target`, one it does. `source_name` is the referenced source's name for `id`,
    verbatim; `source` says which source and where in it, and `read_on` when it was read."""

    kind: str
    id: str
    target: str
    source_name: str
    source: str
    read_on: str


#: What a starting object's `applies` may say: for every participant of the civilisation, for a
#: participant whose team holds the civilisation (a team bonus), or only on a Nomadic map.
STARTING_APPLIES: Final[tuple[str, ...]] = ("always", "team", "nomadic-map")

#: What a starting object is: a unit, a building, or a resource object placed for the player.
STARTING_OBJECT_KINDS: Final[tuple[str, ...]] = ("unit", "building", "resource-object")

#: What a starting-object row is: the `baseline` every participant of its civilisation starts with
#: (its civilisation may be `"*"`), or a `bonus` that adds to a baseline. A bonus alone is never a
#: full starting set.
STARTING_ROLES: Final[tuple[str, ...]] = ("baseline", "bonus")

#: The preset value that stands for every lobby preset: the pack's bullet carries no preset
#: qualifier, which is a statement about the bullet and not a verified fact about the game.
ANY_PRESET: Final[str] = "any"

_STARTING_OBJECT_KEYS: Final[tuple[str, ...]] = (
    "civilisation",
    "role",
    "preset",
    "kind",
    "object",
    "count",
    "applies",
    "source_key",
    "source_text",
    "read_on",
)
_STARTING_OPEN_KEYS: Final[tuple[str, ...]] = ("civilisation", "preset", "what", "request")


@dataclass(frozen=True, slots=True)
class StartingObject:
    """An object a participant starts with: `count` of `object` (a `kind`), stated as a `role`
    (`STARTING_ROLES`): a `baseline`, whose civilisation may be `"*"`, or a civilisation's `bonus`
    that adds to it. Under lobby `preset` (`ANY_PRESET` when the source qualifies none),
    `applies` as `STARTING_APPLIES` says. `unit_id` is `rules.json`'s identifier when it names the
    object, else `None` (a Llama, a Mule Cart, a Horse and a Forage Bush are not entities of the
    pack). `source_key` and `source_text` are the pack's help string key and the bullet verbatim."""

    civilisation: str
    role: str
    preset: str
    kind: str
    object: str
    count: int
    applies: str
    source_key: str
    source_text: str
    read_on: str
    unit_id: str | None = None


@dataclass(frozen=True, slots=True)
class StartingObjectOpen:
    """A starting value no source states, as a request to the owner: `civilisation` and `preset`
    (each `"*"` for all), `what` is missing, asked for by `request` in the feature's
    owner-readings file. Never read as a default."""

    civilisation: str
    preset: str
    what: str
    request: str


@dataclass(frozen=True, slots=True)
class StartingObjectsAnswer:
    """What `Snapshot.starting_objects_for` knows: the `added` objects the table states (baseline
    and bonus rows), and the `open` values still owed to the owner that concern this pair. A
    caller that needs a total must treat a non-empty `open` as a gap, and a result with no
    `baseline` row as a gap, whatever `added` holds."""

    added: tuple[StartingObject, ...]
    open: tuple[StartingObjectOpen, ...]

    @property
    def has_baseline(self) -> bool:
        """Whether a `baseline` row applies to the pair."""
        return any(row.role == "baseline" for row in self.added)


@dataclass(frozen=True, slots=True)
class Withdrawal:
    """A value of `rules.json` this snapshot does not answer: the `field` of one entity, why, and
    the task that owns the right value."""

    kind: str
    id: str
    field: str
    reason: str
    owner_task: str
    withdrawn_on: str


@dataclass(frozen=True, slots=True)
class Citation:
    """One sentence of a pack help string, verbatim under its key."""

    source_key: str
    source_text: str
    read_on: str


@dataclass(frozen=True, slots=True)
class Prerequisite:
    """What the entity (`kind`, `id`) certainly requires for each of `civilisations`: every
    `(kind, id)` of `requires`, none when it is empty. `citations` say so."""

    kind: str
    id: str
    civilisations: tuple[str, ...]
    requires: tuple[tuple[str, str], ...]
    citations: tuple[Citation, ...]


@dataclass(frozen=True, slots=True)
class PrerequisiteOpen:
    """An entity and civilisations for which no prerequisite row is stated, and why."""

    kind: str
    id: str
    civilisations: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class Snapshot:
    """One packaged knowledge snapshot, verified against its own content on load.

    `directory` is the snapshot's directory name under the packaged `snapshots/` root, `identity`
    is its FR-024 identity, `promoted` is FR-034's flag (never true without `validation` set — see
    `parse_promotion`), and `validation` is the FR-030 record `promoted` depends on, or `None` for
    a snapshot that has not been validated at all. T640 extends this dataclass with the normalised
    rules body it carries. `supersedes` (T746) is the digest of the snapshot of the same build this
    one replaces for resolution by build, or `None`; it is checked against the other installed
    snapshots by `_superseded_directories`, not here, because one snapshot cannot see the rest.
    `aliases` (T761) is the validated content of `aliases.toml`, in file order, or `()` for a
    snapshot without one; `alias_for` finds the one an identifier has. `normaliser_version` (T763)
    is the version `snapshot.toml` names (the first when it names none), which `rules.json`'s
    `civilisations` shape has been checked against.
    """

    directory: str
    identity: SnapshotIdentity
    promoted: bool = False
    validation: ValidationRecord | None = None
    supersedes: str | None = None
    aliases: tuple[Alias, ...] = ()
    normaliser_version: int = 1
    starting_objects: tuple[StartingObject, ...] = ()
    starting_objects_open: tuple[StartingObjectOpen, ...] = ()
    has_starting_objects: bool = False
    withdrawals: tuple[Withdrawal, ...] = ()
    prerequisites: tuple[Prerequisite, ...] = ()
    prerequisites_open: tuple[PrerequisiteOpen, ...] = ()

    def prerequisite_for(self, kind: str, entity_id: str, civilisation: str) -> Prerequisite | None:
        """The row stating the entity's prerequisites for `civilisation`, or `None`."""
        for row in self.prerequisites:
            if (row.kind, row.id) == (kind, entity_id) and civilisation in row.civilisations:
                return row
        return None

    def prerequisite_open_for(
        self, kind: str, entity_id: str, civilisation: str
    ) -> PrerequisiteOpen | None:
        """The open row naming the entity for `civilisation`, or `None`."""
        for row in self.prerequisites_open:
            if (row.kind, row.id) == (kind, entity_id) and civilisation in row.civilisations:
                return row
        return None

    def withdrawal_for(self, kind: str, entity_id: str, field_name: str) -> Withdrawal | None:
        """The withdrawal of `field_name` on this entity, or `None`."""
        for row in self.withdrawals:
            if (row.kind, row.id, row.field) == (kind, entity_id, field_name):
                return row
        return None

    def starting_objects_for(self, civilisation: str, preset: str) -> StartingObjectsAnswer:
        """The table's answer for `civilisation` under `preset`: the rows whose civilisation
        matches (a `baseline` row's `"*"` matches all) and whose preset is `preset` or
        `ANY_PRESET`, and the open rows whose civilisation and preset match (`"*"` matches all). A
        snapshot without the table answers with nothing added and nothing open, which is not a
        statement that nothing is owed: check `has_starting_objects`."""
        added = tuple(
            row
            for row in self.starting_objects
            if (
                row.civilisation == civilisation
                or (row.role == "baseline" and row.civilisation == "*")
            )
            and row.preset in (preset, ANY_PRESET)
        )
        owed = tuple(
            row
            for row in self.starting_objects_open
            if row.civilisation in (civilisation, "*") and row.preset in (preset, "*")
        )
        return StartingObjectsAnswer(added=added, open=owed)

    def alias_for(self, kind: str, entity_id: str) -> Alias | None:
        """The alias of `entity_id` under `kind`, or `None`. Whether `rules.json` names the id
        directly is the caller's to check first: the loader guarantees an alias never shadows one,
        so the two never both answer."""
        for alias in self.aliases:
            if alias.kind == kind and alias.id == entity_id:
                return alias
        return None


def compute_digest(
    rules_json: bytes,
    effects_toml: bytes,
    aliases_toml: bytes | None = None,
    starting_objects_toml: bytes | None = None,
    withdrawals_toml: bytes | None = None,
    prerequisites_toml: bytes | None = None,
) -> str:
    """The FR-024 digest over a snapshot's canonical content: `rules.json` then `effects.toml`,
    then `aliases.toml` when the snapshot has one (T761), then `starting_objects.toml` when it has
    one (T925; a snapshot with that file and no aliases hashes the file in the aliases' place order,
    never before it).

    Each file is hashed with its name and byte length as an unambiguous prefix, so the two files
    cannot be shuffled or truncated into producing the same digest as a different pair of
    contents. Returned as `"sha256:" + hex digest`, the same shape `MANIFEST.json` already uses
    for a pack's own per-file digests. With `aliases_toml` left `None` the bytes hashed are exactly
    the two-file digest every snapshot installed before T761 was recorded with; an empty
    `aliases_toml` (a present, empty file) is not `None` and digests differently.
    """
    hasher = hashlib.sha256()
    parts = list(zip(DIGESTED_FILENAMES, (rules_json, effects_toml), strict=True))
    if aliases_toml is not None:
        parts.append((ALIASES_FILENAME, aliases_toml))
    if starting_objects_toml is not None:
        parts.append((STARTING_OBJECTS_FILENAME, starting_objects_toml))
    if withdrawals_toml is not None:
        parts.append((WITHDRAWALS_FILENAME, withdrawals_toml))
    if prerequisites_toml is not None:
        parts.append((PREREQUISITES_FILENAME, prerequisites_toml))
    for filename, content in parts:
        hasher.update(filename.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(len(content).to_bytes(8, "big"))
        hasher.update(content)
    return f"sha256:{hasher.hexdigest()}"


def _snapshots_root() -> resources.abc.Traversable:
    """The packaged `snapshots/` root, resolved through `importlib.resources` alone."""
    return resources.files(_PACKAGE).joinpath("snapshots")


def list_snapshot_directories() -> tuple[str, ...]:
    """Every directory committed under the packaged `snapshots/` root, sorted by name.

    Never a bare filesystem walk: this is the same `importlib.resources` traversal `load_snapshot`
    uses, so a snapshot that is invisible to one is invisible to the other.
    """
    root = _snapshots_root()
    if not root.is_dir():
        return ()
    return tuple(sorted(entry.name for entry in root.iterdir() if entry.is_dir()))


def _require_table(data: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = data.get(key)
    if not isinstance(value, dict):
        raise SnapshotError(f"snapshot.toml: missing or malformed [{key}] table")
    return value


def _require_str(table: Mapping[str, Any], key: str, *, table_name: str = "snapshot") -> str:
    value = table.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SnapshotError(f"snapshot.toml: [{table_name}].{key} must be a non-blank string")
    return value


def _require_int(table: Mapping[str, Any], key: str) -> int:
    value = table.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise SnapshotError(f"snapshot.toml: [snapshot].{key} must be an integer")
    return value


def _load_toml(snapshot_toml_text: str) -> Mapping[str, Any]:
    try:
        return tomllib.loads(snapshot_toml_text)
    except tomllib.TOMLDecodeError as exc:
        raise SnapshotError(f"snapshot.toml is not valid TOML: {exc}") from exc


def parse_identity(snapshot_toml_text: str) -> SnapshotIdentity:
    """Parse `snapshot.toml`'s `[snapshot]` table into a `SnapshotIdentity`.

    Reads exactly the four FR-024 fields and ignores every other key `snapshot.toml` may carry
    (`promoted`, `civilisations_modelled`, a `[validation]` table): those belong to the promotion
    sequence `parse_promotion` reads, not this function's identity mechanism, and a table that
    carries them is not malformed.
    """
    data = _load_toml(snapshot_toml_text)
    table = _require_table(data, "snapshot")
    return SnapshotIdentity(
        source=_require_str(table, "source"),
        source_version=_require_str(table, "source_version"),
        describes_build=_require_int(table, "describes_build"),
        digest=_require_str(table, "digest"),
    )


def parse_normaliser_version(snapshot_toml_text: str) -> int:
    """`snapshot.toml`'s optional `[snapshot].normaliser_version` (T763): the normaliser version
    `rules.json` was derived with. Absent means the first, which every snapshot written before the
    key existed was derived with. A present value must be an integer the normaliser has (a `bool`
    is not one); anything else is `SnapshotError`. Whether `rules.json` has the shape that version
    writes is not knowable from this file; `load_snapshot` checks it."""
    table = _require_table(_load_toml(snapshot_toml_text), "snapshot")
    if "normaliser_version" not in table:
        return normalise.FIRST_NORMALISER_VERSION
    try:
        return normalise.check_normaliser_version(table["normaliser_version"])
    except ValueError as exc:
        raise SnapshotError(f"snapshot.toml: [snapshot].normaliser_version: {exc}") from exc


def _is_strictly_increasing_by_number(ids: Sequence[str]) -> bool:
    """Every identifier is a decimal number and each is greater than the one before: sorted by
    number, and so with no identifier twice."""
    if not all(i.isascii() and i.isdigit() for i in ids):
        return False
    numbers = [int(i) for i in ids]
    return all(before < after for before, after in pairwise(numbers))


def _check_rules_shape(directory: str, version: int, rules_json: bytes) -> None:
    """T763: `rules.json` has the `civilisations` shape the normaliser version `snapshot.toml`
    names writes: a table of trees for the second version, never one for the first. Refused with
    `SnapshotError`. A first-version `rules.json` is otherwise not inspected here (a hand-written
    stub may omit `civilisations` altogether), and one that is not JSON is the digest's concern,
    not this check's. A second-version tree is exactly the three lists of identifier strings, each
    sorted by number with no identifier twice, as the normaliser writes it (contracts/
    knowledge-base.md, "On disk")."""
    try:
        rules = json.loads(rules_json)
    except ValueError:
        rules = None
    civilisations = rules.get("civilisations") if isinstance(rules, dict) else None
    if version < 2:
        if isinstance(civilisations, dict):
            raise SnapshotError(
                f"{directory}: rules.json carries a table of civilisation trees but "
                "snapshot.toml names normaliser_version 1 (or none); name version 2"
            )
        return
    if not isinstance(civilisations, dict):
        raise SnapshotError(
            f"{directory}: snapshot.toml names normaliser_version {version} but rules.json's "
            "civilisations is not a table of civilisation trees"
        )
    for name, tree in civilisations.items():
        ok = (
            isinstance(tree, dict)
            and set(tree) == set(normalise.CIVILISATION_TREE_KINDS)
            and all(
                isinstance(ids, list) and all(isinstance(i, str) for i in ids)
                for ids in tree.values()
            )
        )
        if not ok:
            raise SnapshotError(
                f"{directory}: civilisation {name!r} must be a table of exactly "
                f"{list(normalise.CIVILISATION_TREE_KINDS)}, each a list of identifier strings"
            )
        for kind, ids in tree.items():
            if not _is_strictly_increasing_by_number(ids):
                raise SnapshotError(
                    f"{directory}: civilisation {name!r} lists its {kind} identifiers out of "
                    "order or twice; each list is sorted by number, each identifier once"
                )


def parse_supersedes(snapshot_toml_text: str) -> str | None:
    """`snapshot.toml`'s optional `[snapshot].supersedes` (T746): the digest of the snapshot this
    one replaces for resolution by build, or `None` when the key is absent.

    A present value must be a `sha256:`-prefixed 64-character digest - the same shape
    `SnapshotIdentity` requires of its own - or `SnapshotError`. Whether it names an installed
    snapshot of the same build is not knowable from one file; `_superseded_directories` checks it
    where every snapshot is loaded together.
    """
    table = _require_table(_load_toml(snapshot_toml_text), "snapshot")
    value = table.get("supersedes")
    if value is None:
        return None
    if not isinstance(value, str) or not _is_digest_shape(value):
        raise SnapshotError(
            "snapshot.toml: [snapshot].supersedes must be a 'sha256:'-prefixed 64-character hex "
            f"digest naming the snapshot it replaces, got {value!r}"
        )
    return value


def _parse_validation_record(table: Mapping[str, Any]) -> ValidationRecord:
    """Build a `ValidationRecord` from a non-empty `[validation]` table.

    The four FR-030 fields are read strictly (`SnapshotError` if any is missing or blank); every
    other key the table carries — T642's per-build carry-forward notes, for instance — is kept
    verbatim in `details` rather than dropped, so a validation method this module does not know
    about is not silently truncated.
    """
    details = {key: value for key, value in table.items() if key not in _VALIDATION_REQUIRED_FIELDS}
    return ValidationRecord(
        method=_require_str(table, "method", table_name="validation"),
        checked_against=_require_str(table, "checked_against", table_name="validation"),
        performed_by=_require_str(table, "performed_by", table_name="validation"),
        performed_at=_require_str(table, "performed_at", table_name="validation"),
        details=details,
    )


def _require_carry_forward_build_list(value: Any, *, key: str) -> tuple[int, ...]:
    """`[validation.carry_forward].intervening_builds` (or any similarly-shaped list): a non-empty,
    strictly ascending, duplicate-free tuple of build numbers. Raised as `SnapshotError` — this is
    a shape problem, not the "a declared build has no attestation" problem
    `SnapshotCarryForwardIncomplete` names."""
    if not isinstance(value, list) or not value:
        raise SnapshotError(
            f"[validation.carry_forward].{key} must be a non-empty list of build numbers, "
            f"got {value!r}"
        )
    builds: list[int] = []
    for item in value:
        if not isinstance(item, int) or isinstance(item, bool):
            raise SnapshotError(
                f"[validation.carry_forward].{key} entries must be integers, got {item!r}"
            )
        builds.append(item)
    if builds != sorted(builds) or len(set(builds)) != len(builds):
        raise SnapshotError(
            f"[validation.carry_forward].{key} must be strictly ascending with no duplicates, "
            f"got {builds!r}"
        )
    return tuple(builds)


def _check_carry_forward_completeness(validation: ValidationRecord, describes_build: int) -> None:
    """research.md D4's invariant, enforced structurally, for a `method = "carry-forward"`
    validation record (T642).

    A carry-forward record must declare, in `details["carry_forward"]`:

    - `source_last_implemented_build` (int): the source revision's own newest build.
    - `intervening_builds` (list[int]): every build between it and `describes_build`, ascending,
      ending in `describes_build` itself — the set this carry-forward has to cover.
    - `builds` (list of tables): one per-build attestation for each entry in `intervening_builds`,
      each carrying `_CARRY_FORWARD_BUILD_FIELDS` — the notes consulted, where they were read, the
      date, and the reading — all non-blank.

    A build declared in `intervening_builds` with no matching `builds` entry raises
    `SnapshotCarryForwardIncomplete` naming which build is missing. A `builds` entry for a build
    *not* declared in `intervening_builds` is equally refused (as a plain `SnapshotError`): an
    attestation the record does not also claim as required proves nothing about completeness.

    This does not, and cannot, verify that `intervening_builds` is itself the *true* complete set
    of builds the source has not implemented — that is the transcriber's own claim, carried as data
    (`source_last_implemented_build_evidence`) for a reviewer to check, exactly as FR-031 already
    expects of any human transcription. What is enforced here is that the record cannot claim
    coverage it does not also attest.
    """
    if validation.method != "carry-forward":
        return
    carry_forward = validation.details.get("carry_forward")
    if not isinstance(carry_forward, dict):
        raise SnapshotCarryForwardIncomplete(
            '[validation] method = "carry-forward" requires a [validation.carry_forward] table '
            "naming source_last_implemented_build, intervening_builds and a per-build builds list "
            "(research.md D4)"
        )
    source_last_implemented_build = carry_forward.get("source_last_implemented_build")
    if not isinstance(source_last_implemented_build, int) or isinstance(
        source_last_implemented_build, bool
    ):
        raise SnapshotError(
            "[validation.carry_forward].source_last_implemented_build must be an integer, got "
            f"{source_last_implemented_build!r}"
        )
    intervening_builds = _require_carry_forward_build_list(
        carry_forward.get("intervening_builds"), key="intervening_builds"
    )
    if intervening_builds[0] <= source_last_implemented_build:
        raise SnapshotError(
            "[validation.carry_forward].intervening_builds must all be later than "
            f"source_last_implemented_build ({source_last_implemented_build}), "
            f"got {intervening_builds!r}"
        )
    if intervening_builds[-1] != describes_build:
        raise SnapshotError(
            "[validation.carry_forward].intervening_builds must end with describes_build "
            f"({describes_build}), got {intervening_builds!r}"
        )
    builds_table = carry_forward.get("builds")
    if not isinstance(builds_table, list) or not builds_table:
        raise SnapshotCarryForwardIncomplete(
            "[validation.carry_forward].builds must be a non-empty list of per-build attestations"
        )
    attested: dict[int, Mapping[str, Any]] = {}
    for entry in builds_table:
        if not isinstance(entry, dict):
            raise SnapshotError("[validation.carry_forward].builds entries must be tables")
        build = entry.get("build")
        if not isinstance(build, int) or isinstance(build, bool):
            raise SnapshotError(
                "[validation.carry_forward].builds entries must carry an integer 'build', "
                f"got {build!r}"
            )
        if build in attested:
            raise SnapshotError(
                f"[validation.carry_forward].builds carries more than one entry for build {build}"
            )
        for field_name in _CARRY_FORWARD_BUILD_FIELDS:
            value = entry.get(field_name)
            if not isinstance(value, str) or not value.strip():
                raise SnapshotCarryForwardIncomplete(
                    f"[validation.carry_forward].builds entry for build {build} is missing a "
                    f"non-blank {field_name!r} (research.md D4: the notes consulted, where they "
                    "were read, the date, and the reading)"
                )
        attested[build] = entry
    missing = [build for build in intervening_builds if build not in attested]
    if missing:
        raise SnapshotCarryForwardIncomplete(
            f"carry-forward validation record is missing an attestation for build(s) {missing} "
            f"— every build between source_last_implemented_build "
            f"({source_last_implemented_build}) and describes_build ({describes_build}) must be "
            "listed with its notes consulted, where, when and the reading (research.md D4)"
        )
    extra = sorted(set(attested) - set(intervening_builds))
    if extra:
        raise SnapshotError(
            f"[validation.carry_forward].builds attests build(s) {extra} not declared in "
            "intervening_builds — an attestation for a build the record does not also claim as "
            "required to cover is not evidence of completeness"
        )


def parse_promotion(snapshot_toml_text: str) -> tuple[bool, ValidationRecord | None]:
    """Parse `snapshot.toml`'s FR-034 promotion flag and its FR-030 validation record.

    `[snapshot].promoted` defaults to `False` when absent — an omitted flag is not a promotion.
    A `[validation]` table that is absent, or present with no keys at all, is "no validation
    recorded" and parses to `None`; a `[validation]` table that is present but missing one of the
    four required fields is malformed and raises `SnapshotError` regardless of `promoted`, because
    a partial validation record is not the same thing as none at all. `method = "carry-forward"`
    is checked the same way, by the same discipline (T642, research.md D4): its
    `[validation.carry_forward]` content must attest every build it declares as needing coverage,
    regardless of `promoted` — see `_check_carry_forward_completeness`. Setting `promoted = true`
    together with `validation is None` raises `SnapshotPromotionError`: FR-034's "MUST NOT promote
    an unvalidated snapshot" is enforced here, at the one place both are read together.
    """
    data = _load_toml(snapshot_toml_text)
    table = _require_table(data, "snapshot")
    promoted = table.get("promoted", False)
    if not isinstance(promoted, bool):
        raise SnapshotError(
            f"snapshot.toml: [snapshot].promoted must be a boolean, got {promoted!r}"
        )
    validation_table = data.get("validation")
    validation: ValidationRecord | None
    if validation_table is None or (isinstance(validation_table, dict) and not validation_table):
        validation = None
    elif not isinstance(validation_table, dict):
        raise SnapshotError("snapshot.toml: [validation] must be a table")
    else:
        validation = _parse_validation_record(validation_table)
        if validation.method == "carry-forward":
            describes_build = table.get("describes_build")
            if not isinstance(describes_build, int) or isinstance(describes_build, bool):
                raise SnapshotError(
                    "snapshot.toml: [snapshot].describes_build must be an integer before a "
                    "carry-forward [validation] record can be checked for completeness"
                )
            _check_carry_forward_completeness(validation, describes_build)
    if promoted and validation is None:
        raise SnapshotPromotionError(
            "snapshot.toml: promoted = true requires a non-empty [validation] record (FR-034); "
            "an unvalidated snapshot is never promoted"
        )
    return promoted, validation


def parse_aliases(aliases_toml_text: str, rules: Mapping[str, Any]) -> tuple[Alias, ...]:
    """Parse and validate `aliases.toml` against the `rules.json` body `rules` (T761, FR-022d).

    Refused with `SnapshotError`: invalid TOML; a top-level key other than the `alias` array of
    tables; an entry that is not a table; an entry key outside `_ALIAS_KEYS`, or missing, or not a
    non-blank string (an integer `id` is refused, not coerced: `rules.json` keys are strings); a
    `kind` outside `ALIAS_KINDS`; a `target` that `rules.json` does not name under the same `kind`
    (so an alias never chains through another); an `id` that `rules.json` names under that `kind`
    (the pack's own entity is never shadowed, and an alias is never the way to reach a named one);
    and a second alias for one (`kind`, `id`). A file with no `[[alias]]` at all parses to `()`.
    """
    try:
        data = tomllib.loads(aliases_toml_text)
    except tomllib.TOMLDecodeError as exc:
        raise SnapshotError(f"{ALIASES_FILENAME} is not valid TOML: {exc}") from exc
    unexpected_tables = sorted(set(data) - {"alias"})
    if unexpected_tables:
        raise SnapshotError(
            f"{ALIASES_FILENAME}: only [[alias]] tables are allowed, got {unexpected_tables}"
        )
    entries = data.get("alias", [])
    if not isinstance(entries, list):
        raise SnapshotError(f"{ALIASES_FILENAME}: 'alias' must be an array of [[alias]] tables")
    entities = rules.get("entities", {})
    aliases: list[Alias] = []
    seen: set[tuple[str, str]] = set()
    for position, entry in enumerate(entries, start=1):
        where = f"{ALIASES_FILENAME}: [[alias]] number {position}"
        if not isinstance(entry, dict):
            raise SnapshotError(f"{where} must be a table")
        extra = sorted(set(entry) - set(_ALIAS_KEYS))
        if extra:
            raise SnapshotError(f"{where} carries key(s) {extra} outside {list(_ALIAS_KEYS)}")
        for key in _ALIAS_KEYS:
            value = entry.get(key)
            if not isinstance(value, str) or not value.strip():
                raise SnapshotError(f"{where}: {key} must be a non-blank string, got {value!r}")
        alias = Alias(**{key: entry[key] for key in _ALIAS_KEYS})
        where = f"{ALIASES_FILENAME}: alias of {alias.kind} {alias.id!r}"
        if alias.kind not in ALIAS_KINDS:
            raise SnapshotError(
                f"{where}: kind must be one of {list(ALIAS_KINDS)}, got {alias.kind!r}"
            )
        named = entities.get(alias.kind, {})
        if alias.id in named:
            raise SnapshotError(
                f"{where}: rules.json already names {alias.kind} {alias.id!r}, so it needs no "
                "alias and an alias never shadows a named entity"
            )
        if alias.target not in named:
            raise SnapshotError(
                f"{where}: target {alias.target!r} is not a {alias.kind} rules.json names"
            )
        if (alias.kind, alias.id) in seen:
            raise SnapshotError(f"{where}: more than one alias for {alias.kind} {alias.id!r}")
        seen.add((alias.kind, alias.id))
        aliases.append(alias)
    return tuple(aliases)


def _non_blank(where: str, entry: Mapping[str, Any], key: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SnapshotError(f"{where}: {key} must be a non-blank string, got {value!r}")
    return value


def parse_starting_objects(
    text: str, rules: Mapping[str, Any]
) -> tuple[tuple[StartingObject, ...], tuple[StartingObjectOpen, ...]]:
    """Parse and validate `starting_objects.toml` against the `rules.json` body `rules` (T925).

    Refused with `SnapshotError`: invalid TOML; a top-level key other than the `starting_object`
    and `open` arrays of tables; an entry that is not a table, that carries a key outside its
    key set (`unit_id` is the one optional key of a `starting_object`), or lacks a required one;
    a non-blank-string key that is not one; a `count` that is not a positive integer (a bool is
    refused); a `role` outside `STARTING_ROLES`; a `kind` outside `STARTING_OBJECT_KINDS`; an
    `applies` outside `STARTING_APPLIES`; a `civilisation` that `rules.json` does not model (`"*"`
    is allowed for a `baseline` row only); a `unit_id` that `rules.json` does not name as a unit,
    or whose name differs from `object`; and a second row for one (role, civilisation, preset,
    object, applies). An `[[open]]` row names a civilisation `rules.json` models, or `"*"`.
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise SnapshotError(f"{STARTING_OBJECTS_FILENAME} is not valid TOML: {exc}") from exc
    unexpected = sorted(set(data) - {"starting_object", "open"})
    if unexpected:
        raise SnapshotError(
            f"{STARTING_OBJECTS_FILENAME}: only [[starting_object]] and [[open]] tables are "
            f"allowed, got {unexpected}"
        )
    civilisations = rules.get("civilisations", {})
    units = rules.get("entities", {}).get("unit", {})
    rows: list[StartingObject] = []
    seen: set[tuple[str, str, str, str, str]] = set()
    entries = data.get("starting_object", [])
    if not isinstance(entries, list):
        raise SnapshotError(f"{STARTING_OBJECTS_FILENAME}: 'starting_object' must be an array")
    for position, entry in enumerate(entries, start=1):
        where = f"{STARTING_OBJECTS_FILENAME}: [[starting_object]] number {position}"
        if not isinstance(entry, dict):
            raise SnapshotError(f"{where} must be a table")
        extra = sorted(set(entry) - set(_STARTING_OBJECT_KEYS) - {"unit_id"})
        if extra:
            raise SnapshotError(f"{where} carries key(s) {extra} outside its key set")
        text_keys = [key for key in _STARTING_OBJECT_KEYS if key != "count"]
        values = {key: _non_blank(where, entry, key) for key in text_keys}
        count = entry.get("count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise SnapshotError(f"{where}: count must be a positive integer, got {count!r}")
        if values["role"] not in STARTING_ROLES:
            raise SnapshotError(
                f"{where}: role must be one of {list(STARTING_ROLES)}, got {values['role']!r}"
            )
        if values["kind"] not in STARTING_OBJECT_KINDS:
            raise SnapshotError(
                f"{where}: kind must be one of {list(STARTING_OBJECT_KINDS)}, "
                f"got {values['kind']!r}"
            )
        if values["applies"] not in STARTING_APPLIES:
            raise SnapshotError(
                f"{where}: applies must be one of {list(STARTING_APPLIES)}, "
                f"got {values['applies']!r}"
            )
        star = values["role"] == "baseline" and values["civilisation"] == "*"
        if values["civilisation"] not in civilisations and not star:
            raise SnapshotError(
                f"{where}: civilisation {values['civilisation']!r} is not one rules.json models"
            )
        unit_id: str | None = None
        if "unit_id" in entry:
            unit_id = _non_blank(where, entry, "unit_id")
            named = units.get(unit_id)
            if values["kind"] != "unit" or named is None:
                raise SnapshotError(f"{where}: unit_id {unit_id!r} is not a unit rules.json names")
            if named.get("name") != values["object"]:
                raise SnapshotError(
                    f"{where}: unit_id {unit_id!r} is {named.get('name')!r} in rules.json, "
                    f"not {values['object']!r}"
                )
        key = (
            values["role"],
            values["civilisation"],
            values["preset"],
            values["object"],
            values["applies"],
        )
        if key in seen:
            raise SnapshotError(f"{where}: more than one row for {list(key)}")
        seen.add(key)
        rows.append(StartingObject(count=count, unit_id=unit_id, **values))
    owed: list[StartingObjectOpen] = []
    open_entries = data.get("open", [])
    if not isinstance(open_entries, list):
        raise SnapshotError(f"{STARTING_OBJECTS_FILENAME}: 'open' must be an array")
    for position, entry in enumerate(open_entries, start=1):
        where = f"{STARTING_OBJECTS_FILENAME}: [[open]] number {position}"
        if not isinstance(entry, dict):
            raise SnapshotError(f"{where} must be a table")
        extra = sorted(set(entry) - set(_STARTING_OPEN_KEYS))
        if extra:
            raise SnapshotError(f"{where} carries key(s) {extra} outside its key set")
        values = {key: _non_blank(where, entry, key) for key in _STARTING_OPEN_KEYS}
        if values["civilisation"] != "*" and values["civilisation"] not in civilisations:
            raise SnapshotError(
                f"{where}: civilisation {values['civilisation']!r} is neither '*' nor modelled"
            )
        owed.append(StartingObjectOpen(**values))
    return tuple(rows), tuple(owed)


def parse_withdrawals(text: str, rules: Mapping[str, Any]) -> tuple[Withdrawal, ...]:
    """Parse and validate `withdrawals.toml` against the `rules.json` body `rules`.

    Refused with `SnapshotError`: invalid TOML; a top-level key other than `withdrawal`; an entry
    that is not a table of exactly `_WITHDRAWAL_KEYS`, each a non-blank string; a `field` outside
    `WITHDRAWABLE_FIELDS`; an entity `rules.json` does not name; and a second row for one
    (kind, id, field).
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise SnapshotError(f"{WITHDRAWALS_FILENAME} is not valid TOML: {exc}") from exc
    entries = data.get("withdrawal")
    if set(data) != {"withdrawal"} or not isinstance(entries, list):
        raise SnapshotError(f"{WITHDRAWALS_FILENAME}: only [[withdrawal]] tables are allowed")
    rows: list[Withdrawal] = []
    seen: set[tuple[str, str, str]] = set()
    for position, entry in enumerate(entries, start=1):
        where = f"{WITHDRAWALS_FILENAME}: [[withdrawal]] number {position}"
        if not isinstance(entry, dict) or set(entry) - set(_WITHDRAWAL_KEYS):
            raise SnapshotError(f"{where} must be a table of {list(_WITHDRAWAL_KEYS)}")
        row = Withdrawal(**{key: _non_blank(where, entry, key) for key in _WITHDRAWAL_KEYS})
        if row.field not in WITHDRAWABLE_FIELDS:
            raise SnapshotError(f"{where}: field {row.field!r} cannot be withdrawn")
        if row.id not in rules.get("entities", {}).get(row.kind, {}):
            raise SnapshotError(f"{where}: rules.json names no {row.kind} {row.id!r}")
        key = (row.kind, row.id, row.field)
        if key in seen:
            raise SnapshotError(f"{where}: more than one row for {list(key)}")
        seen.add(key)
        rows.append(row)
    return tuple(rows)


def _named_entity(where: str, entry: object, rules: Mapping[str, Any]) -> tuple[str, str]:
    """The `(kind, id)` of `entry`, which must be an entity `rules.json` names."""
    if not isinstance(entry, dict):
        raise SnapshotError(f"{where} must be a table")
    kind, entity_id = _non_blank(where, entry, "kind"), _non_blank(where, entry, "id")
    if entity_id not in rules.get("entities", {}).get(kind, {}):
        raise SnapshotError(f"{where}: rules.json names no {kind} {entity_id!r}")
    return kind, entity_id


def _array(where: str, entry: Mapping[str, Any], key: str) -> list[Any]:
    value = entry.get(key)
    if not isinstance(value, list):
        raise SnapshotError(f"{where}: {key!r} must be an array")
    return value


def _covered_civilisations(
    where: str, entry: Mapping[str, Any], rules: Mapping[str, Any]
) -> tuple[str, ...]:
    """A non-empty list of distinct civilisations `rules.json` models."""
    names = _array(where, entry, "civilisations")
    known = rules.get("civilisations", {})
    if not names or not all(isinstance(name, str) and name in known for name in names):
        raise SnapshotError(f"{where}: civilisations must be names rules.json models, not {names}")
    if len(set(names)) != len(names):
        raise SnapshotError(f"{where}: a civilisation is listed twice")
    return tuple(names)


def parse_prerequisites(
    text: str, rules: Mapping[str, Any]
) -> tuple[tuple[Prerequisite, ...], tuple[PrerequisiteOpen, ...]]:
    """Parse and validate `prerequisites.toml` against the `rules.json` body `rules`.

    Refused with `SnapshotError`: invalid TOML; a top-level key other than the `prerequisite` and
    `open` arrays; an entry that is not a table of exactly its key set; a blank string; an entity
    or a required entity `rules.json` does not name; a requirement outside `REQUIREMENT_KINDS`,
    repeated, or naming the row's own entity; `civilisations` empty, repeated or not modelled;
    `sources` empty or not tables of `source_key` and `source_text`; and a second row, answered or
    open, for one (entity, civilisation). That a `source_text` is in the pack is not checkable
    here (the loader reads no pack); the package's tests check it.
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise SnapshotError(f"{PREREQUISITES_FILENAME} is not valid TOML: {exc}") from exc
    if set(data) - {"prerequisite", "open"}:
        raise SnapshotError(f"{PREREQUISITES_FILENAME}: only [[prerequisite]] and [[open]] tables")
    seen: set[tuple[str, str, str]] = set()

    def _claim(where: str, entity: tuple[str, str], civilisations: tuple[str, ...]) -> None:
        for civilisation in civilisations:
            if (*entity, civilisation) in seen:
                raise SnapshotError(f"{where}: a second row for {entity} and {civilisation}")
            seen.add((*entity, civilisation))

    def _entries(table: str, keys: tuple[str, ...]) -> Iterator[tuple[str, Mapping[str, Any]]]:
        for position, entry in enumerate(_array(PREREQUISITES_FILENAME, data, table), start=1):
            where = f"{PREREQUISITES_FILENAME}: [[{table}]] number {position}"
            if not isinstance(entry, dict) or set(entry) != set(keys):
                raise SnapshotError(f"{where} must be a table of exactly {list(keys)}")
            yield where, entry

    rows: list[Prerequisite] = []
    if "prerequisite" in data:
        for where, entry in _entries("prerequisite", _PREREQUISITE_KEYS):
            entity = _named_entity(where, entry, rules)
            civilisations = _covered_civilisations(where, entry, rules)
            requires: list[tuple[str, str]] = []
            for item in _array(where, entry, "requires"):
                required = _named_entity(f"{where}: requires", item, rules)
                if (
                    set(item) != {"kind", "id"}
                    or required[0] not in REQUIREMENT_KINDS
                    or required == entity
                    or required in requires
                ):
                    raise SnapshotError(f"{where}: requirement {item!r} is not allowed")
                requires.append(required)
            read_on = _non_blank(where, entry, "read_on")
            citations: list[Citation] = []
            for item in _array(where, entry, "sources"):
                if not isinstance(item, dict) or set(item) != {"source_key", "source_text"}:
                    raise SnapshotError(f"{where}: a source is a source_key and a source_text")
                citations.append(
                    Citation(
                        source_key=_non_blank(where, item, "source_key"),
                        source_text=_non_blank(where, item, "source_text"),
                        read_on=read_on,
                    )
                )
            if not citations:
                raise SnapshotError(f"{where}: sources must not be empty")
            _claim(where, entity, civilisations)
            rows.append(Prerequisite(*entity, civilisations, tuple(requires), tuple(citations)))
    owed: list[PrerequisiteOpen] = []
    if "open" in data:
        for where, entry in _entries("open", _PREREQUISITE_OPEN_KEYS):
            entity = _named_entity(where, entry, rules)
            civilisations = _covered_civilisations(where, entry, rules)
            _claim(where, entity, civilisations)
            reason = _non_blank(where, entry, "reason")
            owed.append(PrerequisiteOpen(*entity, civilisations, reason))
    return tuple(rows), tuple(owed)


def _check_added_buildings(
    directory: str, effects_toml: bytes, rules_json: bytes, aliases: Sequence[Alias]
) -> None:
    """T764: every building a `produced_at` effect adds is a building the snapshot knows — one
    `rules.json` names, or one its `aliases.toml` states (an identifier a recording carries). An
    effect cannot check that itself, as it never sees the rules; the loader holds both. Refused
    with `SnapshotError`, naming the identifier. The check reads the **parsed** effects, never the
    bytes of the file, so an escaped TOML spelling of `produced_at` is checked like any other; a
    file that is not a valid effects file is refused here, as it would be at the first query."""
    try:
        parsed = effects.parse_effects_toml(effects_toml.decode("utf-8"))
    except (ValueError, effects.EffectsError) as exc:
        raise SnapshotError(f"{directory}: effects.toml is not valid: {exc}") from exc
    references = effects.producing_building_references(parsed)
    if not references:
        return
    try:
        rules = json.loads(rules_json)
    except ValueError as exc:
        raise SnapshotError(f"{directory}: rules.json is not valid text: {exc}") from exc
    named = rules.get("entities", {}).get("building", {}) if isinstance(rules, dict) else {}
    aliased = {alias.id for alias in aliases if alias.kind == "building"}
    for reference in references:
        if reference not in named and reference not in aliased:
            raise SnapshotError(
                f"{directory}: effects.toml adds producing building {reference!r}, which neither "
                "rules.json nor aliases.toml names as a building"
            )


def load_snapshot(directory: str) -> Snapshot:
    """Load one packaged snapshot by its directory name under `snapshots/`.

    Recomputes the digest over the packaged `rules.json` and `effects.toml` and compares it with
    the digest `snapshot.toml` records; a disagreement raises `SnapshotDigestMismatch` instead of
    returning anything — there is no code path that serves stale or tampered content (FR-025). The
    digest is checked before promotion is read: a tampered snapshot is refused on that basis alone,
    regardless of what its `promoted`/`[validation]` fields claim. Once the digest matches,
    `parse_promotion` is applied and may itself raise `SnapshotPromotionError` (FR-034) — loading
    an unpromoted, unvalidated snapshot is not an error; it is only excluded from
    `load_resolvable_snapshots`.
    """
    snapshot_dir = _snapshots_root().joinpath(directory)
    if not snapshot_dir.is_dir():
        raise SnapshotError(f"no packaged snapshot directory {directory!r}")
    try:
        identity_text = snapshot_dir.joinpath(IDENTITY_FILENAME).read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        # A `ValueError`, but not a `SnapshotError`: left bare it is outside the deployment-fault
        # set and would surface as a defect (T666n). A TOML syntax error is already wrapped by
        # `_load_toml`; this is the one failure that precedes it.
        raise SnapshotError(
            f"{directory}: {IDENTITY_FILENAME} is not valid UTF-8 text: {exc}"
        ) from exc
    identity = parse_identity(identity_text)
    rules_json = snapshot_dir.joinpath("rules.json").read_bytes()
    effects_toml = snapshot_dir.joinpath("effects.toml").read_bytes()
    aliases_file = snapshot_dir.joinpath(ALIASES_FILENAME)
    aliases_toml = aliases_file.read_bytes() if aliases_file.is_file() else None
    starting_file = snapshot_dir.joinpath(STARTING_OBJECTS_FILENAME)
    starting_toml = starting_file.read_bytes() if starting_file.is_file() else None
    withdrawals_file = snapshot_dir.joinpath(WITHDRAWALS_FILENAME)
    withdrawals_toml = withdrawals_file.read_bytes() if withdrawals_file.is_file() else None
    prerequisites_file = snapshot_dir.joinpath(PREREQUISITES_FILENAME)
    prerequisites_toml = prerequisites_file.read_bytes() if prerequisites_file.is_file() else None
    recomputed = compute_digest(
        rules_json,
        effects_toml,
        aliases_toml,
        starting_toml,
        withdrawals_toml,
        prerequisites_toml,
    )
    if recomputed != identity.digest:
        covered = (
            "rules.json and effects.toml"
            + (" and aliases.toml" if aliases_toml is not None else "")
            + (f" and {STARTING_OBJECTS_FILENAME}" if starting_toml is not None else "")
            + (f" and {WITHDRAWALS_FILENAME}" if withdrawals_toml is not None else "")
            + (f" and {PREREQUISITES_FILENAME}" if prerequisites_toml is not None else "")
        )
        raise SnapshotDigestMismatch(
            f"{directory}: recorded digest {identity.digest} does not match the digest "
            f"recomputed over {covered}, {recomputed}"
        )
    promoted, validation = parse_promotion(identity_text)
    aliases: tuple[Alias, ...] = ()
    if aliases_toml is not None:
        try:
            aliases_text = aliases_toml.decode("utf-8")
            rules = json.loads(rules_json)
        except ValueError as exc:
            raise SnapshotError(
                f"{directory}: {ALIASES_FILENAME} or rules.json is not valid text: {exc}"
            ) from exc
        if not isinstance(rules, dict):
            raise SnapshotError(f"{directory}: rules.json must be a JSON object")
        try:
            aliases = parse_aliases(aliases_text, rules)
        except SnapshotError as exc:
            raise SnapshotError(f"{directory}: {exc}") from exc
    starting: tuple[StartingObject, ...] = ()
    starting_open: tuple[StartingObjectOpen, ...] = ()
    if starting_toml is not None:
        try:
            starting_rules = json.loads(rules_json)
            if not isinstance(starting_rules, dict):
                raise SnapshotError("rules.json must be a JSON object")
            starting, starting_open = parse_starting_objects(
                starting_toml.decode("utf-8"), starting_rules
            )
        except ValueError as exc:
            # `SnapshotError` is a `ValueError`; a bare one is a text or JSON fault.
            raise SnapshotError(f"{directory}: {exc}") from exc
    withdrawals: tuple[Withdrawal, ...] = ()
    if withdrawals_toml is not None:
        try:
            withdrawal_rules = json.loads(rules_json)
            if not isinstance(withdrawal_rules, dict):
                raise SnapshotError("rules.json must be a JSON object")
            withdrawals = parse_withdrawals(withdrawals_toml.decode("utf-8"), withdrawal_rules)
        except ValueError as exc:
            raise SnapshotError(f"{directory}: {exc}") from exc
    prerequisites: tuple[Prerequisite, ...] = ()
    prerequisites_open: tuple[PrerequisiteOpen, ...] = ()
    if prerequisites_toml is not None:
        try:
            prerequisite_rules = json.loads(rules_json)
            if not isinstance(prerequisite_rules, dict):
                raise SnapshotError("rules.json must be a JSON object")
            prerequisites, prerequisites_open = parse_prerequisites(
                prerequisites_toml.decode("utf-8"), prerequisite_rules
            )
        except ValueError as exc:
            raise SnapshotError(f"{directory}: {exc}") from exc
    _check_added_buildings(directory, effects_toml, rules_json, aliases)
    normaliser_version = parse_normaliser_version(identity_text)
    _check_rules_shape(directory, normaliser_version, rules_json)
    return Snapshot(
        directory=directory,
        identity=identity,
        promoted=promoted,
        validation=validation,
        supersedes=parse_supersedes(identity_text),
        aliases=aliases,
        normaliser_version=normaliser_version,
        starting_objects=starting,
        starting_objects_open=starting_open,
        has_starting_objects=starting_toml is not None,
        withdrawals=withdrawals,
        prerequisites=prerequisites,
        prerequisites_open=prerequisites_open,
    )


def _superseded_directories(snapshots: Sequence[Snapshot]) -> frozenset[str]:
    """The directories of every snapshot another snapshot supersedes, after checking that every
    `supersedes` can be honoured (T746; see the module docstring, "Supersession").

    Refused with `SnapshotError`, each naming the snapshot at fault: a superseding snapshot that is
    not promoted (it never resolves, so it would hide a promoted one and leave the build with none);
    a `supersedes` naming no installed snapshot, naming one of another build, naming one that is not
    promoted, or naming a digest that more than one installed snapshot of the build carries; a
    snapshot superseded by two (two live snapshots for the build, which resolution would otherwise
    only discover on first use); and a cycle, including a snapshot superseding itself.
    """
    target_of: dict[str, str] = {}
    superseded_by: dict[str, str] = {}
    for snapshot in snapshots:
        if snapshot.supersedes is None:
            continue
        name = f"{snapshot.directory!r}"
        if not snapshot.promoted:
            raise SnapshotError(
                f"{name} supersedes {snapshot.supersedes} but is not promoted: an unpromoted "
                "snapshot never resolves, so it cannot replace a promoted one"
            )
        build = snapshot.identity.describes_build
        same_digest = [s for s in snapshots if s.identity.digest == snapshot.supersedes]
        targets = [s for s in same_digest if s.identity.describes_build == build]
        if not targets:
            if same_digest:
                raise SnapshotError(
                    f"{name} supersedes {snapshot.supersedes}, which describes build "
                    f"{same_digest[0].identity.describes_build}, not build {build}: a snapshot "
                    "may only supersede one of the same build"
                )
            raise SnapshotError(
                f"{name} supersedes {snapshot.supersedes}, which no installed snapshot carries"
            )
        if len(targets) > 1:
            raise SnapshotError(
                f"{name} supersedes {snapshot.supersedes}, which more than one installed snapshot "
                f"of build {build} carries: {[t.directory for t in targets]}"
            )
        (target,) = targets
        if not target.promoted:
            raise SnapshotError(
                f"{name} supersedes {target.directory!r}, which is not promoted: only a promoted "
                "snapshot can be superseded"
            )
        if target.directory in superseded_by:
            raise SnapshotError(
                f"{target.directory!r} is superseded more than once, by "
                f"{superseded_by[target.directory]!r} and {snapshot.directory!r}: a build would "
                "keep two current snapshots"
            )
        superseded_by[target.directory] = snapshot.directory
        target_of[snapshot.directory] = target.directory
    for start in target_of:
        seen = [start]
        current = start
        while current in target_of:
            current = target_of[current]
            if current in seen:
                raise SnapshotError(
                    "snapshots supersede each other in a cycle: "
                    + " -> ".join(repr(d) for d in [*seen, current])
                )
            seen.append(current)
    return frozenset(superseded_by)


@functools.cache
def load_all_snapshots() -> tuple[Snapshot, ...]:
    """Every packaged snapshot, loaded and digest-verified, in directory-name order.

    Used by the immutability test that walks every committed snapshot directory — a snapshot that
    fails to load (a bad digest, a malformed identity, an unpromotable promotion flag) raises
    rather than being silently skipped. Includes unpromoted snapshots: they are valid, loadable
    data, just not resolvable by build (`load_resolvable_snapshots` is the filtered set), and
    includes superseded ones (T746), which stay the way to find the snapshot an identity names.
    **A `supersedes` that cannot be honoured raises here** (`_superseded_directories`), so no
    consumer of the installed set - the resolver, the immutability walk, a reproduction - ever sees
    an inconsistent one.

    **Cached (T652b)**, the same way `query._rules`/`query._civilisations_modelled`/`effects.
    _effects` already are: the packaged `snapshots/` tree is immutable once committed (FR-025), so
    re-reading and re-digesting it for every query in one analysis — 612 times, for one committed
    recording's own entity/field product, before this task — could never observe a different
    answer. `packages/knowledge/tests/conftest.py`'s autouse fixture clears this cache (and
    `load_resolvable_snapshots`'s and `snapshot_for`'s) around every test in this package, because
    `test_snapshot.py` monkeypatches `_snapshots_root` to a fresh, ephemeral `tmp_path` per test —
    a real production caller never does, so the cache lives for the whole process there, exactly
    like the other three.
    """
    snapshots = tuple(load_snapshot(name) for name in list_snapshot_directories())
    _superseded_directories(snapshots)
    return snapshots


@functools.cache
def load_resolvable_snapshots() -> tuple[Snapshot, ...]:
    """Every packaged snapshot that is **promoted** — the set FR-034's "only a promoted snapshot
    is resolvable by build" describes; `snapshot_for(build)` resolves among the subset
    `load_current_snapshots` returns.

    An unpromoted snapshot loads without error through `load_all_snapshots` (it is not corrupt,
    merely not yet validated) but never appears here: promotion, not mere presence on disk, is
    what makes a snapshot answerable. **A superseded snapshot is still promoted and still appears
    here** (T746): this is the promoted set, which the immutability and re-derivation walks need;
    `load_current_snapshots` is the set resolution by build reads.

    **Cached (T652b)** — see `load_all_snapshots`'s own docstring for why, and for the
    test-isolation fixture this relies on.
    """
    return tuple(snapshot for snapshot in load_all_snapshots() if snapshot.promoted)


def load_current_snapshots() -> tuple[Snapshot, ...]:
    """Every promoted snapshot **no other snapshot supersedes** (T746) - the set `snapshot_for`
    resolves against, so a superseded snapshot is never what a build resolves to.

    Not cached of its own: both inputs are (`load_all_snapshots`, `load_resolvable_snapshots`), so
    it costs a set difference, and a cache of its own would be one more thing the test-isolation
    fixture has to know to clear (`packages/knowledge/tests/conftest.py`).
    """
    superseded = _superseded_directories(load_all_snapshots())
    return tuple(
        snapshot for snapshot in load_resolvable_snapshots() if snapshot.directory not in superseded
    )


@functools.cache
def _promoted_snapshot_for(build: int) -> Snapshot | KnowledgeGap:
    """FR-027's build resolution: an exact match on `describes_build` among
    `load_current_snapshots()` (the promoted snapshots none supersedes), or a gap.

    Exactly one parameter, no more: there is no nearest, no latest and no fallback parameter,
    because an argument that exists will eventually be passed
    (`test_snapshot_for_accepts_exactly_one_required_parameter` asserts this structurally, not
    only by review). A recording from a build with no promoted snapshot is
    `KnowledgeGap(cause="no-snapshot-for-build", build=build)`, never the nearest promoted snapshot
    and never the unpromoted snapshot that happens to share the same `describes_build` — promotion
    still gates resolvability (contracts/knowledge-base.md, "Promotion").

    A snapshot another snapshot supersedes (T746) is skipped: it is still promoted, but it is no
    longer what the build resolves to.

    More than one **current** promoted snapshot claiming the same `describes_build` is not a gap
    and not silently resolved by picking one: it is a data-integrity violation this module has no
    business papering over, so it raises `SnapshotError` instead. Nothing upstream of promotion
    (T639) or carry-forward (T642) prevents two promoted snapshots from describing the same build,
    and a `supersedes` is the only way to say one replaces the other, so this is checked here, at
    the one place both would be read together.

    **Cached (T652b)**, per `build` — see `load_all_snapshots`'s own docstring for why, and for the
    test-isolation fixture this relies on. This is the function `coverage.py`'s per-(entity, field)
    loop called once per pair before T652b resolved the build once for the whole stream instead;
    caching it here is a second, independent defence against the same cost, for any future caller
    that still resolves per-entity (`query._resolve_entity`, which this function underlies).
    """
    matches = tuple(
        snapshot
        for snapshot in load_current_snapshots()
        if snapshot.identity.describes_build == build
    )
    if not matches:
        return KnowledgeGap(cause="no-snapshot-for-build", build=build)
    if len(matches) > 1:
        raise SnapshotError(
            f"more than one promoted snapshot describes build {build}: "
            f"{[snapshot.directory for snapshot in matches]}"
        )
    return matches[0]


def verify_installed_snapshots() -> None:
    """Raise if the installed knowledge cannot answer for **any** build, whichever recording asks
    (T666h) - everything that is a fact about the deployment rather than about one recording.

    Three conditions, none of which needs a recording: every packaged snapshot loads and passes its
    digest check, and every `supersedes` can be honoured (`load_all_snapshots` raises on the first
    that does not, `SnapshotDigestMismatch` or another `SnapshotError`); and no two current promoted
    snapshots describe one build, which is the condition `snapshot_for` raises on - read here
    through `_promoted_snapshot_for` itself, once per build the promoted snapshots describe, so the
    check and the resolver cannot disagree about what counts as a duplicate.

    **It is cheap after the first call and says nothing it did not find.** Both resolvers are
    `functools.cache`d, so a healthy deployment pays one tree read for the process's life and
    thereafter one cache lookup per promoted build, with no I/O. A failure is *not* cached - a
    raised call is not memoised - so the first request after a repair sees it. A build with no
    promoted snapshot is a gap, not a fault, and passes. Returns nothing; raises `SnapshotError`
    (or an `OSError` for a packaged file that cannot be read).
    """
    builds = {snapshot.identity.describes_build for snapshot in load_current_snapshots()}
    for build in sorted(builds):
        _promoted_snapshot_for(build)


#: The one snapshot a reproduction has pinned for the current context (FR-043, T658), or `None` —
#: its value in every other call. A `ContextVar` and not a module global: it is set and restored by
#: `pinned_snapshot` below and nowhere else, and a concurrent task or thread never sees it.
_pinned: contextvars.ContextVar[Snapshot | None] = contextvars.ContextVar(
    "aoe2stats_knowledge_pinned_snapshot", default=None
)


@contextlib.contextmanager
def pinned_snapshot(pinned: Snapshot) -> Iterator[None]:
    """Resolve `pinned.identity.describes_build` to `pinned` itself while the block runs, whether
    or not it is promoted (FR-043, SC-005).

    Reproducing an analysis means resolving **the snapshot its identity names**, never "the one
    promoted for the build now": a knowledge refresh promotes a second snapshot and demotes the
    first, and the first must stay answerable by the identity that recorded it. Every reader of
    `snapshot_for` — the query surface, the coverage pass, a document builder — then sees the one
    snapshot, so no part of a reproduction can quietly read the newer one.

    This pins only what the caller passes: it does not choose a snapshot, does not search for one
    and falls back to nothing. A build the pinned snapshot does not describe resolves exactly as it
    always does. The previous pin (`None`, for every real call) is restored on exit even if the body
    raises.
    """
    token = _pinned.set(pinned)
    try:
        yield
    finally:
        _pinned.reset(token)


def snapshot_for(build: int) -> Snapshot | KnowledgeGap:
    """FR-027's build resolution — see `_promoted_snapshot_for` — unless `pinned_snapshot` is
    active for this build, in which case the pinned snapshot (FR-043).

    Exactly one parameter, no more: there is no nearest, no latest and no fallback parameter,
    because an argument that exists will eventually be passed. The pin is context, not an argument,
    and only a reproduction sets it.
    """
    pinned = _pinned.get()
    if pinned is not None and pinned.identity.describes_build == build:
        return pinned
    return _promoted_snapshot_for(build)


# `snapshot_for` is a plain function over a cached one: the cache is still cleared the way every
# existing caller clears it (`snapshot_for.cache_clear()`), and still never holds a pinned answer.
snapshot_for.cache_clear = _promoted_snapshot_for.cache_clear  # type: ignore[attr-defined]
