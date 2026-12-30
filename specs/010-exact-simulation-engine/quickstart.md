# Quickstart: verifying the programme, gate by gate

**Plan**: [plan.md](./plan.md) | **Contracts**: [contracts/](./contracts/)

Paths beginning with `~` are on the owner's machine. The engine and the examiner live in the private
repository, `~/dev/aoe2-engine`.

## Before G0 ends

1. **What is held is intact.** Both commands print only `OK` lines.

   ```bash
   (cd ~/dev/aoe2-calibration/build-188329 && shasum -a 256 -c SHA256SUMS)
   ```

   ```bash
   (cd ~/dev/aoe2-calibration/recordings && shasum -a 256 -c SHA256SUMS)
   ```

2. **The record is confirmed.** The box of the private `docs/legal-record.md` is ticked and dated by
   the owner, and it says who reads the code and what leaves the machine (research R8).

3. **E1: the Mac game plays a Windows-pool match** (research R2). The owner, in the installed game,
   with automatic updates held back:
   1. take a `working` recording of about twenty minutes that includes fights;
   2. copy its `.aoe2record` out of the zip into the game's recordings folder, leaving the zip alone;
   3. play it to the end at the highest speed, stopping about every two minutes and in the last minute
      to note the clock and one player's four stocks;
   4. note any "out of sync" message, and who resigns and when.

   *Follows*: every noted sum fits the checkpoints around it, and the end matches the recording.
   *Departs*: a sum fits neither neighbour nor anything between, or the game says so. Repeat once on
   another recording before believing either.

4. **The code can be read.** After 2 only: Ghidra shows a readable step loop, and a count of the
   simulation routines that are readable, unreadable or protected.

5. **The examiner can fail.** On its own tests it rejects an altered order, an altered checkpoint and
   an engine that copies what it is given.

6. **The boundary holds.** The check of this repository passes, and fails on a planted file.

## G1 to G4

1. Run the examiner on the working set until the gate's measure is met there.
2. Commit the engine, then run the gate on the set [contracts/gates.md](./contracts/gates.md) names.
3. Run it again, and once built for the other processor family: the outputs are identical.
4. Write the gate file and stop. The next gate waits for the owner's decision.

At G4, add the second machine (SC-006) and the time against the match's length (SC-005).

## At any time

Stopping changes nothing here: no package, application or workflow of this repository depends on the
private one (SC-008).
