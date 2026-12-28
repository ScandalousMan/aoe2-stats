"""What one civilisation's own tree in the vendored pack says of one entity.

`rules.json` carries one age and one producing building per entity, the commonest across
civilisations. A reader that must not overstate for one civilisation asks here. The pack is the one
the snapshot's `source_version` names, and each file read is checked against the pack's manifest.
The snapshot's digest does not cover the trees; the pinned revision does.
"""

from __future__ import annotations

import functools
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from importlib import resources
from typing import Any, Final

from aoe2stats_knowledge import query, snapshot
from aoe2stats_knowledge.gaps import KnowledgeGap

_PACKAGE: Final[str] = "aoe2stats_knowledge"
_KINDS: Final[Mapping[str, str]] = {"Unit": "unit", "Tech": "technology", "Building": "building"}


@dataclass(frozen=True, slots=True)
class TreeReading:
    #: Every building the tree places the entity at; `None` in it for a node naming none.
    places: frozenset[str | None]
    #: The lowest age of the entity's nodes and of the same-named nodes of its kind: an order may
    #: name one of those for another.
    age: int


@dataclass(frozen=True, slots=True)
class _Node:
    age: int
    building: str | None
    name: str | None


@functools.cache
def _pack(commit: str) -> tuple[resources.abc.Traversable, Mapping[str, str]] | None:
    for pack in resources.files(_PACKAGE).joinpath("packs").iterdir():
        manifest = json.loads(pack.joinpath("MANIFEST.json").read_text(encoding="utf-8"))
        if manifest["commit"] == commit:
            return pack, manifest["files"]
    return None


@functools.cache
def _file(commit: str, path: str) -> Any:
    found = _pack(commit)
    if found is None or path not in found[1]:
        return None
    pack, files = found
    content = pack.joinpath(path).read_bytes()
    if f"sha256:{hashlib.sha256(content).hexdigest()}" != files[path]:
        raise snapshot.SnapshotDigestMismatch(f"{path} is not the file the pack's manifest names")
    return json.loads(content)


@functools.cache
def _nodes(commit: str, civilisation: str) -> Mapping[tuple[str, str], tuple[_Node, ...]] | None:
    """The entities the tree offers, unavailable nodes left out."""
    tree = _file(commit, f"trees/{civilisation.upper()}.json")
    if tree is None:
        return None
    nodes: dict[tuple[str, str], list[_Node]] = {}
    entries = [("building", e["building_id"], e["building_id"], e) for e in tree["buildings"]]
    entries += [
        (_KINDS[e["use_type"]], e["node_id"], e.get("building_id"), e) for e in tree["units_techs"]
    ]
    for kind, identifier, building, entry in entries:
        if entry["node_status"] != "NotAvailable":
            node = _Node(
                entry["age_id"],
                None if building is None else str(building),
                entry.get("name"),
            )
            nodes.setdefault((kind, str(identifier)), []).append(node)
    return {key: tuple(found) for key, found in nodes.items()}


@functools.cache
def _line(commit: str, technology: str) -> tuple[str, ...]:
    """The units whose upgrade this technology is: the trees name the unit, not the technology."""
    data = _file(commit, "data.json")
    upgrades = data["data"]["unit_upgrades"]
    return tuple(unit for unit, raw in upgrades.items() if str(raw["ID"]) == technology)


def reading(entity: query.EntityRef, *, civilisation: str) -> TreeReading | KnowledgeGap:
    """The tree's account of `entity`, or a gap when the tree does not offer it."""
    resolved = query._resolve_entity(entity, civilisation=civilisation, field_name="available_to")
    if not isinstance(resolved, tuple):
        return resolved
    snap, _, alias = resolved
    identifier = entity.id if alias is None else alias.target
    commit = snap.identity.source_version
    nodes = _nodes(commit, civilisation)
    mine: list[_Node] = []
    if nodes is not None:
        mine += nodes.get((entity.kind, identifier), ())
        if entity.kind == "technology":
            for unit in _line(commit, identifier):
                mine += nodes.get(("unit", unit), ())
    if nodes is None or not mine:
        return KnowledgeGap(
            cause="field-absent",
            build=entity.build,
            entity_kind=entity.kind,
            entity_id=entity.id,
            field="available_to",
            civilisation=civilisation,
            detail="the pack's tree does not offer it",
        )
    names = {node.name for node in mine if node.name}
    same = [
        node.age
        for (kind, _), found in nodes.items()
        if kind == entity.kind
        for node in found
        if node.name in names
    ]
    return TreeReading(
        places=frozenset(node.building for node in mine),
        age=min([node.age for node in mine] + same),
    )
