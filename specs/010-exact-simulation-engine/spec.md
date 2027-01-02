# Feature Specification: Exact simulation engine — replay the match itself, without running the game

**Feature Branch**: `spec/010-exact-simulation-engine`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Propose two distinct engines. A first engine that shows only what can be
deduced with certainty, without reconstruction. A second engine that must reconstruct exactly how the
match unfolded: see whether jisaksson found a solution, otherwise set up the strategy to reverse
engineer the AoE2 DE engine. The analysis must be possible without launching the game in the
background, unlike CaptureAge."

## Context

A recording holds what players ordered, not what happened. The game rebuilds the match by running its
own simulation over those orders. This project now answers that with two engines that share nothing
but their input:

| | Engine 1: what is proven | Engine 2: what happened |
| --- | --- | --- |
| Feature | 008, narrowed on 2026-12-27 | this one |
| Method | reads facts the recording holds, and what they strictly imply | re-runs the match in a simulation of our own |
| When it does not know | says nothing | stops, and says where |
| Unit deaths, stocks by resource, positions, population | never | yes, up to the point it is verified |
| Ships | as soon as built | only after the gates below |

[ADR 0003](../../docs/adr/0003-two-reconstruction-engines.md) records the split, the owner's rulings
and the assessment of prior art. In short: nobody has an exact, headless solution to reuse.
`aoe.jisaksson.com` simulates fights approximately and labels them estimates; `librematch/genie` is a
real engine port that targets one older game build and does not finish its own matches; CaptureAge
drives the running game. The CaptureAge team has not answered the owner, so nothing here waits for it.

### The one thing that makes this checkable

Every 500 simulation steps the game writes into the recording a checkpoint: for each player, eleven
numbers computed from its live state (feature 009's report, §6). A simulation that is right reproduces
them; one that is wrong does not. So every recording already archived is a free exam, with no game
running and nobody reading a screen. It is a strong check and not a complete one: the numbers are
sums and counts, so two errors can cancel, and between two checkpoints nothing is checked.

### A second witness: matches that players broadcast

The checkpoints give sums. A player's own broadcast shows the parts: each stock, the population, the
villagers on each resource and the game clock, read off the screen by watching. On 2026-12-27 one
broadcast match was paired with its recording and sixteen readings were compared with the
checkpoints: twelve equalled a neighbouring checkpoint exactly, and the other four fell between two
checkpoints while the stocks were moving (`docs/data-sources.md` §6, "A broadcast match, paired with
its recording"). The same day's recordings were of the build of the binary the owner holds, so the
examination set this feature needs can be gathered from matches being played now.

### Honest odds

This is a research programme and may fail. An exact simulation needs the same movement, the same
random draws and the same arithmetic as the game, to the last bit, for thousands of steps, and again
after each game update. The only public attempt runs to hundreds of thousands of lines. The feature is
therefore cut into gates, each cheap enough to lose, and engine 1 never depends on it.

## Clarifications

### Session 2026-12-27

- Q: Which reverse-engineering method is allowed? → A: Static decompilation of the Mac binary the
  owner holds, without modifying it or working around any protection. The owner chose it knowing that
  the publisher's rules and Steam's terms forbid reverse engineering in principle, and that the
  European interoperability exception does not clearly cover rewriting an engine (FR-001 to FR-006).
- Q: May the game's own data file be read? → A: For this engine only, and locally: read on the
  owner's machine, never committed and never served. The refusal in `docs/data-sources.md` §6 stands
  for the rest of the project (FR-004).
- Q: The simulation departs from the game partway through a match. What does the site show? → A:
  Everything up to the last checkpoint that agrees, and where the reconstruction stops (FR-012).
- Q: What becomes of 008's hypothetical rules and estimates? → A: They leave engine 1 and are paused.
  Engine 2 is where those values must come from.

- Q: Who takes the readings the engines are calibrated on? → A: The assistant may, on its own, from
  matches that players such as Hera broadcast, by pairing the video with the publisher's recording of
  the same match (FR-021, FR-022). The owner is no longer the only source of readings.
- Q: How large may the examination set be, and where does the private work live? → A: At most 40
  recordings, on the owner's machine only and never deleted, even on an objection (FR-022); and a
  private repository of its own (FR-006).

## User Scenarios & Testing _(mandatory)_

### User Story 1 - Know, with a number, whether exact simulation is within reach (Priority: P1)

The owner gives the engine a recording and gets back how far it reproduces the game: the number of
consecutive checkpoints that agree, the clock where the first one differs, and which quantity
differed for which player. From that, and from what it cost to get there, the owner decides whether
to go on.

**Why this priority**: it is the cheapest result that can end the programme. Everything else is
wasted if the opening minutes cannot be reproduced.

**Independent Test**: run the engine on a recording made on the target build and compare each
player's checkpoint with the one in the file; the report names the first difference.

**Acceptance Scenarios**:

1. **Given** a recording of the target build, **When** it is simulated, **Then** the report gives the
   count of agreeing checkpoints, the total, and the clock, player and quantity of the first
   difference.
2. **Given** the same recording simulated twice, **When** the results are compared, **Then** they are
   identical byte for byte.
3. **Given** a recording with one order altered, **When** it is simulated, **Then** the report shows a
   difference; an exam nothing can fail proves nothing.
4. **Given** a recording of another build, **When** it is submitted, **Then** the engine refuses it
   and names the build, and simulates nothing.

---

### User Story 2 - See what really happened, as far as it is verified (Priority: P2)

A player opens a match and sees, from the second engine, when each unit was created and died, when
each building was finished and lost, when each technology completed, and each player's stocks and
population. The view states the clock up to which the game's own checkpoints confirm it, and shows
nothing after.

**Why this priority**: it is the purpose of the feature, and it is impossible before User Story 1.

**Independent Test**: take a recording the engine follows for part of its length; everything shown is
earlier than the last agreeing checkpoint, and the view names that clock.

**Acceptance Scenarios**:

1. **Given** a match verified to its end, **When** it is opened, **Then** the whole match is shown and
   marked as verified to its end.
2. **Given** a match that diverges at a checkpoint, **When** it is opened, **Then** nothing dated after
   the last agreeing checkpoint is shown, and the view says where and why it stops.
3. **Given** a match the engine cannot simulate, **When** it is opened, **Then** engine 1's facts are
   shown as usual and the second engine's absence is explained.
4. **Given** both engines have something to say about the same fact, **When** it is shown, **Then** the
   viewer can tell which engine said it; if they contradict each other, engine 2's result is withheld
   and the contradiction recorded.

---

### User Story 3 - Survive a game update (Priority: P3)

After a game update, the owner learns whether the engine still reproduces new recordings, and what
changed if not. Matches of builds already supported keep their results.

**Why this priority**: an engine right for one build is a demonstration. The game is updated several
times a year.

**Independent Test**: run the engine for one build on recordings of the next, and measure what it
takes to support it.

**Acceptance Scenarios**:

1. **Given** a recording of a build not yet supported, **When** it is analysed, **Then** engine 1's
   facts are published and nothing from engine 2.
2. **Given** a build newly supported, **When** recordings of an older supported build are simulated
   again, **Then** their results are unchanged.

### Edge Cases

- **The binary and the recordings are of different builds.** On 2026-12-27 the installed copy and the
  matches being played were of one build. A game update ends that: recordings of the old build stop
  being made and expire at the source, and the installed copy may be replaced. The copy studied and
  its examination set are therefore fixed together, at G0 (FR-007).
- **The Mac build does not compute like the Windows one.** Most recordings come from Windows clients,
  whose processor rounds and orders arithmetic differently. A routine read correctly from the Mac
  binary can still give a different last bit (FR-008).
- **Protected or unreadable code.** If part of the binary is encrypted or guarded, the work on it
  stops there and the gap is recorded. It is never worked around (FR-002).
- **A checkpoint agrees by chance.** Sums can hide two errors that cancel. Agreement is a run from the
  start; one agreement after a difference restores nothing (FR-010).
- **Between the last agreeing checkpoint and the first difference.** Where the error began is not
  known, so nothing in that stretch is shown.
- **An order the engine does not know.** The simulation stops at that order. It never skips it. One
  exception, for diagnosis only: a run on a working recording may go on past an order it recognises but
  cannot carry out yet, if every quantity that order could change is marked as not computed. Such a run
  has no verified length, passes no gate and is never published.
- **Computer players, custom scenarios, other game modes, restored games.** Refused at first, each with
  its reason, from what the recording's header says and never from the map's name; the target is
  random-map matches between people, ranked or not (Out of Scope). A custom random map is not refused:
  the recording carries the world it produced. If such a map also changes the rules during play, the
  first difference shows it.
- **A recording whose checkpoints are missing or unreadable.** Nothing can be verified, so nothing is
  shown.

## Requirements _(mandatory)_

### How the game may be studied

- **FR-001**: Before the first routine is decompiled, a dated record MUST state the copy studied and
  its build, the legal reading relied on with its weaknesses, and that the owner accepts the risk.
- **FR-002**: Only a lawfully held copy MAY be studied, and only at rest. The work MUST NOT modify the
  binary, attach to or inject into a running game, or circumvent any protection or encryption. A
  protected routine is recorded as unavailable. Playing a recording in the unmodified game, by hand and
  with nothing attached to it, and reading the screen is not covered by "at rest": the owner MAY do it,
  before the record of FR-001 as after it.
- **FR-003**: No decompiler output, no disassembly, no game file and no close transcription of any of
  them MAY enter this repository, which is public, nor any artifact, log, issue or pull request.
  One exception, ruled by the owner on 2026-12-31: an assistant's reading session MAY read decompiler
  output, one routine at a time, so that text reaches its model provider and the session's transcript
  on the owner's machine. The transcript enters no repository. The exception does not cover the values
  of the data files (FR-004).
- **FR-004**: The game's data files, which are the data file and the drop-site list (`dropsites.json`,
  added 2027-01-02), MAY be read by this engine only, from locations the owner
  configures on their own machine. Their values MUST NOT be committed, uploaded or served, and MUST NOT
  reach the knowledge base, engine 1 or any test fixture. The copy of a player's unit data that each
  recording carries comes from the data file, and is treated the same by this engine. Without either file the engine refuses to run
  and says so.
- **FR-005**: What is learned MUST be written as a description of behaviour in the project's own
  words, one entry per mechanism, with the build it was read from, the confidence, and the
  checkpoints that later confirmed or refuted it. The simulation is written from those descriptions,
  not from decompiler output.
- **FR-006**: Until the publication gate (FR-016) is passed, the behaviour descriptions and the
  engine's source MUST be kept in a private place of the owner's choosing. This repository holds the
  specification, the examination results and nothing derived from the binary.

### What the engine must reproduce

- **FR-007**: The first target MUST be one build, the one of the binary studied, examined against
  recordings of that same build. The copy studied, its data file and the examination set MUST be
  fixed together before the build stops being played. At least one third of the set MUST be set aside
  and used only for the gates.
- **FR-008**: The examination set MUST contain recordings made on Windows clients. An engine that
  agrees only with recordings made on the Mac is not a pass.
- **FR-009**: The engine MUST take only the recording and the data files of its build as inputs (the
  data file and the drop-site list, both under FR-004). It MUST NOT need the game installed, running or reachable, nor a display, a network or a person.
- **FR-010**: Every simulation MUST be compared with every checkpoint of the recording, on every
  quantity and every player. The verified length is the run of agreeing checkpoints from the start;
  any tolerance is forbidden.
- **FR-011**: The meaning of each checkpoint quantity MUST be established by this project before it
  counts as evidence. A quantity not understood is reported as such, and the verified length says
  which quantities it rests on.
- **FR-012**: Nothing dated after the last agreeing checkpoint MAY be published, and the publication
  MUST state that clock and the first difference.
- **FR-013**: The same recording, data and engine version MUST give byte-identical results on every
  machine the engine runs on.

### Gates

- **FR-014**: The work MUST proceed through these gates, in order. Each ends in a written result and a
  decision by the owner to go on, change course or stop, and no work of a later gate starts before.
  One exception: the readings of FR-021 MAY be taken at any time on working recordings, because
  broadcasts disappear. Nothing is built on them before the gate that needs them.

  | Gate | Question | Passed when |
  | --- | --- | --- |
  | G0 | Is there anything to work with? | The record of FR-001 exists; the binary's simulation code is readable without circumvention; the copy, its data file and an examination set of the same build, Windows recordings included, are held; their checkpoints decode |
  | G1 | Do we understand the starting state? | From the recording and the data file of its build, the first checkpoint is reproduced for every player of every examination recording |
  | G2 | Can we follow an economy? | The first five minutes are reproduced on at least half of the set-aside recordings, and the cost so far allows an estimate of the whole |
  | G3 | Can we follow a fight? | At least half of the set-aside recordings are verified past their first unit lost in combat |
  | G4 | Can we follow a match? | The share SC-002 sets is verified to the end |
  | G5 | May it be published? | FR-016 is answered |

- **FR-015**: Each gate MUST carry an effort limit fixed when the previous one is passed; the owner
  fixes G0's, which has none before it. Reaching the limit without passing is itself a result and goes
  to the owner; it is never extended silently.
- **FR-016**: Before any result of this engine is shown to anyone but the owner, or any of its source
  is made public, the owner MUST rule on: the legal position, with professional advice recommended;
  whether the source may be public; where the engine runs, since the deployed service may not hold
  the data file (FR-004), while the owner's target since 2026-12-31 is the application's own server; and
  the constitutional amendments this needs, at least for the engine's
  language (II), recomputation (IV), intellectual property (X) and portability (XII).

### Calibration on broadcast matches

- **FR-021**: A reading MAY be taken from a public broadcast of a match by watching it in the platform's
  own player. Each reading MUST record the video, the position in it, the game clock shown, the value,
  who read it and when. The pairing of a video with a recording MUST be shown by the players, the date
  and the map, and by readings that agree with that recording's checkpoints; a pairing with a
  disagreement is dropped, never adjusted. Only a reading taken at the instant of a checkpoint can agree
  or disagree: between two checkpoints a stock may take any value. Nothing of the video itself, no image
  and no sound, MAY be downloaded, kept or committed.
- **FR-022**: The recordings of the examination set are third parties' matches. They MUST be fetched
  from the publisher only, as a fixed list chosen for a stated reason, never by following a player or
  on a schedule; MUST NOT exceed the 40 the owner approved on 2026-12-27; MUST be kept whole and out of
  this repository; and MUST be in the processing register.
- **FR-023**: A quantity the checkpoints only sum MUST be checked against broadcast readings before
  it is published: at least each separate stock and the population.

### Living beside engine 1

- **FR-017**: Engine 1 MUST work, be tested and ship without this engine, and MUST NOT read anything
  it produces.
- **FR-018**: Every published value MUST name the engine that produced it, and this engine's values
  MUST carry its version, the build and the verified length.
- **FR-019**: Every fact engine 1 proves for a match MUST be checked against this engine's result. A
  contradiction withholds this engine's result for that match and is recorded as a defect in one of
  the two.
- **FR-020**: This work MUST NOT add load, code or risk to the capture path (constitution I).

### Key Entities

- **Behaviour description**: how one mechanism of the game works, in the project's words, with its
  build, confidence and confirming checkpoints.
- **Checkpoint**: the game's own numbers for one player at one instant, read from the recording.
- **Examination**: one recording simulated by one engine version, with the verified length and the
  first difference.
- **Examination set**: the recordings of one build, split between those used while working and those
  set aside for the gates.
- **Broadcast reading**: a value read from a public video of a match, with its video, position, clock,
  reader and date, tied to the recording of the same match.
- **Verified length**: the clock of the last checkpoint before the first difference.
- **Gate result**: the measure, the effort spent and the owner's decision.

## Success Criteria _(mandatory)_

### Measurable Outcomes

- **SC-001**: For every recording examined, the owner reads in one report how much of the match is
  verified and what first went wrong.
- **SC-002**: At G4, at least 80 % of the set-aside recordings of the target build are verified to
  their last checkpoint.
- **SC-003**: The count of published facts dated after the last agreeing checkpoint is zero.
- **SC-004**: The count of published facts that contradict one proven by engine 1 is zero.
- **SC-005**: A match is simulated without the game, faster than the match itself lasted.
- **SC-006**: The same recording simulated on two different machines gives identical results.
- **SC-007**: The count of files in this repository's history containing decompiler output, game
  files or values extracted from the data file is zero.
- **SC-008**: Stopping the programme at any gate leaves engine 1 and the site working unchanged.

## Assumptions

- The owner lawfully holds the installed Mac copy. Its build and what its strings show were recorded
  by feature 009; whether it was updated since is checked at G0.
- The target build is the one of the installed copy. The recordings fetched on 2026-12-27 are of that
  build and carry checkpoints. That they were made on Windows clients is inferred from who played
  them, and G0 confirms it.
- The owner accepts that G2, not this specification, decides whether the goal is realistic.
- The project stays non-commercial (constitution X).
- Published descriptions of the file formats and of the checkpoints, `librematch/genie` included, may
  be read as documentation and cited. No code is taken from genie, whose licence and origin the owner
  did not choose to take on.

## Out of Scope

- Driving a running game by program, reading its memory or modifying it (FR-002 says what the owner may
  do by hand), and any use of CaptureAge's interface or credential.
- Approximating what cannot be simulated. An estimated fight is what the existing viewers do, and is
  not what this engine is for.
- Computer players, custom scenarios, campaigns and restored games.
- Drawing the match on a map. This feature produces facts; a viewer is another feature.
- Anything engine 1 proves (feature 008).

## Dependencies

- **008**: engine 1, its proven facts and its checkpoint reader.
- **009**: the feasibility and reverse-engineering reports this feature rests on, in
  `docs/research/`.
- **The owner**: the record of FR-001 and one decision per gate.

## Risks

- **It may simply not be reachable.** One wrong rounding early in a match spoils everything after it.
  G1 and G2 exist to learn that cheaply.
- **Legal exposure.** The publisher's usage rules, on which the whole site relies to show game
  content, forbid reverse engineering. The exposure therefore reaches the site and not only this
  engine. FR-003, FR-004, FR-006 and FR-016 limit it and do not remove it.
- **Losing the match between binary and recordings.** The next game update separates them within
  weeks. Fixing the set early costs little; missing it means starting again on the next build.
- **Exact only on the owner's machine.** The data file cannot be deployed, so a working engine may
  still be unable to serve the site; FR-016 decides.
- **Maintenance without end.** Every game update can change a routine. User Story 3 measures it.
- **Pulling effort from what already works.** Engine 1 ships first, and no gate of this engine blocks
  it.
