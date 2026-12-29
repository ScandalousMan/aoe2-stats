#!/usr/bin/env python3
"""The licence gate over `packages/game-assets/` (constitution X, FR-011, SC-003).

Read-only, no network, stdlib only — modelled on `spec_lint.py`. Runs over every root in
`ASSET_ROOTS` (`packages/game-assets/`, `packages/design-system/tokens/fonts/`,
`packages/knowledge/packs/` and `packages/knowledge/snapshots/`). Every pack directory under one of
those roots must carry a `LICENCE.md` recording all five fields
[contracts/asset-pack.md](../../specs/004-visual-parity/contracts/asset-pack.md) requires; its
`Ruling` must lead with one of exactly two verdicts, `COPY IN` or `READ ONLY` — any other leading
text, a typo included, fails the gate rather than passing it silently; a `Ruling` of `READ ONLY`
must hold no payload file; each root must stay under its own size budget; every recorded pack must
agree with its mirror in `docs/asset-packs.md`; and the Microsoft "Game Content Usage Rules"
disclaimer must still be present in `README.md` — the constitution's own wording is "remove either
anchor and the permission lapses", and this is the check that notices.

Run: uv run scripts/checks/asset_packs.py
Exit: 0 clean, 1 on any failure.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

#: contracts/asset-pack.md's five required `LICENCE.md` fields, in that order.
REQUIRED_FIELDS: tuple[str, ...] = (
    "Source",
    "Licence",
    "Permitted usage",
    "Ruling",
    "Checked",
)

#: research.md D5's budget on the whole `packages/game-assets` payload.
SIZE_BUDGET_BYTES = 10 * 1024 * 1024

#: typography-tokens.md §4.4's budget on the whole `packages/design-system/tokens/fonts` payload —
#: a separate constant from `SIZE_BUDGET_BYTES` deliberately: the two are different facts with
#: different justifications, and a shared constant would make one of them a coincidence.
FONT_SIZE_BUDGET_BYTES = 1 * 1024 * 1024

#: specs/006-replay-analysis-foundations/research.md D3's budget on the whole
#: `packages/knowledge/packs` payload - vendored source files at pinned commits, read only by the
#: normaliser, never the network. Measured 2026-09-20: T636's `aoe2techtree` pack alone was ~6.3 MB
#: (`trees/*.json`, 53 civilisation files, ~5.3 MB; `data.json` ~926 KB; `strings.en.json` ~185 KB),
#: budgeted at 12 MiB. T707 vendors a second revision beside it (a snapshot must stay re-derivable
#: from the pack it was imported from, so a newer revision never replaces an older one): measured
#: 2026-10-08, the two packs total 13,461,664 bytes (~12.8 MiB), the second being ~6.9 MB (56 tree
#: files). Budgeted at 24 MiB (25,165,824 bytes), a little under double that measurement. A third
#: revision of the same size (~20.4 MB in all) fits; a fourth (~27.3 MB) does not. The budget does
#: not stop a third pack and is not meant to: it stops a stray duplicate beyond that. Whether a
#: pack belongs at all is `pinned_source_commit.py`'s question (it refuses a pack with no
#: manifest, two packs pinning one commit, and a pack no snapshot names). Revisit the number when
#: a fourth pack is proposed.
KNOWLEDGE_PACK_SIZE_BUDGET_BYTES = 24 * 1024 * 1024

#: specs/006-replay-analysis-foundations/contracts/knowledge-base.md's on-disk layout for
#: `packages/knowledge/snapshots` — measured, not estimated (T637/T652i). The three snapshots
#: committed as of 2026-09-22 total 551,139 bytes (~538 KiB): 271,983 bytes for
#: `aoe2techtree-177723-test`, 277,174 for `aoe2techtree-180059` (each holding `snapshot.toml`,
#: `rules.json` and `effects.toml`, `aoe2techtree-180059` also `disagreements.toml`) and 1,982 for
#: the near-empty `aoe2techtree-test-stub`. `rules.json`, the largest file in a real snapshot, is
#: normalised entities derived from the pack above, not the pack itself. Budgeted at roughly 15x
#: today's measured total — a handful more snapshots at today's largest single-snapshot size —
#: because this root is append-only by design (written once, never edited); the multiple is stated
#: so a future re-measurement can say whether it still holds rather than re-deriving it from
#: scratch. Unchanged from the estimate T637 first set until T835: the measurement backing it sat
#: inside it for as long as the root held few snapshots.
#:
#: **Raised to 16 MiB by T835 (2026-11-02).** The root is append-only, a snapshot is never edited,
#: and a build gets a new one each time its rows are closed, so it only grows. Measured the same
#: day before T835, the root held 8,065,767 bytes against the 8 MiB budget (8,388,608), and the two
#: fifty-six-civilisation snapshots of build 185872 are 1.0 and 1.09 MB, so the next one, which
#: carries every row's `validated_by` with a paragraph naming the carry, did not fit. With
#: `aoe2techtree-188329-civilisations-56` (1,389,692 bytes) the root is 9,455,459 bytes (9.02 MiB).
#: The new budget is 16 MiB (16,777,216 bytes): 1.77 times that total, room for five more
#: snapshots at the size of the largest. Revisit the number when a sixth is proposed.
#:
#: **Raised to 24 MiB by 008 T989 (2026-12-27).** Its five superseding snapshots (an age withdrawal
#: for two builds, the prerequisites table for three) do not fit in 16 MiB, each being a whole copy
#: of the one it supersedes plus a small file or two. Revisit when a build's snapshot is next
#: superseded.
KNOWLEDGE_SNAPSHOT_SIZE_BUDGET_BYTES = 24 * 1024 * 1024


@dataclass(frozen=True)
class AssetRoot:
    """One root this gate covers, and how much of the gate applies to it.

    Every root gets the size-budget check — that half is unconditional. Whether the rest (a
    `LICENCE.md` per pack, the closed-set `Ruling`, the `docs/asset-packs.md` mirror) applies
    depends on what a subdirectory under the root *is*: a vendored pack under its own licence, or
    a snapshot derived from one and already carrying its own provenance in `snapshot.toml`
    (contracts/knowledge-base.md's "On disk" section lists no `LICENCE.md` in a snapshot's layout,
    and its "Licence gate" section never discusses one). `requires_licence=False` is that
    distinction, not a per-root-name special case threaded through every check function.
    """

    path: Path
    size_budget_bytes: int
    requires_licence: bool = True


#: Every assets root this gate covers. Constitution X's "a pack whose licence is not recorded MUST
#: NOT be added" is enforced only where this gate looks — until feature 005 T523 that was exactly
#: one directory, so a font (or any future asset kind) landing anywhere else was covered by nothing
#: and did not even trigger the CI job. Feature 006 T637 adds the two knowledge-base roots for the
#: same reason: each holds files this gate has to keep honest, and until both are listed here the
#: gate neither sees a knowledge pack nor runs when one changes. `packages/knowledge/snapshots` is
#: `requires_licence=False`: a snapshot's provenance lives in its own `snapshot.toml` identity, not
#: in a per-snapshot `LICENCE.md` that the on-disk layout never has.
ASSET_ROOTS: tuple[AssetRoot, ...] = (
    AssetRoot(REPO / "packages" / "game-assets", SIZE_BUDGET_BYTES),
    AssetRoot(REPO / "packages" / "design-system" / "tokens" / "fonts", FONT_SIZE_BUDGET_BYTES),
    AssetRoot(REPO / "packages" / "knowledge" / "packs", KNOWLEDGE_PACK_SIZE_BUDGET_BYTES),
    AssetRoot(
        REPO / "packages" / "knowledge" / "snapshots",
        KNOWLEDGE_SNAPSHOT_SIZE_BUDGET_BYTES,
        requires_licence=False,
    ),
)

#: Directories under `packages/game-assets/` that hold package plumbing rather than an asset pack
#: (T401: the resolver's source and its build/test tooling live beside the pack directories, not
#: inside one). A pack is a directory the licence gate can hold to `contracts/asset-pack.md`'s
#: layout; these are not that, and the gate must not mistake them for an unrecorded pack.
_NON_PACK_DIR_NAMES = {"src", "node_modules"}

#: The two halves of the Microsoft "Game Content Usage Rules" disclaimer sentence, copied verbatim
#: from the assertions `Footer.test.tsx` already makes against the same `README.md` paragraph — so
#: this check and the front-end test guard the identical anchor rather than two independently
#: worded approximations of it.
_DISCLAIMER_HALF_1 = (
    'aoe2-stats was created under Microsoft\'s "Game Content Usage Rules" using assets from'
)
_DISCLAIMER_HALF_2 = "Age of Empires II: Definitive Edition, (c) Microsoft Corporation."

_FIELD_LINE_RE = re.compile(r"^-\s+\*\*(?P<name>[^*]+)\*\*:\s*(?P<value>.*)$")
_TABLE_SEPARATOR_RE = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


# ---------------------------------------------------------------------------- LICENCE.md parsing


def parse_licence_fields(text: str) -> dict[str, str]:
    """Parse a `LICENCE.md`'s `- **Field**: value` bullets into a dict keyed by field name.

    A field's value may wrap across several lines — every real record in this repository does —
    so a line that is not itself a new `- **Field**:` bullet is treated as a continuation of the
    field most recently opened, joined with a space. A field the text never states is simply
    absent from the returned dict; this function does not decide what "missing" means.
    """
    fields: dict[str, str] = {}
    current: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        match = _FIELD_LINE_RE.match(line.strip())
        if match:
            current = match.group("name").strip()
            fields[current] = match.group("value").strip()
            continue
        if current is not None and line.strip():
            fields[current] = f"{fields[current]} {line.strip()}".strip()
    return fields


# ------------------------------------------------------------------------------------ pack checks


def _pack_dirs(assets_root: Path) -> list[Path]:
    """Every immediate subdirectory of `assets_root` that could plausibly be a pack — i.e. not
    the package's own source or tooling directories (see `_NON_PACK_DIR_NAMES`) and not a hidden
    directory such as a VCS or editor artifact."""
    if not assets_root.is_dir():
        return []
    return sorted(
        (
            entry
            for entry in assets_root.iterdir()
            if entry.is_dir()
            and entry.name not in _NON_PACK_DIR_NAMES
            and not entry.name.startswith(".")
        ),
        key=lambda entry: entry.name,
    )


#: The two verdicts a `LICENCE.md`'s `Ruling` field is allowed to lead with — confirmed as exactly
#: two by contracts/knowledge-base.md's "Licence gate" section and every ruling column in
#: research.md D3 across all three assets roots this gate has ever covered; no third verdict is
#: recorded anywhere. `\**\s*` tolerates the markdown bold markers every real `Ruling` value opens
#: with (e.g. `**COPY IN**. MIT grants...`) without treating them as part of the verdict itself.
#: Matched with `re.match`, i.e. anchored at the start of the string — "leads with", not "contains
#: somewhere" — so a sentence that mentions the other verdict in its reasoning does not pass on a
#: technicality.
_RULING_LABEL_RE = re.compile(r"\**\s*(COPY IN|READ ONLY)\b", re.IGNORECASE)


def _ruling_label(ruling: str) -> str:
    """The verdict a `LICENCE.md`'s `Ruling` field leads with (`COPY IN` or `READ ONLY`), for
    `main()`'s one-line-per-pack report — not the sentence or two of reasoning that follows it."""
    match = _RULING_LABEL_RE.match(ruling)
    return match.group(1).upper() if match else ruling


def check_pack(pack_dir: Path) -> list[str]:
    """One pack directory's own checks: a `LICENCE.md`, all five required fields present in it
    (one failure string per missing field); a non-empty `Ruling` must lead with one of exactly two
    verdicts, `COPY IN` or `READ ONLY` — any other leading text, a typo of either included, is its
    own failure naming the pack and the actual text found, closing the gap where the gate used to
    accept anything that was not the literal substring `READ ONLY`; and — when `Ruling` leads with
    `READ ONLY` — no payload file besides the record itself."""
    failures: list[str] = []
    licence_path = pack_dir / "LICENCE.md"
    if not licence_path.is_file():
        failures.append(f"{pack_dir.name}: no LICENCE.md found")
        return failures

    fields = parse_licence_fields(read(licence_path))
    for field in REQUIRED_FIELDS:
        if not fields.get(field, "").strip():
            failures.append(f"{pack_dir.name}: LICENCE.md is missing the '{field}' field")

    ruling_value = fields.get("Ruling", "").strip()
    ruling_match = _RULING_LABEL_RE.match(ruling_value) if ruling_value else None
    if ruling_value and not ruling_match:
        failures.append(
            f"{pack_dir.name}: Ruling must lead with COPY IN or READ ONLY, found {ruling_value!r}"
        )

    if ruling_match and ruling_match.group(1).upper() == "READ ONLY":
        payload_files = sorted(
            entry.name
            for entry in pack_dir.iterdir()
            if entry.is_file() and entry.name != "LICENCE.md"
        )
        if payload_files:
            failures.append(
                f"{pack_dir.name}: Ruling is READ ONLY but the directory holds files copied in: "
                + ", ".join(payload_files)
            )
    return failures


def check_size_budget(assets_root: Path, size_budget_bytes: int) -> list[str]:
    """Total on-disk size of every file under `assets_root`, recursively; one failure when it
    exceeds `size_budget_bytes`. The budget is always a caller-supplied parameter (research.md D5
    fixes the real figure; this module never assumes it)."""
    if not assets_root.is_dir():
        return []
    total_bytes = sum(entry.stat().st_size for entry in assets_root.rglob("*") if entry.is_file())
    if total_bytes > size_budget_bytes:
        return [
            f"{assets_root.name} is {total_bytes} bytes, over its {size_budget_bytes}-byte budget"
        ]
    return []


# ------------------------------------------------------------------------------------ docs mirror


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _markdown_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    """Every pipe-delimited markdown table in `text`, as `(header_cells, data_rows)`."""
    lines = text.splitlines()
    tables: list[tuple[list[str], list[list[str]]]] = []
    index = 0
    while index < len(lines) - 1:
        header_line = lines[index].strip()
        separator_line = lines[index + 1].strip()
        if header_line.startswith("|") and _TABLE_SEPARATOR_RE.match(separator_line):
            header = _split_table_row(header_line)
            rows: list[list[str]] = []
            cursor = index + 2
            while cursor < len(lines) and lines[cursor].strip().startswith("|"):
                rows.append(_split_table_row(lines[cursor]))
                cursor += 1
            tables.append((header, rows))
            index = cursor
        else:
            index += 1
    return tables


def _documented_packs(docs_text: str) -> dict[str, dict[str, str]]:
    """`{pack_name: {field: value}}`, read from every table in `docs_text` whose header names a
    `Pack` column and all five `REQUIRED_FIELDS` columns (case-insensitive)."""
    documented: dict[str, dict[str, str]] = {}
    for header, rows in _markdown_tables(docs_text):
        header_lower = [cell.lower() for cell in header]
        if "pack" not in header_lower:
            continue
        if not all(field.lower() in header_lower for field in REQUIRED_FIELDS):
            continue
        pack_index = header_lower.index("pack")
        field_index = {field: header_lower.index(field.lower()) for field in REQUIRED_FIELDS}
        for row in rows:
            if len(row) != len(header):
                continue
            pack_name = row[pack_index].strip()
            if not pack_name:
                continue
            documented[pack_name] = {field: row[idx].strip() for field, idx in field_index.items()}
    return documented


def check_docs_mirror(assets_root: Path, docs_file: Path) -> list[str]:
    """Every pack directory under `assets_root` with a `LICENCE.md` must have exactly one row in
    `docs_file` whose `Pack` cell equals the directory name, and every field the `LICENCE.md`
    states must match that row's corresponding cell exactly once stripped of surrounding
    whitespace. A pack absent from the table is one failure; a pack present with any field
    disagreeing is a separate failure per field."""
    failures: list[str] = []
    documented = _documented_packs(read(docs_file))

    for pack_dir in _pack_dirs(assets_root):
        licence_path = pack_dir / "LICENCE.md"
        if not licence_path.is_file():
            continue
        pack_name = pack_dir.name
        fields = parse_licence_fields(read(licence_path))
        if pack_name not in documented:
            failures.append(f"{pack_name}: recorded in LICENCE.md but absent from {docs_file.name}")
            continue
        documented_fields = documented[pack_name]
        for field in REQUIRED_FIELDS:
            expected = fields.get(field, "").strip()
            actual = documented_fields.get(field, "").strip()
            if expected != actual:
                failures.append(
                    f"{pack_name}: '{field}' disagrees between LICENCE.md ({expected!r}) and "
                    f"{docs_file.name} ({actual!r})"
                )
    return failures


# ------------------------------------------------------------------------------- the disclaimer


def check_disclaimer(readme_file: Path) -> list[str]:
    """One failure when `readme_file` no longer carries both halves of the Microsoft "Game
    Content Usage Rules" disclaimer sentence — constitution X's first anchor. The footer half of
    the same anchor is `Footer.test.tsx`'s job, not this one's; this check does not reformat or
    reflow the paragraph, only requires it be present."""
    text = read(readme_file)
    if _DISCLAIMER_HALF_1 not in text or _DISCLAIMER_HALF_2 not in text:
        return [
            f"{readme_file.name}: the Game Content Usage Rules disclaimer paragraph is missing "
            "or has been altered — constitution X's permission for every pack lapses without it"
        ]
    return []


# ------------------------------------------------------------------------------------- aggregate


def check_asset_packs(
    assets_root: Path, docs_file: Path, readme_file: Path, size_budget_bytes: int
) -> list[str]:
    """Run every check above over every immediate subdirectory of `assets_root` plus the two
    repository-wide checks, and return every failure concatenated."""
    failures: list[str] = []
    for pack_dir in _pack_dirs(assets_root):
        failures.extend(check_pack(pack_dir))
    failures.extend(check_size_budget(assets_root, size_budget_bytes))
    failures.extend(check_docs_mirror(assets_root, docs_file))
    failures.extend(check_disclaimer(readme_file))
    return failures


def check_asset_roots(
    roots: tuple[AssetRoot, ...], docs_file: Path, readme_file: Path
) -> list[str]:
    """The multi-root composition `main()` actually runs (typography-tokens.md §9.2 point 3):
    `check_size_budget` (with that root's own budget) for every one of `roots`, plus
    `check_disclaimer` **exactly once** — the disclaimer is a repository-wide anchor, not a
    per-root one, so calling `check_asset_packs` once per root would report its failure once per
    root too. `check_pack` and `check_docs_mirror` only run for a root whose `requires_licence` is
    true: a snapshot root (contracts/knowledge-base.md's "Licence gate" section) is derived data
    whose provenance lives in its own `snapshot.toml`, not a per-directory `LICENCE.md`, so holding
    it to that half of the gate would fail it for a file it was never meant to carry. Composed
    alongside `check_asset_packs`, not in place of it: that aggregate's signature and behaviour
    stay untouched for its existing single-root callers."""
    failures: list[str] = []
    for asset_root in roots:
        if asset_root.requires_licence:
            for pack_dir in _pack_dirs(asset_root.path):
                failures.extend(check_pack(pack_dir))
            failures.extend(check_docs_mirror(asset_root.path, docs_file))
        failures.extend(check_size_budget(asset_root.path, asset_root.size_budget_bytes))
    failures.extend(check_disclaimer(readme_file))
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()

    docs_file = REPO / "docs" / "asset-packs.md"
    readme_file = REPO / "README.md"

    for asset_root in ASSET_ROOTS:
        print(f"asset_packs: {asset_root.path.relative_to(REPO)}\n")
        for pack_dir in _pack_dirs(asset_root.path):
            if asset_root.requires_licence:
                licence_path = pack_dir / "LICENCE.md"
                fields = parse_licence_fields(read(licence_path)) if licence_path.is_file() else {}
                ruling = _ruling_label(fields.get("Ruling") or "UNRECORDED")
                checked = fields.get("Checked") or "UNRECORDED"
                print(f"  {pack_dir.name}: {ruling} (checked {checked})")
            else:
                print(f"  {pack_dir.name}: derived, no licence record required")
        print()

    failures = check_asset_roots(roots=ASSET_ROOTS, docs_file=docs_file, readme_file=readme_file)

    if failures:
        print()
        for failure in failures:
            print(f"  FAIL  {failure}")
        print(f"\n{len(failures)} failure(s).")
        return 1
    print("\nclean.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
