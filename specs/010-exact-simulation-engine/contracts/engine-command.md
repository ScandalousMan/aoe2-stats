# Contract: the engine's command

**Requirements**: FR-004, FR-009, FR-013; edge cases of the spec.

One command, no server, no display, no network.

```text
engine simulate --recording PATH --data-file PATH --out PATH
```

- The data file's place is given by the caller; the engine has no default and never searches for it.
- The output is one line per checkpoint instant and per player, with the eleven words the engine
  computed, then one closing line. Nothing in it carries a date, a path or a duration.
- The same inputs give the same bytes.

| Exit code | Meaning | Written |
| --- | --- | --- |
| 0 | simulated to the end of the recording | every checkpoint |
| 10 | build not supported; the build is named | nothing |
| 11 | data file missing, or not the one of that build | nothing |
| 12 | kind of match refused: computer player, scenario, scripted map, restored game | nothing |
| 13 | recording unreadable | nothing |
| 20 | an order or mechanism the engine does not know; the simulation stops there | checkpoints before it, and the clock and kind in the closing line |

An unknown order is never skipped. A message never quotes a value of the data file, chat text or a
player's name. A crash is a defect, never one of these codes.
