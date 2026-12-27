# Phase 0 — Research: Match reconstruction

**Date**: 2026-11-06 | **Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

Three audits of this repository ran in parallel (the canonical stream and its adapter, the knowledge
base, the analyzer and the web reader), and every measurement below was then re-run by hand against
the three committed reference recordings and their canonical goldens. The scripts were throwaway;
each measurement states what it counted so that a task can turn it into a test.

This document owns the measurements it states until a named task moves the ones that describe the
outside world into `docs/data-sources.md` (R13). It restates nothing that file already holds.

## What the spec assumed, and what the recordings say

| Spec assumption | Verdict | Where |
| --------------- | ------- | ----- |
| Each order names its producing building (Edge Cases, FR-011) | **False of the canonical stream.** Most queue commands name several buildings and the stream keeps the first. | R1 |
| A recorded queue command can be counted as paid until measured (FR-003b) | **Contradicted by the recordings themselves**, before any playback reading. | R2 |
| A later order refused before an age proves the age (FR-006) | **Holds on 3,235 of 3,241 orders**; the six exceptions are one knowledge defect. | R3 |
| A later order can confirm a technology the way it confirms an age | **False.** Orders name the line's base unit after every upgrade. | R15 |
| The winning side is available to FR-010a | **Not in the stream**, and FR-002 forbids the one place it exists. A deduction rule settles it. | R8 |
| Spending on military units needs only `cost` (register) | **The knowledge base has no unit class.** | R10 |
| Population can be priced by the knowledge base (FR-001a) | **The knowledge base has no population field.** | R5 |
| The refuted death heuristic is recorded in `docs/data-sources.md` §2 (FR-012) | **Wrong citation.** It is recorded in 006's spec, User Story and Clarifications on the group-silence observable. | R5 |
| A unit cancellation can be attributed to a building (FR-011) | **No committed recording carries one**, so the rule is written and tested synthetically only. | R7 |
| A unit can be dated from the first command that names it (the owner's rule, 2026-11-15) | **Only as "seen".** A unit no command names is never seen, and the first naming is at or after the unit appears; units entering are counted from the queue. | R16 |
| A unit an enemy attacked and that then does nothing is dead (the owner's rule, 2026-11-15) | **Finds a minority of the silent units.** It is kept as the identified part of an estimate, never as a count. | R16 |

## R1 — Queue commands name several buildings, and the canonical stream keeps one

**Measured.** The pinned engine's queue action carries a list of producing buildings. Counted over
every queue action of each committed recording:

| Recording | Queue actions | Naming one building | Naming two to seven |
| --------- | ------------- | ------------------- | ------------------- |
| 500546441 | 899 | 173 | 726 |
| 504695319 | 810 | 545 | 265 |
| 511523321 | 410 | 187 | 223 |

The adapter emits one `unit-queued` per action carrying the first building only, a narrowing 006's
contract names as known (canonical-events contract, "Two additions") and which cost nothing then,
because no published datum read a building object. Every datum of this feature that is per building
does: ordered production time per building (FR-013), the queue ahead of an age-up (FR-010) and the
attribution of a cancellation (FR-011).

**Decision.** Widen the vocabulary, additively: `unit-queued` gains `building_objects`, every
producing building the command names, in the engine's order. `building_object` stays, equal to the
first, so 006's golden timeline and every existing consumer are untouched. The canonical goldens are
regenerated under the fixtures README's rules, and the register gains the field. This is 006's
vocabulary changed by 008, through the seam that vocabulary exists to provide; principle V is the
reason it is a type change in `packages/core` and not a re-parse in this feature.

**What stays unknown, and settles it.** How the game spreads a command's `amount` over the buildings
it names: one unit in each, the amount in each, or the amount spread over the buildings by some
rule. Spending changes by a factor of the building count between the first two readings, so this is
the first playback reading requested (owner reading O2). A simulation that distributes each unit to
the building that frees first changed none of the single-building contradictions in R2, so the
distribution is not what R2 is about.

**Alternatives rejected.** Reconstructing from the engine's output directly, below the canonical
seam: it re-couples this feature to one engine, which is what 006 FR-015 forbids.

## R2 — The recording holds commands the game refused

This is the finding that orders the plan. FR-003b lets a recorded queue command count as paid until
a measurement says otherwise. The repository already holds that measurement, in two forms.

**Direct evidence: a technology commanded twice.** A technology is researched once. In the three
recordings, 32 technologies are commanded exactly twice by the same participant. 25 pairs are less
than a second apart, nearly all two tenths of a second, and five pairs are age-ups (500546441 player
2's Feudal and Castle Age and player 1's Imperial Age; 504695319 player 2's Feudal and Imperial
Age). The game cannot have accepted both commands of a pair, so the recording keeps a command the
simulation refused. 006's first-occurrence collapse (006 FR-018) already discards the second of each
pair, which is right for a double click and not established for the 7 pairs more than a second apart
(500546441 player 1's technology 213, at 864 s and 1,590 s, is the widest): there, which of the two
the game accepted is not known, and if it was the second, the published click time is wrong.

**Indirect evidence: the queue model contradicts the recording's own proofs.** For each of the 22
age-ups in the committed recordings, the FR-010 model was computed with every recorded order ahead
of the age-up in its Town Center executed, production times from the knowledge base for the
participant's civilisation and team, and no housing pause (which could only make the arrival later).
Then the first later order the game refuses before the new age (R3) was found. In **10 of the 22**,
that proof comes before the modelled arrival, by 16 s to 593 s. The proof is the stronger fact: the
age was reached by then. So the model put work in the queue that was never there.

| Recording | Participant | Age | Modelled arrival is after the proof by |
| --------- | ----------- | --- | -------------------------------------- |
| 500546441 | 1 | Castle | 113 s |
| 500546441 | 1 | Imperial | 593 s |
| 500546441 | 2 | Castle | 164 s |
| 504695319 | 1 | Feudal | 157 s |
| 504695319 | 1 | Castle | 90 s |
| 504695319 | 4 | Feudal | 82 s |
| 504695319 | 4 | Castle | 63 s |
| 511523321 | 1 | Feudal | 16 s |
| 511523321 | 2 | Feudal | 23 s |
| 511523321 | 2 | Castle | 201 s |

One case shows the size. 504695319 player 1 commanded 26 Villagers at one Town Center before
clicking Feudal Age at 496 s; that building can produce at most about 20 in that time. Its Feudal Age
is proven by 641 s, which leaves room for less than one Villager ahead of it.

**Candidate causes**, none established: queue commands refused for want of resources or of queue
space, recorded as the research pairs show refused commands are; cancellations recorded in a form
the adapter does not decode (no committed recording carries a single cancellation action, and the
queue action has an unnamed field taking the values 1 to 4); production times the knowledge base
gets wrong. Housing is not a candidate: it lengthens the queue.

**Decision.**

1. FR-003b's hypothesis is **refuted and retired**, and the spec's FR-003b, Assumptions and
   unresolved decisions were amended in this plan's change to record the measurement. Published, it
   would give age-up arrivals that the recording refutes in 10 of 22 cases, which FR-019 makes a
   defect and SC-001 a failure; under the spec's own discipline (FR-012: a strategy already measured
   and refuted is not adopted), nothing else was possible.
2. Telling an executed command from a refused one becomes the first gate of this feature (G1 in the
   plan). Its inputs are owner readings O1 and O2: the Town Center queue at each age-up click, and
   what a command naming several buildings put in each.
3. Spending (US1) and arrivals (US2) are built behind that gate and published only through it.

**What this costs if the gate cannot be closed exactly.** A refusal for want of resources depends on
the stockpile, and the stockpile depends on income, which the register holds `blocked`. If the
readings show refusals that no observed fact distinguishes, then no exact rule exists for spending
or arrivals and the owner's rule cannot be met for them: that is an arbitration (the plan's
Complexity Tracking names it), not a reason to publish the hypothesis.

## R3 — The age proof rule holds, and found one knowledge defect

**Measured.** For each order in the three recordings, the knowledge base's `age_requirement` for
the participant's civilisation and team was compared with the participant's own age-up clicks. An
order that requires an age the participant has not yet clicked is impossible under FR-006's first
proof rule. Of 3,241 orders with an answer, 6 are: 511523321 player 2 (Sicilians) ordered unit
1658 six times, from 625 s, before clicking Castle Age at 1,130 s, and the knowledge base answers
Castle Age for it.

**Decision.** Two things, both kept:

- The rule is adopted as **P1** (contracts/rules.md), its evidence being this measurement and the
  game's own interface, which offers no command for an entity whose age has not been reached; owner
  reading O3 confirms the Sicilians case in the game.
- The disagreement is a knowledge defect, filed through 006's owner-readings mechanism and fixed by
  a superseding snapshot (006, T851), not worked around here. And the measurement becomes a
  permanent test over every committed recording, because it is a free cross-check of
  `age_requirement` that no other test performs. FR-020 makes `age_requirement` required, so this
  feature also adds it to the `requires_knowledge` of the age-up datum, which turns its gaps
  blocking (006 research D7).

## R4 — The starting state

**Measured** (006 research D1, and `docs/data-sources.md` §2, "Settled: each human player's
starting-attribute array…"): each human player's starting attributes sit at a self-verifying anchor,
and the first four values are read as the four stockpiles. The lobby carries the starting-resources
and starting-age presets, both read into `match-started`; the population limit is in the engine's
output and is not read. Every committed recording has the same presets.

**Decision.**

- **Starting resources** are decoded by the Tier A decoder 006 research D1 sized and left to this
  feature, emitted as the declared `starting-attributes` event, and published at `decoded`. FR-026's
  derivation from the lobby and civilisation is kept as a cross-check, never as a fallback: a
  disagreement is a defect.
- **Starting age** comes from the lobby preset. What each value of it means is read from a
  referenced source and confirmed by the owner (O4); until then a recording whose value is not the
  one confirmed gaps every age-dependent value.
- **Starting units and buildings** are not in the attribute array and the knowledge base has no such
  table. They are a new hand-transcribed knowledge table per build, civilisation and preset, read
  from a referenced source and verified by the owner (FR-026), added through 006's snapshot
  mechanism.
- **Population limit** is read from the lobby into `match-started`, beside the other presets.
- Attribute indices beyond the first four are not interpreted. A candidate meaning (current
  population, population headroom) is adopted only from a referenced source and an owner reading at
  0:00 of a committed recording.

The starting objects of the map (006 research D1, Tier B) stay out of scope (spec, Out of Scope).

## R5 — Population and Town Center idle time: what the recording can settle

FR-012 requires this analysis before any method is chosen. Its conclusion is that **no method is
chosen in this plan.** Two prerequisites are missing and every candidate needs a playback reading.

**Missing knowledge.** The knowledge base carries no population cost and no population space. Five
civilisation effects that touch population are recorded `modelled = no` for exactly that reason (the
Incas, Dravidians, Bengalis, Lithuanians and Saxons effects in the build 188329 snapshot). Both fields
must be added, from a lawful source, through 006's snapshot mechanism, before population can be
computed at all.

**Measured facts about what the stream carries.**

- Commands with unit ids: only move, interact and order (006 canonical-events contract). Even those
  carry an empty id list in a large share of cases: in 500546441, 3,032 of 5,272 moves and 510 of
  1,135 interacts. Why is not established; a reused selection is a candidate.
- Deletions: 82 across the three recordings. 60 delete an object no earlier event names; 20 delete an
  object the same participant had targeted with an interact; 2 delete an object earlier seen as a
  commanded unit or a producing building.
- Placements carry a building type and a position, no object id and no builders.

**Strategies, each a candidate until a playback reading checks it.**

| # | Strategy | Observed facts it uses | Settles | Status |
| - | -------- | ---------------------- | ------- | ------ |
| S1 | A unit commanded at a time is alive then | move, interact, order with ids | a lower bound on the living, never a death | adoptable as a proof (P3); bounds only |
| S2 | A deleted own unit dies at the deletion | `object-deleted` tied to a unit | deaths by deletion | candidate; needs the tie (R6) |
| S3 | A unit no longer commanded is dead | silence | deaths | **refuted** (006 spec, group-silence clarification); never adopted |
| S4 | Production completes at its modelled time unless housed | queue model, population, capacity | births | candidate; depends on R2's gate and on S5 |
| S5 | A house counts from its modelled completion | placement, interact targets on its foundation, construction time | capacity | candidate; the foundation's object id is known only when a builder targets it |
| S6 | An object id first commanded after a queue order is that order's unit | id first appearance, queue model | births at a proven time | candidate; ids are allocated to every object, not only units |
| S7 | A housing pause is the time a queue holds an item and the modelled population equals the capacity | S4 and S5 | idle by housing | candidate; inherits every error of S4 and S5 |
| S8 | Idle by empty queue is the time a building's modelled queue is empty | queue model | idle by empty queue | candidate; depends on R2's gate only |

**What follows.** S8 is the only candidate that needs neither deaths nor capacity, so Town Center
idle time by empty queue is reachable as soon as R2's gate closes. Population needs deaths, and the
recording carries no death except a deletion, so an exact population figure needs a rule that the
owner's readings at stated times confirm — and if no candidate survives those readings, that is an
arbitration (Complexity Tracking), because the spec requires an exact figure. FR-010 also reads idle
time ahead of an age-up, so the age-up arrivals carry a housing rule from the start: **D-HOUSE-0**,
no housing pause ahead of an age-up, a candidate that the 22 age-up readings check.

**Sequencing.** Population and idle time are filed as their own phase, after G1, with the two
knowledge fields and the readings O6 first. Their register entries are added as `planned` in the
change that files their tasks (FR-001a), not now.

**The spec's citation was wrong, and is corrected in this change.** FR-012 cited
`docs/data-sources.md` §2 for the refuted death heuristic; that section records the absence of a
post-game statistics block. The refutation is in 006's spec, in the group-silence user story and its
clarification, and in the group-silence register entry's non-claim, which FR-012 now cites.

## R6 — Tying a deletion to the building it removes

**Measured** (R5): 60 of 82 deletions name an object no earlier event names. A foundation deleted
before anyone works on it is exactly such an object, and it is the one deletion FR-003a refunds.

**Decision.** One proof rule and one deduction rule, both closed:

- **P2**: an object that a building-scoped order names (a queue or a research issued from it) is a
  building of the type that order states, standing at that time.
- **D-TIE-1** (candidate): a deleted object is the participant's most recent untied placement when
  the participant's own interact targeted it within a stated window after that placement and no
  other placement intervened. The window is fitted on the owner's reading of three deletions (O5)
  and not before.
- Every other deletion is reported, as FR-003a requires, with the candidate placements and the
  refund each would have given; the refund hypothesis (**D-REFUND-1**: a foundation deleted before
  construction began is refunded in full, anything else nothing) changes a published value only
  through a tied deletion.

## R7 — Cancellations

No committed recording carries a unit cancellation, and the adapter's cancellation payload layout is
unproven (006 canonical-events contract). The rule is written, because FR-011 forbids leaving one
unattributed: **D-CANCEL-1**, a cancellation of unit _u_ and count _n_ is attributed to the
participant's building with the most recently queued, not yet started, items of _u_, removing from
the end of its queue, and never more items than are unstarted there (FR-017). It is tested on
synthetic streams, and the rule's record says no recording has exercised it. It is not an
arbitration: what it lacks is a recording that carries one, so that the payload layout the adapter
guards (006 canonical-events contract) is proven and the rule can be checked. Owner reading O7 asks
for one. Until then the adapter emits no cancellation event, so the rule settles nothing, and the
reconstruction's limits say so. Research has no observed cancellation at all (spec, Edge Cases), and
R2 shows its consequence.

## R8 — The winning side

The stream carries resignations and the final clock, and no outcome (006 canonical-events contract;
`docs/data-sources.md` §2 on the post-game block). The match result exists on the API's match rows,
and FR-002 forbids that input.

**Decision.** **D-WIN-1**, adopted: the winning side is the one team none of whose members
resigned, when every member of every other team resigned before the match ended; otherwise no
winning side is established and FR-010a's winning-side clause does not apply. Its evidence is the
meaning of the command itself: a resignation is a defeat, and a match in which every member of every
other team is defeated is won by the team that remains. No ruling is needed for that. Its limit is
stated on the record: a match ended any other way (every building and unit destroyed, a disconnect)
establishes no winner, and the clause then does not apply. In the committed recordings it establishes
a winner in all three (the 2v2 ends with both members of one team resigning). The fixtures README
records no result, so the match rows' result is not used even to corroborate it (FR-002 would not
forbid that, but a corroboration read from production needs the owner).

**The attack clause of FR-010a** reads an interact command whose target is the researching
building's object, issued by a participant of another team. Interact is the only command class
whose target is an object; 46, 49 and 34 such commands target another participant's producing
building in the three recordings, so the clause is exercised. Commands that carry no target (attack
move, formation) are invisible to it, and the rule's record says so.

## R9 — Technologies and buildings controlled

Two kinds of condition have no observed completion and no rule in the spec beyond FR-007's
requirement that one exist.

- **A technology researched** (Kamandaran, Szlachta Privileges, Perfusion, and every unit upgrade,
  R15). The confirming order of FR-010 has no lawful analogue: it would need prerequisites, which
  the register holds `blocked` (FR-024), and R15 shows a unit upgrade leaves no trace in later
  orders either. **D-TECH-1**, on the owner's ruling (spec Clarifications, Session 2026-11-06; FR-007a):
  an executed research counts completed at its modelled arrival when the recording demonstrates
  that nothing prevented it. The obstacles the recording can show are enumerated: a resignation
  before the arrival; the owner's own deletion of the researching building before it (the building
  object is named by the research order, so a matching `object-deleted` is readable); an enemy
  command targeting that building between the click and the arrival, neutralised only by an order
  issued from the building after the arrival, which proves it stood. The rule's record names the
  obstacle it cannot show, a cancellation, so the value is exact under that stated limit and never
  under an unstated one. Neither the optimistic reading (completed unless resigned) nor the
  pessimistic one (never researched) was accepted: the first assumes, the second refuses to look.
  In the committed recordings the rule decides the Persians' Kamandaran in 504695319 (commanded at
  36:01) and the training time of 665 units ordered after a line upgrade (R15).
- **Buildings controlled** (Saxons' discount per Town Center or Castle, the Cumans' second Town
  Center in the Feudal Age). **P2** proves a building standing at each order issued from it, and
  nothing proves a completion or a destruction. Candidate **D-CONTROL-1**, written by applying the
  owner's FR-007a discipline to this condition, deferred by the owner on 2026-11-10 until it is
  re-derived in the light of feature 009's findings: a building counts as
  controlled at an order's time when an earlier order issued from it proves it stood, and no enemy
  command has targeted it since that proof; a building targeted since its last proof counts again
  only from its next proof; the starting Town Center counts from the start. A placed building from
  which no order was ever issued never counts, because the recording never showed it finished, and
  the rule's record says so. What the rule cannot show: a destruction with no enemy command in the
  recording, and a building that stood but was never used.

## R10 — Military units

The register's method for the military share reads "units the knowledge base classes as military",
and the knowledge base has no class: selectors are explicit identifier lists, never class names.

**Decision, on the owner's ruling (spec Clarifications, Session 2026-11-06; FR-001b).** The
classification is a knowledge fact and goes into the knowledge base, as one class per unit per
build, in three values: `economic` (Villagers in every form, fishing ships, trade units),
`military` (combat units) and `neither` (Monks, Missionaries, transport ships, the King). The
military share counts `military` only; `neither` is in no figure. A unit without a class gaps the
share. The classes are transcribed from a referenced source and the ruling, not inferred from a
producing building.

## R11 — Market transactions and other resource movements

Selling and buying at the Market moves resources and is reconstructable in principle (the price
moves deterministically with every player's transactions), but it is an exchange, not an order.
**Decision**: excluded from spending. The register's method says so, so a reader does not take the
figure for net resource flow. Tribute is not in the stream at all.

## R12 — The reconstruction is a package of its own, with its own version

**Decision.** A new workspace package, `packages/reconstruction`, depending on `aoe2stats-core` and
`aoe2stats-knowledge` only. It is pure: a canonical stream and a snapshot in, a reconstruction out.
Its version fills the identity's `reconstruction_engine` slot, which 006 reserved for it, and which
the reproduce path today refuses whenever it is not `not-applicable`.

- It is declared on `apps/analyzer`'s own manifest, because the deployed function installs only what
  the analyzer declares (006 plan, Technical Context, the 2026-09-04 fault).
- It cannot live in `apps/analyzer`: the rules registry and the invariants are library code that the
  golden and synthetic tests exercise without an application.
- It cannot live in `packages/knowledge`: the knowledge base never decides which condition held
  (spec, The owner's rule); this package does.

**Rules are data, like the register.** The closed sets of proof rules and deduction rules live in one
TOML file inside the package, loaded with the standard library, with a generated view and a drift
test exactly like the register's (006 research D6). A rule carries its evidence, the owner's ruling
where it rests on one, its playback readings, and a status; only an adopted rule may settle a
published value (contracts/rules.md).

## R15 — A queue order names the line's base unit, whatever has been upgraded

**Measured.** After a participant researches a unit upgrade, their later queue orders still carry
the base unit's identifier. 500546441 player 1 researched Crossbowman at 1,078 s and then ordered
unit 4, the Archer, 167 times, and unit 24, the Crossbowman, never; across the three recordings,
not one of the 24 upgrade researches is followed by an order of the upgraded unit, and no upgraded
unit is ordered before its upgrade. The recording names the button pressed, not the unit produced.

**Consequences.**

- There is no proof rule for an upgrade technology from later orders; a candidate "P4" was
  considered and is refuted by this measurement before being written. Every technology is settled by
  D-TECH-1 (R9).
- The production time of an order depends on the line's stage at that moment: an Archer trains in
  35 s, a Crossbowman in 27 s, and the order is the same. Across the three recordings 665 unit orders
  follow an upgrade that changes the training time (Archer to Crossbowman and Arbalester, Skirmisher
  to Elite Skirmisher, Cavalry Archer to Heavy Cavalry Archer). Costs do not change along those lines
  in these snapshots, so spending is untouched, but ordered production time, the queue ahead of an
  age-up and idle time all are.
- The knowledge base knows which unit a technology produces (`upgrades_unit`) and not which unit it
  upgrades from, so the line cannot be walked from an order's identifier. **A line table is a new
  knowledge fact**: per build, the base unit of each line and its stages in order, transcribed from a
  referenced source through 006's snapshot mechanism, like the population fields (R5) and the
  economic-unit list (R10). The reconstruction then prices and times an order at the stage every
  upgrade counted researched (D-TECH-1) by that moment selects.

## R16 — The owner's four estimation rules, measured (2026-11-15)

The owner asked (2026-11-15) for imperfect values while the exact ones wait: a unit exists from its
first command, a producing building from its first order, idle time follows, and an object that was
attacked and does nothing afterwards is dead or destroyed. Each was measured on the three committed
canonical goldens before the spec was amended (spec, Clarifications, Session 2026-11-15). The
script was throwaway, like the others; each row says what it counted.

**What "named" and "targeted" mean here.** A unit is _named_ when its object id is in the unit list
of a `units-commanded` event of its owner. Only three command classes ever carry a non-empty list:
`move`, `interact` and `order`; in the three goldens no other class does. A unit is _targeted_ when
an `interact` event of a participant of another team has its object id as the target. A producing
building is named by each `unit-queued` or `research-queued` event that states it.

**Rule 1, a unit exists from its first command.**

| Recording | `move` with an empty unit list | `interact` with an empty unit list | Commands with ids that name several units |
| --------- | ------------------------------ | ---------------------------------- | ----------------------------------------- |
| 500546441 | see R5 | see R5 | 2,013 of 3,109 |
| 504695319 | 1,985 of 2,827 | 432 of 1,096 | 910 of 1,556 |
| 511523321 | 932 of 2,038 | 199 of 661 | 885 of 1,708 |

Per participant, the distinct units ever named against the units ordered (the sum of `count` over
`unit-queued`, refused commands included, so the true share named is higher than the ratio shown;
the named side includes the starting units):

| Recording | Slot | Units ordered | Distinct units named | Named exactly once |
| --------- | ---- | ------------- | -------------------- | ------------------ |
| 500546441 | 1 | 399 | 342 | 20 |
| 500546441 | 2 | 509 | 399 | 55 |
| 504695319 | 1 | 435 | 202 | 38 |
| 504695319 | 2 | 316 | 235 | 40 |
| 504695319 | 3 | 236 | 198 | 41 |
| 504695319 | 4 | 277 | 200 | 26 |
| 511523321 | 1 | 174 | 143 | 12 |
| 511523321 | 2 | 236 | 169 | 26 |

So the first command cannot count units. Whether it also dates them late can be probed without any
other source: for each named unit, take the earliest clock at which any object with a higher id
appears anywhere in the stream (as a commanded unit, the target of an `interact`, a producing
building or a deleted object). Where that clock precedes the unit's own first command, the unit's
first command came after a later-numbered object was already in play:

| Recording | Named units with a higher id seen earlier | Median gap | Ninetieth percentile |
| --------- | ----------------------------------------- | ---------- | -------------------- |
| 500546441 | 483 of 741 | 38 s | 505 s |
| 504695319 | 642 of 835 | 69 s | 489 s |
| 511523321 | 205 of 312 | 41 s | 311 s |

That gap is a lateness only if object ids are allocated in increasing order of creation. The
recordings are consistent with it (each later Town Center has a higher id than the starting one) and
nothing here proves it, so it is filed as an open question and no estimate rests on it. What is
established is weaker: a unit is first named at or after it appears.

**A unit list can name a building.** In the three goldens, 11, 9 and 15 object ids are both in a
command's unit list (classes `order` and `interact`, never `move`) and the producing building of an
order. So an id from which an order is issued is a building, whatever lists name it (spec FR-030).
A building that produces nothing and is named in a unit list cannot be told from a unit.

**Decision.** The first and last command naming a unit are published as the interval it was _seen_
(P3 already adopts "alive when commanded"): an exact fact about commands, so an observed datum and
not an estimate (R17). Units entering are counted from the production queue (strategy S4 of R5),
which gives a count and a modelled time for every unit ordered, named or not.

**Rule 2, a producing building exists from its first order.** It is proof P2, already adopted. The
goldens hold 33, 72 and 32 producing buildings, counted on the stream as it is today, which keeps
the first building of each command (R1); the widened stream can only show more. Every building a
command names counts as seen. A building that produces nothing never issues an
order, so the rule gives no house and no population capacity; the estimates use the lobby's
population limit instead, which is observed.

**Rule 4, attacked and then silent.** Per participant: the named units an enemy command ever
targets; of those, the ones their owner names again after the last targeting, and the ones never
named again, which the rule counts lost; then the named units whose last naming is more than five
minutes before their owner's exit, and how many of those no enemy command targeted at or after that
last naming.

| Recording | Slot | Named | Ever targeted | Named again after | Never again (rule: lost) | Silent over 5 min before exit | Of those, never targeted since |
| --------- | ---- | ----- | ------------- | ----------------- | ------------------------ | ----------------------------- | ------------------------------ |
| 500546441 | 1 | 342 | 77 | 52 | 25 | 160 | 144 |
| 500546441 | 2 | 399 | 89 | 58 | 31 | 242 | 214 |
| 504695319 | 1 | 202 | 67 | 25 | 42 | 155 | 122 |
| 504695319 | 2 | 235 | 48 | 19 | 29 | 135 | 109 |
| 504695319 | 3 | 198 | 52 | 13 | 39 | 133 | 105 |
| 504695319 | 4 | 200 | 50 | 34 | 16 | 139 | 126 |
| 511523321 | 1 | 143 | 51 | 29 | 22 | 67 | 58 |
| 511523321 | 2 | 169 | 58 | 24 | 34 | 89 | 67 |

The rule is not the one 006 refuted. That one needed damage, which is unobservable, and then counted
every silent unit; this one needs an enemy command on the unit, which is observed. But it errs both
ways and the table shows the larger way: three quarters or more of the long-silent units were never
targeted, and a silent unit is a Villager left to gather as readily as a dead soldier. Losses to
automatic target acquisition, patrols, attack-moves and fire from buildings carry no target at all.
The smaller way: a targeted unit that survived and was never individually selected again is counted
lost.

For producing buildings, an enemy command targets 11, 14 and 9 of them. Four in each recording
issue an order after the last targeting; 7, 10 and 5 never do, and the rule counts them destroyed.
A building that fell out of use and was targeted once is among them.

**A second, independent trace of losses.** A participant cannot hold more population than the
lobby's limit. Counting births from the queue and removing only the identified losses, a
participant who keeps producing at the limit must have lost units that nothing identifies. That
excess is an estimate of its own (spec FR-033). It needs the population each unit occupies, a
knowledge field R5 already says is missing; an identified loss names an object of no known type,
so it is counted for one.

**Deletions are not read.** A deleted unit should leave the living population, and 006's FR-014
forbids blending a deletion into any inferred quantity; its register entry repeats it. The
estimates therefore ignore deletions and state the error. R5 counted how few deletions name an
object earlier seen as a commanded unit or a producing building, so the cost is small on these
recordings. Lifting FR-014 for this one use is the owner's decision.

**Nothing in the recording scores these estimates.** The checkpoints feature 009 found carry a
truncated sum of stocks; their sixth word is not a count of a player's units and buildings
(`docs/data-sources.md` §2). The only oracle is the game's playback: the population figure at
stated times, and the units and buildings lost, if the playback's end-of-match statistics report
them, which reading O6.1 asks. Those figures are not like for like with the estimates (the game's
buildings lost covers every building, the estimate producing buildings only), so each recorded
error says how the two differ.

**Where each estimate errs**, which its non-claim must state (spec FR-029):

| Estimate | Errs high when | Errs low when |
| -------- | -------------- | ------------- |
| Units entering, from the queue | refused commands are counted (R2), until G1 | a unit appears without an order (a civilisation effect); a converted unit is never named by its new owner |
| Identified losses | a targeted unit survives and is never named again; a deleted unit had been targeted | the loss has no targeting command: most of them |
| Population excess | units entering are overcounted (refused commands) or dated early (a housing pause); a civilisation effect raises the limit and the knowledge base does not model it | the participant is below the limit: nothing is forced |
| Living population | losses are missed below the limit; a deleted unit stays; refused commands are counted below the limit | a targeted unit that survived is counted lost; an identified loss dated late is removed on top of an excess already removed for it; a lost unit that occupied less than one is counted for one |
| Idle periods | a housing pause held items the model had already completed, so the modelled queue reads empty | refused commands fill a queue that was in fact empty, until G1 |
| Buildings destroyed | an obsolete building was targeted once | the building fell to units that were never ordered onto it |

**What this gives D-CONTROL-1, without re-deriving it.** The owner deferred that rule until after
feature 009. One measurement is recorded for that day: a building that issues an order after an
enemy targeting stood throughout, if an object id is never reused, which is stronger than the
candidate's "from its next proof". Twelve buildings in the goldens are in that case.

## R17 — Where an estimate lives, and what keeps it away from the exact values

**What is exact is not an estimate.** When an object was first and last seen is computed exactly
from observed commands, so it is an `observed` datum, as 006 classes its own first-occurrence
reading of age-up commands; `derived` is 006's word for what is computed from reconstructed state.
006's FR-010 requires an inferred value to be
worded so it cannot be read as a measurement, and this is one. The two seen data are published
beside the participant's other data, computed outside the estimates sub-package, and the estimates
read them.

**The tier and the block already exist.** 006 publishes one inferred datum, the group-silence
episodes, under the document's inferred data, with a confidence and a non-claim, and its validator
already confines such data there and keeps stronger tiers out. The estimates are new data in that
place. No new block, no new validator rule for the tier.

**The method lives in the register entry**, as the group-silence thresholds do, and not in the rules
registry: that registry holds rules that settle an exact value, and its contract refuses a rule that
names a confidence. An estimation method is neither a proof nor a deduction.

**The code lives in the reconstruction package, behind a one-way wall.** The estimates need the
order fold, the queue mechanics and the knowledge base's production times, all of which the package
has or will have. They sit in their own sub-package, which the modules producing reconstructed
values never import; a test walks the imports and fails if one does, and a second test compares the
reconstructed block with the estimates computed and not computed (spec FR-028, SC-012).

**The queue mechanics are shared, the policies are not.** How a queue advances is arithmetic. Which
commands were executed and how a command spreads over its buildings are policies: the exact path
takes them from adopted rules (G1), the estimates take interim ones until then (spec FR-031). The
shared queue item therefore holds whether it was executed as a plain value its caller supplies; the
settlement that decided it belongs to the exact path alone. The interim policies are four, each
stated in the register entry and each replaced by what its row names:

| Interim policy | States | Replaced by |
| -------------- | ------ | ----------- |
| execution | every recorded unit order is counted; a research counts once, at its first occurrence (006 FR-018) | D-EXEC-1 |
| distribution | each unit of a command goes to the named building whose modelled queue ends soonest | D-DIST-1 |
| state | an age is in force from the modelled completion of its age-up item in the same queue model; no other condition changes a production time | D-AGE-1 and the settled state |
| occupancy | an object of no known unit type (an identified loss, a unit that changed owner) occupies one population | a method that gives an object id a unit type, if one is ever measured |

None of the four is evidence about the game. Each is a stated assumption of an estimate, which is
what the `inferred` tier is for, and each error direction is in R16's table.

**A breach withholds the estimate, not the document.** The reconstruction's invariants refuse a
document; a living population that goes negative is dropped with its population excess and the
document says why (spec FR-034). It cannot pass the limit, by construction. Otherwise a defect in an estimate would block an exact value, which is the
dependency FR-028 forbids, by another road.

**The error is recorded, not asserted.** A playback reading that differs from an estimate is
written beside the reading with the difference (spec FR-037). The test fails when a reading has no
recorded difference, never when the difference is large.

## R18 — The recording announces each age reached (2026-12-27)

**Finding.** When a player reaches an age, the game writes a message into the recording's chat stream.
Prompted by reading `aoe.jisaksson.com`, whose viewer uses it, then measured here on the three
committed recordings: every one of the 22 age-ups clicked is followed by its announcement.

| Recording | Age-ups clicked | Announced after the click |
| --- | --- | --- |
| 500546441 | 6 | 6 |
| 504695319 | 12 | 12 |
| 511523321 | 4 | 4 |

For 11 of the 22, the announcement comes the unmodified research time (130, 160 or 190 seconds) after
the click, to the tenth of a second. The others come later, as a queue ahead of the research would
make them, or earlier, as a research-speed bonus would; neither cause was checked.

**How to tell it from a player's message.** The text is in the recorder's language (504695319 is in
German), so it is not read. The operation's JSON carries a second text field, `messageAGP`. In all 22
announcements it begins `@#N<player_id,N`, where N is the participant. One message imitates an
announcement: in 511523321, at 0.1 s, the visible text names the Imperial Age, `messageAGP` is empty
and no click precedes it. Its origin is not known.

**What it replaces.** R2's and D-AGE-1's reason to model arrivals, and the arrival half of the O1
readings. It does not tell which queued items the game executed, so gate G1's question stands for
spending.

**Also found.** The adapter emits these 22 messages, and the imitation, as chat sent by the
participant.

## R19 — The total of the four stocks, confirmed on screen (2026-12-27)

Feature 009 corroborated the checkpoints' stock total only at the first checkpoint. A broadcast match
of build 188329 was paired with its recording and read at sixteen moments; the result and its limits
are in `docs/data-sources.md` §6 ("A broadcast match, paired with its recording"). It supports
publishing the total (FR-045). At 07:18 the screen shows a population of 19 where the object count of
the nearest checkpoint is 34, so that count is not the population.

## R13 — Where the new measurements live

The measurements in R1 (queue commands naming several buildings), R2 (refused commands kept in the
recording), R5 (empty unit-id lists, deletions naming unseen objects), R15 (orders name the
line's base unit) and R16 (which command classes carry unit ids) describe the recording format, an outside-world subject, so a task moves each into `docs/data-sources.md` §2 under a test
that asserts it, and this file becomes their record of origin. The age-proof consistency of R3 is a
property of the knowledge base against the recordings, asserted by its test and recorded nowhere
else.

## R14 — Performance budget

SC-008 bounds the analysis at twice today's time, and **no baseline exists**: the repository measures
peak memory over the stream (`packages/replay-engine/tests/test_extract_limits.py`) and no elapsed
time. The first phase records the baseline over the committed recordings before any reconstruction
code lands, in a test that later phases must keep green. [2026-11-15: no figure is committed; the
first phase builds the timing harness, and later phases compare the same run with and without the
new code, since a timing taken on one machine cannot be compared on another (T909).] The reconstruction is one pass over the
stream plus a knowledge query per distinct (entity, civilisation, state), memoised; the memory
ceiling of 003's analysis contract binds it as it binds the stream.

## What remains unknown

- Which recorded commands the game executed (R2), and how a command naming several buildings
  distributes its amount (R1). Owner readings O1, O2.
- Whether any exact rule distinguishes a refused command from an executed one. If not, an
  arbitration (R2).
- The meaning of the lobby's starting-age values and of the attribute array past its fourth value
  (R4). Owner reading O4 and a referenced source.
- Whether any candidate population rule survives the readings (R5). Owner readings O6.
- Why so many move and interact commands carry no unit ids (R5).
- Whether object ids are allocated in increasing order of creation, and never reused (R16). A test
  over the goldens can refute it; only the game can confirm it.
- How an object id gets a unit type (R16). Without it the estimates count units of no type.
- How far each estimate is from the game (R16). Owner readings O6.
