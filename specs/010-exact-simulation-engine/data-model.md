# Data model: exact simulation engine

**Plan**: [plan.md](./plan.md) | **Spec**: [spec.md](./spec.md)

Nothing here is stored in the application's database. Entities are files, in the private repository
unless the last column says public.

| Entity | Fields | Rules | Where |
| --- | --- | --- | --- |
| **Study record** (FR-001) | copy, build, checksum, legal reading and weaknesses, who reads the code and what leaves the machine (research R8), owner's confirmation and date | no routine is read before the date is filled | `docs/legal-record.md`, private |
| **Examination recording** | match id, date, map, minutes, build, checkpoint count, SHA-256, split (`working` or `set-aside`), origin (what supports "not made on the Mac") | at most 40; the split never changes; no player is named | `examination/build-188329.json`, private; files on the owner's machine only |
| **Checkpoint** | sync index, world time, and for each player eleven words | read by the examiner, never by the engine (R10) | read from the recording |
| **Word standing** | word number, meaning, `established` / `corroborated` / `not_established` / `constant`, evidence | only `established` words are named as what a verified length rests on | private; summary public in the gate result |
| **Behaviour description** (FR-005) | see [contracts/behaviour-description.md](./contracts/behaviour-description.md) | written by a reader, used by a writer (R9) | `docs/behaviour/`, private |
| **Broadcast reading** (FR-021) | match id, video address, position, game clock, quantity, value, whether it was read at a checkpoint's second, reader, date | only a reading at a checkpoint's second tests the pairing; a pairing with one disagreement is dropped; no image or sound kept | private; count public |
| **Examination** | see [contracts/examination-report.md](./contracts/examination-report.md) | recomputable from recording, data files and engine version | private; summary public |
| **Gate result** (FR-014) | see [contracts/gates.md](./contracts/gates.md) | ends in an owner decision with a date | `gates/`, public |

## States

**Behaviour description**: `draft` → `written` → `confirmed` or `refuted`. An examination confirms or
refutes it, never a second reading. A refuted one goes back to `draft` and keeps its history.

**Word standing**: `not_established` → `corroborated` → `established`. A contradicting sample moves it
back to `not_established`. `constant` is a word with one value in every sample read: it is compared like
the others, proves nothing, and becomes `not_established` at the first sample that differs.

**Gate**: `not_started` → `open` (limit fixed) → `passed`, `failed` or `limit_reached` → owner decision
`go_on`, `change_course` or `stop`. No later gate is `open` while an earlier one has no decision.
