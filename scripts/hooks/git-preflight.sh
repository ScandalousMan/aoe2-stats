#!/usr/bin/env bash
# PreToolUse hook on Bash: refuse a `git commit` or `git push` that CLAUDE.md already forbids.
#
# Exit 2 blocks the call and returns the message to the agent, the same contract
# gate-implementer.sh uses. Exit 0 allows it.
#
# Why this exists rather than the prose alone: CLAUDE.md has said "never commit a red tree" since
# 001, and on 2026-08-27 a commit went in with 96 failing tests because only the one file an agent's
# hand-back mentioned was checked. The same session cut a branch from a stale local `main` and
# reimplemented a phase that had already merged. Both are mechanical, so both are checked here.
#
# Split by cost, deliberately:
#   commit -> the engine boundary (~10 s) and freshness (~1 s). Freshness is cheap, and it is the
#             check that would have saved a whole phase.
#   push   -> those, and the full suite (~45 s). Paid once per PR rather than once per task.
#
# The engine boundary (010 T1006): a repository that carries `scripts/checks/engine_boundary.py` is
# checked before every commit and push, because this repository is public and CI sees a file only
# once it is published. The hook runs before the command, so it reads the working tree (which is what
# `git add x && git commit` and `git commit -a` are about to record) and the commits `origin/main`
# does not have: those of HEAD and, for a push, of every word of the command that names a commit,
# of every local branch with `--all`/`--branches`, of every tag with `--tags`/`--follow-tags`, of
# every ref with `--mirror`. Where `origin/main` or HEAD does not resolve, the whole history is read.
# A refusal (exit 1) and a check that could not be made (exit 2) both block. NO escape hatch skips it.
#
# What it does not cover, beyond what the script's own docstring lists:
#   - a push whose refs the command does not spell out: `push.default=matching`, a configured
#     `remote.<name>.push` or `push.followTags`, an abbreviated option, a variable or a substitution;
#   - a ref the command itself creates before pushing it, or a directory it creates and commits in;
#   - a push of a tag that points at a file or a tree rather than a commit;
#   - a repository, or a worktree on a branch, that does not carry the script;
#   - the owner's own commands: this hook covers an agent's only;
#   - a run past the hook's timeout in `.claude/settings.json`, which the harness does not block on.
#
# Escape hatch, for everything except the engine boundary: NO_GIT_PREFLIGHT=1 for the genuine
# exception (a deliberate WIP commit, a docs-only branch where the suite is irrelevant). Use it
# consciously; it is not the default for a reason.
# Written inline (`NO_GIT_PREFLIGHT=1 git commit ...`) it is read from the command text, and applies
# only to the git invocation it prefixes, exactly as the shell would scope it (T735).
#
# Where it looks: the repository each `git commit`/`git push` will act on — the payload's `cwd`
# followed through any `cd` and `git -C` in the command — not CLAUDE_PROJECT_DIR. From a
# `.claude/worktrees/<name>` session the project directory is the main checkout, and on 2026-10-17
# that checked whatever branch the main checkout had and refused every commit of a fresh worktree.
# `git_preflight_targets.py` does the parsing; this file does the checking.
set -uo pipefail

command -v git >/dev/null 2>&1 || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

# The command the agent is about to run arrives as JSON on stdin.
payload="$(cat 2>/dev/null || true)"
[ -z "$payload" ] && exit 0
parser="$(cd "$(dirname "$0")" && pwd)/git_preflight_targets.py"
targets="$(printf '%s' "$payload" | python3 "$parser" 2>/dev/null)"
[ -z "$targets" ] && exit 0

# --- The engine boundary: before the escape hatch, which does not skip it -------------------------

# pushed_commits <root>: the commits the words of a push name there.
pushed_commits() {
  printf '%s' "$payload" | python3 "$parser" --words 2>/dev/null | while IFS= read -r word; do
    case "$word" in
      --all | --branches) git -C "$1" for-each-ref --format='%(refname)' refs/heads ;;
      --tags | --follow-tags) git -C "$1" for-each-ref --format='%(refname)' refs/tags ;;
      --mirror) git -C "$1" for-each-ref --format='%(refname)' ;;
      -*) ;;
      *) printf '%s\n' "$word" ;;
    esac
  done | while IFS= read -r name; do
    git -C "$1" rev-parse --verify --quiet "$name^{commit}" 2>/dev/null
  done | grep -xE '[0-9a-f]{40,64}' | sort -u # `a..b` or `^a` resolves to more than a commit id
}

# boundary <directory> <is_push>: exit 2 with the reason if the repository there must not publish.
boundary() {
  local root script out sha
  root="$(git -C "$1" rev-parse --show-toplevel 2>/dev/null)" || return 0
  script="$root/scripts/checks/engine_boundary.py"
  [ -f "$script" ] || return 0

  local args=(--repo "$root" --worktree)
  if git -C "$root" rev-parse --verify --quiet 'origin/main^{commit}' >/dev/null \
    && git -C "$root" rev-parse --verify --quiet 'HEAD^{commit}' >/dev/null; then
    args+=(--range origin/main..HEAD)
    if [ "$2" = "1" ]; then
      for sha in $(pushed_commits "$root"); do args+=(--range "origin/main..$sha"); done
    fi
  else
    args+=(--history)
  fi

  if ! out="$(python3 "$script" "${args[@]}" 2>&1 </dev/null)"; then
    {
      echo "The engine boundary check refused $root (010 FR-003, FR-004)."
      echo "Remove what it names, from the commits too if it is in one. NO_GIT_PREFLIGHT does not skip it."
      printf '%s\n' "$out"
    } >&2
    return 2
  fi
}

# Every target, bypassed ones included, once per directory, as a push if any of them is one.
while IFS=$'\t' read -r kind directory; do
  is_push=0
  [ "$kind" = "push" ] && is_push=1
  boundary "$directory" "$is_push" || exit 2
done < <(printf '%s\n' "$targets" | awk -F'\t' '{ print $1 "\t" $3 }' \
           | sort -r | awk -F'\t' '!seen[$2]++')

[ "${NO_GIT_PREFLIGHT:-0}" = "1" ] && exit 0

# macOS ships no `timeout`; without one the fetch below failed and freshness was never checked.
with_timeout() {
  if command -v timeout >/dev/null 2>&1; then timeout "$@"; else shift; "$@"; fi
}

# check <directory> <is_push>: exit 2 with the reason if the repository there must not commit/push.
check() {
  local is_push="$2"
  cd "$1" 2>/dev/null || return 0
  git rev-parse --git-dir >/dev/null 2>&1 || return 0
  local branch
  branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"

  # --- Freshness: is this branch built on a stale view of the remote? ----------------------------
  # Cheap, and the check that would have prevented a phase being reimplemented over an
  # already-merged PR. Never blocks on a network failure — offline is not a reason to refuse a commit.
  if git remote get-url origin >/dev/null 2>&1; then
    if with_timeout 20 git fetch --quiet origin 2>/dev/null; then
      base="origin/main"
      if git rev-parse --verify --quiet "$base" >/dev/null; then
        if [ "$branch" != "main" ] && ! git merge-base --is-ancestor "$base" HEAD 2>/dev/null; then
          behind="$(git rev-list --count "HEAD..$base" 2>/dev/null || echo '?')"
          {
            echo "Branch '$branch' in $PWD is $behind commit(s) behind $base."
            echo
            echo "CLAUDE.md and the git-workflow skill: orient against the remote before committing."
            echo "A branch cut from a stale view reimplements work that has already merged — that cost"
            echo "a whole phase on 2026-08-27."
            echo
            echo "Check what you are missing, then rebase or branch again:"
            echo "  git log --oneline HEAD..$base"
            echo "  git rebase $base"
            echo
            echo "If the divergence is intentional, prefix the git command: NO_GIT_PREFLIGHT=1 git commit ..."
          } >&2
          return 2
        fi
      fi
    fi
  fi

  # --- Merged-branch check: never stack new work on a branch whose PR already landed --------------
  if [ "$is_push" = "1" ] && [ "$branch" != "main" ] && command -v gh >/dev/null 2>&1; then
    merged="$(with_timeout 20 gh pr list --state merged --head "$branch" --limit 1 \
                --json number --jq '.[0].number' 2>/dev/null || true)"
    if [ -n "$merged" ] && [ "$merged" != "null" ]; then
      {
        echo "Branch '$branch' already has a merged PR (#$merged)."
        echo
        echo "Pushing more commits here does not reopen it, and the branch name no longer describes"
        echo "what it carries. Cut a new branch from origin/main for this work:"
        echo "  git switch -c <new-branch> origin/main"
        echo
        echo "If you really mean to update this branch, prefix it: NO_GIT_PREFLIGHT=1 git push ..."
      } >&2
      return 2
    fi
  fi

  # --- The suite, on push only --------------------------------------------------------------------
  if [ "$is_push" = "1" ]; then
    local range="origin/main..HEAD"
    git rev-parse --verify --quiet origin/main >/dev/null || range="HEAD"
    changed="$(git diff --name-only "$range" 2>/dev/null)"

    if printf '%s' "$changed" | grep -qE '\.py$' && command -v uv >/dev/null 2>&1; then
      if ! out="$(uv run --quiet pytest -q 2>&1)"; then
        {
          echo "Python tests are failing. Do not push a red tree (CLAUDE.md, Commits)."
          printf '%s\n' "$out" | tail -30
        } >&2
        return 2
      fi
    fi

    if printf '%s' "$changed" | grep -qE '\.(ts|tsx)$' && command -v pnpm >/dev/null 2>&1; then
      if ! out="$(pnpm test 2>&1)"; then
        {
          echo "Front-end tests are failing. Do not push a red tree (CLAUDE.md, Commits)."
          printf '%s\n' "$out" | tail -30
        } >&2
        return 2
      fi
    fi
  fi

  return 0
}

# One check per repository, push first: a push runs everything a commit does, and more.
status=0
while IFS=$'\t' read -r kind directory; do
  is_push=0
  [ "$kind" = "push" ] && is_push=1
  ( check "$directory" "$is_push" ) || { status=$?; break; }
done < <(printf '%s\n' "$targets" | awk -F'\t' '$2 != "1" { print $1 "\t" $3 }' \
           | sort -r | awk -F'\t' '!seen[$2]++')

exit "$status"
