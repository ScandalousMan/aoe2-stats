"""008 T989 (FR-044): the prerequisites table, `prerequisites.toml`, and `query.prerequisites`.

Three layers: the parser's refusals on a small synthetic `rules.json`; the committed tables against
the packs' help strings and the civilisations' trees; and what the query answers from them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from aoe2stats_knowledge import gaps, query, snapshot
from aoe2stats_knowledge.snapshot import (
    SnapshotError,
    compute_digest,
    load_snapshot,
    parse_prerequisites,
)

_PACKAGE = Path(__file__).resolve().parents[1]
_BUILDS = (180059, 185872, 188329)
_PACKS = {180059: "aoe2techtree", 185872: "aoe2techtree-3bb43b1", 188329: "aoe2techtree-e56728e"}
_CHAINS = {
    180059: "aoe2techtree-180059-owner-readings",
    185872: "aoe2techtree-185872-age-withdrawal",
    188329: "aoe2techtree-188329-age-withdrawal",
}

_RULES: dict[str, Any] = {
    "civilisations": {"Franks": {}, "Khmer": {}},
    "entities": {"building": {"49": {}, "103": {}}, "unit": {"5": {}}},
}

_ROW = """[[prerequisite]]
kind = "building"
id = "49"
requires = [{ kind = "building", id = "103" }]
civilisations = ["Franks"]
sources = [{ source_key = "26131", source_text = "s" }]
read_on = "2026-12-27"
"""

_OPEN = """[[open]]
kind = "building"
id = "49"
civilisations = ["Khmer"]
reason = "r"
"""


def _strings(build: int) -> dict[str, str]:
    path = _PACKAGE / "packs" / _PACKS[build] / "strings.en.json"
    strings: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
    return strings


def _current(build: int) -> snapshot.Snapshot:
    resolved = snapshot.snapshot_for(build)
    assert isinstance(resolved, snapshot.Snapshot)
    return resolved


def _ask(kind: str, entity_id: str, civilisation: str, build: int) -> Any:
    entity = query.EntityRef(kind=kind, id=entity_id, build=build)
    return query.prerequisites(entity, civilisation=civilisation)


# ------------------------------------------------------------------------------------ the parser


def test_a_well_formed_table_loads() -> None:
    (row,), (owed,) = parse_prerequisites(_ROW + _OPEN, _RULES)
    assert row.requires == (("building", "103"),)
    assert row.citations[0].read_on == "2026-12-27"
    assert owed.civilisations == ("Khmer",)


@pytest.mark.parametrize(
    "text",
    [
        "not toml [",
        "[other]\nx = 1\n",
        "prerequisite = 3\n",
        _ROW + "stray = 1\n",
        _ROW.replace('read_on = "2026-12-27"\n', ""),
        _ROW.replace('id = "49"', 'id = "999"'),
        _ROW.replace('kind = "building"\nid', 'kind = "relic"\nid'),
        _ROW.replace('id = "103"', 'id = "999"'),
        _ROW.replace('{ kind = "building", id = "103" }', '{ kind = "unit", id = "5" }'),
        _ROW.replace('id = "103"', 'id = "49"'),
        _ROW.replace(
            '{ kind = "building", id = "103" }',
            '{ kind = "building", id = "103" }, { kind = "building", id = "103" }',
        ),
        _ROW.replace('["Franks"]', "[]"),
        _ROW.replace('["Franks"]', '["Atlantis"]'),
        _ROW.replace('["Franks"]', '["Franks", "Franks"]'),
        _ROW.replace('[{ source_key = "26131", source_text = "s" }]', "[]"),
        _ROW.replace('source_text = "s"', 'source_text = " "'),
        _ROW.replace(', source_text = "s"', ""),
        _ROW + _ROW,
        _ROW + _ROW.replace("26131", "26135"),
        _ROW + _OPEN.replace('"Khmer"', '"Franks"'),
        _OPEN + _OPEN,
        _OPEN.replace('reason = "r"\n', ""),
    ],
)
def test_a_planted_violation_is_refused(text: str) -> None:
    with pytest.raises(SnapshotError):
        parse_prerequisites(text, _RULES)


def test_the_digest_covers_the_table_when_present_and_not_otherwise() -> None:
    five = (b"{}", b"e", None, None, None)
    assert compute_digest(*five, None) == compute_digest(b"{}", b"e")
    assert compute_digest(*five, b"a") != compute_digest(b"{}", b"e")
    assert compute_digest(*five, b"a") != compute_digest(*five, b"b")


def test_the_loader_refuses_a_table_changed_under_its_digest(tmp_path: Path) -> None:
    loaded = _current(188329)
    assert loaded.prerequisites
    directory = _PACKAGE / "snapshots" / loaded.directory
    files = [
        (directory / name).read_bytes()
        for name in (
            "rules.json",
            "effects.toml",
            "aliases.toml",
            "starting_objects.toml",
            "withdrawals.toml",
            "prerequisites.toml",
        )
    ]
    assert compute_digest(*files) == loaded.identity.digest
    assert compute_digest(*files[:-1]) != loaded.identity.digest


# ------------------------------------------------------------------------- the committed tables


@pytest.mark.parametrize("build", _BUILDS)
def test_the_snapshot_adds_the_table_and_copies_the_rest(build: int) -> None:
    loaded, previous = _current(build), load_snapshot(_CHAINS[build])
    assert loaded.directory == f"aoe2techtree-{build}-prerequisites"
    assert loaded.supersedes == previous.identity.digest
    assert not previous.prerequisites
    old = _PACKAGE / "snapshots" / previous.directory
    for path in old.iterdir():
        if path.name != "snapshot.toml":
            assert (_PACKAGE / "snapshots" / loaded.directory / path.name).read_bytes() == (
                path.read_bytes()
            ), path.name


@pytest.mark.parametrize("build", _BUILDS)
def test_every_source_sentence_is_verbatim_in_the_pack(build: int) -> None:
    rows = _current(build).prerequisites
    assert rows
    for citation in (c for row in rows for c in row.citations):
        assert citation.source_text in _strings(build)[citation.source_key], citation


@pytest.mark.parametrize("build", _BUILDS)
def test_the_cited_strings_are_the_same_in_all_three_packs(build: int) -> None:
    keys = {c.source_key for row in _current(build).prerequisites for c in row.citations}
    for key in keys:
        assert len({_strings(other)[key] for other in _BUILDS}) == 1, key


@pytest.mark.parametrize("build", _BUILDS)
def test_every_row_names_only_what_its_civilisations_trees_offer(build: int) -> None:
    loaded = _current(build)
    rules = query._rules(loaded.directory)
    for row in loaded.prerequisites:
        for civilisation in row.civilisations:
            tree = rules["civilisations"][civilisation]
            for kind, entity_id in ((row.kind, row.id), *row.requires):
                assert entity_id in tree[kind], (civilisation, kind, entity_id)


# ------------------------------------------------------------------------------------- the query


@pytest.mark.parametrize("build", _BUILDS)
@pytest.mark.parametrize(
    ("kind", "entity_id", "civilisation", "requires", "keys"),
    [
        ("building", "49", "Franks", [("building", "103")], ["26131"]),
        ("building", "87", "Franks", [("building", "12")], ["26135"]),
        ("building", "101", "Franks", [("building", "12")], ["26135"]),
        ("building", "50", "Franks", [("building", "68")], ["26157"]),
        ("building", "84", "Franks", [("building", "68")], ["26157"]),
        ("building", "50", "Incas", [("building", "2556")], ["26509"]),
        ("building", "84", "Incas", [("building", "2556")], ["26509"]),
        ("unit", "5", "Franks", [("technology", "47")], ["28047"]),
        ("unit", "36", "Franks", [("technology", "47")], ["28047"]),
        ("unit", "420", "Franks", [("technology", "47")], ["28047"]),
        (
            "building",
            "236",
            "Turks",
            [("technology", "47"), ("technology", "64")],
            ["28047", "28320"],
        ),
    ],
)
def test_a_stated_row_answers(
    kind: str,
    entity_id: str,
    civilisation: str,
    requires: list[tuple[str, str]],
    keys: list[str],
    build: int,
) -> None:
    answer = _ask(kind, entity_id, civilisation, build)
    assert isinstance(answer, query.Answer)
    assert answer.value == tuple(query.EntityRef(k, i, build) for k, i in requires)
    assert [c.source_key for c in answer.citations] == keys
    assert answer.source == "prerequisites.toml"


@pytest.mark.parametrize("build", _BUILDS)
@pytest.mark.parametrize(
    ("kind", "entity_id"),
    [("building", i) for i in ("49", "87", "101", "50", "84")],
)
def test_the_khmer_need_no_building(kind: str, entity_id: str, build: int) -> None:
    answer = _ask(kind, entity_id, "Khmer", build)
    assert isinstance(answer, query.Answer), answer
    assert answer.value == ()
    assert [c.source_key for c in answer.citations] == ["120177"]


@pytest.mark.parametrize("build", _BUILDS)
@pytest.mark.parametrize(
    ("kind", "entity_id", "civilisation"),
    [
        ("building", "87", "Sicilians"),
        ("building", "101", "Sicilians"),
        ("building", "49", "Cumans"),
        ("building", "50", "Poles"),
        ("building", "84", "Poles"),
        ("building", "1889", "Khitans"),
        ("technology", "101", "Franks"),
        ("technology", "102", "Franks"),
        ("technology", "103", "Khmer"),
        # No row at all, and an entity the civilisation's tree does not offer.
        ("unit", "83", "Franks"),
        ("building", "101", "Aztecs"),
    ],
)
def test_an_open_or_missing_row_is_a_gap(
    kind: str, entity_id: str, civilisation: str, build: int
) -> None:
    answer = _ask(kind, entity_id, civilisation, build)
    assert isinstance(answer, gaps.KnowledgeGap), answer
    assert answer.cause == "field-absent"
    assert answer.detail


def test_the_earlier_refusals_come_first() -> None:
    assert _ask("building", "49", "Franks", 1).cause == "no-snapshot-for-build"
    assert _ask("building", "999999", "Franks", 188329).cause == "entity-absent"
    assert _ask("building", "49", "Atlantis", 188329).cause == "civilisation-not-modelled"


def test_an_alias_answers_as_its_target() -> None:
    loaded = _current(188329)
    aliased = [a for a in loaded.aliases if loaded.prerequisite_for(a.kind, a.target, "Franks")]
    assert aliased, "no alias of a stated entity: nothing exercises the alias path"
    alias = aliased[0]
    answer = _ask(alias.kind, alias.id, "Franks", 188329)
    assert isinstance(answer, query.Answer)
    assert answer.alias == alias
