# Implementation Plan: Exact simulation engine

**Branch**: `plan/010-exact-simulation-engine` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/010-exact-simulation-engine/spec.md`

## Summary

Write a simulation of our own that takes a recording and the game's data files, re-runs the match, and
is right for exactly as long as it reproduces the checkpoints the game wrote into the recording. The
work is a sequence of gates, each ending in the owner's decision. This plan is detailed only for the
next two: FR-014 forbids work on later ones, and their cost cannot be guessed honestly.

Phase 0 changed four things.

1. **The first experiment needs no decompilation.** The Mac version reportedly has no crossplay with
   Windows, so nothing shows that the copy we may study computes like the game that made the
   recordings. Playing one of those recordings in the owner's Mac game tests it in under an hour,
   before anything is read (research R2, experiment E1).
2. **G1 needs exact movement.** Players issue at least 24 commands before the first checkpoint, more
   than half of them moves across the set, and one checkpoint word is published as a sum of positions.
   The order of work in ADR 0003 is corrected (R4).
3. **The checkpoints say more than was thought.** Words 2 and 6 are corroborated from recordings
   alone. With word 10 they are consistent with which object was created or lost, and do not prove it
   (R3, amended 2027-01-01 by T1013).
4. **One question was never put to the owner.** An assistant that reads decompiled code sends it to
   its model provider. The record of FR-001 must say whether that is accepted (R8).

## What the owner must decide

| # | Decision | Blocks | Recommendation |
| --- | --- | --- | --- |
| D1 | Confirm the study record (FR-001) | any decompilation | after E1, and once D2 is written into it |
| D2 | May an assistant read decompiler output, which leaves the machine? (R8) | who does the reading | yes for one routine at a time, never for the data file's values |
| D3 | Play E1 in the Mac game (R2) | the end of G0 | first of all; it may make D1 and D2 pointless |
| D4 | G0's effort limit: 3 working days (R12) | opening G0 formally | accept; G1's, proposed at 15, is ruled with G0's decision, and G2's comes from G1's cost |
| D5 | Download Ghidra 12.2, JDK 25 and Gradle (R7), and Rust's target for the second processor family (R11) | reading the code; the two-family build | after D1 |

**Ruled by the owner on 2026-12-31**: D1 yes, the risk is accepted and the engine stays private; D2 yes;
D3 withdrawn, E1 will not be played (research R2); D4 3 days; D5 yes. They also set a target: the engine
is studied, written and examined on their Mac, then runs on the application's server, today Vercel. Two
things stand between the two, and neither blocks G0 or G1: the data file may not leave the owner's
machine (FR-004), and the server bounds how long one call may run (`docs/adr/0002-hosting.md`), a
tighter limit than SC-005. Both are put to the owner before any deployment (FR-016).

The examiner and the boundary check depend on none of these.

## Technical Context

**Language/Version**: Rust 1.95 (edition 2024) for the engine; Python 3.13 for the examiner and for
this repository's boundary check (R6).

**Primary Dependencies**: engine: one crate for decompression, otherwise the standard library, and no
platform mathematical function. Examiner: the standard library. Reading: Ghidra 12.2 with JDK 25, on
the owner's machine, never a dependency of any code.

**Storage**: files on the owner's machine. No table, column or migration.

**Testing**: `cargo test` on invented data; `pytest` for the examiner, which must reject altered
input; the examination itself on real recordings, run only where they and the data file are. In this
repository, `uv run pytest` for the boundary check.

**Target Platform**: the owner's Mac, Apple silicon, built for both processor families (R11). Where
it would run for the site is one of FR-016's questions.

**Project Type**: a command-line program and its examiner, in a private repository; specification,
gate results and one check here.

**Performance Goals**: SC-005, faster than the match lasted: about 13 ms per step on one core (R5).

**Constraints**: byte-identical results (FR-013); no tolerance (FR-010); no decompiler output in any
repository, the private one included; no data-file value printed or committed; no network; the
set-aside recordings opened only by a gate run.

**Scale/Scope**: 23 functional requirements, 8 success criteria, 6 gates. 37 recordings; the working
ones run from about 50,000 to 416,000 steps. The only public attempt runs to more than 300,000 lines
(009's report, §4), which is the order of magnitude to keep in mind at G2.

## Constitution Check

_GATE: passed before Phase 0 with two justified deviations, and re-checked after Phase 1. Each
principle was read in `.specify/memory/constitution.md`._

| # | Principle | Verdict | Why |
| --- | --- | --- | --- |
| **I** | Capture Outranks Analysis | **PASS** | No code, load or schedule touches capture (FR-020) |
| **II** | Python Backend | **DEVIATION**, justified below | The engine is Rust. Nothing of the application is |
| **III** | External data through a DataProvider | **PASS** | The engine opens no connection. The recordings are already held; this plan fetches none |
| **IV** | Raw Is Sacred, Derived Is Disposable | **PASS until G5** | Recordings are never modified: the examiner hides checkpoints in a temporary copy. Results are recomputable on the owner's machine only, because the data file cannot leave it, so nothing may be published on them before FR-016's amendment |
| **V** | Isolated, Pluggable Engine | **PASS** | The parser and its interface are untouched. The engine reads the recording itself, in its own process |
| **VI**, **VII** | Tokens First; Visual Tests | **NOT ENGAGED** | No interface before G5 |
| **VIII** | No Secrets in the Clear | **PASS** | No secret and no environment variable |
| **IX** | GDPR by Design | **PASS** | Processing-register activity 12 already covers the 37 recordings and the broadcast readings. The recordings stay on the owner's machine. Reports and gate files name matches, never players; chat is not read |
| **X** | Intellectual Property | **DEVIATION**, justified below | The usage rules this principle rests on forbid reverse engineering |
| **XI** | English | **PASS** | |
| **XII** | Portable by Construction | **PASS until G5** | The application does not depend on the engine. Running it for the site would need the amendment FR-016 names |

**Post-design re-check.** No verdict changed. The design added two protections: the reader and the
writer never share a context (R9, amended 2027-01-01), and a check here refuses files that cross the boundary.

## Project Structure

### Documentation (this feature)

```text
specs/010-exact-simulation-engine/
├── spec.md
├── plan.md                        # this file
├── research.md                    # R1..R13
├── data-model.md
├── quickstart.md                  # what to verify at each gate; experiment E1
├── contracts/
│   ├── engine-command.md          # inputs, output, refusals
│   ├── examination-report.md      # what is compared and reported
│   ├── behaviour-description.md   # what a description may and may not hold
│   └── gates.md                   # gate results and their thresholds in recordings
├── gates/                         # one public result per gate, written when it is run
├── checklists/
└── tasks.md                       # G0 and G1 only
```

### Source code: this repository

```text
scripts/checks/engine_boundary.py             # NEW: refuses tracked files that cross FR-003 and FR-004
scripts/checks/tests/test_engine_boundary.py  # NEW: planted files, each refused
.github/workflows/pr.yml                      # runs it on every pull request
scripts/hooks/git-preflight.sh                # runs it before a commit and a push, while the file is still private
scripts/research/009-native-simulation/tests/ # words 2, 6 and 10 on the committed recordings
docs/data-sources.md                          # §2, once that test exists
```

### Source code: the private repository (`aoe2-engine`)

```text
docs/legal-record.md         # the record of FR-001
docs/behaviour/              # behaviour descriptions: a writer never sees the code behind them
examination/                 # manifest, word standings, broadcast readings
examiner/                    # Python: hides checkpoints, runs the engine, compares, reports
engine/                      # Rust
├── src/recording/           # header, starting world, orders and step lengths
├── src/data_file/           # reads the owner's data files
├── src/numeric/             # 32-bit arithmetic, random generator, ordering
├── src/world/               # objects, players, map
├── src/step/                # the step loop and its order
├── src/mechanisms/          # one module per behaviour description
└── src/checkpoint.rs        # computes the eleven words; never reads the recording's
```

**Structure Decision**: two repositories, as FR-006 requires, and no dependency in either direction.
Decompiler output, the binary, the data file and the recordings are in neither. They stay in folders
of the owner's machine, and a writer's session does not open the one that holds decompiler output.

## Phases

Only the first two are specified for work. `/speckit-tasks` writes tasks for these and none beyond.

**G0: is there anything to work with?**

1. E1 was to come first. The owner withdrew it on 2026-12-31 (research R2).
2. Meanwhile: the boundary check here, before anything exists that could cross it; then the examiner,
   tested against a stand-in engine; then the word test of R3.
3. D2 written into the record, then D1, then FR-003 and ADR 0003 amended to match the answer.
4. Ghidra, then a bounded look: is the step loop readable, how much is protected, does the arithmetic
   merge operations (R6).
5. `gates/G0.md`, and the owner's decision.

Beside them, broadcast readings are taken while the videos exist. They serve FR-023, at G5; FR-014
makes the exception.

**G1: do we understand the starting state, and the first seconds?** G1a, the counts: recording
reader, data-file reader, starting objects, ids, queues and placements. G1b, the motion: step loop,
random generator, movement, first gathering. Then the gate on all 37 recordings, and `gates/G1.md`
with the list of mechanisms five minutes need and what G2 would cost.

**G2 to G4** follow the spec's questions. After each decision this plan is amended by hand with the
next phase; it is never regenerated.

**G5** carries User Story 2's view, FR-017 to FR-019's comparison with engine 1, and the
constitutional amendments. User Story 3 is measured when a later build exists and G4 has passed.
Neither is designed here.

## Complexity Tracking

| Deviation | Why it is needed | Simpler alternative rejected because |
| --- | --- | --- |
| II: a program in Rust | 32-bit arithmetic exact to the last bit, 13 ms per step (R5, R6) | Python has no native 32-bit float and is expected to be too slow for whole matches. The Rust is confined to a private program the application never imports |
| X: reverse engineering against the usage rules the site relies on | the owner chose it on 2026-12-27, knowing this (ADR 0003; risk R13 in `docs/risks.md`) | observing without decompiling was recommended for its lower risk and refused. FR-001 to FR-006 limit the exposure and do not remove it; publication is a separate decision |
| A second repository | FR-006: this one is public | a private folder here would be one mistaken `git add` from publication |
