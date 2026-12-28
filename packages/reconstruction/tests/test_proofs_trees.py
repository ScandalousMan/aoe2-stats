"""Every proof the knowledge base can yield, against each civilisation's own tree.

The knowledge base states one age and one producing building per entity, the commonest across
civilisations. The expectation here is read from the vendored pack's trees and lists, never from the
code under test.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Final

import pytest

from aoe2stats_core.replay.events import MatchStartedPayload, ParticipantEntry
from aoe2stats_knowledge import effects, snapshot
from aoe2stats_reconstruction.proofs import _Match

_KNOWLEDGE: Final = Path(__file__).resolve().parents[2] / "knowledge"
_KINDS: Final = {"Unit": "unit", "Tech": "technology", "Building": "building"}
_Node = tuple[int, int | None, str]  # age, producing building, name


def _pack(commit: str) -> Path:
    (found,) = (
        pack
        for pack in (_KNOWLEDGE / "packs").iterdir()
        if json.loads((pack / "MANIFEST.json").read_text())["commit"] == commit
    )
    return found


def _tree(path: Path) -> dict[tuple[str, int], list[_Node]]:
    tree = json.loads(path.read_text())
    nodes: dict[tuple[str, int], list[_Node]] = defaultdict(list)
    for entry in tree["buildings"]:
        if entry["node_status"] != "NotAvailable":
            nodes["building", entry["building_id"]].append(
                (entry["age_id"], entry["building_id"], entry["name"])
            )
    for entry in tree["units_techs"]:
        if entry["node_status"] != "NotAvailable":
            nodes[_KINDS[entry["use_type"]], entry["node_id"]].append(
                (entry["age_id"], entry.get("building_id"), entry["name"])
            )
    return nodes


@pytest.mark.parametrize("build", [180059, 185872, 188329])
def test_no_proof_exceeds_what_the_civilisations_tree_supports(build: int) -> None:
    resolved = snapshot.snapshot_for(build)
    assert isinstance(resolved, snapshot.Snapshot)
    pack = _pack(resolved.identity.source_version)
    lines: dict[int, list[int]] = defaultdict(list)
    for unit, raw in json.loads((pack / "data.json").read_text())["data"]["unit_upgrades"].items():
        lines[raw["ID"]].append(int(unit))
    rules = json.loads((_KNOWLEDGE / "snapshots" / resolved.directory / "rules.json").read_text())

    wrong: list[tuple[Any, ...]] = []
    seen: set[str] = set()
    for raw_id, civilisation in effects.civilisation_id_names(resolved.directory).items():
        tree = _tree(pack / "trees" / f"{civilisation.upper()}.json")

        def nodes(
            kind: str, identifier: int, tree: dict[tuple[str, int], list[_Node]] = tree
        ) -> list[_Node]:
            found = list(tree.get((kind, identifier), []))
            if kind == "technology":
                for unit in lines.get(identifier, []):
                    found += tree.get(("unit", unit), [])
            return found

        participant = ParticipantEntry(slot=1, civilisation=raw_id, team=None)
        match = _Match(MatchStartedPayload(build=build, map_name=None, participants=(participant,)))
        for kind, table in rules["entities"].items():
            for stated in map(int, table):
                mine = nodes(kind, stated)
                names = {node[2] for node in mine}
                for state, entity, rule in match.proofs(kind, stated, 1):
                    seen.add(rule)
                    where = (civilisation, kind, stated, rule, entity)
                    if rule == "P1":
                        # Same-named things count: a recording may name one for the other.
                        same = [
                            node[0]
                            for (other, _), found in tree.items()
                            if other == kind
                            for node in found
                            if node[2] in names
                        ]
                        ages = [node[0] for node in mine] + same
                        if not mine or entity > min(ages):
                            wrong.append(where)
                    elif rule == "P7":
                        if {node[1] for node in mine} != {entity}:
                            wrong.append(where)
                    elif not nodes(state, entity):
                        wrong.append(where)

    assert seen == {"P1", "P5", "P6", "P7"}
    assert not wrong, f"{len(wrong)} unsupported proofs, among them {wrong[:12]}"
