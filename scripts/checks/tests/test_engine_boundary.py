"""Tests for `scripts/checks/engine_boundary.py` (010 T1005; FR-003, FR-004, SC-007).

Every plant is built at run time, from fragments, in a throwaway repository under `tmp_path`. A
plant written out literally here would make the check refuse its own tests.
"""

from __future__ import annotations

import bz2
import gzip
import io
import json
import lzma
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "checks" / "engine_boundary.py"
FIXTURES = "tests/fixtures/replays"

SECRET = "content-that-must-never-be-printed"
ADDRESS = "00401a2c"
ROUTINE = "FUN" + "_" + ADDRESS


def _env() -> dict[str, str]:
    """Git without the caller's configuration or repository: CI has no identity, and a test run
    started from a git hook inherits `GIT_DIR`."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    for role in ("AUTHOR", "COMMITTER"):
        env |= {f"GIT_{role}_NAME": "t", f"GIT_{role}_EMAIL": "t@example.invalid"}
    return env


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, env=_env(), check=True, capture_output=True, text=True
    ).stdout.strip()


def check(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(repo), *args],
        env=_env(),
        capture_output=True,
        text=True,
    )


def write(repo: Path, path: str, data: bytes) -> Path:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target


def commit(repo: Path, message: str = "c") -> str:
    git(repo, "add", "-A", "-f")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    write(path, "README.md", b"hello\n")
    commit(path, "base")
    return path


def zipped(member: str, data: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member, data)
    return buffer.getvalue()


def tarred(member: str, data: bytes) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        info = tarfile.TarInfo(member)
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


BODY = SECRET.encode()


def assert_refused(result: subprocess.CompletedProcess[str], path: str, rule: str) -> None:
    out = result.stdout + result.stderr
    assert result.returncode == 1, out
    assert f"{path}: {rule}" in out, out
    assert SECRET not in out
    assert ADDRESS not in out.replace(path, "")


# ------------------------------------------------------------------------------- one plant per rule

PLANTS = {
    "data file": ("data/empires2_x2_p1.dat", BODY, "game-file"),
    "graphics": ("art/unit.SLD", BODY, "game-file"),
    "random map script": ("maps/arabia.rms", BODY, "game-file"),
    "ghidra project": ("study/aoe.gpr", BODY, "decompiler-project"),
    "ghidra repository folder": ("study/aoe.rep/idata/00/~00", BODY, "decompiler-project"),
    "ida database": ("study/aoe.i64", BODY, "decompiler-project"),
    "windows executable": ("docs/notes.md", b"MZ\x90\x00\x03\x00" + BODY, "executable"),
    "elf executable": ("bin/tool", b"\x7fELF\x02\x01\x01\x00" + BODY, "executable"),
    "mach-o executable": ("logo.png", b"\xcf\xfa\xed\xfe\x0c\x00" + BODY, "executable"),
    "fat mach-o": ("a.txt", b"\xca\xfe\xba\xbe\x00\x00\x00\x02" + BODY, "executable"),
    "static library": ("lib.txt", b"!<arch>\n" + BODY, "executable"),
    "recording": ("data/match.aoe2record", BODY, "recording"),
    "older recording": ("data/match.mgz", BODY, "recording"),
}


@pytest.mark.parametrize("plant", PLANTS.values(), ids=PLANTS.keys())
def test_each_plant_is_refused(repo: Path, plant: tuple[str, bytes, str]) -> None:
    path, data, rule = plant
    write(repo, path, data)
    commit(repo)
    assert_refused(check(repo), path, rule)


GENERATED = {
    "routine": ROUTINE,
    "mac routine": "FUN" + "_" + "100" + ADDRESS,
    "thunk": "thunk_" + ROUTINE,
    "global": "_DAT" + "_" + ADDRESS,
    "label": "LAB" + "_" + ADDRESS,
    "other tool's routine": "sub" + "_" + ADDRESS.upper(),
    "other tool's data": "dword" + "_" + ADDRESS,
    "temporary": "iVar" + "1",
    "pointer temporary": "puVar" + "12",
    "stack slot": "local" + "_" + "1c",
    "parameter": "param" + "_" + "1",
    "untyped": "undefined" + "4",
    "unaffected register": "unaff" + "_" + "RBX",
    "concatenation": "CONCAT" + "44",
}


@pytest.mark.parametrize("name", GENERATED.values(), ids=GENERATED.keys())
def test_a_generated_name_is_refused_without_its_line(repo: Path, name: str) -> None:
    write(repo, "notes.md", f"{SECRET} {name} = 0;\n".encode())
    commit(repo)
    result = check(repo)
    assert_refused(result, "notes.md", "decompiler-name")
    assert name not in result.stdout + result.stderr


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-16-be", "utf-8-sig"])
def test_a_generated_name_is_seen_whatever_the_encoding(repo: Path, encoding: str) -> None:
    write(repo, "export.c", f"{SECRET} {ROUTINE}".encode(encoding))
    commit(repo)
    assert_refused(check(repo), "export.c", "decompiler-name")


def test_ordinary_names_pass(repo: Path) -> None:
    words = "local_db local_time sub_total param_name FUN_facts DAT_file byte_count undefined"
    write(repo, "ok.py", words.encode())
    write(repo, "MZ.md", b"MZ is where this sentence starts\n")
    commit(repo)
    result = check(repo)
    assert result.returncode == 0, result.stdout + result.stderr


# ------------------------------------------------------------------- name families (review B3)
#
# Each name is a (head, tail) pair joined at run time.

PARAM = "param" + "_1"

FAMILIES: dict[str, list[tuple[str, str]]] = {
    "temporary": [
        ("pv", "Var1"),
        ("ppv", "Var2"),
        ("B", "Var1"),
        ("U", "Var3"),
        ("D", "Var3"),
        ("auV", "ar12"),
    ],
    "stack": [
        ("uStack", "_28"),
        ("auStack", "_c8"),
        ("local", "_res8"),
        ("param", "_1_00"),
        ("stack", "0x00000008"),
    ],
    "x86 register": [("in_", "RAX"), ("in_", "FS_OFFSET"), ("in_", "XMM0_Qa")],
    "arm64 register": [
        ("in_", "x8"),
        ("in_", "w0"),
        ("in_", "d0"),
        ("in_", "s0"),
        ("in_", "tpidr_el0"),
    ],
    "location": [
        ("SUB", "_" + ADDRESS),
        ("EXT", "_" + ADDRESS),
        ("switchD", "_" + ADDRESS),
        ("caseD", "_a"),
        ("s_Hello", "_" + ADDRESS),
        ("PTR_s_Hello_world", "_" + ADDRESS),
    ],
    "operator": [
        ("SUB", "84(a, 0)"),
        ("ZEXT", "816(a)"),
        ("CONCAT", "412(a, b)"),
        ("SCARRY", "4(a, b)"),
    ],
    "type": [("undefined", "3"), ("undefined", "5"), ("undefined", "7")],
    "other tools": [
        ("j_sub", "_" + ADDRESS),
        ("nullsub", "_12"),
        ("fcn", "." + ADDRESS),
        ("data", "_" + ADDRESS),
        ("data", "_100" + ADDRESS),
        ("var", "_18h"),
    ],
}


@pytest.mark.parametrize(
    "name",
    [head + tail for names in FAMILIES.values() for head, tail in names],
    ids=[f"{family}-{i}" for family, names in FAMILIES.items() for i in range(len(names))],
)
def test_each_family_of_generated_names_is_refused(name: str) -> None:
    import scripts.checks.engine_boundary as boundary

    data = f"  x = {name};\n".encode()
    assert list(boundary.Inspection("notes.md").findings(data)) == [("notes.md", "decompiler-name")]


INNOCENT = {
    "bind name": f"WHERE id = :{PARAM}",
    "printf bind name": f"WHERE id = %({PARAM})s",
    "parameters mapping": f"{{'{PARAM}': 5}}",
    "double-quoted mapping": f'{{"{PARAM}" : 5}}',
    "subscript": f'compiled.params["{PARAM}"]',
    "dated data": "data_20261230 data_202612",
    "dated string": "s_backup_20261230",
    "s3 flag": "in_s3 = in_v2 or in_h1 or in_q4",
    "not registers": "in_x in_x86 in_w3c in_lr built_in_x8 in_x86_64",
    "analytics and camel case": "BVar myVar1 envVar2 newVar3",
    "other stacks": "callStack_1 fullStack_2 errorStack_0",
    "plain words": "SUB10 SUBSTR(a) CONCAT_WS(a) var_name var_1 arg_2 undefined9 undefined10",
    "more words": "tests_00401000 has_deadbeef1 TEXT_401000 nullsub_x fcn.name",
}


@pytest.mark.parametrize("text", INNOCENT.values(), ids=INNOCENT.keys())
def test_innocent_spellings_pass(text: str) -> None:
    import scripts.checks.engine_boundary as boundary

    assert list(boundary.Inspection("notes.md").findings(text.encode())) == []


SPLIT = PARAM + "_1"

BOUND = {
    "split bind name": f"id IN (:{SPLIT}, :{PARAM}_2)",
    "split printf bind name": f"WHERE id IN (%({SPLIT})s)",
    "split parameters mapping": f"{{'{SPLIT}': 5}}",
    "escaped json": f'"{{\\"{PARAM}\\": 5}}"',
    "escaped json, split": f'"{{\\"{SPLIT}\\": 5}}"',
    "dated lowercase names": " ".join(
        f"{prefix}_{date}"
        for prefix in ("sub", "loc", "off", "byte", "word", "dword", "def", "j_sub")
        for date in ("202612", "20261230")
    ),
}


@pytest.mark.parametrize("text", BOUND.values(), ids=BOUND.keys())
def test_more_spellings_of_ordinary_code_pass(text: str) -> None:
    import scripts.checks.engine_boundary as boundary

    assert list(boundary.Inspection("notes.md").findings(text.encode())) == []


@pytest.mark.parametrize(
    "text",
    [
        SPLIT,
        f"int {SPLIT};",
        f"'{SPLIT}'",
        f'\\"{PARAM}\\"',
        "FUN" + "_20261230",
        "DAT" + "_20261230",
        "sub" + "_00401000",
        "in_" + "x1",
    ],
)
def test_the_relief_is_no_wider_than_those_spellings(text: str) -> None:
    import scripts.checks.engine_boundary as boundary

    assert list(boundary.Inspection("notes.md").findings(text.encode()))


@pytest.mark.parametrize("text", [PARAM, f"int {PARAM};", f"'{PARAM}'", f"f({PARAM})s"])
def test_the_bare_parameter_name_is_still_refused(text: str) -> None:
    import scripts.checks.engine_boundary as boundary

    assert list(boundary.Inspection("notes.md").findings(text.encode()))


@pytest.mark.parametrize("path", [f"{ROUTINE}.txt", f"out/{ROUTINE}/notes.txt"])
def test_a_generated_name_in_a_path_is_refused_and_masked(repo: Path, path: str) -> None:
    write(repo, path, b"clean")
    commit(repo)
    result = check(repo)
    assert result.returncode == 1, result.stdout + result.stderr
    assert path.replace(ROUTINE, "<generated-name>") + ": decompiler-name" in result.stderr
    assert ADDRESS not in result.stdout + result.stderr


@pytest.mark.parametrize("member", [f"{ROUTINE}.txt", f"{ROUTINE}/"])
def test_a_generated_name_in_an_archive_member_is_refused(repo: Path, member: str) -> None:
    write(repo, "a.zip", zipped(member, b""))
    commit(repo)
    result = check(repo)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "a.zip!<generated-name>" in result.stderr
    assert ADDRESS not in result.stdout + result.stderr


# ------------------------------------------------------------------------ recordings and archives


@pytest.mark.parametrize("wrap", [zipped, tarred])
def test_an_archived_recording_is_refused_outside_the_fixtures(repo: Path, wrap) -> None:
    write(repo, "data/match.pack", wrap("inner/match.aoe2record", BODY))
    commit(repo)
    assert_refused(check(repo), "data/match.pack!inner/match.aoe2record", "recording")


def test_a_recording_in_a_nested_archive_is_refused(repo: Path) -> None:
    write(repo, "a.zip", zipped("b.zip", zipped("match.aoe2record", BODY)))
    commit(repo)
    assert_refused(check(repo), "a.zip!b.zip!match.aoe2record", "recording")


def test_a_gzipped_recording_is_refused(repo: Path) -> None:
    write(repo, "match.aoe2record.gz", gzip.compress(BODY))
    commit(repo)
    assert_refused(check(repo), "match.aoe2record.gz!match.aoe2record", "recording")


@pytest.mark.parametrize(("suffix", "compress"), [(".xz", lzma.compress), (".bz2", bz2.compress)])
def test_a_recording_compressed_another_way_is_refused(repo: Path, suffix: str, compress) -> None:
    write(repo, f"match.aoe2record{suffix}", compress(BODY))
    commit(repo)
    assert_refused(check(repo), f"match.aoe2record{suffix}!match.aoe2record", "recording")


def test_a_zip_behind_other_bytes_is_opened(repo: Path) -> None:
    write(repo, "photo.jpg", b"\xff\xd8\xff" + zipped("match.aoe2record", BODY))
    commit(repo)
    assert_refused(check(repo), "photo.jpg!match.aoe2record", "recording")


def test_an_archive_too_large_to_read_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.checks.engine_boundary as boundary

    monkeypatch.setattr(boundary, "MAX_UNPACKED_BYTES", 10)
    data = zipped("x.txt", b"x" * 11)
    assert list(boundary.Inspection("a.zip").findings(data)) == [("a.zip", "unreadable-archive")]


def test_archives_nested_too_deep_are_refused() -> None:
    import scripts.checks.engine_boundary as boundary

    data = b"x"
    for level in range(boundary.MAX_DEPTH + 1):
        data = zipped(f"{level}.zip", data)
    assert [rule for _, rule in boundary.Inspection("a.zip").findings(data)] == [
        "unreadable-archive"
    ]


def old_tar(member: str, data: bytes) -> bytes:
    """A v7 archive: no magic, so only its header checksum tells what it is."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        info = tarfile.TarInfo(member)
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    raw = bytearray(buffer.getvalue())
    raw[257:265] = bytes(8)
    raw[148:156] = b" " * 8
    raw[148:156] = b"%06o\0 " % sum(raw[:512])
    return bytes(raw)


def tar_of(*members: str) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for member in members:
            info = tarfile.TarInfo(member)
            info.size = len(BODY)
            archive.addfile(info, io.BytesIO(BODY))
    return buffer.getvalue()


def gzip_named(name: str, data: bytes) -> bytes:
    buffer = io.BytesIO()
    with gzip.GzipFile(filename=name, mode="wb", fileobj=buffer) as stream:
        stream.write(data)
    return buffer.getvalue()


def broken_second_header(archive: bytes) -> bytes:
    raw = bytearray(archive)
    raw[1024 + 148] ^= 1  # one header block and one data block come first
    return bytes(raw)


HIDDEN = "match.aoe2record"

HIDING = {
    "v7 tar in tgz": ("a.tgz", gzip.compress(old_tar(HIDDEN, BODY)), f"a.tgz!{HIDDEN}"),
    "v7 tar": ("a.pack", old_tar(HIDDEN, BODY), f"a.pack!{HIDDEN}"),
    "gzip header name": ("m.gz", gzip_named(HIDDEN, BODY), f"m.gz!{HIDDEN}"),
    "second gzip member": (
        "m.gz",
        gzip_named("a.txt", b"a") + gzip_named(HIDDEN, BODY),
        f"m.gz!{HIDDEN}",
    ),
}


@pytest.mark.parametrize("plant", HIDING.values(), ids=HIDING.keys())
def test_a_recording_cannot_hide_in_a_header(plant: tuple[str, bytes, str]) -> None:
    import scripts.checks.engine_boundary as boundary

    path, data, shown = plant
    assert (shown, "recording") in boundary.Inspection(path).findings(data)


UNREAD = {
    "corrupt second header": ("a.tar", broken_second_header(tar_of("a.txt", HIDDEN))),
    "two tars": ("a.tar", tar_of("a.txt") + tar_of(HIDDEN)),
    "xz then zip": ("a.xz", lzma.compress(b"x") + zipped(HIDDEN, BODY)),
    "bzip2 then zip": ("a.bz2", bz2.compress(b"x") + zipped(HIDDEN, BODY)),
    "gzip then zip": ("a.gz", gzip.compress(b"x") + zipped(HIDDEN, BODY)),
}


@pytest.mark.parametrize("plant", UNREAD.values(), ids=UNREAD.keys())
def test_bytes_left_unread_are_not_cleared(plant: tuple[str, bytes]) -> None:
    import scripts.checks.engine_boundary as boundary

    path, data = plant
    assert (path, "unreadable-archive") in boundary.Inspection(path).findings(data)


WHOLE = {
    "tar": ("a.tar", tar_of("a.txt", "b.txt")),
    "v7 tar": ("a.tar", old_tar("a.txt", BODY)),
    "padded gzip": ("a.gz", gzip.compress(b"x") + bytes(512)),
    "two gzip members": ("a.gz", gzip.compress(b"x") + gzip.compress(b"y")),
    "padded xz": ("a.xz", lzma.compress(b"x") + bytes(8)),
    "two bzip2 streams": ("a.bz2", bz2.compress(b"x") + bz2.compress(b"y")),
    "zeros": ("a.bin", bytes(2048)),
}


@pytest.mark.parametrize("plant", WHOLE.values(), ids=WHOLE.keys())
def test_a_whole_archive_passes(plant: tuple[str, bytes]) -> None:
    import scripts.checks.engine_boundary as boundary

    path, data = plant
    assert list(boundary.Inspection(path).findings(data)) == []


def tar_member(
    name: str, kind: bytes, data: bytes = b"", target: str = "", form: int = tarfile.PAX_FORMAT
) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=form) as archive:
        info = tarfile.TarInfo(name)
        info.type, info.size, info.linkname = kind, len(data), target
        archive.addfile(info, io.BytesIO(data) if data else None)
    return buffer.getvalue()


KINDS = {
    "hard link": tarfile.LNKTYPE,
    "symlink": tarfile.SYMTYPE,
    "directory": tarfile.DIRTYPE,
    "fifo": tarfile.FIFOTYPE,
    "unknown type": b"Z",
}


@pytest.mark.parametrize("kind", KINDS.values(), ids=KINDS.keys())
def test_every_tar_member_name_is_read(kind: bytes) -> None:
    import scripts.checks.engine_boundary as boundary

    data = tar_member(HIDDEN, kind, target="other")
    assert (f"a.tar!{HIDDEN}", "recording") in boundary.Inspection("a.tar").findings(data)


@pytest.mark.parametrize("kind", KINDS.values(), ids=KINDS.keys())
def test_data_under_a_member_that_is_no_file_is_not_cleared(kind: bytes) -> None:
    import scripts.checks.engine_boundary as boundary

    data = tar_member("a.txt", kind, BODY.ljust(600, b"."), target="other")
    rules = [rule for _, rule in boundary.Inspection("a.tar").findings(data)]
    assert "unreadable-archive" in rules


@pytest.mark.parametrize("target", [HIDDEN, f"{ROUTINE}.c"], ids=["recording", "generated"])
def test_a_link_target_is_read(target: str) -> None:
    import scripts.checks.engine_boundary as boundary

    data = tar_member("link", tarfile.SYMTYPE, target=target)
    assert list(boundary.Inspection("a.tar").findings(data))


def test_a_zip_directory_entry_is_read_too() -> None:
    import scripts.checks.engine_boundary as boundary

    found = list(boundary.Inspection("a.zip").findings(zipped(f"{HIDDEN}/", BODY)))
    assert (f"a.zip!{HIDDEN}/", "recording") in found
    assert (f"a.zip!{HIDDEN}/", "unreadable-archive") in found


@pytest.mark.parametrize("form", [tarfile.USTAR_FORMAT, tarfile.PAX_FORMAT, tarfile.GNU_FORMAT])
def test_links_and_folders_of_an_ordinary_tar_pass(form: int) -> None:
    import scripts.checks.engine_boundary as boundary

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=form) as archive:
        for name, kind, target in (
            ("folder", tarfile.DIRTYPE, ""),
            ("folder/" + "long" * 20, tarfile.REGTYPE, ""),
            ("hard", tarfile.LNKTYPE, "folder/" + "long" * 20),
            ("soft", tarfile.SYMTYPE, "folder"),
        ):
            info = tarfile.TarInfo(name)
            info.type, info.linkname = kind, target
            archive.addfile(info)
    assert list(boundary.Inspection("a.tar").findings(buffer.getvalue())) == []


@pytest.mark.parametrize("form", ["tar", "tar.gz"])
def test_an_archive_git_makes_passes(repo: Path, tmp_path: Path, form: str) -> None:
    import scripts.checks.engine_boundary as boundary

    write(repo, "folder/" + "long" * 40, b"x" * 700)
    (repo / "soft").symlink_to("folder")
    commit(repo)
    out = tmp_path / f"a.{form}"
    git(repo, "archive", f"--format={form}", f"--output={out}", "HEAD")
    assert list(boundary.Inspection(out.name).findings(out.read_bytes())) == []


def test_recordings_are_allowed_in_the_fixtures(repo: Path) -> None:
    write(repo, f"{FIXTURES}/one.zip", zipped("one.aoe2record", BODY))
    write(repo, f"{FIXTURES}/two.aoe2record", BODY)
    commit(repo)
    result = check(repo)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_fixtures_folder_allows_recordings_and_nothing_else(repo: Path) -> None:
    write(repo, f"{FIXTURES}/one.zip", zipped("tool.txt", b"\x7fELF\x02" + BODY))
    commit(repo)
    assert_refused(check(repo), f"{FIXTURES}/one.zip!tool.txt", "executable")


UNREADABLE = {
    "truncated zip": ("a.zip", zipped("x.txt", BODY)[:20]),
    "seven zip": ("a.7z", b"7z\xbc\xaf\x27\x1c" + BODY),
    "rar": ("a.bin", b"Rar!\x1a\x07\x01\x00" + BODY),
    "zstandard": ("a.zst", b"\x28\xb5\x2f\xfd" + BODY),
    "truncated gzip": ("a.gz", gzip.compress(BODY)[:12]),
}


@pytest.mark.parametrize("plant", UNREADABLE.values(), ids=UNREADABLE.keys())
def test_an_archive_that_cannot_be_opened_is_refused(repo: Path, plant: tuple[str, bytes]) -> None:
    path, data = plant
    write(repo, path, data)
    commit(repo)
    assert_refused(check(repo), path, "unreadable-archive")


def test_a_symlink_is_not_followed(repo: Path, tmp_path: Path) -> None:
    outside = write(tmp_path, "outside.txt", f"{SECRET} {ROUTINE}".encode())
    (repo / "link").symlink_to(outside)
    commit(repo)
    result = check(repo, "--worktree")
    assert result.returncode == 0, result.stdout + result.stderr


# ------------------------------------------------------------------------------- commit ranges


def add_then_remove(repo: Path, path: str = "leak.c") -> tuple[str, str]:
    base = git(repo, "rev-parse", "HEAD")
    write(repo, path, f"{SECRET} {ROUTINE}".encode())
    added = commit(repo, "add")
    (repo / path).unlink()
    commit(repo, "remove")
    return base, added


def test_add_then_remove_is_seen_by_the_range_and_not_by_the_tracked_files(repo: Path) -> None:
    base, added = add_then_remove(repo)
    assert check(repo).returncode == 0
    result = check(repo, "--range", f"{base}..HEAD")
    assert_refused(result, "leak.c", "decompiler-name")
    assert added[:12] in result.stdout + result.stderr


def test_a_range_excludes_what_the_base_already_has(repo: Path) -> None:
    add_then_remove(repo)
    base = git(repo, "rev-parse", "HEAD")
    write(repo, "ok.txt", b"ok")
    commit(repo)
    assert check(repo, "--range", f"{base}..HEAD").returncode == 0


def test_a_rename_out_of_the_fixtures_is_seen_in_a_range(repo: Path) -> None:
    write(repo, f"{FIXTURES}/m.aoe2record", BODY)
    base = commit(repo)
    git(repo, "mv", f"{FIXTURES}/m.aoe2record", "m.aoe2record")
    commit(repo, "move")
    git(repo, "rm", "-q", "m.aoe2record")
    commit(repo, "drop")
    assert_refused(check(repo, "--range", f"{base}..HEAD"), "m.aoe2record", "recording")


def test_the_first_commit_of_a_history_is_read(tmp_path: Path) -> None:
    repo = tmp_path / "fresh"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    write(repo, "leak.c", f"{SECRET} {ROUTINE}".encode())
    commit(repo, "root")
    git(repo, "rm", "-q", "leak.c")
    commit(repo, "drop")
    assert_refused(check(repo, "--history"), "leak.c", "decompiler-name")


def merge_setup(repo: Path) -> str:
    """A branch and a moved main, left mid-merge so a caller can add what only the merge has."""
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-q", "-c", "feature")
    write(repo, "feature.txt", b"f")
    commit(repo)
    git(repo, "switch", "-q", "main")
    write(repo, "main.txt", b"m")
    commit(repo)
    git(repo, "switch", "-q", "feature")
    git(repo, "merge", "-q", "--no-ff", "--no-commit", "main")
    return base


def test_a_file_added_by_a_merge_commit_itself_is_seen(repo: Path) -> None:
    base = merge_setup(repo)
    write(repo, "evil.c", f"{SECRET} {ROUTINE}".encode())
    merge = commit(repo, "merge")
    git(repo, "rm", "-q", "evil.c")
    commit(repo, "drop")
    result = check(repo, "--range", f"{base}..HEAD")
    assert_refused(result, "evil.c", "decompiler-name")
    assert merge[:12] in result.stdout + result.stderr


def test_a_file_added_then_removed_on_a_merged_branch_is_seen(repo: Path) -> None:
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-q", "-c", "side")
    add_then_remove(repo)
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "side")
    assert_refused(check(repo, "--range", f"{base}..HEAD"), "leak.c", "decompiler-name")


def test_merging_main_in_does_not_blame_the_merge_for_mains_files(repo: Path) -> None:
    """What main brings was published by main; the range is what main does not have."""
    git(repo, "switch", "-q", "-c", "feature")
    write(repo, "feature.txt", b"f")
    commit(repo)
    git(repo, "switch", "-q", "main")
    add_then_remove(repo, "old.c")
    write(repo, "notes.c", f"{SECRET} {ROUTINE}".encode())
    commit(repo)
    git(repo, "switch", "-q", "feature")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "main")
    result = check(repo, "--range", "main..HEAD")
    assert "old.c" not in result.stdout + result.stderr
    # ... although the merged tree still tracks the file, and that is refused.
    assert_refused(result, "notes.c", "decompiler-name")
    assert "(commit " not in result.stderr
    # Once the branch drops it, nothing the branch adds is left to refuse.
    git(repo, "rm", "-q", "notes.c")
    commit(repo)
    result = check(repo, "--range", "main..HEAD")
    assert result.returncode == 0, result.stdout + result.stderr


RANGES = [
    "nope..HEAD",
    "HEAD..nope",
    "0" * 40 + "..HEAD",
    "HEAD",
    "..HEAD",
    "HEAD..",
    "",
    "HEAD...HEAD",
    "--all..HEAD",
]


@pytest.mark.parametrize("revisions", RANGES)
def test_a_range_that_cannot_be_resolved_fails(repo: Path, revisions: str) -> None:
    result = check(repo, f"--range={revisions}")
    assert result.returncode == 2, result.stdout + result.stderr
    assert "cannot check" in result.stderr


def test_an_empty_range_passes_and_says_it_read_no_commit(repo: Path) -> None:
    result = check(repo, "--range", "HEAD..HEAD")
    assert result.returncode == 0
    assert "0 commit(s)" in result.stdout


@pytest.mark.parametrize("args", [("--range", "HEAD..HEAD"), ("--history",)])
def test_a_shallow_clone_cannot_be_asked_about_commits(
    repo: Path, tmp_path: Path, args: tuple[str, ...]
) -> None:
    add_then_remove(repo)
    clone = tmp_path / "shallow"
    git(tmp_path, "clone", "-q", "--depth", "1", repo.as_uri(), str(clone))
    result = check(clone, *args)
    assert result.returncode == 2
    assert "shallow" in result.stderr
    assert check(clone).returncode == 0


def test_outside_a_repository_fails(tmp_path: Path) -> None:
    result = check(tmp_path)
    assert result.returncode == 2
    assert "cannot check" in result.stderr


def test_a_missing_object_fails(repo: Path) -> None:
    oid = git(repo, "rev-parse", "HEAD:README.md")
    (repo / ".git" / "objects" / oid[:2] / oid[2:]).unlink()
    result = check(repo)
    assert result.returncode == 2
    assert "cannot check" in result.stderr


# ------------------------------------------------------------------------- working tree, history


def test_the_working_tree_covers_untracked_modified_and_staged(repo: Path) -> None:
    plant = f"{SECRET} {ROUTINE}".encode()
    write(repo, "untracked.c", plant)
    write(repo, "README.md", plant)
    write(repo, "staged.c", plant)
    git(repo, "add", "staged.c")
    write(repo, "staged.c", b"cleaned after staging")
    result = check(repo, "--worktree")
    for path in ("untracked.c", "README.md", "staged.c"):
        assert_refused(result, path, "decompiler-name")


def test_the_default_mode_reads_the_index_only(repo: Path) -> None:
    write(repo, "untracked.c", ROUTINE.encode())
    write(repo, "README.md", ROUTINE.encode())
    assert check(repo).returncode == 0


def test_an_ignored_file_is_left_alone_until_forced_in(repo: Path) -> None:
    write(repo, ".gitignore", b"*.c\n")
    write(repo, "ignored.c", ROUTINE.encode())
    assert check(repo, "--worktree").returncode == 0
    git(repo, "add", "-f", "ignored.c")
    assert check(repo).returncode == 1


def test_a_file_deleted_from_the_working_tree_is_still_read_from_the_index(repo: Path) -> None:
    write(repo, "staged.c", ROUTINE.encode())
    git(repo, "add", "staged.c")
    (repo / "staged.c").unlink()
    assert check(repo, "--worktree").returncode == 1


def test_the_root_is_checked_when_started_from_a_subfolder(repo: Path) -> None:
    write(repo, "sub/ok.txt", b"ok")
    commit(repo)
    write(repo, "untracked.c", ROUTINE.encode())
    assert check(repo / "sub", "--worktree").returncode == 1


@pytest.mark.parametrize("ref", ["branch", "tag", "remote"])
def test_history_reads_every_branch_tag_and_remote(repo: Path, ref: str) -> None:
    git(repo, "switch", "-q", "-c", "other")
    add_then_remove(repo)
    tip = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-q", "main")
    git(repo, "branch", "-q", "-D", "other")
    name = {"branch": "refs/heads/x", "tag": "refs/tags/x", "remote": "refs/remotes/o/x"}[ref]
    git(repo, "update-ref", name, tip)
    assert check(repo).returncode == 0
    assert_refused(check(repo, "--history"), "leak.c", "decompiler-name")


# ------------------------------------------------------------------- the drop-site list (T1036b)
#
# Invented content: only the shape of the list is public.

LIST_NAME = "dropsites.json"
LIST_KEY = "drop_site_list"
LIST = {LIST_KEY: [{"invented_gatherer": SECRET, "invented_site": 7}]}
COMPACT = json.dumps(LIST, separators=(",", ":")).encode()
PRETTY = json.dumps(LIST, indent=4).encode()


@pytest.mark.parametrize(
    "path",
    [LIST_NAME, f"a/b/{LIST_NAME}", "data/DropSites.JSON", f"{FIXTURES}/{LIST_NAME}"],
)
def test_the_drop_site_list_is_refused_by_its_name(repo: Path, path: str) -> None:
    write(repo, path, BODY)
    commit(repo)
    assert_refused(check(repo), path, "game-file")


NAMED_MEMBERS = {
    "zip": ("a.zip", zipped(f"x/{LIST_NAME}", BODY), f"a.zip!x/{LIST_NAME}"),
    "zip, windows folders": ("a.zip", zipped(f"x\\{LIST_NAME}", BODY), f"a.zip!x\\{LIST_NAME}"),
    "tar.gz": ("a.tgz", tarred(LIST_NAME.upper(), BODY), f"a.tgz!{LIST_NAME.upper()}"),
    "gzip": (f"{LIST_NAME}.gz", gzip.compress(BODY), f"{LIST_NAME}.gz!{LIST_NAME}"),
    "gzip header name": ("m.gz", gzip_named(LIST_NAME, BODY), f"m.gz!{LIST_NAME}"),
}


@pytest.mark.parametrize("plant", NAMED_MEMBERS.values(), ids=NAMED_MEMBERS.keys())
def test_an_archive_member_named_like_the_list_is_refused(plant: tuple[str, bytes, str]) -> None:
    import scripts.checks.engine_boundary as boundary

    path, data, shown = plant
    assert (shown, "game-file") in boundary.Inspection(path).findings(data)


COPIES = {
    "compact": COMPACT,
    "pretty": PRETTY,
    "windows lines": b"\r\n  " + PRETTY.replace(b"\n", b"\r\n") + b"\r\n",
    "utf-8 with a mark": PRETTY.decode().encode("utf-8-sig"),
    "utf-16": PRETTY.decode().encode("utf-16"),
    "utf-16-le": COMPACT.decode().encode("utf-16-le"),
    "utf-16-be": COMPACT.decode().encode("utf-16-be"),
    "empty": json.dumps({LIST_KEY: []}).encode(),
    "beside another key": json.dumps({"note": 1} | LIST).encode(),
}


@pytest.mark.parametrize("data", COPIES.values(), ids=COPIES.keys())
def test_a_renamed_copy_of_the_list_is_refused(repo: Path, data: bytes) -> None:
    write(repo, "notes/readme.txt", data)
    commit(repo)
    result = check(repo)
    assert_refused(result, "notes/readme.txt", "game-file")
    assert LIST_KEY not in result.stdout + result.stderr
    assert "invented" not in result.stdout + result.stderr


WRAPPED = {
    "zip": ("a.zip", zipped("x.txt", PRETTY), "a.zip!x.txt"),
    "tar.gz": ("a.tgz", tarred("x.txt", COMPACT), "a.tgz!x.txt"),
    "gzip": ("x.gz", gzip.compress(COMPACT), "x.gz!x"),
    "xz": ("x.xz", lzma.compress(PRETTY), "x.xz!x"),
    "bzip2": ("x.bz2", bz2.compress(COMPACT), "x.bz2!x"),
    "nested": ("a.zip", zipped("b.zip", zipped("x", COMPACT)), "a.zip!b.zip!x"),
}


@pytest.mark.parametrize("plant", WRAPPED.values(), ids=WRAPPED.keys())
def test_a_copy_of_the_list_in_an_archive_is_refused(plant: tuple[str, bytes, str]) -> None:
    import scripts.checks.engine_boundary as boundary

    path, data, shown = plant
    assert list(boundary.Inspection(path).findings(data)) == [(shown, "game-file")]


MENTIONS = {
    "prose": ("spec.md", f"The list ({LIST_NAME}) has one key, `{LIST_KEY}`, an array.\n"),
    "example in prose": ("contract.md", f'Shape:\n\n    {{"{LIST_KEY}": []}}\n'),
    "code": ("load.py", f'NAME = "{LIST_NAME}"\nentries = document["{LIST_KEY}"]\n'),
    "dict literal": ("build.py", f'{{"{LIST_KEY}": entries for entries in found}}\n'),
    "nested key": ("schema.json", json.dumps({"properties": {LIST_KEY: []}})),
    "not an array": ("config.json", json.dumps({LIST_KEY: LIST_NAME})),
    "not an object": ("keys.json", json.dumps([LIST_KEY])),
    "similar name": (f"not-{LIST_NAME}", "{}"),
    "other suffix": ("dropsites.py", "pass\n"),
}


@pytest.mark.parametrize("plant", MENTIONS.values(), ids=MENTIONS.keys())
def test_mentioning_the_list_is_not_copying_it(plant: tuple[str, str]) -> None:
    import scripts.checks.engine_boundary as boundary

    path, text = plant
    assert list(boundary.Inspection(path).findings(text.encode())) == []


# Other complete, valid spellings of the same document.

ENTRIES = json.dumps(LIST[LIST_KEY])
ONE_ESCAPE = LIST_KEY.replace("_", "\\u005f", 1)
UPPER_ESCAPE = LIST_KEY.replace("_", "\\u005F")
ALL_ESCAPED = "".join(f"\\u{ord(c):04x}" for c in LIST_KEY)
HUGE = "9" * 5000
DEPTH = 200_000
DEEP = "[" * DEPTH + "]" * DEPTH


def document(*pairs: tuple[str, str]) -> str:
    """An object written by hand: `json.dumps` cannot repeat a key or choose its escapes."""
    return "{" + ",".join(f'"{key}":{value}' for key, value in pairs) + "}"


SPELLINGS = {
    "key repeated, array first": document((LIST_KEY, ENTRIES), (LIST_KEY, "0")),
    "key repeated, array last": document((LIST_KEY, "0"), (LIST_KEY, ENTRIES)),
    "one character escaped": document((ONE_ESCAPE, ENTRIES)),
    "escaped in capitals": document((UPPER_ESCAPE, ENTRIES)),
    "wholly escaped": document((ALL_ESCAPED, ENTRIES)),
    "huge integer": document((LIST_KEY, f"[{HUGE}]")),
    "huge negative integer beside": document(("n", f"-{HUGE}"), (LIST_KEY, ENTRIES)),
    "huge float": document((LIST_KEY, f"[{HUGE}.5e{HUGE}]")),
    "deep inside the list": document((LIST_KEY, DEEP)),
    "deep beside the list": document((LIST_KEY, ENTRIES), ("n", DEEP)),
}


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16", "utf-16-le", "utf-16-be"])
@pytest.mark.parametrize("text", SPELLINGS.values(), ids=SPELLINGS.keys())
def test_every_spelling_of_the_list_is_refused(text: str, encoding: str) -> None:
    import scripts.checks.engine_boundary as boundary

    data = text.encode(encoding)
    assert list(boundary.Inspection("x.txt").findings(data)) == [("x.txt", "game-file")]


def test_a_deeply_nested_copy_is_refused_by_its_path(repo: Path) -> None:
    write(repo, "notes/x.txt", document((LIST_KEY, DEEP)).encode())
    commit(repo)
    assert_refused(check(repo), "notes/x.txt", "game-file")


NOT_COPIES = {
    "nested key": document(("a", document((LIST_KEY, ENTRIES)))),
    "nested escaped key": document(("a", document((ALL_ESCAPED, ENTRIES)))),
    "in a top-level array": "[" + document((LIST_KEY, ENTRIES)) + "]",
    "repeated, never an array": document((LIST_KEY, "0"), (LIST_KEY, "{}")),
    "escaped key, not an array": document((ALL_ESCAPED, "0")),
    "huge integer, not an array": document((LIST_KEY, HUGE)),
    "prose with an escape": f"Spelled {ONE_ESCAPE} in JSON: " + document((ONE_ESCAPE, "[]")),
    "another escape": document(("caf\\u00e9", "[]")),
    "deep, no mention": document(("a", DEEP)),
    "deep array": "[" * DEPTH + f'"{LIST_KEY}"' + "]" * DEPTH,
}


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
@pytest.mark.parametrize("text", NOT_COPIES.values(), ids=NOT_COPIES.keys())
def test_what_only_looks_like_a_spelling_of_the_list_passes(text: str, encoding: str) -> None:
    import scripts.checks.engine_boundary as boundary

    assert list(boundary.Inspection("x.txt").findings(text.encode(encoding))) == []


# ------------------------------------------------------------------------------ this repository


def test_this_repository_as_it_stands_passes() -> None:
    result = check(REPO)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_check_and_its_tests_pass_their_own_check(repo: Path) -> None:
    for source in (SCRIPT, Path(__file__)):
        write(repo, source.name, source.read_bytes())
    commit(repo)
    result = check(repo)
    assert result.returncode == 0, result.stdout + result.stderr
