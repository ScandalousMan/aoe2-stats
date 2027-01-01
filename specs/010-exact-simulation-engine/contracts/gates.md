# Contract: gate results

**Requirements**: FR-014, FR-015, FR-016, SC-007, SC-008. One public file per gate, `gates/G<n>.md`.

Each file holds: the question; the measure against the spec's "passed when"; the engine version; the
number of gate runs so far, since every run on the reserved set wears it out; effort spent against the
limit; what is not known; the next limit proposed; the owner's decision, in their words, dated.

| Gate | Counted on | Needed |
| --- | --- | --- |
| G0 | the checklist in [quickstart.md](../quickstart.md) | every line answered, E1 included |
| G1 | all 37 recordings | first checkpoint, all players, all eleven words, on 37 |
| G2 | the 13 set aside | every checkpoint of the first five minutes, on at least 7 |
| G3 | the 13 set aside | verified past the first unit lost in combat, on at least 7 |
| G4 | the 13 set aside | verified to the end, on at least 11 |
| G5 | the owner | FR-016 answered |

For G3, the instant of the first unit lost comes from the engine's own run, and counts only if it is
earlier than the verified length. A match without a loss in combat is not counted as a pass.

The output does not carry that instant yet: it is added to engine-command.md when G3 is planned.

At a gate the engine is built from the reported commit just before the run, by the command that runs
the gate, since nothing else ties a program to its commit. A run is recorded before the engine starts,
so one that crashes counts.

A set-aside recording the engine refuses (code 12) counts as not passed, and the gate file says how many
were refused.

A gate file names no player, holds nothing derived from the binary, and describes mechanisms only by
name.
