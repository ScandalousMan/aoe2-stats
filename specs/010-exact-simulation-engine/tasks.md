---
description: 'Task list for the exact simulation engine: gates G0 and G1 only'
---

# Tasks: Exact simulation engine

**Input**: Design documents from `/specs/010-exact-simulation-engine/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: mandatory. Each code task writes its tests first and shows them failing in its hand-back.
An examiner that cannot fail proves nothing (spec, User Story 1, scenario 3).

**Organization**: by gate, because FR-014 orders the work and each gate may end it. Every task below
serves User Story 1. **G2 to G5, User Story 2 and User Story 3 have no tasks**: they are written by
hand after the decision that opens them (plan, "Phases").

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel: different files, no dependency on an incomplete task
- **[US1]**: User Story 1; tasks of the first two phases serve every story and carry no label
- **Owner task**: only the owner can do it. An agent prepares it and never answers it. Each says
  whether it asks for **information**, **arbitration** or **validation**
- **Reader task** / **Writer task**: see "Two roles" below

IDs start at T1001: T998 was the highest id defined on any remote branch on 2026-12-30.

## What everyone must know before starting

**Two repositories.** A path starting with `~/dev/aoe2-engine` is in the private repository. Any other
path is in this one, which is public. A private task is committed there, then ticked here in a commit
whose body gives the private commit's hash. That tick is the only one allowed to travel without its
code. This repository's hooks test nothing in the other: a private task is done when
`~/dev/aoe2-engine/scripts/gate.sh` exits 0, run by the lead and not only by the agent.

**Never here, whatever the reason** (FR-003, FR-004): decompiler output, disassembly, a routine's
address, a name the tool generated, a value of the data file. This covers task notes, commit messages,
pull requests and gate files. Mechanisms are named, not described.

**The data file's values are never printed**, in either repository, a test failure included. Programs
read them; no session sees them (research R8).

**Two roles** (research R9). A **reader** sees decompiler output and writes behaviour descriptions. A
**writer** sees descriptions, published documents and examination reports, and never opens
`~/dev/aoe2-decompiled`, where the decompiler's project and output live. One context never holds
both roles: each task is a subagent with one role, and the main session, which dispatches both, reads no
routine (research R9, amended 2027-01-01). If the owner
answers D2 with no, reader tasks become owner tasks and the limit proposed for G1 is revised before T1023.

**The 13 `set-aside` recordings are opened by T1042 and by nothing else** (FR-007), checksums aside. A task that says
"the working recordings" means the 24.

**No code from librematch/genie**, nor from any other implementation. Published descriptions of
formats may be read and cited.

**No tolerance** (FR-010). A difference of one unit is a difference.

**Effort is counted** (FR-015): each day on which work on a gate was run is a line in
`~/dev/aoe2-engine/docs/effort.md`. When the limit is reached, work stops and the gate file is written.

---

## Phase 1: Setup, and what cannot wait

**Goal**: the experiment that can end the programme is in the owner's hands, and the boundary is
guarded before anything exists that could cross it.

**Independent test**: a planted file is refused here; the private gate exits 0; the owner has the E1
sheet.

- [x] T1001 [P] Prepare experiment E1 (research R2; quickstart, "Before G0 ends", step 3) in
      `~/dev/aoe2-engine/examination/e1.md`. Choose two `working` recordings of about twenty minutes on
      ordinary maps, with fights, a first and a spare. Say which player to follow by colour or slot,
      never by name. List about a dozen instants at which to pause, the clocks of checkpoints spread
      over the match and its end, without their values. Give the commands that check both `SHA256SUMS`
      files and copy the `.aoe2record` out of the zip, the folder the installed game reads (find it on
      this Mac, do not guess), and how to hold back Steam's update. Add an empty table: game clock, four
      stocks, remarks. The expected checkpoints go in a separate file,
      `~/dev/aoe2-engine/examination/e1-expected.md`, so that they do not influence the reading.
- [ ] T1002 **WITHDRAWN by the owner on 2026-12-31, not done** (research R2). Was: **Owner task
      (information).** After T1001. Play E1 in the Mac game as the sheet says and
      fill its table. Under an hour. "The game refuses the file" is an answer.
- [x] T1003 **Owner task (arbitration), D4.** Accept or change the effort limit research R12 proposes for
      G0 (FR-015). G1's is ruled in T1023.
- [x] T1004 [P] Take broadcast readings while the videos exist (FR-021). FR-014 allows this before its
      gate, since a broadcast disappears from its platform within weeks (`docs/data-sources.md` §6, "A
      broadcast match, paired with its recording"), and FR-023 will need these readings long after. For
      each `working` recording whose broadcast is still online, read about ten instants spread over the
      match, each stock and the population, with the fields of data-model.md, into
      `~/dev/aoe2-engine/examination/readings.json`. Include the sixteen readings already taken if their
      record can be found, and say so if not. Read at the second of a checkpoint: only such a reading
      tests the pairing. One that differs, read a second time, drops the pairing; a reading taken
      between two checkpoints is kept and marked as testing nothing. Watch in the platform's player
      only: no download, no image kept.
- [x] T1005 Write `scripts/checks/engine_boundary.py`, standard library only, and
      `scripts/checks/tests/test_engine_boundary.py` (FR-003, FR-004, SC-007). It looks among tracked
      files and among **every blob added by the commits of a given range**, since a file added then
      removed in one pull request stays public. Two more modes: the working tree (staged, modified, and
      untracked files git does not ignore), and the whole history of every branch. It refuses: game
      files and decompiler projects by extension; executables by their leading bytes whatever their
      name; text carrying the names a decompiler generates. A recording is refused outside
      `tests/fixtures/replays/`, zipped ones included, by looking inside the archive. Plant one file per
      rule, each refused with its path and rule but without its content; plant the add-then-remove case;
      the repository as it stands passes. The tests build their plants at run time, or the check refuses
      its own tests. The docstring states what it cannot see: a data-file value typed as a number, a
      paraphrase, and an ignored file forced in, committed and pushed by one command.
- [x] T1006 After T1005. Run it where it can still help. In `.github/workflows/pr.yml`, a job of its own
      with no path filter, on the full range of the pull request. Its checkout needs the whole
      history (`fetch-depth: 0`); on a push to `main` the range is the push's own. In
      `scripts/hooks/git-preflight.sh`, since the workflow sees a file only once it is public. The hook
      runs **before** the command, so with `git add x && git commit` or `git commit -a` the staged files are
      not there yet: before a commit and before a push, check the working tree and the commits the
      remote's `main` does not have. The hook's escape hatch does not skip this check, in the environment
      or inline. It runs in the repository the command targets, when that repository carries the script. The hook covers an
      agent's commands, not the owner's own. Extend its tests in `scripts/hooks/tests/`: both forms above, a
      push of a file added then removed, and the escape hatch, each refused.
- [x] T1007 [P] Give the private repository its working rules. `~/dev/aoe2-engine/CLAUDE.md`: the
      section above, in short. `~/dev/aoe2-engine/scripts/gate.sh`: format, lint, types and tests of
      everything present, non-zero on any failure. `~/dev/aoe2-engine/.github/workflows/ci.yml`: runs it
      on Linux, on invented data only. `~/dev/aoe2-engine/.claude/`: an `implementer` agent whose
      hand-back runs the gate, and a hook that refuses any tool call naming `~/dev/aoe2-decompiled`,
      `Bash` included, since a rule on `Read` alone does not stop `cat`; a reader's session is opened in
      that folder instead, with `docs/behaviour/` added to it. Show the gate failing on a planted red
      test, and the hook refusing a `Read` and a `cat`. Start `docs/effort.md` there.

**Checkpoint**: E1 was withdrawn on 2026-12-31 (T1002), so the plan goes on with its risk open.

---

## Phase 2: The examiner (blocks every later phase)

**Goal**: a program that hides the checkpoints, runs an engine, and reports how far it is right,
before any engine exists ([contracts/examination-report.md](./contracts/examination-report.md)).

**Independent test**: `~/dev/aoe2-engine/scripts/gate.sh`, and the three rejections of T1011.

Python 3.13, standard library. It shares no code with the engine and does not import this repository;
the reader of `scripts/research/009-native-simulation/checkpoints.py` may be copied, with its origin
stated.

- [x] T1008 Build recordings out of nothing for the tests, in
      `~/dev/aoe2-engine/examiner/tests/invented.py`: a compressed header with a build number, then
      orders, steps of varying length and checkpoints whose words follow a rule that depends on the
      orders. Parameters: players, order list, a player whose lane stops, missing or truncated
      checkpoints. No byte comes from a real recording.
- [x] T1009 After T1008. Read and hide, in `~/dev/aoe2-engine/examiner/recording.py`: every checkpoint
      with its world time and lanes, straight from a zip; and a copy whose 88 lane words are overwritten,
      unused lanes included, because an empty lane also tells the engine something (research R10). The
      copy has the same length and differs nowhere else; the original's checksum is unchanged. The
      contract gives the engine a path, so the copy is written to a temporary folder and removed after
      the run.
- [x] T1010 [P] After T1008. Compare, in `~/dev/aoe2-engine/examiner/compare.py`: contract fields
      `checkpoints_total` to `run_by_word`, and rules 1 to 4. Tests: agreement after a difference counts
      for nothing; the first difference is the lowest player then word; a missing or extra line, or a
      word written `-`, is a difference; a diagnostic run has no verified length (rules 7 and 8); no
      checkpoint means no verified length, with the reason; a word that is not `established` shortens
      the length and is never named in `rests_on` (FR-011).
- [x] T1011 After T1009 and T1010. The command, `~/dev/aoe2-engine/examiner/run.py`: takes the engine's
      command, the data file and a selection of the manifest; checks each recording's checksum; writes
      one report per recording. A `set-aside` recording is refused unless a gate is named; then a
      diagnostic run is refused, `engine/` and `examiner/` must hold no uncommitted change (the run's
      own record, written elsewhere, does not count), and the run is added to
      `~/dev/aoe2-engine/examination/gate-runs.json`, and rule 5 withholds the differences. In
      `~/dev/aoe2-engine/examiner/tests/test_rejects.py`, with stand-in engines: a right one passes in
      full; an altered order, an altered checkpoint word and an engine that copies the lanes it is given
      are each rejected (rule 6); a crash is reported as a defect, never as an exit code of the
      contract.
- [x] T1012 After T1011. Check it on real files: on the working recordings, its checkpoints equal, word
      for word, those printed by this repository's 009 reader, and the counts equal the manifest's.
      Record the result in `~/dev/aoe2-engine/examination/README.md`.

**Checkpoint**: the examiner exists and can fail.

---

## Phase 3: Gate G0, is there anything to work with? (User Story 1)

**Goal**: every line of quickstart's "Before G0 ends" has an answer.

**Independent test**: [gates/](./gates/README.md) holds G0's result and the owner's dated decision.

- [x] T1013 [P] [US1] Turn research R3 into a test on the three committed recordings, in
      `scripts/research/009-native-simulation/tests/test_checkpoints.py`: words 2, 6 and 10 when word 6
      moves by one. Define "one thing changed" before counting, and assert what is found, exceptions
      included: a first count on 2026-12-30, without isolating the changes, found villager rises whose
      word 10 step was **not** above all earlier ones, in two of the three recordings. Either the
      isolation removes them or R3's sentence on ids is too strong; say which. Amend R3 by hand if it is.
- [x] T1014 [US1] After T1013. Update "Settled: every recording carries the game's own per-player state
      checkpoint every 500 syncs" in `docs/data-sources.md` §2 with what that test asserts, pointing at it
      for the numbers, and the same claims in `scripts/research/009-native-simulation/README.md` and the
      reader's docstring.
- [x] T1015 [P] [US1] Complete the private evidence. Add `origin` to each entry of
      `~/dev/aoe2-engine/examination/build-188329.json`: what supports "not made on the Mac", and which
      recordings have a player seen broadcasting from a PC (FR-008, research R2). Metadata only: no
      `set-aside` file is opened. Check on the 24 `working` that none is of a kind the engine's contract
      refuses (code 12): on 2026-12-30 each had one chapter, two human players and the same game type
      and mode, one of them unranked. Write the eleven words' standings to
      `~/dev/aoe2-engine/examination/word-standings.json` from research R3, as T1013 leaves it.
- [ ] T1016 [US1] **WITHDRAWN with T1002, not done.** Was: After T1002. Compare the owner's table with the expected checkpoints and write the
      verdict in `~/dev/aoe2-engine/examination/e1.md`: follows, departs, unclear or refused, in
      quickstart's terms. If it is unclear, give the owner more instants to read before T1017. If it departs, ask the owner for the spare recording before believing it.
- [x] T1017 [US1] After T1016, withdrawn: the record says E1 was not played. Complete the draft `~/dev/aoe2-engine/docs/legal-record.md` (FR-001):
      E1's verdict and what it changes; question D2, whether an assistant may read decompiler output,
      which reaches its model provider, with the plan's recommendation and what a refusal costs; who
      reads; where the output lives. Leave the owner's box empty.
- [x] T1018 [US1] **Owner task (arbitration), D2 then D1.** After T1017. Answer D2 in the record, then
      confirm the record and date it, or refuse. The agent then amends FR-003 and ADR 0003 to match: with a
      yes, they name the reading session, its transcript and its model provider as the one exception to
      "log"; with a no, they say that no assistant reads that output. No routine is read before both are
      done.
- [x] T1019 [US1] **Owner task (validation), D5.** After T1018. Approve downloading Ghidra 12.2, JDK 25
      and Gradle from their publishers, and Rust's `x86_64-apple-darwin` target through `rustup`, for
      T1024. The agent then checks the published checksums, installs them, and creates
      `~/dev/aoe2-decompiled` outside every repository and synchronised folder.
- [x] T1020 [US1] **Reader task.** After T1019, T1007 and T1003. A bounded look, one routine at a time, never an
      analysis of the whole binary (research R7): is the step loop readable; how many of the simulation
      routines met are readable, unreadable or protected; does the arithmetic merge a multiplication and
      an addition (research R6). A protected routine is recorded as unavailable and left alone (FR-002).
      Answers in our own words in `~/dev/aoe2-engine/docs/reading-survey.md`, saying how the routines
      were sampled. Stop at the G0 limit.
- [x] T1021 [US1] After T1005. Check that nothing here depends on the private repository (SC-008): no
      import, workflow, dependency or path of `apps/`, `packages/`, `scripts/` or `.github/` names it,
      the boundary check and its tests aside. Run the boundary check once over the whole history
      (SC-007). Give both results in G0's file.
- [x] T1022 [US1] Write `specs/010-exact-simulation-engine/gates/G0.md` in the shape of
      [contracts/gates.md](./contracts/gates.md): one answer per line of quickstart's list, E1 included;
      both checksum files verified that day; effort against the limit; what is unknown; the limit
      proposed for G1. If E1 departed, the three ways on that research R2 names, each with its cost. Name
      no player, and describe the code by counts and mechanism names only.
- [x] T1023 [US1] **Owner task (arbitration), gate G0.** Go on, change course or stop, and G1's effort
      limit if it goes on (FR-015), in the owner's words and dated, in G0's file. Nothing below starts
      before this (FR-014).

**Checkpoint**: stopping here is a valid end of the feature.

---

## Phase 4: G1a, the counts (User Story 1)

**Goal**: from the recording and the data file, words 0, 2, 5, 6, 8 and 10 of the first checkpoint,
and word 1 where nothing was gathered (research R4). A marker, never a pass.

**Independent test**: the examiner's `run_by_word` on the working recordings, in diagnostic runs.

- [x] T1024 [US1] **Writer task.** Start the Rust program in `~/dev/aoe2-engine/engine/`: edition 2024,
      one decompression crate and nothing else, lints that refuse platform mathematical functions, fused
      operations outside the one function of research R6 as amended on 2027-01-01, unordered
      collections, threads and clocks in a step (research R6). Extend
      `~/dev/aoe2-engine/scripts/gate.sh` to it, and plant one violation per lint to show it refused. Add
      the second processor family's build target.
- [x] T1025 [US1] **Writer task.** After T1024. Read the recording in
      `~/dev/aoe2-engine/engine/src/recording/`: build, players, map, starting objects, orders and the
      length of every step (never assumed, research R5). Exit codes 10, 12 and 13 of
      [contracts/engine-command.md](./contracts/engine-command.md), one test each on invented recordings.
      An order it does not know is kept as unknown, not dropped. It steps over checkpoints and exposes
      nothing of them. It reads no chat.
- [x] T1026 [P] [US1] **Writer task.** After T1024. Read the data file in
      `~/dev/aoe2-engine/engine/src/data_file/`, from the path given and nowhere else (FR-004), identified
      by its checksum; exit code 11 when it is missing or another build's. The layout comes from published
      descriptions, cited; where none exists in prose, another parser's source may be read as one, its
      facts noted in our words and none of its code taken. Tests run on an invented file. On the real one, a check says only whether every
      byte was consumed, and no message quotes a value.
- [x] T1027 [US1] **Reader task.** Describe, in `~/dev/aoe2-engine/docs/behaviour/`, one file each, in the
      form of [contracts/behaviour-description.md](./contracts/behaviour-description.md) (FR-005): the
      starting world and the order in which its objects are created and numbered; what queueing a unit
      and placing a building do before the first checkpoint; how each of the eleven words is computed;
      and, for each kind of order seen before the first checkpoint, which words it can change by then and
      for whom, indirect effects included (a herd animal that changes owner when a unit comes near).
- [x] T1028 [US1] **Writer task.** After T1025, T1026 and T1027. Objects, players and map in
      `~/dev/aoe2-engine/engine/src/world/`, with the numbering described.
- [x] T1029 [US1] **Writer task.** After T1028. Queues, placements and their costs in
      `~/dev/aoe2-engine/engine/src/mechanisms/`, one module per description. Any other order stops the
      simulation there, exit code 20 (never skipped). With `--diagnose` it goes on as the contract says; the
      table of what each kind of order can change is written here, from the descriptions.
- [x] T1030 [P] [US1] **Writer task.** After T1028. The eleven words in
      `~/dev/aoe2-engine/engine/src/checkpoint.rs`, from the state alone. A word whose computation needs
      G1b is written `-`, as the contract says; the examiner counts it as a difference.
- [x] T1031 [US1] **Writer task.** After T1029 and T1030. The command `engine simulate` and its output,
      in `~/dev/aoe2-engine/engine/src/main.rs`: the contract to the letter, no network, display or
      default path (FR-009), the same bytes twice (FR-013).
- [x] T1031a [US1] **Writer task.** After T1031, and before T1042. What the examiner lacks for a gate, in
      `~/dev/aoe2-engine/examiner/`: the report carries a hash of the engine's output, or T1042 cannot show
      three outputs identical; an engine that hangs is stopped and reported as a defect; at a gate, the
      engine is built by the gate's own command from the reported commit; the manifest and the word
      standings, too, must hold no uncommitted change. One test each, seen failing first.
      Amend [contracts/examination-report.md](./contracts/examination-report.md) by hand to match: the hash, allowed on a `set-aside`
      recording too, and the two files refused when uncommitted. Point the docstring of `compare.py` at
      engine-command.md, which now holds the grammar. Comparing the two arithmetics of research R6 needs
      two committed trees: a report on uncommitted work does not say which one ran.
- [x] T1032 [US1] After T1031. Run the examiner on the working recordings, with `--diagnose`. For each
      word of G1a that differs, the end of its run in `run_by_word` says what to read
      or write next; a new mechanism is
      a new description, by a reader, then its module, by a writer. Done when those words agree at the
      first checkpoint for every player of the 24, or when what is left needs motion, a word written `-`
      because of a move included, and the note in `~/dev/aoe2-engine/docs/effort.md` shows why.

**Checkpoint**: G1a reached. Record the days spent: it is the first real measure of cost.

---

## Phase 5: G1b, the motion (User Story 1)

**Goal**: all eleven words of the first checkpoint on the working recordings.

**Independent test**: `verified_checkpoints` is at least 1 on all 24.

- [x] T1033 [US1] **Reader task.** Describe in `~/dev/aoe2-engine/docs/behaviour/` the step loop and the
      order of things within it, and the random generator: its seed, who draws from it, and in what order.
- [x] T1034 [US1] **Reader task.** After T1033. Describe there how a unit moves: path, speed, turning,
      groups, obstacles, rounding and precision at each stage. State what was not understood.
- [x] T1035 [US1] **Reader task.** After T1033. Describe there the first gathering (villagers at work,
      amounts held) and the states and action terms that words 3, 4 and 9 sum.
- [x] T1036 [US1] **Writer task.** After T1033. The step loop in `~/dev/aoe2-engine/engine/src/step/` and
      the generator in `~/dev/aoe2-engine/engine/src/numeric/`, with their draws counted so that two runs
      can be compared.
- [x] T1036a [US1] **Writer task.** After T1036. Count, on the working recordings, the orders before the first
      checkpoint that could form a group by `~/dev/aoe2-engine/docs/behaviour/groups.md`, positions left
      aside: two or more units whose field it names is not 0, units of an order that names none included. Write the counts, and no value, in `~/dev/aoe2-engine/docs/effort.md`.
- [ ] T1034a [US1] **Reader task.** After T1036a. The walk of a formation, and when a group still draws, which T1034
      only outlined. Needed before T1037 if T1036a counts at least one such order; if it counts none, this waits
      for G2 and the lead says so here. **Waits for G2** (T1036a, 2027-01-02): T1037 starts without it.
- [x] T1035a [US1] **Reader task.** After T1035, and before T1038. The change of source on the way, and the order in
      which sources sharing a tile are found: T1035 names both and describes neither.
- [ ] T1037 [US1] **Writer task.** After T1036a, and T1034a unless it waits for G2. Movement, in
      `~/dev/aoe2-engine/engine/src/mechanisms/`. Test it first on recordings where word 7 is the only
      one that differs. While T1034a waits, an order that could form a group stops the run, or marks
      its words with `--diagnose`: T1036a counted the working recordings only, not the 37 of the gate.
- [x] T1036b [US1] Before T1037a. `scripts/checks/engine_boundary.py` refuses a copy of the drop-site list, by its
      name and by its content, as it refuses the data file. Test it in `scripts/checks/tests/test_engine_boundary.py`.
- [x] T1037a [US1] **Writer task.** After T1036 and T1036b, and before T1038. The `--dropsites PATH` option of
      [contracts/engine-command.md](./contracts/engine-command.md): read the list in
      `~/dev/aoe2-engine/engine/src/data_file/`, identified by its checksum (exit code 11), and pass the
      option from `~/dev/aoe2-engine/examiner/run.py` and `~/dev/aoe2-engine/examiner/wrong_words.py`. One test each, on invented files, seen failing first.
- [ ] T1038 [US1] **Writer task.** After T1035a, T1036 and T1037a. Gathering, and the words left open by T1030.
- [ ] T1038a [US1] **Writer task.** Before T1042. The recording reader refuses, and never skips, objects it cannot
      place: `~/dev/aoe2-engine/docs/formats/recording.md`, "From the landmark", names the one case where it
      would lose some without an error. None of the 24 has it; the other 13 may.
- [ ] T1039 [US1] After T1037 and T1038. Repeat T1032's loop on all eleven words until the first
      checkpoint agrees for every player of the 24 without `--diagnose`, or the G1 limit is reached.
      Each turn updates the descriptions' state from the examination, and
      `~/dev/aoe2-engine/examination/word-standings.json`: a word becomes `established` when the engine
      reproduces it from its described meaning (FR-011).
- [ ] T1040 [P] [US1] After T1036. Build for both processor families and compare the outputs byte for
      byte on the working recordings (FR-013, research R11), as a script,
      `~/dev/aoe2-engine/scripts/two-families.sh`. Run it after every turn of T1039. Let the gate's own build
      (T1031a) make the other family too: it makes the host's only, and T1042's third run needs it.

**Checkpoint**: the working recordings pass, or the limit is reached. Both lead to Phase 6.

---

## Phase 6: Gate G1, do we understand the starting state? (User Story 1)

**Goal**: the measure, its cost, and a decision.

**Independent test**: [gates/](./gates/README.md) holds G1's result and the owner's dated decision.

- [ ] T1041 [US1] List, in `~/dev/aoe2-engine/docs/g2-estimate.md`, the mechanisms the first five minutes
      of the working recordings need, from their orders, and what G2 would cost given G1's days
      (research R13). Before the gate run, so that its result does not colour the estimate.
- [ ] T1042 [US1] After T1038a, T1040 and T1041, engine committed and built from that commit by the command that
      runs the gate (contracts/gates.md). The gate run: the examiner on all 37
      recordings, naming G1, then once more and once on the other processor family, the three outputs
      identical. Passed when the first checkpoint agrees on 37 (contracts/gates.md). A set-aside recording
      that fails is a result: it is not opened to find out why. If the limit was reached before the
      working set passed, skip this run and say so; the reserved set stays unworn.
- [ ] T1043 [US1] After T1042. Write `specs/010-exact-simulation-engine/gates/G1.md`: the measure, the
      engine version, the number of gate runs, effort against the limit, the count and names of the
      mechanisms five minutes need, G2's estimate and proposed limit, what is unknown.
- [ ] T1044 [US1] **Owner task (arbitration), gate G1.** Go on, change course or stop, and G2's effort
      limit if it goes on (FR-015), in the owner's words and dated, in G1's file.
- [ ] T1045 [US1] After T1044. If the owner goes on, amend `specs/010-exact-simulation-engine/plan.md` by
      hand with G2 and append its tasks here, T1034a among them if it still waits; never re-run `/speckit-plan` or `/speckit-tasks`. If the
      owner stops, close the feature and update risk R14 in `docs/risks.md`. Either way, run
      `/speckit-analyze` before merging.

---

## Requirements: which task, or which gate

| Requirement | Where |
| --- | --- |
| FR-001 | T1017, T1018 |
| FR-002 | T1002 (played by hand), T1020, and every reader task |
| FR-003, SC-007 | T1005, T1006, T1018, T1021 |
| FR-004 | T1005, T1007, T1026, T1036b, T1037a |
| FR-005 | T1027, T1033, T1034, T1034a, T1035, T1035a |
| FR-006 | T1007; publication waits for G5 |
| FR-007 | held (research R1); T1011 guards the set aside; T1022 verifies it again |
| FR-008 | T1015, and T1042 |
| FR-009 | T1031, T1037a |
| FR-010 | T1010, T1011, T1038a |
| FR-011 | T1010, T1013, T1015, T1039 |
| FR-013 | T1024, T1031, T1040, T1042 |
| FR-014, FR-015 | T1003, T1022, T1023, T1043, T1044 |
| FR-020, SC-008 | T1021: no task touches the capture path |
| FR-021 | T1004 |
| FR-022 | held: 37 of at most 40, activity 12 of the processing register; no task fetches a recording |
| SC-001 | T1011 |
| SC-002, SC-005, SC-006 | G4: **no task yet**; T1040 is a first, partial check of SC-006 |
| FR-012, FR-016, FR-017, FR-018, FR-019, FR-023, SC-003, SC-004 | G5 and User Story 2: **no task yet** |

User Story 1's scenarios: 1 is T1010 and T1011; 2 is T1031 and T1042; 3 is T1011; 4 is T1025.

## Dependencies and execution order

- **Start at once, in parallel**: T1001, T1004, T1005, T1007 and T1013. T1002 and T1003 are the owner's.
- **Critical path of G0**, T1002 and T1016 withdrawn: T1019, T1020, T1022, T1023. It waits on the
  owner once more, at T1023; the examiner is built meanwhile (T1008 to T1012, after T1007).
- **T1015** follows T1013 for the standings; its `origin` half waits for nothing.
- **T1022** waits for every other task of phases 1 to 3, except those that a departing or refused E1, or
  a refused record, makes pointless; it names them.
- **Phase 4** waits for T1023. T1024 comes first; T1025 then T1026 may overlap; T1027 can run beside
  them, in a subagent of its own.
- **Phase 5** waits for T1032. T1037 and T1038 both touch `mechanisms/` and run one after the other.
- **Phase 6** waits for T1039, whichever way it ends, and its gate run, T1042, for T1038a too.

## Parallel example: the first day

```text
T1001  E1 sheet (then the owner plays, T1002)
T1005  boundary check, this repository
T1007  rules and gate, private repository
T1004  broadcast readings, before the videos go
T1013  word test, this repository
```

T1005 and T1013 share this working tree: neither edits the other's files, and one suite run at the end
covers both.

## Implementation strategy

1. **E1 first**, withdrawn on 2026-12-31 (T1002).
2. **The boundary, then the examiner.** Useful whatever E1 says, and needing no decision.
3. **G0's decision.** The smallest complete result: phases 1 to 3.
4. **G1a, then G1b, then the gate.** One phase per `/speckit-implement`, naming the task range and the
   stop condition. Since 2027-01-01 one main session orchestrates, each reader or writer task being a subagent
   (research R9, amended); the private repository's gate is run by the writer, then by the main session.

The loops, T1032 and T1039, are the only tasks that are not one agent each. Each turn is one reader or
one writer invocation, and a mechanism large enough to need several is appended here as a lettered task.
