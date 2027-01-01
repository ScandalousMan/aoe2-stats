# Contract: the examination report

**Requirements**: FR-010, FR-011, FR-012, SC-001; research R3 and R10.

The examiner hides the checkpoints from the engine, runs it, and compares its output with the original
recording. It shares no code with the engine.

| Field | Content |
| --- | --- |
| `match`, `build`, `split` | from the manifest |
| `engine_version` | commit; at a gate, uncommitted changes under `engine/` or `examiner/` are refused |
| `checkpoints_total` | in the recording |
| `verified_checkpoints` | agreeing checkpoints counted from the start; all players, all eleven words, exact equality |
| `verified_until_ms` | world time of the last of them; absent if none |
| `rests_on` | the `established` words |
| `first_difference` | world time, player, word, expected, computed; the lowest player then word if several |
| `run_by_word` | for each word, its own run from the start, and where that run ends: world time, player, expected, computed (or `-`); the lowest player if several. A diagnosis, never a verified length |
| `stopped` | the engine's exit code and closing line when it did not reach the end |
| `defect` | a crash, an unknown code, or an output that contradicts its code. Such a run has no verified length |
| `no_verified_length` | the reason, when there is none (rules 4 and 8, or a defect) |
| `gate`, `withheld` | the gate named; that rule 5 withheld something |

Rules:

1. No tolerance and no option that adds one.
2. An agreement after a difference counts for nothing.
3. A player who has resigned is compared for as long as the recording carries a lane for them.
4. A recording with missing or unreadable checkpoints has no verified length, and the report says why.
   One is due at each multiple of the checkpoint interval. A recording of several chapters is refused
   here, before the engine sees it.
5. On a `set-aside` recording, `first_difference`, `run_by_word` and the closing line in `stopped` are
   withheld; only the verified length and the exit code are written. Otherwise the reserved set becomes a second working set.
6. The examiner must fail on its own tests: an altered order, an altered checkpoint word, and an
   engine stand-in that copies the checkpoints it is given.
7. A word written `-` is a difference. So is a missing line, or an extra one, which spoils the checkpoint
   at or after its time, or the last one.
8. A diagnostic run has no verified length, and the report says so; only `run_by_word` is read from it. It
   is refused when a gate is named.

What is public is the summary in the gate result: match, total, verified length, and for `working`
recordings the first difference.
