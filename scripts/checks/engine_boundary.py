"""Refuse what may never enter this public repository (feature 010: FR-003, FR-004, SC-007).

Rules, each reported as `path: rule`, never with the content that broke it:

- `game-file`: a file of the game, by its extension, the data file among them; and the drop-site
  list, by its name (`dropsites.json`, in any folder and any case) or, under any other name, by
  its content (a JSON document that is an object with an array under `drop_site_list`, however
  the key is escaped or repeated); an object nested too deeply to parse, which holds that key or
  a `\\u00` escape, is refused too;
- `decompiler-project`: a project or database of a decompiler, by its extension or `.rep` folder;
- `executable`: a program or library, by its leading bytes, whatever its name;
- `decompiler-name`: a name a decompiler generates, for a routine, a location or a variable;
- `recording`: a recorded game outside `tests/fixtures/replays/`;
- `unreadable-archive`: an archive that cannot be opened here, so cannot be cleared.

Zip, tar, gzip, bzip2 and xz archives are opened, nested ones too, and every rule applies to the
files they hold. Names are read for every tar member and its link target, every zip entry, and the
name a gzip header records. Bytes of a tar or compressed stream that are left unread, other than
zero padding, and data under an entry that is not a regular file, make it `unreadable-archive`.

`decompiler-name` applies to content, file paths and archive member names; in a shown path the name
is replaced by `<generated-name>`. The list of names is finite. `<addr>` is 6 to 16 hex digits, a
digit among them:

- Ghidra: `FUN_`, `LAB_`, `DAT_`, `PTR_`, `UNK_`, `SUB_`, `EXT_`, `switchD_` before `<addr>`;
  `r0x<addr>`; string labels `s_<text>_<addr>` (8 digits or more); `caseD_<hex>`;
  temporaries `<type>Var<n>` and stack slots `<type>Stack_<hex>`, the type being one letter after
  up to four `p` or `a`; `local_<hex>` with a digit, `local_res<hex>`; `param_<n>`;
  `stack0x<8 hex>`; `unaff_`, `extraout_`, `in_stack_`, `in_register_`; registers `in_<reg>`
  (below); `undefined<1 to 8>`; `CONCAT`, `SEXT`, `ZEXT` before two digits or more; `SUB<nn>(`,
  `CARRY<n>(`, `SCARRY<n>(`, `SBORROW<n>(`.
- IDA: `sub_`, `j_sub_`, `loc_`, `locret_`, `off_`, `byte_`, `word_`, `dword_`, `qword_`,
  `unk_`, `stru_`, `asc_`, `algn_`, `jpt_`, `def_` before `<addr>`; `nullsub_<n>`.
- Binary Ninja: `sub_<addr>`, `data_<addr>`.
- radare2 and rizin: `fcn.<addr>`, `loc.<addr>`, `var_<hex>h`, `arg_<hex>h`.

The registers `<reg>` of `in_<reg>` are these and no others. x86: `AX` to `DX`, `SI`, `DI`, `BP`,
`SP`, alone or after `R` or `E`; `AL` to `DL`, `AH` to `DH`; `R8` to `R15`, with `D`, `W` or `B`;
`XMM<n>`, `YMM<n>`, `ZMM<n>`, `MM0` to `MM7`; `CS`, `DS`, `ES`, `SS`, `FS`, `GS`, `FS_OFFSET`,
`GS_OFFSET`; `CF`, `ZF`, `SF`, `OF`, `PF`, `NG`, `ZR`, `CY`, `OV`. arm64: `x`, `w`, `d`, `s`,
`q`, `v`, `h`, `b` numbered 0 to 31; `sp`, `xzr`, `wzr`, `tpidr_el0`, `tpidrro_el0`, `fpcr`,
`fpsr`, `nzcv`.

Spellings let through on purpose, because ordinary code writes them: `param_<n>`, split or not, as
a bound SQL parameter (after `:`, within `%(` and `)s`, as a quoted mapping key, escaped as in
JSON or not, or a quoted subscript); 6 or 8 digits starting with 19 or 20, read as a date, after
`s_` or an IDA or Binary Ninja prefix; the registers `in_s3`, `in_v1`, `in_v2`, `in_h1` to
`in_h3` and `in_q1` to `in_q4`.

The tracked files (the index) are always read. Each option adds to them:

- `--range BASE..HEAD`: every blob added by a commit of the range, merge commits included, since a
  file added then removed in one pull request stays public. Repeatable.
- `--worktree`: the working tree (modified, and untracked files git does not ignore).
- `--history`: every blob added by any commit of any branch, remote branch, tag or HEAD.

Exit: 0 clean, 1 something refused, 2 the check could not be made (not a repository, a range that
does not resolve, a shallow clone asked about commits, an object or file that cannot be read). A
caller must treat 2 as a refusal.

What it cannot see:

- a value of the data file or of the drop-site list typed as a number, in code, JSON or prose;
- a copy of the drop-site list that no longer parses as one JSON document (cut short, commented,
  pasted into prose or code, followed by other bytes, saved in an encoding other than UTF-8,
  16 or 32), or whose top-level key was renamed or moved, unless its name still gives it away;
- a paraphrase or a transcription of a routine that keeps none of the names the list above
  matches (`local_a`, or IDA's `v1` and `a1`, for instance), and a disassembly listing with none;
- what a zip holds beyond what its directory lists, and a tar without the `ustar` mark whose
  first header is damaged;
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
import hashlib
import io
import json
import lzma
import os
import re
import stat
import subprocess
import sys
import tarfile
import zipfile
import zlib
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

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
# The second data file of the game: its name, and the one key of the object it holds.
DROP_SITE_LIST_NAME = "dropsites.json"
DROP_SITE_LIST_KEY = "drop_site_list"
# An object, after any byte order mark and the four blanks JSON allows (NULs already dropped).
OBJECT_START = re.compile(rb"(?:\xef\xbb\xbf|\xff\xfe|\xfe\xff)?[ \t\r\n]*\{")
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
GZIP_MAGIC = b"\x1f\x8b"
XZ_MAGIC = b"\xfd7zXZ\x00"
COMPRESSED_MAGIC = (GZIP_MAGIC, XZ_MAGIC, b"BZh")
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

# Names a decompiler generates; the module docstring lists them. Each pattern starts with a literal,
# which `re` scans for quickly, and looks behind it afterwards: one alternation over every blob took
# most of a minute.
_ADDRESS = rb"(?=[a-fA-F]*[0-9])[0-9a-fA-F]{6,16}(?![A-Za-z0-9])"
_END = rb"(?![A-Za-z0-9_])"
_NOT_IN_A_WORD = rb"[A-Za-z0-9_]"


def _named(literal: bytes, tail: bytes, before: bytes = _NOT_IN_A_WORD) -> tuple[bytes, bytes]:
    """`literal` then `tail`, where no character of `before` precedes the literal."""
    escaped = re.escape(literal)
    return literal, escaped + rb"(?<!" + before + escaped + rb")" + tail


_X86_REGISTERS = (
    rb"(?:[RE]?(?:AX|BX|CX|DX|SI|DI|BP|SP)|[ABCD][LH]|R(?:[89]|1[0-5])[DWB]?"
    rb"|[XYZ]MM[0-9]+(?:_[A-Za-z0-9]+)?|MM[0-7]|[FG]S_OFFSET|[CDESFG]S|[CSZOP]F|NG|ZR|CY|OV)"
)
_ARM64_REGISTERS = (
    rb"(?!(?:s3|v[12]|h[1-3]|q[1-4])(?![0-9]))"
    rb"(?:[xwdsqvhb](?:[12]?[0-9]|3[01])(?:_[0-9]+)?|sp|xzr|wzr|tpidr(?:ro)?_el0|fpcr|fpsr|nzcv)"
)

NAME_RULES = tuple(
    (literal, re.compile(pattern))
    for literal, pattern in (
        (b"r0x", rb"r0x" + _ADDRESS),
        (b"stack0x", rb"stack0x[0-9a-f]{8}"),
        _named(b"fcn.", _ADDRESS),
        _named(b"loc.", _ADDRESS),
        _named(b"local_", rb"(?:res[0-9a-f]+|[0-9a-f]*[0-9][0-9a-f]*)(?:_[0-9]+)*" + _END),
        _named(b"undefined", rb"[1-8]" + _END),
        _named(b"caseD_", rb"[0-9a-f]+" + _END),
        _named(b"nullsub_", rb"[0-9]+" + _END, rb"[A-Za-z0-9]"),
        *(_named(p, rb"(?:[a-z]{2}_)?[0-9a-f]+h" + _END) for p in (b"var_", b"arg_")),
        *(_named(p, rb"[A-Za-z0-9]+") for p in (b"unaff_", b"extraout_", b"in_stack_")),
        _named(b"in_register_", rb"[0-9a-f]+"),
        _named(b"in_", _X86_REGISTERS + _END),
        _named(b"in_", _ARM64_REGISTERS + _END),
        *(_named(p, rb"[0-9]{2,}" + _END) for p in (b"CONCAT", b"SEXT", b"ZEXT")),
        _named(b"SUB", rb"[0-9]{2,}\("),
        *(_named(p, rb"[0-9]+\(") for p in (b"CARRY", b"SCARRY", b"SBORROW")),
    )
)

# `<type>Var<n>` and `<type>Stack_<hex>`: the prefix varies, so it is read backwards.
TYPED_RULES = (
    (b"Var", re.compile(rb"Var[0-9]+" + _END)),
    (b"Stack_", re.compile(rb"Stack_[0-9a-f]+" + _END)),
)
TYPE_PREFIX = re.compile(rb"(?<![A-Za-z0-9_])[pa]{0,4}[A-Za-z]\Z")

# `<prefix>_<address>`: one scan for the address, then the prefix read backwards.
ADDRESS_TAIL = re.compile(rb"_" + _ADDRESS)
ADDRESS_PREFIX = re.compile(
    # An underscore may come before these: thunks and prefixed globals.
    rb"(?<![A-Za-z0-9])(?:FUN|LAB|DAT|PTR|UNK|SUB|EXT|switchD)\Z"
    rb"|(?<!" + _NOT_IN_A_WORD + rb")(?:j_)?"
    rb"(?:sub|loc|locret|off|byte|word|dword|qword|unk|stru|asc|algn|jpt|def|data)\Z"
)
STRING_PREFIX = re.compile(rb"(?<![A-Za-z0-9])s_[^\s\"'`/\\]{0,80}\Z")
DATE = re.compile(rb"_(?:19|20)[0-9]{4}(?:[0-9]{2})?\Z")

PARAMETER = re.compile(rb"param_(?<![A-Za-z0-9_]param_)[0-9]+(?:_[0-9]+)*" + _END)
MAPPING_COLON = re.compile(rb"\s*:")


def _is_bound_parameter(data: bytes, start: int, end: int) -> bool:
    """SQLAlchemy names its binds as Ghidra names parameters; these spellings are only SQL's."""
    before, after = data[max(0, start - 2) : start], data[end : end + 1]
    if before.endswith(b":") or (before == b"%(" and data[end : end + 2] == b")s"):
        return True
    if before == b'\\"' and data[end : end + 2] == before:  # a key in escaped JSON
        return MAPPING_COLON.match(data, end + 2) is not None
    if before[-1:] not in (b"'", b'"') or after != before[-1:]:
        return False
    subscript = before[:1] == b"[" and data[end + 1 : end + 2] == b"]"
    return subscript or MAPPING_COLON.match(data, end + 1) is not None


def generated_names(data: bytes) -> Iterator[tuple[int, int]]:
    """(start, end) of every name a decompiler generates."""
    for literal, pattern in NAME_RULES:
        if literal in data:
            yield from (found.span() for found in pattern.finditer(data))
    for literal, pattern in TYPED_RULES:
        if literal in data:
            for found in pattern.finditer(data):
                prefix = TYPE_PREFIX.search(data, max(0, found.start() - 8), found.start())
                if prefix:
                    yield prefix.start(), found.end()
    if b"param_" in data:
        for found in PARAMETER.finditer(data):
            # SQL writes the split form too: an expanded `IN` numbers its binds a second time.
            if not _is_bound_parameter(data, *found.span()):
                yield found.span()
    for found in ADDRESS_TAIL.finditer(data):
        at, end = found.span()
        date = DATE.match(found[0])
        prefix = ADDRESS_PREFIX.search(data, max(0, at - 12), at)
        # IDA and Binary Ninja prefixes are lowercase; Ghidra's are not.
        if prefix and not (date and prefix[0].islower()):
            yield prefix.start(), end
        elif not date and end - at > 8:
            label = STRING_PREFIX.search(data, max(0, at - 84), at)
            if label:
                yield label.start(), end


def has_generated_name(data: bytes) -> bool:
    return next(generated_names(data), None) is not None


def masked(path: str) -> str:
    """A path without the generated names in it: a refusal must not print what it refuses."""
    raw = os.fsencode(path)
    kept, done = [], 0
    for start, end in sorted(generated_names(raw)):
        if start >= done:
            kept += [raw[done:start], b"<generated-name>"]
        done = max(done, end)
    return os.fsdecode(b"".join([*kept, raw[done:]]))


def decompressor(
    kind: bytes,
) -> lzma.LZMADecompressor | bz2.BZ2Decompressor | zlib._Decompress:
    if kind == GZIP_MAGIC:
        return zlib.decompressobj(wbits=31)
    if kind == XZ_MAGIC:
        return lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    return bz2.BZ2Decompressor()


def gzip_name(data: bytes) -> str:
    """The original name a gzip header records, or nothing."""
    flags, start = data[3], 10
    if not flags & 0x08:
        return ""
    if flags & 0x04:  # an extra field comes first
        start += 2 + int.from_bytes(data[10:12], "little")
    return data[start : data.index(b"\0", start)].decode("latin-1")


def is_tar_header(data: bytes) -> bool:
    """Whether a tar starts here, the old format without the `ustar` mark included."""
    try:
        tarfile.TarInfo.frombuf(data[:512], "utf-8", "surrogateescape")
    except tarfile.TarError:
        return data[257:262] == b"ustar"
    return True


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
            raise CannotCheck(
                f"{printable(masked(path))} cannot be read: {error.strerror}"
            ) from None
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
    # A zip written on Windows may separate folders with backslashes.
    if pure.suffix in GAME_SUFFIXES or pure.name.split("\\")[-1] == DROP_SITE_LIST_NAME:
        yield "game-file"
    if pure.suffix in PROJECT_SUFFIXES or any(part.endswith(".rep") for part in pure.parts[:-1]):
        yield "decompiler-project"
    if pure.suffix in RECORDING_SUFFIXES and not recordings_allowed:
        yield "recording"


def is_drop_site_list(data: bytes) -> bool:
    """Parsed, not searched for: prose and code that mention the key are not a copy."""
    # Dropping NULs reads UTF-16 and UTF-32 here; `json.loads` then reads the encoding itself.
    flat = data.replace(b"\0", b"")
    # Only an object can be the list, and its key is either plain or has a `\u00xx` in it.
    if not OBJECT_START.match(flat):
        return False
    if DROP_SITE_LIST_KEY.encode() not in flat and b"\\u00" not in flat:
        return False

    found = object()

    def holds_the_list(pairs: list[tuple[str, object]]) -> object:
        # Every pair, not the last of each key. Each object becomes a marker, never a list.
        listed = any(k == DROP_SITE_LIST_KEY and isinstance(v, list) for k, v in pairs)
        return found if listed else None

    try:
        # Numbers stay text: converting a very long one raises.
        document = json.loads(
            data, object_pairs_hook=holds_the_list, parse_int=str, parse_float=str
        )
    except ValueError:
        return False
    except RecursionError:
        return True  # an object that may be the list and cannot be read: not cleared
    return document is found


def content_rules(data: bytes) -> Iterator[str]:
    if data.startswith(EXECUTABLE_MAGIC) or (data.startswith(b"MZ") and b"\0" in data[:64]):
        yield "executable"
    if is_drop_site_list(data):
        yield "game-file"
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
        for rule in content_rules(data):
            yield shown, rule
        yield from self._named(shown, name)
        try:
            yield from self._unpack(shown, name, data, depth)
        except CannotCheck:
            raise
        except Exception:
            # Truncated, encrypted, unknown method, too deep, too large: not cleared.
            yield shown, "unreadable-archive"

    def _named(self, shown: str, name: str) -> Iterator[tuple[str, str]]:
        """The rules a name breaks by itself."""
        for rule in path_rules(name, self.recordings_allowed):
            yield shown, rule
        if has_generated_name(os.fsencode(name)):
            yield shown, "decompiler-name"

    def _unpack(self, shown: str, name: str, data: bytes, depth: int) -> Iterator[tuple[str, str]]:
        suffix = PurePosixPath(name.lower()).suffix
        if data.startswith(UNSUPPORTED_MAGIC) or suffix in UNSUPPORTED_SUFFIXES:
            yield shown, "unreadable-archive"
            return

        kind = next((magic for magic in COMPRESSED_MAGIC if data.startswith(magic)), None)
        if kind == b"BZh" and data[4:10] != b"1AY&SY":
            kind = None

        is_zip = data.startswith(ZIP_MAGIC) or suffix == ".zip"
        if not is_zip and kind is None:
            is_zip = zipfile.is_zipfile(io.BytesIO(data))  # a zip behind other bytes
        is_tar = suffix == ".tar" or is_tar_header(data)
        if not (kind or is_zip or is_tar):
            return
        if depth >= MAX_DEPTH:
            raise ValueError("too deep")

        if kind:
            yield from self._compressed(shown, name, data, kind, depth)
        elif is_tar:
            yield from self._tar(shown, data, depth)
        else:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for info in archive.infolist():
                    member = info.filename
                    if info.is_dir():
                        yield from self._named(f"{shown}!{member}", member)
                        if info.file_size:
                            yield f"{shown}!{member}", "unreadable-archive"
                        continue
                    with archive.open(info) as stream:
                        inner = stream.read(self._left() + 1)
                    self._count(inner)
                    yield from self._member(f"{shown}!{member}", member, inner, depth + 1)

    def _compressed(
        self, shown: str, name: str, data: bytes, kind: bytes, depth: int
    ) -> Iterator[tuple[str, str]]:
        """A gzip, xz or bzip2 file: one stream or several end to end, then zero padding."""
        chunks: list[bytes] = []
        recorded: list[str] = []
        rest = data
        while rest.startswith(kind):
            stream = decompressor(kind)
            chunk = stream.decompress(rest, self._left() + 1)
            self._count(chunk)
            if not stream.eof:
                raise ValueError("cut short")
            chunks.append(chunk)
            if kind == GZIP_MAGIC:
                recorded.append(gzip_name(rest))
            rest = stream.unused_data
        if rest.strip(b"\0"):
            yield shown, "unreadable-archive"

        inner = b"".join(chunks)
        pure = PurePosixPath(name)
        stem = pure.stem if pure.suffix.lower() in {".gz", ".xz", ".bz2"} else pure.name
        # The name a gzip header keeps is what `gunzip -N` restores.
        for member in filter(None, recorded):
            yield from self._named(f"{shown}!{member}", member)
        if is_tar_header(inner):
            yield from self._tar(shown, inner, depth)
        else:
            yield from self._member(f"{shown}!{stem}", stem, inner, depth + 1)

    def _tar(self, shown: str, data: bytes, depth: int) -> Iterator[tuple[str, str]]:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            for info in archive:
                member = f"{shown}!{info.name}"
                if info.linkname:
                    yield from self._named(member, info.linkname)
                if not info.isfile():
                    yield from self._named(member, info.name)
                    if info.size:
                        yield member, "unreadable-archive"
                    continue
                stream = archive.extractfile(info)
                assert stream is not None
                inner = stream.read(self._left() + 1)
                self._count(inner)
                yield from self._member(member, info.name, inner, depth + 1)
            # `tarfile` stops without a word at a damaged header or at the first end marker.
            if data[archive.offset :].strip(b"\0"):
                yield shown, "unreadable-archive"

    def _left(self) -> int:
        return MAX_UNPACKED_BYTES - self.unpacked

    def _count(self, unpacked: bytes) -> None:
        if len(unpacked) > self._left():
            raise ValueError("too large")
        self.unpacked += len(unpacked)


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
        print(f"{printable(masked(shown))}: {rule} ({where})", file=sys.stderr)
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
