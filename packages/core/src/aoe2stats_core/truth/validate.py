"""The document validator: the ten rules of ``contracts/analysis-document.md`` and the five of
``specs/008-match-reconstruction/contracts/reconstruction-document.md`` (rules 11 to 14 and 17).

Run by the analyzer before an analysis is written. It takes the register as a mapping of datum id
to a duck-typed entry (``path``, ``tier``, ``status``, ``non_claim``, ``requires_knowledge``,
``engine``), so it depends on nothing but the tier type. It reports every violated rule, not only
the first.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import Any, Protocol

from aoe2stats_core.truth.identity import NOT_APPLICABLE, identity_digest
from aoe2stats_core.truth.tiers import Tier

LEVELS = frozenset({"low", "medium", "high"})

# Top-level keys that are not register data, exactly as the contract's rule 1 words them: the
# wall-clock set and the blocks that describe the document rather than carry values.
# ``schema_version`` is deliberately not here: the register publishes it as
# ``document.schema_version``, so it resolves like any other datum and carries a provenance entry
# (FR-007).
_CHECKPOINTS_STOPPED = "stock_checkpoints_stopped_at_ms"
# The record of knowledge rows an announcement contradicts: outside the register too, and rule 1
# admits one shape of it (contracts/reconstruction-document.md, "Contradicted knowledge").
_CONTRADICTED = "contradicted_knowledge"
_EXEMPT = frozenset(
    {
        "envelope",
        "extracted_at",
        "identity",
        "provenance",
        "knowledge_gaps",
        _CHECKPOINTS_STOPPED,
        _CONTRADICTED,
    }
)
_CONTRADICTION_KINDS = frozenset({"unit", "technology", "building"})
_CONTRADICTION_KEYS = frozenset(
    {
        "entity_kind",
        "entity",
        "claimed_age",
        "participant",
        "order_clock_ms",
        "announced_age",
        "announced_at_ms",
    }
)
_INFERRED = "inferred"
_RECONSTRUCTED = "reconstructed"

# The tiers a datum inside ``reconstructed`` may carry (rule 11).
_BLOCK_TIERS = frozenset({Tier.RECONSTRUCTED, Tier.DERIVED})

# The keys each reconstructed datum's instances carry, exactly (rule 13). Like ``_WILDCARD_VALUES``
# the register states a datum, not its shape, so the shape is stated here: a datum not listed has no
# declared shape and is refused, never silently accepted. ``value``, where declared, is an integer.
_DECLARED_KEYS: dict[str, frozenset[str]] = {
    "reconstruction.resources_spent": frozenset(
        {"participant", "resource", "value", "settled_by", "effects"}
    ),
    "reconstruction.age_up_modelled_arrival_ms": frozenset(
        {"participant", "age", "reached", "value", "settled_by", "effects"}
    ),
    "reconstruction.untied_deletions": frozenset(
        {"participant", "order", "could_change", "candidates"}
    ),
    "reconstruction.proven_state": frozenset(
        {"participant", "state", "entity", "value", "settled_by", "effects"}
    ),
}
_PROVEN_STATE = "reconstruction.proven_state"
# A proven state's one proof names its order in these facts, since the document carries no stream.
_ORDER_FACTS = frozenset({"order_kind", "order_entity", "order_clock_ms"})
_ORDER_KINDS = frozenset({"unit", "research", "placement"})
# Each proven state, to what a proof rule must settle to prove it.
_PROVEN_SETTLES = {
    "age": frozenset({"age"}),
    "building": frozenset({"controlled", "present"}),
    "technology": frozenset({"researched"}),
}
_AGES = frozenset({2, 3, 4})

# A settlement's ``by`` and the rules-registry family it must name (data-model section 5).
_FAMILY_OF_BY = {"proof": "proof", "rule": "deduction"}

# The data of ``contracts/estimates.md``: the estimates (every id with this prefix, under
# ``inferred``) and the leaves of the two seen data. Their presence names the reconstruction engine
# (rule 14).
_ESTIMATE_PREFIX = "participant.estimated_"
_SEEN_DATA = frozenset(
    {
        "participant.units_seen.object",
        "participant.units_seen.first_named_ms",
        "participant.units_seen.last_named_ms",
        "participant.units_seen.later_named_by.participant",
        "participant.units_seen.later_named_by.from_ms",
        "participant.producing_buildings_seen.object",
        "participant.producing_buildings_seen.first_order_ms",
        "participant.producing_buildings_seen.last_order_ms",
    }
)

# Rule 17 (SC-017): the one deduction rule a published value may name, and the one inferred datum
# that is not an estimate of this feature (006's own).
_ADMITTED_DEDUCTION = "D-WIN-1"
_ADMITTED_INFERRED = "participant.group_silence_episodes"


class Entry(Protocol):
    """What the validator reads of a register entry."""

    @property
    def path(self) -> str | None: ...
    @property
    def tier(self) -> Tier: ...
    @property
    def status(self) -> str: ...
    @property
    def non_claim(self) -> str | None: ...
    @property
    def requires_knowledge(self) -> tuple[str, ...]: ...
    @property
    def engine(self) -> int | None: ...


class RuleEntry(Protocol):
    """What rule 12 reads of an entry of the reconstruction's rules registry. Core cannot import the
    reconstruction package, so the caller resolves the registry and passes it in."""

    @property
    def status(self) -> str: ...
    @property
    def family(self) -> str: ...
    @property
    def settles(self) -> str: ...


class DocumentInvalid(ValueError):
    """The document breaks at least one rule; ``rules`` holds every rule number broken."""

    def __init__(self, violations: list[tuple[int, str]]) -> None:
        self.rules: frozenset[int] = frozenset(rule for rule, _ in violations)
        self.violations = tuple(violations)
        super().__init__("; ".join(f"rule {rule}: {text}" for rule, text in violations))


# The value type each wildcard register path admits beneath its one key. The register states the
# path, not the type, so the type is stated here and a wildcard path not listed covers nothing: a
# new wildcard in ``register.toml`` is refused (rule 1) until it is declared here, never silently
# widened to "anything" (FR-011, SC-003). ``engine.deps.*`` is a dependency name to its installed
# version string; ``participants[].age_up_commands.*`` is an age-technology id to the match-clock
# time of the command in milliseconds, which the extractor emits as an integer. ``bool`` is an
# ``int`` to Python and is not a time, so it is excluded explicitly.
_WILDCARD_VALUES: dict[str, type] = {
    "engine.deps.*": str,
    "participants[].age_up_commands.*": int,
    # A resource name to the stockpile the recording states at the start.
    "participants[].starting_resources.*": int,
    # An age ("2" to "4") to its announcement's clock, and a checkpoint's clock to its total.
    "participants[].ages_reached.*": int,
    "participants[].stock_totals.*": int,
    # The display names served beside a stored document (T709a): an id to the snapshot's name for
    # it, one block per entity kind.
    "knowledge_names.technology.*": str,
    "knowledge_names.unit.*": str,
    "knowledge_names.building.*": str,
}


def _scalar_of_kind(value: object, kind: type) -> bool:
    return isinstance(value, kind) and not isinstance(value, bool)


def _leaves(node: Any, path: str, wildcards: Mapping[str, type]) -> Iterator[tuple[str, bool]]:
    """Yield each leaf as ``(path, empty_mapping)``: dict keys joined by '.', every list index
    collapsed to '[]'. ``empty_mapping`` marks the leaf an empty dict leaves behind — a mapping
    with no entry beneath it, which is not a value.

    ``wildcards`` maps a wildcard root (``engine.deps``) to the type its values must have. A mapping
    at such a root is walked key by key and each key is **one** leaf, ``<root>.*``, provided its
    value is a scalar of that type: the key is never spliced into a path, so a dependency name with
    dots in it is one key, and nothing nested beneath it is ever a leaf of the wildcard. A key whose
    value is anything else (a mapping, a list, prose where a number belongs) yields the key's own
    path, which no register datum publishes, so rule 1 refuses it by name."""
    if isinstance(node, dict):
        if not node and path:
            yield path, True
        kind = wildcards.get(path)
        for key, value in node.items():
            child = f"{path}.{key}" if path else str(key)
            if kind is not None:
                yield (f"{path}.*" if _scalar_of_kind(value, kind) else child), False
            else:
                yield from _leaves(value, child, wildcards)
    elif isinstance(node, list):
        if not node:
            yield f"{path}[]", False
        for item in node:
            yield from _leaves(item, f"{path}[]", wildcards)
    else:
        yield path, False


def _blank(value: object) -> bool:
    return not isinstance(value, str) or not value.strip()


def _present_outside_inferred(
    document: Mapping[str, Any],
    register: Mapping[str, Entry],
    fail: Callable[[int, str], None],
) -> set[str]:
    """Rule 1, and the set of published data present outside ``inferred``: the one reading of what
    a document carries, shared by ``validate`` and ``present_data`` so the two cannot disagree.
    ``fail`` receives each rule 1 violation met on the way."""
    # An exact path matches one leaf. A path ending ``.*`` is the register's wildcard for a mapping
    # whose keys are data (``engine.deps.*``): the walk (``_leaves``) turns each key of such a
    # mapping whose value is a scalar of the declared type into the one leaf ``<root>.*``, so the
    # wildcard resolves like an exact path and covers exactly one key, one level deep. A wildcard
    # path with no declared value type is not resolvable at all.
    published_by_path: dict[str, list[str]] = {}
    wildcards: dict[str, type] = {}  # wildcard root (without the trailing '.*') -> value type
    for reg_id, reg_entry in register.items():
        if reg_entry.status == "published" and reg_entry.path is not None:
            kind = _WILDCARD_VALUES.get(reg_entry.path)
            if reg_entry.path.endswith(".*"):
                if kind is None:
                    continue
                wildcards[reg_entry.path[:-2]] = kind
            published_by_path.setdefault(reg_entry.path, []).append(reg_id)

    def resolve(leaf: str) -> list[str]:
        return published_by_path.get(leaf, [])

    present: set[str] = set()
    for key, value in document.items():
        if key in _EXEMPT or key in (_INFERRED, _RECONSTRUCTED):
            continue
        for leaf, empty_mapping in _leaves(value, str(key), wildcards):
            matches = resolve(leaf)
            if len(matches) == 1:
                present.add(matches[0])
            elif not matches:
                if leaf.endswith("[]") and any(
                    p.startswith(leaf + ".") or p.startswith(leaf + "[]") for p in published_by_path
                ):
                    continue  # an empty list whose elements are described further down
                if empty_mapping and leaf in wildcards:
                    continue  # an empty mapping whose entries the wildcard describes: no value
                fail(1, f"leaf {leaf!r} resolves to no published register datum")
            else:
                fail(1, f"leaf {leaf!r} resolves to several data: {sorted(matches)}")
    return present


def present_data(document: Mapping[str, Any], register: Mapping[str, Entry]) -> frozenset[str]:
    """The ids of the published data ``document`` carries outside ``inferred``, read exactly as
    ``validate`` reads them (rule 1's walk, wildcard keys and exempt blocks included).

    It exists for the builder that writes the provenance block: that block must name precisely the
    data the validator will find present (rule 2), so the builder asks the validator rather than
    keeping a second reading that can drift. A leaf that resolves to no datum, or to several, is
    not present here; ``validate`` is what refuses it."""
    return frozenset(_present_outside_inferred(document, register, lambda _rule, _text: None))


def _check_reconstructed(
    document: Mapping[str, Any],
    register: Mapping[str, Entry],
    rules: Mapping[str, RuleEntry] | None,
    fail: Callable[[int, str], None],
) -> set[str]:
    """Rules 11 to 13 on the ``reconstructed`` block; returns the data it validly carries."""
    block = document.get(_RECONSTRUCTED, {})
    carried: set[str] = set()
    if not isinstance(block, Mapping):
        fail(13, "the reconstructed block must be a mapping of datum id to instances")
        return carried
    for datum, instances in block.items():
        entry = register.get(datum)
        if entry is None or entry.status != "published":
            fail(11, f"{datum!r} inside reconstructed is not a published register datum")
            continue
        if entry.tier not in _BLOCK_TIERS:
            fail(11, f"{datum!r} is {entry.tier.value}; it may not appear inside reconstructed")
            continue
        if entry.path is not None:
            fail(11, f"{datum!r} is published at {entry.path!r} and may not also be inside it")
            continue
        carried.add(datum)
        declared = _DECLARED_KEYS.get(datum)
        if declared is None:
            fail(13, f"{datum!r} has no declared instance shape")
            continue
        if not isinstance(instances, list):
            fail(13, f"{datum!r} must be a list of instances")
            continue
        if datum == _PROVEN_STATE:
            _check_proven(document, instances, rules, fail)
        for i, instance in enumerate(instances):
            where = f"{datum!r} instance {i}"
            if not isinstance(instance, Mapping):
                fail(13, f"{where} must be a mapping")
                continue
            keys = set(instance)
            if keys != declared:
                fail(
                    13,
                    f"{where} carries keys {sorted(keys)}, declared {sorted(declared)} "
                    f"(missing {sorted(declared - keys)}, extra {sorted(keys - declared)})",
                )
            if (
                "value" in declared
                and "value" in instance
                and not _scalar_of_kind(instance["value"], int)
            ):
                fail(13, f"{where} has a value that is not an integer")
            if "settled_by" not in declared or "settled_by" not in instance:
                continue
            settlements = instance["settled_by"]
            if not isinstance(settlements, list):
                fail(13, f"{where} settled_by must be a list")
                continue
            for settlement in settlements:
                _check_settlement(settlement, rules, f"{where} settlement", fail)
            if datum == _PROVEN_STATE:
                _check_proof_order(instance.get("value"), settlements, where, fail)
    return carried


def _listed(document: Mapping[str, Any]) -> set[int]:
    return {
        p["player_number"]
        for p in document.get("participants", [])
        if isinstance(p, Mapping) and _scalar_of_kind(p.get("player_number"), int)
    }


def _check_contradicted(document: Mapping[str, Any], fail: Callable[[int, str], None]) -> None:
    """Rule 1 on `contradicted_knowledge`: absent, or a list of one entry per entity in order."""
    if _CONTRADICTED not in document:
        return
    entries = document[_CONTRADICTED]
    if not isinstance(entries, list) or not entries:
        fail(1, f"{_CONTRADICTED} must be a non-empty list when present")
        return
    listed = _listed(document)
    entities: list[tuple[str, int]] = []
    for i, entry in enumerate(entries):
        where = f"{_CONTRADICTED} entry {i}"
        if not isinstance(entry, Mapping) or set(entry) != _CONTRADICTION_KEYS:
            fail(1, f"{where} must carry exactly {sorted(_CONTRADICTION_KEYS)}")
            continue
        kind = entry["entity_kind"]
        numbers = {key: entry[key] for key in _CONTRADICTION_KEYS - {"entity_kind"}}
        if not isinstance(kind, str) or kind not in _CONTRADICTION_KINDS:
            fail(1, f"{where} names a kind outside {sorted(_CONTRADICTION_KINDS)}")
        elif not all(_scalar_of_kind(value, int) and value >= 0 for value in numbers.values()):
            fail(1, f"{where} has a field that is not a non-negative integer")
        else:
            entities.append((kind, entry["entity"]))
            if not {entry["claimed_age"], entry["announced_age"]} <= _AGES:
                fail(1, f"{where} names an age outside {sorted(_AGES)}")
            if entry["announced_age"] > entry["claimed_age"]:
                fail(1, f"{where} is contradicted by an age above the one claimed")
            if entry["order_clock_ms"] >= entry["announced_at_ms"]:
                fail(1, f"{where} has an order that is not before its announcement")
            if entry["participant"] not in listed:
                fail(1, f"{where} names a participant the document does not list")
    if entities != sorted(set(entities)):
        fail(1, f"{_CONTRADICTED} must hold one entry per entity, ordered by kind then id")


def _check_proven(
    document: Mapping[str, Any],
    instances: list[object],
    rules: Mapping[str, RuleEntry] | None,
    fail: Callable[[int, str], None],
) -> None:
    """Rule 13 on what the proven states say: each one possible, proven by a rule that settles
    it, and stated once. The keys are checked with the other data's."""
    listed = _listed(document)
    stated: set[tuple[int, str, int]] = set()
    for i, instance in enumerate(instances):
        if not isinstance(instance, Mapping):
            continue
        where = f"{_PROVEN_STATE!r} instance {i}"
        participant, state = instance.get("participant"), instance.get("state")
        entity = instance.get("entity")
        if not _scalar_of_kind(participant, int) or participant not in listed:
            fail(13, f"{where} names a participant the document does not list")
        if not isinstance(state, str) or state not in _PROVEN_SETTLES:
            fail(13, f"{where} states something outside {sorted(_PROVEN_SETTLES)}")
            continue
        if not isinstance(entity, int) or isinstance(entity, bool) or entity < 0:
            fail(13, f"{where} names an entity that is not a non-negative integer")
        elif state == "age" and entity not in _AGES:
            fail(13, f"{where} names an age outside {sorted(_AGES)}")
        if instance.get("effects") != []:
            fail(13, f"{where} carries effects, which no proof states")
        if isinstance(participant, int) and isinstance(entity, int):
            if (participant, state, entity) in stated:
                fail(13, f"{where} states the same thing twice")
            stated.add((participant, state, entity))
        settlements = instance.get("settled_by")
        for settlement in settlements if isinstance(settlements, list) else []:
            if not isinstance(settlement, Mapping):
                continue
            if settlement.get("at_ms") != instance.get("value"):
                fail(13, f"{where} is settled at a clock that is not its value")
            rule = settlement.get("rule")
            entry = rules.get(rule) if rules is not None and isinstance(rule, str) else None
            if entry is not None and entry.settles not in _PROVEN_SETTLES[state]:
                fail(13, f"{where} is settled by {rule}, which does not prove a {state}")


def _check_recorded_mappings(document: Mapping[str, Any], fail: Callable[[int, str], None]) -> None:
    """Rule 13 on the two mappings read from the recording: ages by number, totals by clock."""
    for participant in document.get("participants", []):
        if not isinstance(participant, Mapping):
            continue
        for key, admits, what in (
            ("ages_reached", lambda k: k in {str(age) for age in _AGES}, "an age"),
            ("stock_totals", lambda k: k.isascii() and k.isdigit(), "a clock"),
        ):
            mapping = participant.get(key, {})
            if not isinstance(mapping, Mapping):
                fail(13, f"{key} must be a mapping")
                continue
            for stated, value in mapping.items():
                if not isinstance(stated, str) or not admits(stated):
                    fail(13, f"{key} has a key that is not {what}: {stated!r}")
                if isinstance(value, int) and value < 0:
                    fail(13, f"{key} has a negative value under {stated!r}")


def _check_proof_order(
    value: object,
    settlements: list[object],
    where: str,
    fail: Callable[[int, str], None],
) -> None:
    """Rule 13 on a proven state: one settlement, naming its order at the published clock."""
    settlement = settlements[0] if len(settlements) == 1 else None
    facts = settlement.get("facts") if isinstance(settlement, Mapping) else None
    if not isinstance(facts, Mapping) or set(facts) != _ORDER_FACTS:
        fail(13, f"{where} needs one settlement whose facts are {sorted(_ORDER_FACTS)}")
        return
    kind, entity, clock = facts["order_kind"], facts["order_entity"], facts["order_clock_ms"]
    if not isinstance(kind, str) or kind not in _ORDER_KINDS:
        fail(13, f"{where} names an order kind outside {sorted(_ORDER_KINDS)}")
    if not _scalar_of_kind(entity, int):
        fail(13, f"{where} names an ordered entity that is not an integer")
    if not _scalar_of_kind(clock, int) or clock != value:
        fail(13, f"{where} names an order clock that is not its value")


def _check_settlement(
    settlement: object,
    rules: Mapping[str, RuleEntry] | None,
    where: str,
    fail: Callable[[int, str], None],
) -> None:
    """Rule 12 on one settlement."""
    if not isinstance(settlement, Mapping):
        fail(12, f"{where} must be a mapping")
        return
    by = settlement.get("by")
    rule_id = settlement.get("rule")
    known = rules.get(rule_id) if rules is not None and isinstance(rule_id, str) else None
    deduction = by == "rule" or (known is not None and known.family == "deduction")
    if deduction and rule_id != _ADMITTED_DEDUCTION:
        fail(17, f"{where} rests on {rule_id!r}; {_ADMITTED_DEDUCTION} is the only deduction")
    family = _FAMILY_OF_BY.get(by) if isinstance(by, str) else None
    if family is None:
        fail(12, f"{where} has a `by` outside {sorted(_FAMILY_OF_BY)}")
    if not isinstance(rule_id, str) or rules is None or rule_id not in rules:
        fail(12, f"{where} names rule {rule_id!r}, which is not in the registry supplied")
        return
    rule = rules[rule_id]
    if rule.status != "adopted":
        fail(12, f"{where} names rule {rule_id!r}, which is {rule.status}, not adopted")
    if family is not None and rule.family != family:
        fail(12, f"{where} says by {by!r} but {rule_id!r} is a {rule.family} rule")


def validate(
    document: Mapping[str, Any],
    register: Mapping[str, Entry],
    *,
    rules: Mapping[str, RuleEntry] | None = None,
) -> None:
    """Raise ``DocumentInvalid`` naming every rule the document breaks; return None if none.

    ``rules`` is the reconstruction's rules registry (rule id to an entry with ``status`` and
    ``family``), resolved by the caller for the engine the identity names. Rule 12 reads it; with
    none supplied, any settlement is refused."""
    found: list[tuple[int, str]] = []

    def fail(rule: int, text: str) -> None:
        found.append((rule, text))

    present = _present_outside_inferred(document, register, fail)

    # Rules 5 to 7 on the inferred block.
    inferred = document.get(_INFERRED, {})
    inferred_present: set[str] = set()
    if not isinstance(inferred, Mapping):
        fail(5, "the inferred block must be a mapping of datum id to instances")
        inferred = {}
    for datum, instances in inferred.items():
        entry = register.get(datum)
        if entry is None or entry.status != "published":
            fail(1, f"inferred datum {datum!r} is not a published register datum")
            continue
        inferred_present.add(datum)
        if entry.tier < Tier.INFERRED:
            fail(6, f"{datum!r} is {entry.tier.value}; it may not appear inside inferred")
        if not isinstance(instances, list):
            fail(5, f"{datum!r} must be a list of instances")
            continue
        if datum == _PROVEN_STATE:
            _check_proven(document, instances, rules, fail)
        for i, instance in enumerate(instances):
            where = f"{datum!r} instance {i}"
            if not isinstance(instance, Mapping):
                fail(5, f"{where} must be a mapping")
                continue
            confidence = instance.get("confidence")
            if not isinstance(confidence, Mapping):
                fail(5, f"{where} carries no confidence")
            else:
                level = confidence.get("level")
                if not isinstance(level, str) or level not in LEVELS:
                    fail(5, f"{where} has a confidence level outside {sorted(LEVELS)}")
                if _blank(confidence.get("basis")):
                    fail(5, f"{where} has an empty confidence basis")
            if entry.non_claim is not None and _blank(instance.get("non_claim")):
                fail(7, f"{where} does not carry the non-claim its register entry declares")

    # Rules 11 to 13 on the reconstructed block.
    _check_recorded_mappings(document, fail)
    _check_contradicted(document, fail)
    reconstructed = _check_reconstructed(document, register, rules, fail)
    for datum in sorted(present):
        if register[datum].tier is Tier.RECONSTRUCTED:
            fail(11, f"{datum!r} is reconstructed and appears outside the reconstructed block")

    # Rules 5 and 6, first halves: a weak datum outside ``inferred``.
    for datum in sorted(present):
        if register[datum].tier >= Tier.INFERRED:
            fail(5, f"{datum!r} is {register[datum].tier.value} and appears outside inferred")
            fail(6, f"{datum!r} is {register[datum].tier.value} and appears outside inferred")

    everything = present | inferred_present | reconstructed

    # Rule 17, the estimates.
    for datum in sorted({*map(str, inferred), *everything}):
        estimated = datum.startswith(_ESTIMATE_PREFIX)
        if estimated or (datum in inferred and datum != _ADMITTED_INFERRED):
            fail(17, f"{datum!r} is an estimate, and none is published")

    stopped = document.get(_CHECKPOINTS_STOPPED, 0)
    if not _scalar_of_kind(stopped, int):
        fail(1, f"{_CHECKPOINTS_STOPPED!r} must be a clock in milliseconds")

    # Rules 2 to 4 on provenance.
    provenance = document.get("provenance", {})
    if not isinstance(provenance, Mapping):
        fail(2, "provenance must be a mapping of datum id to entry")
        provenance = {}
    for datum in sorted(everything - set(provenance)):
        fail(2, f"{datum!r} is present without a provenance entry")
    for datum in sorted(set(provenance) - everything):
        fail(2, f"provenance names {datum!r}, which is not in the document")
    for datum, prov in provenance.items():
        if datum not in everything:
            continue
        if not isinstance(prov, Mapping):
            fail(3, f"provenance of {datum!r} must be a mapping")
            fail(4, f"provenance of {datum!r} names no method")
            continue
        if _blank(prov.get("method")):
            fail(4, f"provenance of {datum!r} names no method")
        # FR-047: the engine marker is the register's, or absent where the register states none.
        engine = register[datum].engine
        marker = prov.get("engine")
        if engine is None:
            if "engine" in prov:
                fail(3, f"provenance of {datum!r} names an engine the register does not")
        elif type(marker) is not int or marker != engine:
            fail(3, f"provenance of {datum!r} must carry 'engine': {engine}, not {marker!r}")
        try:
            tier = Tier(prov.get("tier"))
        except ValueError:
            fail(3, f"provenance of {datum!r} has a missing or unknown tier")
            continue
        if tier is not register[datum].tier:
            fail(
                3,
                f"{datum!r} is {tier.value} in provenance but {register[datum].tier.value} "
                "in the register",
            )
        inputs = prov.get("inputs", [])
        if not isinstance(inputs, list):
            fail(3, f"inputs of {datum!r} must be a list")
            continue
        for source in inputs:
            source_entry = register.get(source) if isinstance(source, str) else None
            if source_entry is None:
                fail(3, f"{datum!r} names input {source!r}, which is not a register datum")
            elif tier < source_entry.tier:
                fail(
                    3,
                    f"{datum!r} is {tier.value}, stronger than its input {source!r} "
                    f"({source_entry.tier.value})",
                )

    # Rule 8: nothing present may need knowledge a gap says is missing. This is the second lock,
    # so it does not lean on what the first lock wrote: the builder computes a gap's ``severity``
    # and ``prevents`` (data-model.md section 7), and a builder fault there must not unlock a
    # datum. The rule therefore reads the gap's own facts, never its labels, and withholds a datum
    # when any of three things holds, whatever the gap's ``severity``:
    #
    # - the gap's ``field`` is one the datum's register ``requires_knowledge`` names. Both are bare
    #   field names (``cost``), which is exactly how ``prevents`` was computed, so this needs no
    #   ``kind.field`` key; a datum on another field is untouched (FR-037: independent values are
    #   left alone);
    # - the datum's id is in the gap's ``prevents`` (the register data it stops, computed from the
    #   same ``requires_knowledge``), which keeps a gap whose field spelling differs honest;
    # - the gap is whole-build, naming no entity and no field because nothing about the build is
    #   known: it withholds every datum that needs any knowledge at all.
    #
    # **Severity is not read.** FR-037 defines informational as "no currently published value
    # depends on it". A datum present in the document is published, so a gap on a field it
    # requires cannot be informational: the label is the builder's fault, and FR-037 ends "no
    # severity may permit a value to be published while an input it depends on is missing". There
    # is no legitimate informational gap on a field a present datum requires, so nothing is lost by
    # ignoring the label and the validator stays a lock that holds without it.
    gaps = document.get("knowledge_gaps", [])
    gap_fields: set[str] = set()
    blocked: set[str] = set()
    whole_build = False
    for gap in gaps if isinstance(gaps, list) else []:
        if not isinstance(gap, Mapping):
            continue
        field = gap.get("field")
        if isinstance(field, str):
            gap_fields.add(field)
        prevents = gap.get("prevents")
        if isinstance(prevents, list):
            blocked.update(item for item in prevents if isinstance(item, str))
        if gap.get("entity") is None and field is None:
            whole_build = True
    for datum in sorted(everything):
        needs = register[datum].requires_knowledge
        if needs and (whole_build or datum in blocked or gap_fields.intersection(needs)):
            fail(8, f"{datum!r} is present but needs {sorted(needs)}, blocked by a knowledge gap")

    # Rules 9 and 10.
    identity = document.get("identity")
    if not isinstance(identity, Mapping):
        fail(9, "the document has no identity block")
    else:
        deps = identity.get("parser_dependencies")
        if not isinstance(deps, Mapping) or not deps:
            fail(9, "identity.parser_dependencies is empty")
        if identity.get("digest") != identity_digest(identity):
            fail(10, "identity.digest does not recompute from the other identity fields")

    # Rule 14: the engine is named exactly when the reconstruction package computed something. A
    # ``reconstructed`` key counts even when empty: the engine ran and found nothing to value.
    computed = (
        _RECONSTRUCTED in document
        or bool(present & _SEEN_DATA)
        or any(str(d).startswith(_ESTIMATE_PREFIX) for d in inferred)
    )
    if isinstance(identity, Mapping):
        named = identity.get("reconstruction_engine") != NOT_APPLICABLE
        if computed and not named:
            fail(14, "reconstruction data is present but reconstruction_engine is not-applicable")
        if named and not computed:
            fail(14, "reconstruction_engine is named but nothing was reconstructed or estimated")

    if found:
        raise DocumentInvalid(found)
