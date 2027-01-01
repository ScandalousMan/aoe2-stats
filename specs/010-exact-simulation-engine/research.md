# Phase 0 research: exact simulation engine

**Plan**: [plan.md](./plan.md) | **Spec**: [spec.md](./spec.md) | **Date**: 2026-12-30

No routine was decompiled and the game's data file was not opened for this document: the record of
FR-001 is not confirmed. Everything below comes from recordings, public sources and the state of the
owner's machine. Measurements on recordings use the 24 `working` recordings of the examination set;
the 13 set aside were not opened. Labels are 009's: DEMONSTRATED, DOCUMENTED, INFERRED, UNKNOWN.

## R1. What G0 already holds

| G0 asks for | State on 2026-12-30 |
| --- | --- |
| The copy studied | Held, checksums verified. Game build 188329; the installed copy is still the same Steam build, 26272505, so nothing has been separated yet |
| Its data file | Held beside it, checksums verified, unopened |
| An examination set of the same build | 37 recordings of at most 40, checksums verified; 24 `working`, 13 `set-aside`, more than the third FR-007 asks for |
| Checkpoints decode | Yes on all 24 working recordings: build 188329, one checkpoint every 500 syncs, 15,644 player samples. This closes 009's unknown on whether this build still writes them |
| The record of FR-001 | **Draft. The owner has not confirmed it.** |
| Simulation code readable without circumvention | **Unknown.** It cannot be looked at before the record is confirmed |
| Windows recordings | See R2 |

**Decision**: G0 is not started over. The plan lists only what is missing.

## R2. The Mac copy is not known to compute like the Windows game

DOCUMENTED: a [report of 2026-10-29](https://forums.ageofempires.com/t/mac-mac-version-cannot-play-with-windows-at-all-not-even-on-lan-and-buyers-are-not-told-before-purchase/290942)
on the publisher's forum, on this very build, quotes the publisher's support: there is no crossplay
for the Mac version. Its author found that the two clients use different API hosts. This is one
user's report of an email, not a statement published by the publisher.

Two consequences, both INFERRED:

1. **FR-008 is probably met.** The set was found through the match history of the Windows pool, which
   Mac players do not enter. It says "not made on the Mac", not "made on Windows": that pool also
   has consoles. A recording whose player broadcast from a PC is the stronger case.
2. **Nothing obliges the two builds to agree to the last bit.** A shared lockstep pool would have
   forced it. Its absence is what one would see if they did not agree, and also what a business
   decision would look like.

**Decision**: the first experiment of the programme is to play a Windows-pool recording in the
owner's Mac game, as any player would (experiment E1, [quickstart.md](./quickstart.md)), and compare
the stocks on screen with that recording's checkpoints to the end.

- **It follows to the end**: the Mac copy reproduces such a match, and the largest technical
  risk of ADR 0003 falls.
- **It departs**: a perfect reading of the Mac copy would not be enough. The owner decides at G0
  between stopping, going on knowing it, and studying a Windows copy, part of which 009 reports as
  encrypted and which FR-002 would then leave unavailable.
- **The game refuses the file**: nothing is learned, and the plan falls back on what the code shows
  about its arithmetic once it may be read.

**Withdrawn by the owner on 2026-12-31**: they report that replays fail almost every time in the Mac
version, so a failure would not tell a different calculation from a bug, and the work must not depend on
that game running. The risk above is therefore carried, not removed. What can still show it: the code's
arithmetic (R6), then the checkpoints of the working recordings, at G1 and G2, later and at a higher
cost than E1. The Mac copy is still the one studied, at rest.

**Rationale**: it needs no decompilation, costs the owner under an hour and can end or redirect the
programme before any reading. **Alternative rejected**: finding out at G2, after the engine is
written.

## R3. What the checkpoint's words mean

FR-011 lets a word count as evidence only once this project has established its meaning. The published
meanings (009's report, §6) were tested against the working recordings.

| Word | Published meaning | Evidence here | Standing |
| --- | --- | --- | --- |
| 0 | sleeping objects | zero on all 15,644 samples | `constant`: nothing shows what it counts |
| 1 | the four stocks, summed | 008 and 009; twelve broadcast readings | established |
| 2 | sum of master ids | when word 6 rises by one, the commonest changes are 122, 216, 123, 592, 218 and 590: villager variants in published unit lists | corroborated |
| 3 | sum of object states | first values are consistent with 2 for a finished object and 0 for a foundation; later values are not explained | `not_established`; first values only |
| 4 | sum of amounts held | not tested | `not_established` |
| 5 | always 0 | zero on all samples | `constant` |
| 6 | live object count | moves by one with word 2 as above; on the working recordings, falls by one with word 2 falling by 594, the sheep. This does not explain the early decreases 009 could not: on the committed recordings word 2 falls by 1,142 or 1,243 there | corroborated, as "objects the player owns", not population |
| 7 | sum of positions, times 100 | not tested | `not_established` |
| 8 | player id | the slot, on all samples | established |
| 9 | action terms | not tested | `not_established` |
| 10 | sum of object ids | on the working recordings, on 40 isolated villager creations, its rise is the new object's id: across each match those never decrease with time. Not so on the committed recordings, see below | `not_established` since 2027-01-01: a contradicting sample moves a word back (data-model.md) |

Master ids are matched to unit names from published lists, not from the data file.

**On the three committed recordings** (measured 2027-01-01,
`scripts/research/009-native-simulation/tests/test_checkpoints.py`), a villager creation was counted
where, between two checkpoints of one player, word 6 rises by one and word 2 by a published villager
id. Word 10's rise is then positive every time, but is not always above every such rise at an earlier
checkpoint of the match:

| Recording | Villager creations counted | Not above an earlier one |
| --- | --- | --- |
| 500546441 | 35 | 3 |
| 504695319 | 52 | 9 |
| 511523321 | 33 | 0 |

The count does not say which of the two rises is not an id, and one high value can account for
several. The definition cannot isolate a creation: a checkpoint holds sums, so two creations and a
loss also raise word 6 by one, and a unit created and another lost leave it unchanged. The 40
creations of the working recordings were counted on 2026-12-30 and are not what the test asserts.

Words 2, 6 and 10 together are therefore **consistent with** what was created or lost, and which
object, when one thing changes between two checkpoints, but the checkpoints cannot show that only one
thing changed. They remain far more diagnostic than the sum of stocks, and are available without a
line of engine.

**Decision**: the examiner compares all eleven words from the first day. A word that is not
established can shorten the verified length and never lengthen it, and the report names the words
the length rests on ([contracts/examination-report.md](./contracts/examination-report.md)). The
measurement is repeated as a test on the committed recordings before `docs/data-sources.md` §2 is
changed, because a living fact there needs one.

## R4. G1 is not only the starting state

The first checkpoint falls at 8.7 to 8.9 s of game time in 20 of the 24 recordings, and as late as
37.4 s. By then players have issued between 24 and 158 commands per recording, 957 in all, 534 of
them moves. Word 7 is published as a sum of positions. So reproducing the first checkpoint "for
every player" needs villagers and scouts that have already walked to the right place.

ADR 0003 read movement after gathering and production. That order cannot pass G1.

**Decision**: G1 is worked in two steps, and the gate itself is unchanged.

- **G1a, counts**: words 0, 2, 5, 6, 8 and 10 of the first checkpoint, and word 1 where nothing has been
  gathered. Starting objects, their ids, what was queued and placed.
- **G1b, motion**: words 3, 4, 7 and 9. Word 3 is here because an object that walks or works may change
  state. Movement on open ground, the step loop, the random generator.

More than half of the commands before the first checkpoint are moves, so an engine without motion that
stopped at the first order it cannot carry out would rarely reach that checkpoint. G1a is therefore measured
with a diagnostic run, which goes on past such an order and marks what it could change as not
computed ([contracts/engine-command.md](./contracts/engine-command.md)). A word lost that way is left to
G1b: G1a may confirm fewer words than it lists.

G1a is an internal marker, never a pass. ADR 0003 is corrected in the same change as this plan.

**Alternative rejected**: narrowing G1 to the counts. It would postpone the hardest question, exact
movement, past the gate built to ask it cheaply.

## R5. Size of the problem

A match of the working set is about 50,000 to 416,000 simulation steps, most of them 13 ms long.
SC-005 therefore gives about 13 ms per step, for hundreds of objects, on one core. The step lengths
vary between and within matches (13, 15, 16, 18, 20, 25 ms are common), so the engine must take each
step's length from the recording and never assume one.

## R6. Language and arithmetic

**Decision**: the engine is written in Rust; the examiner in Python.

- **Rationale**: the game computes in 32-bit floats. Rust does the same operations, never merges a
  multiplication and an addition on its own, and is fast enough for R5. It is already installed here.
- **Rules for FR-013**: no call to the platform's mathematical functions (sine and its
  like may differ between systems), no fused operation unless the code studied has one, no iteration over
  unordered collections, no thread, no clock, no environment read inside a step.
- **A thing to look for first**: compilers for Apple's processors may merge a multiplication and an
  addition where the Windows build does not, which changes the last bit. Whether the Mac copy does is
  visible in the code as soon as it may be read, and it explains E1 whichever way it goes.
- **Alternatives rejected**: Python (R5, and 32-bit arithmetic is awkward and slow); C++ (merging
  depends on compiler flags, and undefined behaviour threatens FR-013).

**Amended 2027-01-01.** Whether the two builds of the game round alike is unknown; what the reading found
is in the private repository. The engine must therefore be able to compute both ways. A merged operation
is refused everywhere except through one function of `numeric/`, governed by one constant of the source:
never an option of the command, so that a commit still has one behaviour (FR-013) and `engine_version`
says which arithmetic ran. Two commits that differ by that constant are compared on the working
recordings; the choice is made before a gate, never by one.

## R7. Tools for reading the binary

**Decision**: Ghidra, run locally, one routine at a time and never the whole binary (009 saw whole
analyses time out). Its [12.2 release](https://github.com/NationalSecurityAgency/ghidra/releases)
needs JDK 25; on Apple silicon its
[guide](https://github.com/NationalSecurityAgency/ghidra/blob/master/GhidraDocs/GettingStarted.md)
has the native part built with Gradle. Neither Ghidra, a Java runtime nor Gradle is installed;
downloading them needs the owner's yes, with
the published checksum verified.

**Rejected**: IDA Free, whose decompiler runs in the vendor's cloud and would send it the code; a
debugger on the running game (FR-002).

## R8. An assistant that reads the code sends it out

FR-003 forbids decompiler output in any "artifact, log, issue or pull request", and FR-004 forbids
uploading the data file's values. An assistant that reads a decompiled routine sends that text to its
model provider, and the session transcript is written on this machine. The spec, ADR 0003 and the draft
legal record do not mention it. This is not a detail of implementation: it decides who can do the
reading.

**Decision**: it goes to the owner before the first routine, as part of the record of FR-001. The
plan is written for the recommended answer:

- the data file is only ever read by programs; no value of it is printed to an assistant's session;
- decompiler output may be read by the assistant if the owner accepts it in the record, one routine
  at a time; transcripts stay out of every repository.

If the owner refuses the second point, the owner reads and dictates the behaviour descriptions, and
the limit proposed for G1 is revised before the owner rules on it.

## R9. Keeping the reading and the writing apart

**Decision**: two roles that never share a session. The **reader** sees decompiler output and writes a
behaviour description. The **writer** sees descriptions, published documents and examination reports,
and writes the engine; it never opens the folder that holds decompiler output. FR-005 asks for this in
prose; separate sessions make it checkable.

**Rejected**: one session doing both, faster and impossible to show afterwards.

**Amended 2027-01-01, ruled by the owner**: no more separate sessions. One main session orchestrates, and
each reader or writer task is a subagent of its own, with its own context. What keeps the two apart is
now this: a subagent has one role; the main session never opens `~/dev/aoe2-decompiled` nor asks a reader for
code; a reader hands over its description files and nothing else. A subagent is not watched by the private
repository's hook, so its brief carries the rules. Weaker than two sessions, since one context dispatches
both; each subagent's transcript stays on this machine and can still be checked.

## R10. Making sure the engine does not read the answers

The recording holds both the input and the exam. **Decision**: the examiner gives the engine a copy
whose checkpoint lanes are overwritten, and compares with the original. The copy is written to a
temporary folder, since the engine takes a path, and removed after the run. An engine that reads a
checkpoint then fails instead of passing. The original file is never modified.

## R11. Two machines without moving the data file

FR-013 and SC-006 ask for identical results on different machines; FR-004 and FR-022 keep the data
file and the recordings on the owner's. **Decision**: day to day, the engine is built for both
processor families on the owner's Mac and the outputs compared; the private repository's CI runs only
invented data on Linux. SC-006 itself needs a second machine of the owner's and is measured at G4.

## R12. Effort limits

FR-015 fixes a gate's limit when the previous one is passed; G0 has none before it and needs one now.

**Decision (proposal to the owner)**: count **working days**, a day on which work on the gate was run,
and record the assistant's usage beside them. G0: 3 days, ruled now. G1: 15 days, ruled with
G0's decision. G2 and later are not proposed
here: G1's cost is the only honest basis for them.

**Ruled by the owner**: 3 days for G0 on 2026-12-31, all used by the end of 2027-01-01, then 2 more on
2027-01-01. G0's limit is therefore 5 days. G1: 15 days, ruled on 2027-01-01.

## R13. What stays unknown

- How much of the simulation code is readable beyond the sample of T1020 (gates/G0.md).
- Whether the Mac game plays a recording of the Windows pool at all.
- What words 4, 7 and 9 hold exactly, and the later values of word 3.
- Which mechanisms a 1v1 needs before five minutes; G1 will list them.
