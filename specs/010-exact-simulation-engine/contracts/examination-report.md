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

Rules:

1. No tolerance and no option that adds one.
2. An agreement after a difference counts for nothing.
3. A player who has resigned is compared for as long as the recording carries a lane for them.
4. A recording with missing or unreadable checkpoints has no verified length, and the report says why.
5. On a `set-aside` recording, `first_difference` and `run_by_word` are withheld and only the verified
   length is written. Otherwise the reserved set becomes a second working set.
6. The examiner must fail on its own tests: an altered order, an altered checkpoint word, and an
   engine stand-in that copies the checkpoints it is given.
7. A word written `-` is a difference.
8. A diagnostic run has no verified length, and the report says so; only `run_by_word` is read from it. It
   is refused when a gate is named.

What is public is the summary in the gate result: match, total, verified length, and for `working`
recordings the first difference.
