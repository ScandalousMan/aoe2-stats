# The proof and deduction rules

<!-- GENERATED FILE. Do not edit. -->

This file is generated from `rules.toml`, the only place a rule is written. Regenerate it with `uv run python -m aoe2stats_reconstruction.rules`; a test fails when the two diverge.

## Proofs (7)

### `P0`

- status: adopted
- settles: team
- statement: the team the header records for a participant is that participant's team
- evidence: 006 canonical-events contract (team)
- readings: none

### `P1`

- status: adopted
- settles: age
- statement: an order of an entity whose age requirement, for the participant's civilisation and team, is N proves that the participant had reached age N by the order's clock
- evidence: specs/008-match-reconstruction/research.md R3
- readings: none
- limits: nothing is proven from a snapshot without a prerequisites table, nor when the civilisation's own tree does not offer the ordered thing, or gives it, or a same-named thing of its kind, a lower age; nothing is proven from a thing whose required age a game announcement contradicts anywhere in the match

### `P2`

- status: adopted
- settles: controlled
- statement: an order issued from a building proves that the building stands at the order's time, and is of the type the order states
- evidence: 006 canonical-events contract (producing building)
- readings: none
- limits: nothing is proven unless the match's snapshot names the stated type as a building

### `P3`

- status: adopted
- settles: alive
- statement: a unit commanded with its id is alive at the command's time
- evidence: specs/008-match-reconstruction/research.md R5, S1
- readings: none

### `P5`

- status: adopted
- settles: present
- statement: an order of a unit, a research or a placement proves that each building the knowledge base states the ordered thing requires, for the participant's civilisation, was there by the order's clock
- applies: a building an ordered thing requires
- evidence: the help strings, as docs/data-sources.md section 6 records them, transcribed in the build's prerequisites table
- readings: none
- limits: the building may have been converted rather than built by the participant; the game may have refused the order, which proves no spending; nothing is said of when the building was finished or of anything after the order; nothing is proven from a thing whose required age a game announcement contradicts anywhere in the match

### `P6`

- status: adopted
- settles: researched
- statement: an order of a unit, a research or a placement proves that each technology the knowledge base states the ordered thing requires, for the participant's civilisation, had been researched by the order's clock
- applies: a technology an ordered thing requires
- evidence: the help strings, as docs/data-sources.md section 6 records them, transcribed in the build's prerequisites table
- readings: none
- limits: the game may have refused the order, which proves no spending; nothing is said of when the research completed; nothing is proven from a thing whose required age a game announcement contradicts anywhere in the match

### `P7`

- status: adopted
- settles: present
- statement: a research order proves that the building the knowledge base makes that research at was there by the order's clock, when it names exactly one, the participant's civilisation has it, that civilisation's own tree places the research, its unit line's nodes included, at that building alone, and neither answer depends on the match state
- applies: the building a research was ordered from
- evidence: the knowledge base's producing building for the research and the civilisation's own tree (006 knowledge-base contract, produced_at and available_to; the vendored pack's trees)
- readings: none
- limits: nothing is proven when an earlier unit order states another type for the object ordered from; the building may have been converted; the game may have refused the order; a building a researched technology can replace by another is not proven, since the object ordered from may be the replacement (the Malay Dock and Harbor); nothing is said of anything after the order; nothing is proven from a thing whose required age a game announcement contradicts anywhere in the match

## Deductions (8)

### `D-AGE-1`

- status: candidate
- settles: age
- statement: an age-up is reached at its computed arrival when a later order proves the new age (P1); without one it is not reached, unless FR-010a's resignation clause holds
- ruling: specs/008-match-reconstruction/spec.md Clarifications, Session 2026-11-03
- readings: none

### `D-HOUSE-0`

- status: candidate
- settles: housing
- statement: no housing pause precedes an age-up
- evidence: the age-up readings (owner reading O1)
- readings: none

### `D-TECH-1`

- status: adopted
- settles: researched
- statement: an executed research counts completed at its modelled arrival when no observable obstacle occurred: no resignation of its owner before the arrival, no deletion of the building by its owner before the arrival, and no enemy command targeting the building between the click and the arrival, unless a later order from that building proves it stood (FR-007a)
- applies: the completion of a research the participant ordered, at its modelled arrival
- evidence: the owner's ruling of spec Clarifications, Session 2026-11-06
- ruling: specs/008-match-reconstruction/spec.md Clarifications, Session 2026-11-06
- readings: none
- limits: an obstacle the recording cannot show: a destruction of the building by a fight, which the recording carries no outcome of

### `D-CONTROL-1`

- status: candidate
- settles: controlled
- statement: a building counts as controlled at an order's time when an earlier order from it proves it stood (P2) and no enemy command has targeted it since; after a targeting, from its next proof; the starting Town Center from time 0
- ruling: owner, 2026-11-10, re-derived in the light of feature 009's findings; then the owner's acceptance of this application of FR-007a (research R9)
- readings: none
- limits: a destruction of the building that no command shows

### `D-CANCEL-1`

- status: candidate
- settles: cancellation
- statement: a cancellation of a unit applies to the building with the most recently queued unstarted items of that unit, taking them from the end of its queue
- evidence: synthetic streams until a recording carries a cancellation (owner reading O7)
- readings: none

### `D-TIE-1`

- status: candidate
- settles: tie
- statement: a deletion is the latest untied placement its owner targeted within a window
- evidence: owner reading O5
- readings: none

### `D-REFUND-1`

- status: candidate
- settles: refund
- statement: a deletion tied to its placement (D-TIE-1) is refunded in full when no villager command named that foundation between its placement and its deletion, which is read as construction never having begun; when one did, or when the deleted building is any other than a foundation, it is refunded nothing. A command counts as a villager command only when every unit it names is shown by the recording to be a villager, and as naming the foundation when its target is the foundation's object
- evidence: the owner's rulings of spec Clarifications, Sessions 2026-11-03 and 2026-11-18
- ruling: specs/008-match-reconstruction/spec.md Clarifications, Sessions 2026-11-03 (the hypothesis) and 2026-11-18 (the observable)
- readings: none
- limits: the canonical stream gives no produced unit a class, emits no starting object and does not carry the unit ids a placement command lists, so no command is shown to come from a villager; nothing shows a deleted building was still a foundation; so the rule cannot yet be computed from a recording (T983, open owner arbitration). Builders sent by the placement command itself do not count as a villager command in the observable as ruled, so such a foundation counts as unstarted and is refunded

### `D-WIN-1`

- status: adopted
- settles: winner
- statement: the winner is the team with no resignation, when every other team's members all resigned; otherwise there is no winner
- evidence: the meaning of the Resign command (research R8)
- readings: none
- limits: a match ended otherwise establishes no winner; commands that name no object (a move or an interact with an empty unit list) show neither a team's survival nor its loss, so they are never read as either
