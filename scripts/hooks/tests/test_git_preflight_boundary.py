"""Tests for the engine boundary check run by `scripts/hooks/git-preflight.sh` (010 T1006).

Each test runs the real hook against its own repository on `main`, level with a bare `origin`, which
carries a copy of the real `scripts/checks/engine_boundary.py`. What the check refuses is its own
tests' business; here one refused name is enough. Refused content is assembled at run time so that
this file passes the check.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOK = REPO / "scripts" / "hooks" / "git-preflight.sh"
CHECK = "scripts/checks/engine_boundary.py"

# A name a decompiler generates, and a file of the game.
GENERATED_NAME = "FUN_" + "140001000"
GAME_FILE = "empires2_x2_p1.dat"

_IDENTITY = {
    f"{role}_{field}": value
    for role in ("GIT_AUTHOR", "GIT_COMMITTER")
    for field, value in (("NAME", "Preflight Test"), ("EMAIL", "preflight@example.invalid"))
}


def _environment(extra: dict[str, str] | None = None) -> dict[str, str]:
    """The ambient environment without its git settings or anyone's git configuration."""
    ambient = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    isolated = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    return {**ambient, **isolated, **_IDENTITY, **(extra or {})}


def _git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=cwd,
        env=_environment(),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _commit(repo: Path, name: str, content: str = "x\n") -> None:
    (repo / name).write_text(content)
    _git("add", "--force", name, cwd=repo)
    _git("commit", "--quiet", "-m", name, cwd=repo)


def _carry_check(repo: Path) -> None:
    (repo / CHECK).parent.mkdir(parents=True)
    shutil.copy(REPO / CHECK, repo / CHECK)
    _git("add", CHECK, cwd=repo)
    _git("commit", "--quiet", "-m", "check", cwd=repo)


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("boundary")
    origin, main = root / "origin.git", root / "main"
    _git("init", "--quiet", "--bare", "-b", "main", str(origin), cwd=root)
    _git("clone", "--quiet", str(origin), str(main), cwd=root)
    _git("switch", "--quiet", "-c", "main", cwd=main)
    _carry_check(main)
    _commit(main, "notes.txt")
    _git("push", "--quiet", "origin", "main", cwd=main)
    return main


@pytest.fixture
def repo(template: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(template, tmp_path / "repo"))


@pytest.fixture(autouse=True)
def _no_ambient_escape_hatch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NO_GIT_PREFLIGHT", raising=False)


def _run(
    command: str, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    return subprocess.run(
        ["bash", str(HOOK)],
        input=json.dumps(payload),
        cwd=cwd,
        env=_environment({"CLAUDE_PROJECT_DIR": str(cwd), **(env or {})}),
        capture_output=True,
        text=True,
        timeout=60,
    )


def _assert_refused(result: subprocess.CompletedProcess[str], rule: str) -> None:
    assert result.returncode == 2, result.stderr
    assert rule in result.stderr


@pytest.mark.parametrize("command", ["git commit -m x", "git push origin HEAD"])
def test_a_clean_repository_is_allowed(repo: Path, command: str):
    result = _run(command, repo)
    assert result.returncode == 0, result.stderr


def test_a_file_added_and_committed_in_one_command_is_refused(repo: Path):
    (repo / GAME_FILE).write_text("x\n")
    _assert_refused(_run(f"git add {GAME_FILE} && git commit -m x", repo), "game-file")


def test_a_modification_committed_with_dash_a_is_refused(repo: Path):
    (repo / "notes.txt").write_text(GENERATED_NAME + "\n")
    _assert_refused(_run("git commit -a -m x", repo), "decompiler-name")


def _add_then_remove(repo: Path) -> None:
    _commit(repo, GAME_FILE)
    _git("rm", "--quiet", GAME_FILE, cwd=repo)
    _git("commit", "--quiet", "-m", "remove", cwd=repo)


@pytest.mark.parametrize("command", ["git commit -m x", "git push origin HEAD"])
def test_a_file_added_then_removed_is_refused(repo: Path, command: str):
    _add_then_remove(repo)
    _assert_refused(_run(command, repo), "game-file")


@pytest.mark.parametrize("command", ["git commit -m x", "git push origin HEAD"])
@pytest.mark.parametrize(
    ("prefix", "env"),
    [
        ("", {"NO_GIT_PREFLIGHT": "1"}),
        ("NO_GIT_PREFLIGHT=1 ", {}),
        ("export NO_GIT_PREFLIGHT=1 && ", {}),
    ],
    ids=["environment", "inline", "exported"],
)
def test_the_escape_hatch_does_not_skip_the_check(
    repo: Path, command: str, prefix: str, env: dict[str, str]
):
    (repo / GAME_FILE).write_text("x\n")
    _assert_refused(_run(prefix + command, repo, env), "game-file")


def test_a_bypassed_and_a_plain_invocation_in_one_directory_keep_both_checks(repo: Path):
    command = "NO_GIT_PREFLIGHT=1 git commit -m x && git push"
    # The boundary check, for a repository with something to refuse.
    (repo / GAME_FILE).write_text("x\n")
    _assert_refused(_run(command, repo), "game-file")
    # And the other checks of the plain invocation, for a stale branch with nothing to refuse.
    (repo / GAME_FILE).unlink()
    _git("switch", "--quiet", "-c", "stale", "HEAD~1", cwd=repo)
    (repo / CHECK).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / CHECK, repo / CHECK)
    _assert_refused(_run(command, repo), "behind origin/main")


def _other_branch(repo: Path) -> None:
    """A refused file on a branch that is not checked out."""
    _git("switch", "--quiet", "-c", "other", cwd=repo)
    _commit(repo, GAME_FILE)
    _git("switch", "--quiet", "main", cwd=repo)


@pytest.mark.parametrize(
    "command",
    [
        "git push origin other",
        "git push origin other:other",
        "git push origin +other:renamed",
        "git push origin refs/heads/other",
        "git push --all origin",
        "git push --mirror origin",
        'bash -c "git push origin other"',
    ],
)
def test_a_push_of_a_branch_that_is_not_checked_out_is_refused(repo: Path, command: str):
    _other_branch(repo)
    _assert_refused(_run(command, repo), "game-file")


@pytest.mark.parametrize(
    "command", ["git push origin v1", "git push --tags", "git push --follow-tags"]
)
def test_a_push_of_a_tag_is_refused(repo: Path, command: str):
    _other_branch(repo)
    _git("tag", "-a", "-m", "v1", "v1", "other", cwd=repo)
    _git("branch", "--quiet", "-D", "other", cwd=repo)
    _assert_refused(_run(command, repo), "game-file")


def test_another_branch_does_not_refuse_a_push_that_does_not_name_it(repo: Path):
    _other_branch(repo)
    result = _run("git push origin main", repo)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("status", [1, 2])
def test_either_failure_status_of_the_check_refuses(repo: Path, status: int):
    (repo / CHECK).write_text(f"raise SystemExit({status})\n")
    assert _run("git commit -m x", repo).returncode == 2


def test_a_command_that_neither_commits_nor_pushes_is_not_checked(repo: Path):
    (repo / CHECK).write_text("raise SystemExit(1)\n")
    result = _run("git status && git add -A && git log -1", repo)
    assert result.returncode == 0, result.stderr


def test_the_targeted_repository_is_the_one_checked(repo: Path, tmp_path: Path):
    (repo / GAME_FILE).write_text("x\n")
    elsewhere = tmp_path / "elsewhere"
    _git("init", "--quiet", str(elsewhere), cwd=tmp_path)
    _assert_refused(_run(f"git -C {repo} commit -m x", elsewhere), "game-file")


def test_a_repository_without_the_script_is_not_checked(tmp_path: Path):
    bare_of_check = tmp_path / "plain"
    _git("init", "--quiet", str(bare_of_check), cwd=tmp_path)
    (bare_of_check / GAME_FILE).write_text("x\n")
    result = _run("git commit -m x", bare_of_check)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("word", ["origin/main..HEAD", "HEAD~1...HEAD", "^HEAD", "HEAD^!"])
def test_a_revision_expression_in_a_push_command_is_not_an_error(repo: Path, word: str):
    result = _run(f"git log '{word}' && git push origin main", repo)
    assert result.returncode == 0, result.stderr


def test_without_origin_main_the_whole_history_is_checked(tmp_path: Path):
    local = tmp_path / "local"
    _git("init", "--quiet", "-b", "main", str(local), cwd=tmp_path)
    # No commit yet: nothing to refuse, and no reason to refuse the first one.
    result = _run("git commit -m x", local)
    assert result.returncode == 0, result.stderr
    _carry_check(local)
    result = _run("git commit -m x", local)
    assert result.returncode == 0, result.stderr
    _add_then_remove(local)
    _assert_refused(_run("git commit -m x", local), "game-file")


@pytest.fixture
def places(template: Path, repo: Path, tmp_path: Path) -> dict[str, Path]:
    """`repo` holds a refused untracked file, `clean` none; `elsewhere` is no repository."""
    (repo / GAME_FILE).write_text("x\n")
    clean = Path(shutil.copytree(template, tmp_path / "clean"))
    spaced = Path(shutil.copytree(repo, tmp_path / "with space"))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    return {"repo": repo, "clean": clean, "spaced": spaced, "elsewhere": elsewhere}


def _run_in(places: dict[str, Path], command: str, cwd: str) -> subprocess.CompletedProcess[str]:
    for name, path in places.items():
        command = command.replace("{" + name + "}", str(path))
    return _run(command, places[cwd])


# The directory the invocation acts on is not the one a plain reading of the command gives.
@pytest.mark.parametrize(
    ("command", "cwd"),
    [
        ('WT={repo}; git -C "$WT" commit -m x', "elsewhere"),
        ('WT={repo} && cd "$WT" && git add -A && git commit -m x', "elsewhere"),
        ('cd "$(git rev-parse --show-toplevel)" && git commit -m x', "repo"),
        ("cd $(git rev-parse --show-toplevel) && git push origin HEAD", "repo"),
        ('git -C "$(git rev-parse --show-toplevel)" commit -am x', "repo"),
        ("(cd {clean} && ls); git commit -m x", "repo"),
        ("(cd {clean} && git status) && git push", "repo"),
        ("cd {clean} && cd - && git commit -m x", "repo"),
        ("pushd {clean}; popd; git commit -m x", "repo"),
        ("git --git-dir={repo}/.git --work-tree={repo} commit -m x", "elsewhere"),
        ('export D={repo}; git -C "$D" push', "elsewhere"),
        ('for d in {repo}; do git -C "$d" commit -m x; done', "elsewhere"),
        ('cd {clean} && git -C "$OLDPWD" commit -m x', "repo"),
        ("GIT_DIR={repo}/.git GIT_WORK_TREE={repo} git commit -m x", "elsewhere"),
        ("git --git-dir {repo}/.git commit -m x", "elsewhere"),
        ('WT="{spaced}"; git -C "$WT" commit -m x', "elsewhere"),
    ],
)
def test_a_directory_the_parser_loses_is_still_checked(
    places: dict[str, Path], command: str, cwd: str
):
    _assert_refused(_run_in(places, command, cwd), "game-file")


@pytest.mark.parametrize(
    "command",
    [
        "if true; then git -C . commit -m x; fi",
        "for i in 1; do git -c user.name=x commit -m x; done",
        "env A=1 git -c user.name=x commit -m x",
        "time git -c user.name=x push",
        "/usr/bin/git commit -m x",
        "if git -c user.name=x commit -m x; then :; fi",
        "! git -C . push",
        "nice -n 5 git -c user.name=x commit -m x",
        "echo . | xargs -I@ git -C @ commit -m x",
        '"git" -C . commit -m x',
        "\\git -C . commit -m x",
        "$(which git) commit -m x",
    ],
)
def test_an_invocation_behind_another_word_is_still_checked(places: dict[str, Path], command: str):
    _assert_refused(_run_in(places, command, "repo"), "game-file")


@pytest.mark.parametrize(
    "refspec",
    [":", "+:", "'refs/heads/*:refs/heads/*'", "'+refs/heads/*'", "'refs/heads/o*:refs/heads/o*'"],
)
def test_a_refspec_that_names_no_single_source_counts_as_all(repo: Path, refspec: str):
    _other_branch(repo)
    _assert_refused(_run(f"git push origin {refspec}", repo), "game-file")


@pytest.mark.parametrize(
    ("command", "cwd"),
    [
        ("git status", "repo"),
        ("ls {repo} && git status", "elsewhere"),
        # Over-checked on purpose: `commit` follows `git`. A clean repository passes it.
        ("git log --grep commit", "clean"),
        ("if true; then git -C . commit -m x; fi", "clean"),
        ("git push origin :", "clean"),
    ],
)
def test_nothing_to_refuse(places: dict[str, Path], command: str, cwd: str):
    result = _run_in(places, command, cwd)
    assert result.returncode == 0, result.stderr


def test_a_repository_without_the_script_is_not_checked_from_elsewhere(
    places: dict[str, Path], tmp_path: Path
):
    plain = tmp_path / "plain"
    _git("init", "--quiet", str(plain), cwd=tmp_path)
    (plain / GAME_FILE).write_text("x\n")
    result = _run(f"git -C {plain} commit -m x", places["elsewhere"])
    assert result.returncode == 0, result.stderr


@pytest.fixture
def tree(template: Path, tmp_path: Path) -> Path:
    """`r` and `a/b/c` hold a refused untracked file, `clean` none; `else` is no repository."""
    for name in ("r", "a/b/c", "clean"):
        shutil.copytree(template, tmp_path / name)
        if name != "clean":
            (tmp_path / name / GAME_FILE).write_text("x\n")
    (tmp_path / "else").mkdir()
    return tmp_path


# The repository is spelled relative to a directory that the command moves to first.
@pytest.mark.parametrize(
    "command",
    [
        "cd {top} && time git -C r commit -m x",
        "cd {top} && if true; then git -C r commit -m x; fi",
        "cd {top} && for d in r; do git -C $d commit -m x; done",
        "cd {top} && D=r && cd $D && git commit -m x",
        "cd .. && time git -C r push",
        "cd {top} && git --git-dir=r/.git --work-tree=r commit -m x",
        "cd {top} && GIT_DIR=r/.git git commit -m x",
        "bash -c 'cd {top} && cd r && git commit -m x'",
        "bash -c 'cd {top} && git -C r commit -m x'",
        "bash -c 'cd {top} && cd a && cd b && git -C c commit -m x'",
        "cd {top} && time git -C ./a/./b/c commit -m x",
    ],
)
def test_a_directory_relative_to_an_earlier_cd_is_checked(tree: Path, command: str):
    _assert_refused(_run(command.replace("{top}", str(tree)), tree / "else"), "game-file")


@pytest.mark.parametrize(
    "command",
    [
        "cd {top} && time git -C clean commit -m x",
        "bash -c 'cd {top} && cd clean && git push origin HEAD'",
    ],
)
def test_a_clean_repository_relative_to_an_earlier_cd_passes(tree: Path, command: str):
    result = _run(command.replace("{top}", str(tree)), tree / "else")
    assert result.returncode == 0, result.stderr


def _boundary(command: str, cwd: Path) -> list[str]:
    payload = {"tool_input": {"command": command}, "cwd": str(cwd)}
    done = subprocess.run(
        [sys.executable, str(HOOK.parent / "git_preflight_targets.py"), "--boundary"],
        input=json.dumps(payload),
        env=_environment(),
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    return done.stdout.splitlines()


def test_a_long_commit_message_is_searched_quickly(tree: Path):
    words = [f"word{n}" for n in range(4000)]
    words += [".", "..", "../..", "/", "~", "a", "b", "c", "r", "scripts", "checks", "else"] * 50
    command = f"git commit -m '{' '.join(words)}'"
    started = time.monotonic()
    lines = _boundary(command, tree / "r")
    assert time.monotonic() - started < 5
    assert lines[0] == "commit"
    assert "!" not in lines
    assert str((tree / "a" / "b" / "c").resolve()) in lines


def test_a_search_that_cannot_be_completed_refuses(tmp_path: Path):
    # Two links to the folder itself: every chain of the two names is another directory.
    for name in ("p", "q"):
        (tmp_path / name).symlink_to(".")
    result = _run("git commit -m 'p q'", tmp_path)
    assert result.returncode == 2
    assert "too many directories" in result.stderr
