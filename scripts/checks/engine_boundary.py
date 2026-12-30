"""Refuse what may never enter this public repository (feature 010: FR-003, FR-004, SC-007).

Rules, each reported as `path: rule`, never with the content that broke it:

- `game-file`: a file of the game, by its extension, the data file among them;
- `decompiler-project`: a project or database of a decompiler, by its extension or `.rep` folder;
- `executable`: a program or library, by its leading bytes, whatever its name;
- `decompiler-name`: a name a decompiler generates, for a routine, a location or a variable;
- `recording`: a recorded game outside `tests/fixtures/replays/`;
- `unreadable-archive`: an archive that cannot be opened here, so cannot be cleared.

Zip, tar, gzip, bzip2 and xz archives are opened, nested ones too, and every rule applies to what
they hold.

The tracked files (the index) are always read. Each option adds to them:

- `--range BASE..HEAD`: every blob added by a commit of the range, merge commits included, since a
  file added then removed in one pull request stays public. Repeatable.
- `--worktree`: the working tree (modified, and untracked files git does not ignore).
- `--history`: every blob added by any commit of any branch, remote branch, tag or HEAD.

Exit: 0 clean, 1 something refused, 2 the check could not be made (not a repository, a range that
does not resolve, a shallow clone asked about commits, an object or file that cannot be read). A
caller must treat 2 as a refusal.

What it cannot see:

- a value of the data file typed as a number, in code, JSON or prose;
- a paraphrase or a transcription of a routine that keeps none of the generated names, and a
  disassembly listing that carries none;
- an ignored file forced in, committed and pushed by one command: a hook runs before the command,
  when the file is not there yet;
- a recording or a game file under another extension, and content encoded or encrypted as text;
- commit messages, pull request texts, and stashes.

Run: uv run scripts/checks/engine_boundary.py --worktree --range origin/main..HEAD
Stdlib only, so it needs no environment.
"""

from __future__ import annotations

import argparse
import bz2
import gzip
import hashlib
import io
import lzma
import os
import re
import stat
import subprocess
import sys
import tarfile
import zipfile
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from typing import IO

RECORDINGS_HOME = "tests/fixtures/replays/"

RECORDING_SUFFIXES = frozenset({".aoe2record", ".mgz", ".mgx", ".mgx2", ".mgl", ".msx"})
GAME_SUFFIXES = frozenset(
    [
        ".dat",
        ".drs",
        ".slp",
        ".smp",
        ".smx",
        ".sma",
        ".sld",
        ".bnk",
        ".wem",
        ".rms",
        ".per",
        ".scn",
        ".scx",
        ".aoe2scenario",
        ".cpn",
        ".cpx",
        ".aoe2campaign",
        ".aoe2spgame",
        ".aoe2mpgame",
    ]
)
PROJECT_SUFFIXES = frozenset(
    [
        ".gpr",
        ".gzf",
        ".gdt",
        ".gbf",
        ".fidb",
        ".idb",
        ".i64",
        ".id0",
        ".id1",
        ".id2",
        ".nam",
        ".til",
        ".bndb",
        ".hop",
        ".rzdb",
    ]
)
EXECUTABLE_MAGIC = (
    b"\x7fELF",
    b"\xfe\xed\xfa\xce",
    b"\xfe\xed\xfa\xcf",
    b"\xce\xfa\xed\xfe",
    b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe",  # fat Mach-O, and Java classes
    b"\xca\xfe\xba\xbf",
    b"\x00asm",
    b"!<arch>\n",
    b"dex\n0",
)
ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
UNSUPPORTED_MAGIC = (
    b"7z\xbc\xaf\x27\x1c",
    b"Rar!\x1a\x07",
    b"\x28\xb5\x2f\xfd",  # zstandard
    b"\x04\x22\x4d\x18",  # lz4
    b"MSCF\x00\x00",
    b"xar!",
)
UNSUPPORTED_SUFFIXES = frozenset([".7z", ".rar", ".zst", ".lz4", ".cab", ".pkg", ".dmg", ".iso"])

# Past these an archive is not read further, and is refused rather than cleared.
MAX_DEPTH = 5
MAX_UNPACKED_BYTES = 512 * 1024 * 1024

# Names a decompiler generates, as (literal, pattern). Each pattern starts with its literal and runs
# only where the literal occurs: one alternation over every blob took most of a minute.
_ADDRESS = rb"(?=[a-fA-F]*[0-9])[0-9a-fA-F]{6,16}(?![A-Za-z0-9])"
_END = rb"(?![A-Za-z0-9_])"


def _named(literal: bytes, tail: bytes, before: bytes = rb"[A-Za-z0-9_]") -> tuple[bytes, bytes]:
    """`literal` then `tail`, where no character of `before` precedes the literal."""
    return literal, literal + rb"(?<!" + before + literal + rb")" + tail


NAME_RULES = tuple(
    (literal, re.compile(pattern))
    for literal, pattern in (
        # An underscore may come before these: thunks and prefixed globals.
        *(
            _named(prefix, _ADDRESS, rb"[A-Za-z0-9]")
            for prefix in (b"FUN_", b"LAB_", b"DAT_", b"PTR_", b"UNK_")
        ),
        *(
            _named(prefix + b"_", _ADDRESS)
            for prefix in b"sub loc off byte word dword qword unk stru".split()
        ),
        (b"r0x", rb"r0x" + _ADDRESS),
        _named(b"local_", rb"[0-9a-f]*[0-9][0-9a-f]*" + _END),
        _named(b"param_", rb"[0-9]+" + _END),
        _named(b"undefined", rb"[1248]" + _END),
        *(_named(prefix, rb"[A-Za-z0-9]+") for prefix in (b"unaff_", b"extraout_", b"in_stack_")),
        *(_named(prefix, rb"[0-9]{2}" + _END) for prefix in (b"CONCAT", b"SEXT", b"ZEXT")),
    )
)
# A temporary: `Var` and a number, after a type prefix of varying length.
TEMPORARY = re.compile(rb"Var[0-9]+" + _END)
TEMPORARY_PREFIX = re.compile(rb"(?<![A-Za-z0-9_])(?:p{1,3}|p{0,3}(?:a[bcilu]|[bcdfilsu]))\Z")


def has_generated_name(data: bytes) -> bool:
    if any(literal in data and pattern.search(data) for literal, pattern in NAME_RULES):
        return True
    return b"Var" in data and any(
        TEMPORARY_PREFIX.search(data, max(0, found.start() - 8), found.start())
        for found in TEMPORARY.finditer(data)
    )


CompressedStream = gzip.GzipFile | lzma.LZMAFile | bz2.BZ2File


class CannotCheck(Exception):
    """The answer is unknown, which is never a pass."""


class Repository:
    def __init__(self, start: str) -> None:
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"}
        }
        self.root = Path(start)
        self.root = Path(os.fsdecode(self.git("rev-parse", "--show-toplevel").rstrip(b"\n")))

    def git(self, *args: str, stdin: bytes = b"") -> bytes:
        done = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(self.root), *args],
            input=stdin,
            capture_output=True,
            env=self.env,
        )
        if done.returncode != 0:
            reason = done.stderr.decode(errors="replace").strip().splitlines()
            raise CannotCheck(f"git {args[0]} failed: {reason[0] if reason else done.returncode}")
        return done.stdout

    def blobs(self, oids: list[str]) -> Iterator[bytes]:
        """The content of each object, one at a time."""
        process = subprocess.Popen(
            ["git", "--no-replace-objects", "-C", str(self.root), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env=self.env,
        )
        assert process.stdin and process.stdout
        with process:
            for oid in oids:
                process.stdin.write(oid.encode() + b"\n")
                process.stdin.flush()
                header = process.stdout.readline().split()
                if len(header) != 3:
                    raise CannotCheck(f"object {oid[:12]} cannot be read")
                size = int(header[2])
                data = process.stdout.read(size + 1)
                if len(data) != size + 1:
                    raise CannotCheck(f"object {oid[:12]} was cut short")
                yield data[:size]

    def index(self) -> list[tuple[str, str]]:
        """(path, blob) of every tracked file. Submodules hold no content here."""
        found = []
        for entry in self.git("ls-files", "-s", "-z").split(b"\0"):
            if not entry:
                continue
            meta, path = entry.split(b"\t", 1)
            mode, oid, _stage = meta.decode().split()
            if mode != "160000":
                found.append((os.fsdecode(path), oid))
        return found

    def untracked(self) -> list[str]:
        out = self.git("ls-files", "--others", "--exclude-standard", "-z")
        return [os.fsdecode(path) for path in out.split(b"\0") if path]

    def working_copy(self, path: str) -> bytes | None:
        """What `git add` would store, or None where there is no file to store."""
        target = self.root / path
        try:
            mode = target.lstat().st_mode
            if stat.S_ISLNK(mode):
                return os.fsencode(os.readlink(target))
            if stat.S_ISREG(mode):
                return target.read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            return None
        except OSError as error:
            raise CannotCheck(f"{printable(path)} cannot be read: {error.strerror}") from None
        return None

    def require_whole_history(self) -> None:
        if self.git("rev-parse", "--is-shallow-repository").strip() != b"false":
            raise CannotCheck("this clone is shallow: fetch the whole history (fetch-depth: 0)")

    def commit_id(self, revision: str) -> str:
        if not revision or revision.startswith(("-", ".")) or revision.endswith("."):
            raise CannotCheck(f"not a revision: {revision!r}")
        try:
            out = self.git("rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}")
        except CannotCheck:
            raise CannotCheck(f"revision does not resolve: {revision!r}") from None
        return out.decode().strip()

    def range_commits(self, revisions: str) -> list[list[str]]:
        ends = revisions.split("..")
        if len(ends) != 2:
            raise CannotCheck(f"a range is written BASE..HEAD, not {revisions!r}")
        base, head = (self.commit_id(end) for end in ends)
        return self.commits(f"{base}..{head}")

    def history_commits(self) -> list[list[str]]:
        head = ["HEAD"]
        try:
            self.commit_id("HEAD")
        except CannotCheck:
            head = []  # a repository with no commit yet, or an orphan branch
        return self.commits("--branches", "--remotes", "--tags", *head)

    def commits(self, *selection: str) -> list[list[str]]:
        """One [commit, *parents] per commit selected."""
        out = self.git("rev-list", "--parents", *selection, "--")
        return [line.split() for line in out.decode().splitlines()]

    def added_blobs(self, commits: list[list[str]]) -> Iterator[tuple[str, str, str]]:
        """(commit, path, blob) for every blob a commit adds or changes.

        A merge adds only what differs from all of its parents: a conflict resolution or a file
        slipped into it. What it takes from a parent is that parent's, which is either in the
        selection itself or already published by the base.
        """
        single = "".join(f"{c[0]}\n" for c in commits if len(c) <= 2)
        out = self.git(
            "diff-tree", "--stdin", "-r", "--root", "--no-renames", "-z", stdin=single.encode()
        )
        for commit, path, oid in parse_raw(out):
            yield commit, path, oid
        for merge, *parents in (c for c in commits if len(c) > 2):
            sides = [
                {
                    (path, oid)
                    for _, path, oid in parse_raw(
                        self.git("diff-tree", "-r", "--no-renames", "-z", parent, merge)
                    )
                }
                for parent in parents
            ]
            for path, oid in sorted(set.intersection(*sides)):
                yield merge, path, oid


def parse_raw(out: bytes) -> Iterator[tuple[str, str, str]]:
    """`diff-tree -z` output: an optional commit id, then pairs of metadata and path."""
    tokens = iter(out.split(b"\0"))
    commit = ""
    for token in tokens:
        if token.startswith(b":"):
            fields = token.decode().split()
            mode, oid = fields[1], fields[3]
            path = os.fsdecode(next(tokens))
            # A deletion has mode 000000, a submodule 160000: neither adds a blob.
            if mode not in {"000000", "160000"}:
                yield commit, path, oid
        elif token:
            commit = token.decode().strip()


def path_rules(path: str, recordings_allowed: bool) -> Iterator[str]:
    pure = PurePosixPath(path.lower())
    if pure.suffix in GAME_SUFFIXES:
        yield "game-file"
    if pure.suffix in PROJECT_SUFFIXES or any(part.endswith(".rep") for part in pure.parts[:-1]):
        yield "decompiler-project"
    if pure.suffix in RECORDING_SUFFIXES and not recordings_allowed:
        yield "recording"


def content_rules(data: bytes) -> Iterator[str]:
    if data.startswith(EXECUTABLE_MAGIC) or (data.startswith(b"MZ") and b"\0" in data[:64]):
        yield "executable"
    # Dropping NULs makes UTF-16 text readable, with or without a byte order mark.
    if has_generated_name(data) or (b"\0" in data and has_generated_name(data.replace(b"\0", b""))):
        yield "decompiler-name"


class Inspection:
    """One file and, if it is an archive, everything inside it."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.recordings_allowed = path.startswith(RECORDINGS_HOME)
        self.unpacked = 0

    def findings(self, data: bytes) -> Iterator[tuple[str, str]]:
        """(shown path, rule)."""
        yield from self._member(self.path, self.path, data, 0)

    def _member(self, shown: str, name: str, data: bytes, depth: int) -> Iterator[tuple[str, str]]:
        for rule in (*path_rules(name, self.recordings_allowed), *content_rules(data)):
            yield shown, rule
        try:
            yield from self._unpack(shown, name, data, depth)
        except CannotCheck:
            raise
        except Exception:
            # Truncated, encrypted, unknown method, too deep, too large: not cleared.
            yield shown, "unreadable-archive"

    def _unpack(self, shown: str, name: str, data: bytes, depth: int) -> Iterator[tuple[str, str]]:
        suffix = PurePosixPath(name.lower()).suffix
        if data.startswith(UNSUPPORTED_MAGIC) or suffix in UNSUPPORTED_SUFFIXES:
            yield shown, "unreadable-archive"
            return

        source = io.BytesIO(data)
        compressed: CompressedStream | None = None
        if data.startswith(b"\x1f\x8b"):
            compressed = gzip.GzipFile(fileobj=source)
        elif data.startswith(b"\xfd7zXZ\x00"):
            compressed = lzma.LZMAFile(source)  # noqa: SIM115 - closed by the `with` below
        elif data.startswith(b"BZh") and data[4:10] == b"1AY&SY":
            compressed = bz2.BZ2File(source)

        is_zip = data.startswith(ZIP_MAGIC) or suffix == ".zip"
        if not is_zip and compressed is None:
            is_zip = zipfile.is_zipfile(io.BytesIO(data))  # a zip behind other bytes
        is_tar = data[257:262] == b"ustar" or suffix == ".tar"
        if not (compressed or is_zip or is_tar):
            return
        if depth >= MAX_DEPTH:
            raise ValueError("too deep")

        if compressed:
            with compressed:
                inner = self._read(compressed)
            if inner[257:262] == b"ustar":
                yield from self._tar(shown, inner, depth)
                return
            pure = PurePosixPath(name)
            stem = pure.stem if pure.suffix.lower() in {".gz", ".xz", ".bz2"} else pure.name
            yield from self._member(f"{shown}!{stem}", stem, inner, depth + 1)
        elif is_tar:
            yield from self._tar(shown, data, depth)
        else:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    with archive.open(info) as stream:
                        inner = self._read(stream)
                    member = info.filename
                    yield from self._member(f"{shown}!{member}", member, inner, depth + 1)

    def _tar(self, shown: str, data: bytes, depth: int) -> Iterator[tuple[str, str]]:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            for info in archive:
                if not info.isfile():
                    continue
                stream = archive.extractfile(info)
                assert stream is not None
                inner = self._read(stream)
                yield from self._member(f"{shown}!{info.name}", info.name, inner, depth + 1)

    def _read(self, stream: IO[bytes] | CompressedStream) -> bytes:
        left = MAX_UNPACKED_BYTES - self.unpacked
        data = stream.read(left + 1)
        if len(data) > left:
            raise ValueError("too large")
        self.unpacked += len(data)
        return data


def blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def printable(path: str) -> str:
    """A path on one line, whatever bytes its name holds."""
    return "".join(c if c.isprintable() else repr(c)[1:-1] for c in path)


def examine(repo: Repository, ranges: list[str], worktree: bool, history: bool) -> int:
    # Resolve everything asked for before reading anything, so a bad argument fails at once.
    selections: list[list[list[str]]] = []
    if ranges or history:
        repo.require_whole_history()
        selections = [repo.range_commits(revisions) for revisions in ranges]
        if history:
            selections.append(repo.history_commits())

    refused: dict[tuple[str, str], str] = {}

    def inspect(path: str, data: bytes, where: str) -> None:
        for shown, rule in Inspection(path).findings(data):
            refused.setdefault((shown, rule), where)

    # (path, blob) -> where it was first met.
    stored: dict[tuple[str, str], str] = {}
    tracked = repo.index()
    for path, oid in tracked:
        stored.setdefault((path, oid), "tracked")
    for commits in selections:
        for commit, path, oid in repo.added_blobs(commits):
            stored.setdefault((path, oid), f"commit {commit[:12]}")
    for ((path, _), where), data in zip(
        stored.items(), repo.blobs([oid for _, oid in stored]), strict=True
    ):
        inspect(path, data, where)

    copies = 0
    if worktree:
        for path in sorted({path for path, _ in tracked} | set(repo.untracked())):
            copy = repo.working_copy(path)
            if copy is None:
                continue
            copies += 1
            # Already read if it is, byte for byte, a blob stored under this path.
            if (path, blob_id(copy)) not in stored:
                inspect(path, copy, "working tree")

    read = f"{len(stored)} stored blob(s)"
    if selections:
        read += f" including {sum(map(len, selections))} commit(s)"
    if worktree:
        read += f", {copies} working file(s)"

    if not refused:
        print(f"engine boundary: clean, {read}")
        return 0
    for (shown, rule), where in sorted(refused.items()):
        print(f"{printable(shown)}: {rule} ({where})", file=sys.stderr)
    print(
        f"engine boundary: {len(refused)} refusal(s), {read}. This repository is public: see"
        " specs/010-exact-simulation-engine/spec.md, FR-003 and FR-004.",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo", default=".", help="a folder of the repository to check")
    parser.add_argument("--range", action="append", default=[], metavar="BASE..HEAD")
    parser.add_argument("--worktree", action="store_true")
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args(argv)
    try:
        return examine(Repository(args.repo), args.range, args.worktree, args.history)
    except CannotCheck as error:
        print(f"engine boundary: cannot check: {error}", file=sys.stderr)
    except Exception as error:
        # The type only: a message could quote the content being read.
        print(f"engine boundary: cannot check: {type(error).__name__}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
