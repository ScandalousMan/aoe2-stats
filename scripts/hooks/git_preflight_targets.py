"""Which repositories a Bash command will commit in or push from, for `git-preflight.sh` (T735).

Two other modes serve the engine boundary check, which over-checks where the parsing above must
not guess: `--boundary` (see `boundary`) and `--words` (see `words`).

Reads the PreToolUse payload on stdin and prints one line per `git commit` or `git push` the command
carries: `<kind>\t<bypass>\t<directory>`, where kind is `commit` or `push`, bypass is `1` when that
invocation carries the escape hatch, and directory is where git will run.

The directory starts at the payload's `cwd` — the shell the command runs in, which is a worktree
when the session is in one — and follows every `cd`/`pushd` before the invocation and every
`git -C`. The hook used to `cd` to the project directory instead, which from a
`.claude/worktrees/<name>` session is the main checkout: on 2026-10-17 it refused every commit of a
branch level with `origin/main` because the main checkout was on another branch one commit behind.

The escape hatch is an environment assignment the shell would give the git process itself — a
`NO_GIT_PREFLIGHT=1` prefix on the same simple command, or an earlier `export NO_GIT_PREFLIGHT=1`.
The hook runs before the command, so an inline assignment never reaches its own environment; it has
to be read from the command text. A prefix on some other command (`NO_GIT_PREFLIGHT=1 true && git
commit`) does not reach git under the shell either, and does not bypass here.

Safe error direction: over-check. Detection is the hook's original regex, applied per simple
command, plus a direct read of git's own options, so a commit hidden where this parser cannot see
git (`bash -c "git commit"`, a commit message quoting `git push`) is still checked, in the
directory the parser had reached. A command `shlex` cannot split (an unquoted heredoc holding an
apostrophe) is checked as one piece in the payload's `cwd`, after a leading `cd <dir> &&` only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
import unicodedata
from dataclasses import dataclass

# The hook's original detector, unchanged: a `git` word, any leading options, then the subcommand.
# Kept for what the parser cannot see; `_git_invocation` adds what this one misses.
_DETECT = {
    kind: re.compile(rf"(^|[;&|]|\s)git\s+(-[^ ]+\s+)*{kind}(\s|$)") for kind in ("commit", "push")
}
_SEPARATORS = {"&&", "||", ";", "|", "&", "\n", ";;", "|&"}
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_BYPASS = "NO_GIT_PREFLIGHT=1"
# git's global options that consume the next word.
_GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
# How many paths `_reachable` may try before the search counts as not completed.
_MAX_LOOKUPS = 100_000
# The line `boundary` adds when the search was not completed: not a directory, so no root is one.
_INCOMPLETE = "!"


@dataclass(frozen=True)
class Target:
    kind: str
    bypass: bool
    directory: str

    def line(self) -> str:
        return f"{self.kind}\t{int(self.bypass)}\t{self.directory}"


def _resolve(base: str, path: str) -> str:
    path = os.path.expanduser(os.path.expandvars(path))
    return os.path.normpath(os.path.join(base, path))


def _segments(command: str) -> list[list[str]]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()<>\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    segments: list[list[str]] = [[]]
    for token in lexer:
        if token in _SEPARATORS or token in {"(", ")"}:
            segments.append([])
        else:
            segments[-1].append(token)
    return [s for s in segments if s]


def _git_invocation(words: list[str], cwd: str) -> tuple[str, str] | None:
    """The subcommand and directory of a direct `git ... commit|push`, or None if not one."""
    if not words or words[0] != "git":
        return None
    directory = cwd
    i = 1
    while i < len(words) and words[i].startswith("-"):
        option = words[i]
        if option == "-C" and i + 1 < len(words):
            directory = _resolve(directory, words[i + 1])
        if option in _GIT_OPTS_WITH_VALUE:
            i += 2
        else:
            i += 1
    if i < len(words) and words[i] in {"commit", "push"}:
        return words[i], directory
    return None


def targets(command: str, cwd: str) -> list[Target]:
    try:
        segments = _segments(command)
    except ValueError:
        return _fallback(command, cwd)

    found: list[Target] = []
    exported = False
    for tokens in segments:
        assignments = []
        while tokens and _ASSIGNMENT.match(tokens[0]):
            assignments.append(tokens[0])
            tokens = tokens[1:]
        if not tokens:
            continue
        head = tokens[0]
        if head in {"cd", "pushd"}:
            args = [t for t in tokens[1:] if not t.startswith("-")]
            if not args:
                cwd = os.path.expanduser("~")
            elif args[0] != "-":
                cwd = _resolve(cwd, args[0])
            continue
        if head == "export" and _BYPASS in tokens[1:]:
            exported = True
            continue
        text = " ".join(tokens)
        kinds = [kind for kind, pattern in _DETECT.items() if pattern.search(text)]
        directory = cwd
        direct = _git_invocation(tokens, cwd)
        if direct:
            # The regex alone misses `git -C <dir> commit` and `git -c k=v push`: an option's value
            # is not itself an option, so the old hook let both through unchecked.
            kind, directory = direct
            if kind not in kinds:
                kinds.append(kind)
        bypass = exported or _BYPASS in assignments
        found.extend(Target(kind, bypass, directory) for kind in kinds)
    return found


def _fallback(command: str, cwd: str) -> list[Target]:
    leading_cd = re.match(r"\s*cd\s+(\S+)\s*(&&|;|\n)", command)
    if leading_cd:
        cwd = _resolve(cwd, leading_cd.group(1).strip("'\""))
    bypass = re.match(rf"\s*{_BYPASS}\s", command) is not None
    return [
        Target(kind, bypass, cwd) for kind, pattern in _DETECT.items() if pattern.search(command)
    ]


def _split(command: str) -> list[str]:
    """The whole text as words, whatever the shell syntax around them."""
    return [word for word in re.split(r"""[\s;&|()<>'"`=]+""", command) if word]


def words(command: str) -> list[str]:
    """Every word of the command that could name what a push publishes (010 T1006).

    The whole text is split, not the parsed refspecs, so that a push inside `bash -c` or behind a
    command `shlex` cannot split still names its branch. A refspec counts by its source side; one
    with no source (`:`) or a pattern (`refs/heads/*`) counts as `--all`. The hook keeps the words
    that resolve to a commit, so a stray word only widens the check.
    """
    found = set()
    for word in _split(command):
        refspec = word.lstrip("+")
        source = refspec.split(":", 1)[0]
        if refspec.startswith(":") or ("*" in word and (":" in word or "refs/" in word)):
            found.add("--all")
        elif source:
            found.add(source)
    return sorted(found)


def _fold(name: str) -> str:
    """A name as a file system that ignores case and composition compares it."""
    return unicodedata.normalize("NFC", name).casefold()


def _reachable(seeds: set[str], words: set[str]) -> tuple[set[str], bool]:
    """Every directory the words name from the seeds, then from each one so found, until no more.

    Also whether the search was completed: it stops after `_MAX_LOOKUPS` paths, and what it has not
    tried then is unknown. A word is tried from a directory only if that directory holds its first
    part, so a long message costs little more than a short one.
    """
    found = set(seeds)
    absolute: set[str] = set()
    relative: dict[str, set[str]] = {}  # first part -> the words that start with it
    for word in words:
        path = os.path.normpath(os.path.expanduser(os.path.expandvars(word)))
        if os.path.isabs(path):
            absolute.add(path)
        elif path != ".":
            relative.setdefault(_fold(path.split(os.sep, 1)[0]), set()).add(path)

    queue: list[str] = []
    lookups = 0

    def look(path: str) -> None:
        # A `.git` stands for the directory that holds it.
        if os.path.basename(path) == ".git":
            path = os.path.dirname(path)
        if path not in found and os.path.isdir(path):
            found.add(path)
            queue.append(path)

    queue.extend(seeds)
    for path in sorted(absolute):
        look(path)
    for directory in queue:  # grows while it is read: nearest first
        try:
            names = {_fold(name) for name in os.listdir(directory)}
        except (FileNotFoundError, NotADirectoryError):
            names = set()
        except OSError:
            names = set(relative)  # it may be entered without being listed: try every word
        names.add("..")
        for first in names & relative.keys():
            for word in relative[first]:
                lookups += 1
                if lookups > _MAX_LOOKUPS:
                    return found, False
                look(os.path.normpath(os.path.join(directory, word)))
    return found, True


def _roots(directories: set[str]) -> list[str]:
    """The nearest folder holding a `.git`, for each directory that is in one."""
    known: dict[str, str | None] = {}

    def root(path: str) -> str | None:
        if path not in known:
            parent = os.path.dirname(path)
            if os.path.exists(os.path.join(path, ".git")):
                known[path] = path
            else:
                known[path] = None if parent == path else root(parent)
        return known[path]

    return sorted({r for d in directories if (r := root(os.path.realpath(d)))})


def boundary(command: str, cwd: str) -> list[str]:
    """What the engine boundary check must look at, or nothing if the command cannot publish.

    Detection is blunt: a word named `git`, by its basename, and later a word `commit` or `push`;
    or anything `targets` finds. The first line is then `push` or `commit`, and each further line
    the root of a repository the command may act on: that of the payload's `cwd`, of every
    directory `targets` finds, and of every directory a word names from one of these or from one so
    found (`_reachable`). Which of them git will really run in is not decided here: all are
    checked. A last line `!` says the search was not completed, which the hook refuses.
    """
    plain = _split(command)
    names = [os.path.basename(word.lstrip("\\")) for word in plain]
    after_git = set(names[names.index("git") + 1 :]) if "git" in names else set()
    parsed = targets(command, cwd)
    kinds = (after_git & {"commit", "push"}) | {target.kind for target in parsed}
    if not kinds:
        return []
    try:
        # `shlex` keeps a quoted path with a space in one piece.
        quoted = [token for segment in _segments(command) for token in segment]
    except ValueError:
        quoted = []
    seeds = {cwd} | {target.directory for target in parsed}
    named = set(plain) | {part for token in quoted for part in token.split("=") if part}
    directories, complete = _reachable(seeds, named)
    kind = "push" if "push" in kinds else "commit"
    # An incomplete search is refused whatever it found, so its roots are not worth resolving.
    return [kind, *(_roots(directories) if complete else [_INCOMPLETE])]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0
    command = (payload.get("tool_input") or {}).get("command") or ""
    if "--words" in sys.argv[1:]:
        print("\n".join(words(command)))
        return 0
    cwd = payload.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if "--boundary" in sys.argv[1:]:
        print("\n".join(boundary(command, cwd)))
        return 0
    for target in targets(command, cwd):
        print(target.line())
    return 0


if __name__ == "__main__":
    sys.exit(main())
