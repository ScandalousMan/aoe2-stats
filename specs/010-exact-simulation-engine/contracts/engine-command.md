# Contract: the engine's command

**Requirements**: FR-004, FR-009, FR-013; edge cases of the spec.

One command, no server, no display, no network.

```text
engine simulate --recording PATH --data-file PATH --dropsites PATH --out PATH [--diagnose]
```

- The data file's place is given by the caller; the engine has no default and never searches for it.
- `--dropsites` is the place of the build's drop-site list, `dropsites.json`, a second file of the
  game's data, under the same rules (settled 2027-01-02): given by the caller, never guessed from the
  data file's place, identified by its checksum, its values never quoted. A `--data-file` that named a
  folder would have let the engine choose what it reads; one option per file does not.
- The output is one line per checkpoint instant and per player, with the eleven words the engine
  computed, then one closing line. A word the engine cannot compute yet is written `-`, never `0`, which
  could agree by accident. Nothing in it carries a date, a path or a duration.
- Its grammar (settled 2027-01-01, as the examiner reads it): ASCII, every line ended by a newline.
  `checkpoint <world_time_ms> <player> <w0> ... <w10>`, in any order; the player is the slot; numbers are
  unsigned decimals without leading zeros. Then one last line, `end complete` or
  `end stopped <clock_ms> <kind>`, either followed by ` diagnostic` in a diagnostic run. The
  kind is one token of letters, digits, `_`, `.` and `-`.
- The recording given is the `.aoe2record`, never an archive. Its checkpoints' world times stay visible;
  their lane words do not.
- What codes 10 to 13 name goes to the error stream, for a person. The examiner keeps the code only.
- The same inputs give the same bytes.

| Exit code | Meaning | Written |
| --- | --- | --- |
| 0 | simulated to the end of the recording | every checkpoint |
| 10 | build not supported; the build is named | nothing |
| 11 | data file or drop-site list missing, or not the one of that build | nothing |
| 12 | kind of match refused: a player who is not human, a game type or mode other than the random map's, a restored game, more than one chapter, a map script that guards an object. Read from the header, never from the map's name; the reason is named | nothing |
| 13 | recording unreadable | nothing |
| 20 | an order or mechanism the engine does not know; the simulation stops there | checkpoints before it, and the clock and kind in the closing line |

An unknown order is never skipped.

**`--diagnose`** is for working recordings while mechanisms are missing. An order whose kind the engine
recognises but cannot carry out yet does not stop it: from there on, each word the order could change is
written `-`, for each player it could change it for. Which words each kind of order can change is a table
in the source, with its reason, and a kind missing from the table stops the run as above. The closing line
says that the run was diagnostic. Without the option the engine never does this.

A message never quotes a value of the data files, chat text or a
player's name. A crash is a defect, never one of these codes.
