# Feature Specification: Match reconstruction — what each player ordered, spent and reached, proven from the recording

**Feature Branch**: `008-match-reconstruction`

**Created**: 2026-10-18

**Status**: Draft

**Input**: User description: "Feature 008 — deterministic reconstruction of a match from its
canonical event stream and the versioned knowledge base. The engine computes every reconstructed
result correctly for every civilisation. Where the recording proves the state at an order, the value
is exact; where it cannot, the published value is an interval whose two bounds the recording proves,
never a point estimate and never a gap."

## Context

Feature 006 built the foundations and stopped at the reconstruction boundary on purpose: the truth
tiers and their register, one canonical event vocabulary whichever parser runs, and a versioned
knowledge base that prices and times every unit, building and technology for a stated build and
civilisation. Its own specification names the reconstruction as the next feature and calls it 007.
That number now belongs to the deployment-storage feature, so the reconstruction is 008; 006's
task T777 renames the references.

Four data are written in the register as `planned` and wait for this feature: what each participant
spent, how much production time they ordered at each building, when each of their age-ups arrived
by the model, and what they spent on military units. Each one is priced or timed by the knowledge
base for the participant's civilisation and team, on the recording's build.

The owner's goal (2026-10-18) is that the engine computes these results **correctly, for every
civilisation**. 006's Phase 8 brings every civilisation to zero blocking gaps in the knowledge base.
This feature turns that knowledge into published values, and the hard part is not the arithmetic.

### A recording proves less than it seems to

A recording is a command log (006, Assumptions). It says that a player queued a unit, placed a
building or clicked an age-up. It never says that the building was finished, that the research
completed, that a building survived, or that production was not paused because the player ran out
of houses. Several published values depend on exactly those facts:

- **An age reached** decides every age-scaled bonus: a Goths infantry discount, a Persians Town
  Center speed, a Hindustanis Villager price. The age-up click is observed; its completion is not.
  A research order also has no observed cancellation (006, canonical events: only unit orders carry
  one), so a clicked age-up may never have completed.
- **A technology researched** decides every bonus conditioned on it: Kamandaran, Szlachta
  Privileges, Perfusion.
- **Buildings standing** decide Saxons' Foot Soldiers discount per Town Center or Castle
  controlled. Placements are observed; completions and destructions never are.
- **When production actually ran** decides an age-up's arrival: an age-up waits in its Town Center's
  queue behind every Villager ordered before it, and a queue stops while the player is housed.

The recording still proves a great deal. A later order the game refuses before an age proves that
age was reached by then. An order issued from a building proves that building stood at that moment.
A unit ordered at a building cannot have started before that building's earlier orders finished.

### Two engines (the owner's ruling, 2026-12-27) — read this first

This feature is now **engine 1: it publishes only what the recording proves**. A second engine that
re-runs the match exactly is feature 010 (`docs/adr/0003-two-reconstruction-engines.md`). What this
specification says elsewhere applies as this table narrows it:

| Part | Standing |
| --- | --- |
| US3, US5; FR-002, FR-005, FR-006, FR-008, FR-014, FR-015, FR-017, FR-018, FR-021 to FR-024, SC-002, SC-005 to SC-008 | in force, for proven values |
| The two observed "seen" data of FR-027, FR-030 and US6 scenario 1; the starting resources the recording decodes (FR-026) | in force |
| US7, FR-041 to FR-048, SC-016 to SC-019 | added by this ruling |
| US2, FR-010, FR-010a, FR-016 | **replaced** by FR-042: the recording states each arrival, so nothing is modelled |
| US1, US4; FR-001, FR-001a, FR-001b, FR-003 to FR-003b, FR-007, FR-007a, FR-009, FR-011 to FR-013, FR-019, FR-020, FR-025, SC-001, SC-003, SC-004, SC-009, SC-010 | **paused**: they need a hypothesis. Engine 2 is where these values must come from |
| The five estimates of US6; FR-028, FR-029, FR-031 to FR-040, SC-011 to SC-015 | **paused**, for the same reason |

A paused part publishes nothing and is worked on by nobody. Its text and tasks stay, so that lifting
the pause is a decision and not a rewrite. The code phase 2 delivered stays too. Of its deduction
rules only D-WIN-1 is in force: a team is the winner when every member of every other team resigned.
D-TECH-1 is adopted in the registry but paused with FR-007a, and settles nothing published; the others
are candidates.

### The owner's rule (amended 2026-11-03)

The knowledge base never decides which condition held; this feature does. **Every published
reconstructed value is one exact value, never an interval, a midpoint or a probability.** Where the
recording proves the state at an order, the value follows from that proof. Where it does not, the
state is settled by a written deduction rule (the owner's ruling, or a rule carrying evidence that
the game behaves that way), and the value names the rule. A rule is a claim: each one is checked
against the game's own playback (FR-019), and a playback reading that disagrees is a defect in the
rule, never a tolerance. Nothing is settled silently: an assumption that is not written down as a
rule is not allowed. This supersedes the interval rule recorded in 006's Clarifications, Session
2026-10-18, for this feature.

### Estimates beside the exact values (the owner's ruling, 2026-11-15)

The exact figures wait on a person: gate G1 on playback readings, and anything engine-exact on
feature 009. Meanwhile the owner wants to understand most of what happened in a match, and accepts
values that are not perfect for that. So this feature also publishes a small set of **estimates**:
when each object a participant commanded was first and last seen, how many units and producing buildings
they probably lost, roughly how much population they had, and when their producing buildings stood
idle.

An estimate is not a weaker reconstructed value. It is published at 006's `inferred` tier, under a
name that says it is an estimate, with a confidence and a statement of what it does not claim (006,
FR-010 and FR-010a). The owner's rule above is untouched: no reconstructed value reads an estimate,
and an estimate that disagrees with a playback reading is a measured error to record, not a defect
that blocks publication. The unit-loss count itself stays non-determinable (006, FR-004); what is
published is a named approximation of it. What the commands show exactly, when an object was first
and last seen, is published as what it is: an observed fact, not an estimate.

The owner's four starting rules (2026-11-15), as the committed recordings amended them
(`specs/008-match-reconstruction/research.md` R16):

- **A unit exists from the first command that names it.** Kept, as the span over which commands
  name the unit. It is not a birth: a unit is first named at or after it appears, by how much is
  not established, and a unit no command names is never seen. The count and time of units entering
  come from the production queue instead.
- **A producing building exists from the first order issued from it.** Kept as written.
- **Idle time follows from those two.** Kept for producing buildings, the Town Center first: the
  time a building's modelled queue is empty between its orders.
- **A unit or producing building that was attacked and does nothing afterwards is dead or
  destroyed.** Kept, with "attacked" read as the one thing a recording shows of an attack, an enemy
  command that targets the object. It finds few of the losses, so the population limit adds an
  excess no command identifies.

## Clarifications

### Session 2026-12-27

- Q: What does the first engine show? → A: Only what can be deduced with certainty, without
  reconstruction: a unit, building or technology that is ordered implies that its prerequisites were
  built or researched (FR-041, FR-043).
- Q: What becomes of the hypothetical rules and the estimates? → A: Out of engine 1, paused. This
  suspends the ruling of 2026-11-15 without revoking it.
- Q: May values be calibrated without the owner playing recordings back? → A: Yes, from matches that
  players broadcast, paired with their recordings (`docs/data-sources.md` §6). The readings this
  feature asked the owner for are paused with what they served.
- Q: Does the recording state when an age was reached? → A: Yes. Found on 2026-12-27 and measured on
  the committed recordings (research R18): all 22 age-ups are announced by the game. This corrects
  the statement above that completion is never observed.

### Session 2026-11-18

- Q: What in the recording shows that a foundation's construction began (FR-003a)? → A: A villager
  command naming that foundation before its deletion. Builders sent by the placement command itself
  are not covered by this observable, and the rule states that limit.
- Q: A participant's starting units are unknown: is the estimated living population published
  without them? → A: No. The population series and the excess are withheld, and the document says
  why, until the starting units are known (FR-031).

### Session 2026-11-15

- Q: The exact figures wait on playback readings and on feature 009. May imperfect values be
  published meanwhile, and where? → A: Yes, in this feature, as a new user story, at the `inferred`
  tier. Spending and age-up arrivals stay exact, and an estimate never feeds an exact value (US6,
  FR-027, FR-028).
- Q: Idle time of what? A recording has no event for a Villager running out of work. → A: Of every
  producing building, the Town Center first. Idle Villagers are not attempted (FR-035, Out of
  Scope).
- Q: "A unit an enemy attacked and that does nothing afterwards is dead" marks few units on the
  committed recordings (research R16). How are losses estimated? → A: That rule gives the identified
  losses; the population limit adds an estimated population excess wherever the estimated living
  population would pass it. Each is published as an estimate of its own, never as a count of units
  lost (FR-032, FR-033).
- Q: Is a unit born at the first command that names it? → A: No. Decided in planning on the
  measurement, stated to the owner in the same session and not contested: units entering are
  counted from the production queue, and the first command gives a unit the identity a loss needs
  (FR-030, FR-031, research R16).
- Q: 006's register records that an approximation of unit losses is not acceptable. Is one now? →
  A: Yes, under its own name and tier. The owner chose to publish the estimates when asked with
  that record stated. The count itself stays non-determinable (FR-039).
- Q: Do the estimates read explicit deletions? → A: No. Decided in planning: 006's FR-014 keeps
  deletions out of every inferred quantity, and lifting it is the owner's to ask for. A deleted
  unit stays in the estimated living population, and the non-claim says so (FR-036).

### Session 2026-11-06

- Q: The military share needs a class per unit, and the knowledge base has none. Villagers, fishing
  ships and trade units are economic; combat units are military; what are Monks, Missionaries,
  transport ships and the King? → A: Neither. Units are in three classes: economic, military, and
  neither; the military share counts the military class only, and the neither class is in neither
  figure. The class per unit is a knowledge fact, transcribed per build.
- Q: A technology has no confirming order, ever (an order names the line's base unit after every
  upgrade). Does a researched technology count as completed at its modelled arrival (optimistic) or
  never (pessimistic)? → A: Neither is exact. The reconstruction MUST demonstrate that nothing
  prevented the research from completing before it counts the technology as researched: the
  command was executed, the participant had not resigned before the modelled arrival, the
  researching building was not deleted by its owner before it, and either no enemy command targeted
  the building between the click and the arrival or an order issued from that building after the
  arrival proves it still stood. A technology for which that cannot be shown counts as not
  researched, and the value names what was missing (FR-007a).

### Session 2026-11-03

- Q: Should "resources spent" mean what the orders committed, or what the player actually paid
  (refunds, possibly refused commands)? → A: What the player actually paid, as one exact value: a
  refund is applied by a written hypothesis (a foundation deleted before its construction began is
  refunded in full, otherwise nothing), and the hypothesis is named in the document (FR-003,
  FR-003a, FR-003b).
- Q: Where the recording does not prove a condition (an age reached, a technology), is a value an
  interval between the possible answers, or one exact value? → A: One exact value, always. The
  condition is settled by a written deduction rule and the value names it; no published
  reconstructed value is an interval (The owner's rule, FR-007, FR-008).
- Q: When is an age-up reached? → A: At its click, plus the production of every order ahead of it in
  the same building, plus its research time for that civilisation with every bonus that applies.
  It counts as reached if a later order that requires the new age confirms it. Without such an
  order it counts as not reached, unless a resignation ends the match within 60 seconds after the
  computed arrival and either the researching building was not targeted by an enemy attack command
  between the click and the computed arrival, or the participant who clicked it is on the winning
  side (FR-010, FR-010a).
- Q: Must each participant's starting state (units, buildings, resources) be known? → A: Yes. It is
  derived from the recording's lobby settings and the participant's civilisation through the
  knowledge base; where the mode or the civilisation leaves a doubt, the owner verifies the values
  in the game, and nothing is guessed (FR-026).
- Q: Population and Town Center idle time depend on deaths and house completions, which the
  recording does not carry. What is published? → A: Both are required as exact figures. The method
  is not chosen yet: the possible deduction strategies are analysed first, however advanced the
  logic, and each candidate rule is checked against the game's playback before it is adopted
  (FR-001a, FR-012).

## User Scenarios & Testing _(mandatory)_

### User Story 1 - See what a player spent, priced for their own civilisation (Priority: P1)

A player opens the analysis of one of their matches and sees, for each participant, the resources
they spent by resource, and the part of it spent on military units, priced with every bonus their
civilisation and their team actually had at the moment of each order.

**Why this priority**: it is the first reconstructed number, it is what every later analysis builds
on, and it is the one the owner's goal names first: correct for every civilisation.

**Independent Test**: analyse a committed reference recording and compare each participant's
spending with the golden fixture, built by hand from the recording's orders and the knowledge base,
and checked against what the game itself reports when the recording is played to its end (FR-019).

**Acceptance Scenarios**:

1. **Given** a recording where a Malians player builds a Dock, **When** it is analysed, **Then** the
   Dock is priced with the Malians wood discount, and the spending names the effect applied.
2. **Given** a Goths player who orders infantry before and after clicking Feudal Age, **When** it is
   analysed, **Then** each order is priced at the discount of the age in force at that moment, with
   Feudal in force from the age-up's arrival (US2, FR-010), and the order names what settled it.
3. **Given** a participant whose ally's team bonus lowers a cost, **When** it is analysed, **Then**
   the bonus is applied, because the team is read from the recording itself.
4. **Given** a participant who cancels queued units, **When** it is analysed, **Then** the
   cancelled units are subtracted from the spending.

---

### User Story 2 - See when each age-up arrived, and how sure that is (Priority: P1)

A player sees, for each participant, when each age-up was clicked (observed, already published by
006) and when it arrived by the model, as one exact time, with what settled it: an order that
confirms the new age, or the written rule that counts it reached or not reached.

**Why this priority**: age-up timing is the single most-used figure in match review, and it is the
clearest case of the owner's rule: the click is observed, the arrival is reconstructed, and the two
must never be confused.

**Independent Test**: for each age-up in each committed recording, the modelled arrival equals the
arrival time the game reports when the recording is played back (FR-019), and an age-up counted as
not reached is one the game shows as not reached.

**Acceptance Scenarios**:

1. **Given** an age-up clicked with nothing ahead of it in its Town Center, **When** it is analysed,
   **Then** the arrival is the click plus that civilisation's research time, with every speed bonus
   that applies.
2. **Given** an age-up clicked behind three queued Villagers, **When** it is analysed, **Then** the
   arrival is after those three Villagers' production times.
3. **Given** a later order the game refuses before the new age, **When** it is analysed, **Then**
   the age-up counts as reached and names that order as its confirmation.
4. **Given** no later order confirms the age and no resignation ends the match within 60 seconds of
   the computed arrival, **When** it is analysed, **Then** the age-up counts as not reached, and
   every later order is priced at the previous age.
5. **Given** a resignation that ends the match 40 seconds after the computed arrival, with the
   researching building never targeted by an enemy attack command, **When** it is analysed,
   **Then** the age-up counts as reached and names that rule.

---

### User Story 3 - Every reconstructed value says how it was settled (Priority: P2)

A reader of the analysis, or of the published document, can tell for any reconstructed value what
settled each condition it depends on (an order that proves it, or a written deduction rule), and
which knowledge snapshot and effects priced it.

**Why this priority**: a value settled by a rule nobody can see is an estimate wearing a disguise.
006's provenance spine already requires every value to carry where it came from; this extends it to
what settled each condition.

**Independent Test**: for any reconstructed value in a published document, follow its provenance to
the orders and rules that settled each condition and to the snapshot identity, and recompute the
value by hand.

**Acceptance Scenarios**:

1. **Given** a value whose condition no order proves, **When** a reader inspects it, **Then** it
   names the deduction rule that settled the condition and the facts the rule used.
2. **Given** a value whose condition an order proves, **When** a reader inspects it, **Then** it
   names that order.

---

### User Story 4 - The view shows a modelled value as modelled (Priority: P2)

The match analysis view shows each reconstructed value next to the observed ones, as one number
labelled as modelled, and lets a player see whether a condition was proven by an order or settled by
a rule.

**Why this priority**: the published document is correct without it, but the owner's goal is a
player seeing correct results, and a modelled value shown as if it were read from the recording
would undo the separation at the last step.

**Independent Test**: render the analysis of each committed recording and check that every
reconstructed value appears labelled as modelled, apart from the observed ones, in light and dark
themes.

**Acceptance Scenarios**:

1. **Given** an age-up, **When** the view renders it, **Then** the observed click and the modelled
   arrival are shown apart, and an age-up counted as not reached says so.
2. **Given** a value withheld by a blocking knowledge gap, **When** the view renders it, **Then** it
   says what is missing, as 006 already does for gaps.

---

### User Story 5 - The same recording always reconstructs to the same result (Priority: P3)

An analysis recomputed with the same parser, knowledge snapshot and reconstruction version yields
the same bytes, and a new reconstruction version publishes a new analysis rather than overwriting
the old one.

**Why this priority**: 006 already guarantees it for everything it publishes (FR-040 to FR-043);
this feature must not be the first thing that breaks it.

**Independent Test**: analyse each committed recording twice and compare bytes; bump the
reconstruction version and confirm both analyses are kept and resolvable.

**Acceptance Scenarios**:

1. **Given** identical inputs, **When** analysed twice, **Then** the documents are byte-identical.
2. **Given** a new reconstruction version, **When** an old analysis is reproduced from its
   identity, **Then** it reproduces exactly.

---

### User Story 6 - See roughly what each player had, lost and left idle (Priority: P2)

A player opens the analysis of a match and sees, for each participant and labelled as estimates:
roughly how much population they had alive over the match, how many units and producing buildings
they probably lost and when, and for each producing building the periods its queue stood empty. Each
estimate carries a confidence and says what it does not claim.

**Why this priority**: it is what lets a player read the shape of a game (a boom, a fight, an idle
Town Center) while the exact figures wait on readings, and it waits on neither gate. It is P2 and
not P1 because every figure in it is an estimate, and US1 and US2 remain the feature's purpose.

**Independent Test**: analyse each committed recording; the estimates reproduce their golden byte
for byte, appear only where 006 publishes inferred data, each with a confidence and a non-claim; and
the reconstructed values are byte-identical whether the estimates are computed or not.

**Acceptance Scenarios**:

1. **Given** a unit first named by its owner's command at minute 9 and last named at minute 14,
   **When** it is analysed, **Then** it is published as seen from minute 9 to minute 14, and it is
   not counted lost.
2. **Given** a unit an enemy command targets at 14:10, which no command of its owner names again,
   **When** it is analysed, **Then** it is counted as an identified estimated loss at 14:10.
3. **Given** a unit an enemy command targets, which its owner's command names again afterwards,
   **When** it is analysed, **Then** that targeting counts no loss.
4. **Given** a participant whose estimated living population would exceed the lobby's population
   limit, **When** it is analysed, **Then** the excess is published as the estimated population
   excess, apart from the identified losses, and the estimated living population never exceeds the
   limit.
5. **Given** a producing building with orders at minutes 5 and 9 whose modelled queue empties at
   minute 6, **When** it is analysed, **Then** an estimated idle period from minute 6 to minute 9 is
   published for that building.
6. **Given** a producing building an enemy command targets after its last order, **When** it is
   analysed, **Then** it is counted as estimated destroyed at that command, and nothing is
   estimated for it afterwards.
7. **Given** a producing building an enemy command targets, which issues an order afterwards,
   **When** it is analysed, **Then** it is not counted destroyed.

### User Story 7 - See only what is certain (Priority: P1)

A player opens a match and sees, for each participant, what the recording proves: when each age was
reached, which buildings and technologies were certainly there and by when, when each commanded unit
and producing building was first and last seen, and the total of unspent resources through the match.
Nothing shown is a guess, and what is not known is said to be unknown.

**Why this priority**: it is what engine 1 is for, it depends on no owner reading, and it stays true
whatever becomes of engine 2.

**Independent Test**: analyse each committed recording; every age-up shows the time the game
announced, every proven state names the order that proves it, and no value carries a hypothesis.

**Acceptance Scenarios**:

1. **Given** a match where the game announced a player's Feudal Age, **When** it is analysed, **Then**
   the arrival is the announcement's time, as an observed fact beside the click.
2. **Given** a player who orders an Archer at 12:00, **When** it is analysed, **Then** the Feudal Age
   and an Archery Range are shown as certainly there by 12:00 at the latest, naming that order, and
   nothing says when the range was finished.
3. **Given** a player who placed a building from which nothing was ordered and which nothing else
   proves, **When** it is analysed, **Then** it is shown as placed, never as built.
4. **Given** an age-up clicked and never announced before the recording ends, **When** it is analysed,
   **Then** it is shown as clicked, with no arrival read in this recording.
5. **Given** a chat message written by a player to look like an announcement, **When** it is analysed,
   **Then** it yields no arrival.
6. **Given** any moment of the match, **When** unspent resources are shown, **Then** they are the
   game's own total at its last checkpoint, for the four resources together, never split.

### Edge Cases

- **A recording that stops early.** It covers what its recorder saw. An age reached after the end is
  not announced in it, so the absence of an announcement proves nothing.
- **Refused orders and proofs.** A command the game refused, for want of resources or housing, still
  shows that the client offered it, so it proves its prerequisites. It proves no spending.
- **A building proven, then destroyed.** A proof holds at its order's time. Nothing is said of later.
- **A participant resigns.** Nothing is attributed after resignation (006, canonical events, exit
  discipline); spending stops there, and an age-up clicked before it counts as reached only under
  FR-010a.
- **Several Town Centers.** An age-up is queued in one named building; the queue ahead of it is that
  building's only, since each order names its producing building.
- **A cancellation that names no building.** A unit cancellation carries the unit and count but not
  the building (006, canonical events). Where more than one building could hold the cancelled units,
  the cancellation is attributed by a written rule (FR-011), never left open.
- **A research ordered twice.** Repeats collapse to the first occurrence (006, FR-018); a research
  re-ordered after a cancellation the recording cannot see is therefore indistinguishable from the
  first, and its arrival names that limit.
- **A condition proven only after the order it prices.** A proof of an age at minute 12 proves
  nothing about an order at minute 10 by itself; the order at minute 10 is priced by the age in force
  at minute 10 under FR-010.
- **A recording whose build has no snapshot, or a civilisation with a blocking gap.** Every value
  that depends on the missing knowledge is withheld, every independent value is still produced
  (006, FR-037, FR-038).
- **A condition no order touches.** If no order proves a condition either way, the written
  deduction rule for that kind of condition settles it (FR-007); the rule set covers every condition
  any effect depends on, so no value is left without one.
- **A deleted building or unit.** A deletion may have refunded resources (an unfinished foundation)
  or not (a finished building, a unit); the written refund hypothesis settles it (FR-003a).
- **A free or zero-cost order.** Priced at what the knowledge base answers, zero included; never
  skipped.
- **A unit no command ever names.** It is never seen. It enters the estimated living population
  through its queue order (FR-031) and leaves it only through the population limit (FR-033).
- **An object named by two participants.** A converted unit is named by its first owner, then by
  another participant. It is published as seen by each, leaves the first owner's estimated living
  population at the other's first command and enters the other's, and is not counted lost (FR-031,
  FR-032).
- **An explicit deletion of a unit.** The estimates do not read it (FR-036). The unit stays in the
  estimated living population, and a deleted unit an enemy command had targeted is counted lost;
  the non-claims state both.
- **A building that produces nothing.** A house, a farm, a wall or a tower issues no order, so it
  is never seen as a building, has no idle time and no estimated destruction. One that a command
  names in its unit list cannot be told from a unit and is counted as one (research R16).
- **Time after a building's last order.** Whether the building was idle, obsolete or gone is not
  shown, so that time is published apart and never summed into idle time (FR-035).
- **Estimates and a resignation.** Nothing is estimated after a participant's resignation. An object
  that no enemy command targeted between its owner's last sighting of it and the resignation is not
  counted lost.
- **A build whose knowledge carries no population.** The estimated living population and the
  estimated population excess are withheld by that knowledge gap; the seen data, the identified
  losses, the buildings destroyed and the idle periods are still published.

## Requirements _(mandatory)_

### What is reconstructed

- **FR-001**: The system MUST publish, for each participant of an analysed match, the four data the
  register holds as `planned` for this feature: resources spent by resource, ordered production
  time per producing building, the modelled arrival of each age-up, and resources spent on military
  units. Each MUST move from `planned` to `published` in the register in the same change that
  publishes it.
- **FR-001b**: Every unit MUST carry one of three classes in the knowledge base, per build:
  `economic`, `military` or `neither`. The military share (FR-001) counts the `military` class
  only. Villagers in every form, fishing ships and trade units are `economic`; combat units are
  `military`; Monks, Missionaries, transport ships and the King are `neither` (Clarifications,
  Session 2026-11-06). A unit with no class is a knowledge gap that withholds the military share.
- **FR-001a**: The system MUST also publish, for each participant, the population over the match and
  each Town Center's idle time, both as exact figures, and both added to the register as `planned` in
  this feature's first register change, with every other datum it intends to publish (006,
  FR-005). The method is chosen by FR-012. Until it is, the only population
  and idle figures published are the estimates of FR-034 and FR-035, under their own names and at
  their own tier.
- **FR-002**: Every reconstructed value MUST be computed from the canonical event stream and the
  versioned knowledge base alone, for the recording's build, the participant's civilisation and the
  participant's team as the recording states them. No other input is admitted.
- **FR-003**: Spending MUST be what the participant actually paid: what was ordered, less what the
  recording shows was cancelled, less every refund the game granted, as one exact value. An order is
  a command, not a completion. The register's method for the spending data MUST be amended to say so
  in the same change that publishes them (FR-001).
- **FR-003a**: A deletion of a placed building MUST be refunded under one written hypothesis: a
  foundation deleted before its construction began is refunded in full, and any other deletion
  refunds nothing. Construction counts as begun when a villager command names the foundation before
  its deletion (Clarifications, Session 2026-11-18; what this can compute is open, see Important
  unresolved decisions). The document MUST name the hypothesis wherever it changed a value. A deletion that
  cannot be tied to one placement MUST be reported with the value it could have changed, never
  silently dropped.
- **FR-003b**: A recorded queue command MUST NOT be counted as paid by itself. Measured 2026-11-06
  on the committed recordings (`specs/008-match-reconstruction/research.md` R2): the recording keeps
  commands the game refused, since the same technology is commanded twice by the same participant
  from the same building, under a second apart, 25 times, and the game accepts one of each pair; and
  with every recorded order executed, 10 of the 22 committed age-ups would arrive after an order
  that proves the age already reached. Which recorded commands the game executed MUST be settled by
  a written rule checked against the game's playback before any spending or arrival is published
  (plan.md, gate G1), and that rule carries the reconstruction version (FR-021). The earlier form of
  this requirement, a hypothesis counting every recorded command as paid until measured, is retired
  by that measurement.

### Proving the state an effect depends on

- **FR-005**: For every order whose price or time depends on match state (an age, a technology, a
  team, a count of buildings controlled), the system MUST determine from the recording the set of
  states that are possible at the moment of that order, and MUST settle it by a proof (FR-006) or a
  written deduction rule (FR-007), never by an unwritten assumption.
- **FR-006**: The system MUST treat as proof only what the recording establishes: an order the game
  refuses before an age or a technology proves that age or technology by the time of that order; an
  order issued from a building proves that building stood at that time; a placement proves at most
  that a building was ordered, never that it was finished or still stands; a click proves only that
  it was ordered. The set of proof rules is closed, written down, and each rule carries the evidence
  that the game behaves that way.
- **FR-007**: Where the proofs leave more than one state possible, a written deduction rule MUST
  settle it. The rule set is closed and covers every kind of condition an effect depends on; each
  rule carries the owner's ruling or evidence that the game behaves that way, and the value MUST name
  the rule and the facts it used.
- **FR-007a**: A technology MUST count as researched only when the recording demonstrates that
  nothing prevented its research from completing: an executed command, no resignation before the
  modelled arrival, no deletion of the researching building by its owner before it, and no enemy
  command targeting that building between the click and the arrival unless a later order from the
  building proves it stood after the arrival. Otherwise it counts as not researched, and every value
  that depends on it names the obstacle, or the proof that was missing. The same discipline applies
  to every condition this feature settles by a rule: a rule demonstrates the absence of every
  observable obstacle, and states which obstacles the recording cannot show.
- **FR-008**: The system MUST NOT publish an interval, a midpoint, a most-likely state or a
  probability for a reconstructed datum. Every reconstructed datum is one exact value.
- **FR-009**: A value MUST NOT be withheld because its state is uncertain. It is withheld only when
  knowledge it depends on is missing (006, FR-037).

### Timing

- **FR-010**: The modelled arrival of an age-up MUST be its click, plus the production of every order
  ahead of it in the same building, plus the idle time ahead of it in that building as FR-012
  establishes it, plus its research time for that civilisation with every effect that holds. The
  age-up counts as reached when a later order that requires the new age confirms it.
- **FR-010a**: Without a confirming order, an age-up MUST count as not reached, unless a resignation
  ends the match no more than 60 seconds after the computed arrival and either the researching
  building was not the target of an enemy attack command between the click and the computed arrival,
  or the participant who clicked it is on the winning side. In that case it counts as reached at the
  computed arrival, and names this rule.
- **FR-011**: The production ahead of an order MUST be computed per producing building, from the
  orders the recording attributes to that building, less the cancellations attributed to it. A
  cancellation that names no building and could belong to more than one MUST be attributed by a
  written rule, never left unattributed.
- **FR-012**: Population and idle time MUST be exact. Before the method is chosen, the plan MUST
  analyse the possible deduction strategies for what the recording does not carry (unit deaths,
  house completions and destructions, housing pauses), using every observed fact (orders, targets of
  commands, later commands to the same units, the starting state of FR-026). Each candidate rule MUST
  be checked against the game's playback (FR-019) before it is adopted. A strategy already measured
  and refuted MUST NOT be adopted (a unit counted dead because it is no longer commanded: 006's
  specification, User Story 4 and its clarification on the group-silence observable, and the
  non-claim of the `participant.group_silence_episodes` register entry). This requirement governs
  the exact figures. The estimates of FR-027 to FR-038 are other data at another tier and adopt no
  rule into the registry; FR-032 is not the refuted rule, since it requires an enemy command on the
  object, and it states its error instead of denying it (research R16).
- **FR-013**: Ordered production time per building MUST be the sum of the knowledge base's
  production time for each order attributed to that building, priced with the effects that held,
  and is a quantity of ordered work, not a timeline of when the building was busy.

### Truth tiers and provenance

- **FR-014**: Every reconstructed datum MUST be published at the `reconstructed` tier (the military
  share at `derived`, as the register already classifies it) and MUST carry 006's provenance: the
  snapshot identity, the effects applied, and, for every condition, the order or deduction rule that
  settled it (US3).
- **FR-015**: A reconstructed value MUST NOT be placed in a field typed `observed` or `decoded`; 006's
  validator MUST reject the document if it is (006, SC-003).
- **FR-016**: The publication MUST keep the observed click and the modelled arrival of an age-up as
  two data, never one (003, FR-043b, as 006 quotes it: publish only what is read from the
  recording, and keep what is modelled apart).

### Correctness

- **FR-017**: The reconstruction MUST hold a closed set of invariants over every analysed match and
  refuse to publish a document that breaks one, recording which invariant broke. At least: no
  spending is negative; cancellations never exceed the orders they cancel; no population is
  negative; no idle time is negative, and a building's idle time plus its production time never
  exceeds the time it existed; no age-up arrives before its click; no order is attributed after its
  participant resigned; the military share never exceeds the total.
  **Amended 2026-12-28 (owner's ruling).** An age proof that the game's own announcement contradicts
  no longer refuses the document. The contradiction points at the knowledge row and does not prove it
  wrong (amended 2026-12-29): the announcement's clock is the recording's word, while its age is read
  from the participant's clicks (FR-042). Before the
  invariants run, every proof the knowledge base gives for an order of that entity is withdrawn from
  the whole match, for every participant, and the document records the contradiction. What the
  recording itself states stands. The invariant stays, over what is left, and every other invariant
  still refuses.
- **FR-018**: Each committed reference recording MUST have a golden reconstruction, written by hand
  from its orders and the knowledge base, which the analysis reproduces exactly.
- **FR-019**: Each golden reconstruction MUST be validated against the game: a person plays the
  recording back in the game to its end and reads, for each participant, every figure the game
  reports that corresponds to a reconstructed datum (at least each age-up time), recorded with who,
  when and the build. Every reported value MUST equal the reconstructed value; a value that differs
  is a defect in a proof rule, a deduction rule or the knowledge base, never a tolerance.
- **FR-020**: For every civilisation of every build a promoted snapshot describes, the system MUST be
  tested to price and time a synthetic order stream that exercises every effect that civilisation
  has, including every conditional one at each of its states.

### Versioning and boundaries

- **FR-021**: The reconstruction MUST carry its own version in the analysis identity (006, FR-040),
  and a change to a proof rule, an invariant or the arithmetic MUST bump it.
- **FR-022**: Identical inputs MUST produce byte-identical documents, and an analysis published
  before a reconstruction or knowledge change MUST reproduce from its identity (006, FR-041, FR-043).
- **FR-023**: The reconstruction MUST run inside the existing on-demand analysis path and MUST NOT
  add a scheduled job, a network call, or work on the capture path (constitution I and III; 006,
  FR-049).
- **FR-024**: The data that depend on the starting state MUST stay `blocked` in the register: the
  income model, exploration coverage and the map-control model. The prerequisite order check MUST
  stay `blocked` on a lawful prerequisites source (006, research D3).
- **FR-026**: Each participant's starting state (units, buildings, resources, age) MUST be known: it
  is derived from the recording's lobby settings and the participant's civilisation through the
  knowledge base. Where a mode or a civilisation leaves a doubt, the value MUST be verified by the
  owner in the game, with the exact values to read, before it is used; nothing is guessed.

### Estimates (the `inferred` tier) and what they are computed from

- **FR-027**: The system MUST publish, for each participant of an analysed match, two observed data
  and five estimates. The observed data are the units its commands name and the producing buildings
  it issues orders from, each with the first and last clock at which it was seen (FR-030). The
  estimates, at 006's `inferred` tier, are the estimated unit losses (FR-032), the estimated
  producing buildings destroyed (FR-032), the estimated population excess (FR-033), the estimated
  living population (FR-034) and the estimated production idle periods (FR-035). Each of the seven
  is a datum with its own register entry (006, FR-002); an estimate's entry carries its method, its
  confidence method and its non-claim (006, FR-010). All seven MUST be in the register as `planned`
  from this feature's first register change (006, FR-005), and each moves to `published` in the
  change that publishes it.
- **FR-028**: No datum of this feature at a stronger tier than `inferred` MAY read an estimate or
  anything computed only for one. The reconstructed values MUST be byte-identical whether the estimates are
  computed or not, and an automated check MUST fail when the code that produces such a datum depends
  on the code that produces an estimate. An estimate MAY read observed,
  decoded, derived and reconstructed inputs, and carries the weaker tier (006, FR-008).
- **FR-029**: Every estimate MUST be named and worded as an estimate, MUST carry a confidence from
  006's closed levels with its basis, and MUST carry a non-claim that states the direction in which
  it errs. Its level MUST be the lowest until playback readings have measured its error (FR-037)
  and its register entry names them as its calibration; what level a measured error earns is
  written in the entry's confidence method in the change that records the error.
- **FR-030**: For every object id that a participant's commands name in a unit list, and from which
  no order is issued as a building, the system MUST publish the first and the last match clock at
  which they name it. For every building a participant issues an order from, counting every
  building a command names, it MUST publish the first and the last clock of those orders. Where
  another participant's commands later name the same unit, the datum MUST say who and from when.
  These are exact facts about commands, published at the `observed` tier, as 006 classes its own
  first-occurrence reading of commands, under names that say what was measured (006, FR-012). Neither is a birth, a completion or a death.
  **Amended 2026-12-28.** A unit list is read from every command that carries one: move, interact,
  order, formation, stance, patrol, attack move, attack ground, stop, wall, repair, auto scout,
  follow, the command the engine calls Unknown44, and the builders of a build command. A command
  that lists no object names none, whatever selection it applied to, and a command's target is
  not in its unit list. A delete or ungarrison command names an object that may be a building or a
  unit: it widens a listed unit's interval and lists none. An id that a gather point or back to work
  command names is a building and is never listed as a unit; a building that only takes commands a
  unit also takes cannot be told apart and is listed. Transform and the commands left undecoded are
  not read. A repeated research order is an order from each building it names. Because builders and
  several unit lists are decoded from raw payloads by this repository, the unit data are published at
  006's `decoded` tier, not `observed`; the building data stay `observed`.
- **FR-031**: The units that enter a participant's estimated living population MUST be: the
  starting units of FR-026; each unit ordered, at the modelled completion of its queue item, less
  the cancellations the recording shows; and a unit another participant's commands named first, at
  this participant's first command naming it. The queue is modelled under interim methods written
  in the estimate's register entry, each until the rule that replaces it is adopted: which commands
  the game executed and how a command spreads over its buildings, until gate G1; which age is in
  force, until the age-up rule of FR-010. Meanwhile the non-claim MUST state that commands the game
  refused are counted. Each replacement is a change that bumps the reconstruction version (FR-021).
  While a participant's starting units are unknown, its living population and population excess MUST
  be withheld, and the document MUST say so for that participant.
- **FR-032**: A unit MUST be counted as an identified estimated loss when a command of a
  participant of another team targets its object id after the last command of its owner that names
  it and before its owner's resignation; the loss is dated at the last such command. A targeting
  that is followed by a command of the owner naming the unit counts no loss. The same rule, with
  the orders issued from a building in place of the commands naming a unit, counts a producing
  building as estimated destroyed. A unit that another participant's commands later name as their
  own is not a loss.
- **FR-033**: Where a participant's estimated living population would exceed the lobby's population
  limit, the excess MUST be published as the estimated population excess at that clock, and removed
  from the living population. It is an estimate of its own, and MUST NOT be attributed to an object
  id or to a unit type. An ordered unit counts for the population the knowledge base says it
  occupies; an identified loss or a change of owner, whose object has no unit type in the
  recording, counts for one, an interim method written in the register entry.
- **FR-034**: The system MUST publish each participant's estimated living population over the
  match, as the value after each change: FR-031's entries, less the identified losses (FR-032),
  less the population excess (FR-033), less the units that changed owner. By FR-033 it never
  exceeds the population limit. It MUST never be negative: a series that goes negative is withheld
  together with the population excess, and the document says why. That never refuses the document,
  since an estimate must not block an exact value.
- **FR-035**: For every producing building, the system MUST publish its estimated idle periods: the
  stretches between its first and its last order during which its modelled queue, built by FR-031's
  method, is empty. The time from a building's last order to its estimated destruction, or
  otherwise its owner's exit or the end of the match, MUST be published apart, under a name that
  says it includes the production of the last items ordered, and MUST NOT be summed into idle time.
  A pause for want of housing is not modelled, and the non-claim MUST say that it reads as an empty
  queue.
- **FR-036**: The estimates MUST NOT read explicit deletions: 006's FR-014 keeps them out of every
  inferred quantity. A deleted unit therefore stays in the estimated living population, and a
  deleted object an enemy command had targeted is counted lost; the non-claims MUST state both. The
  decoded deletion datum is unchanged.
- **FR-037**: Every estimate for which the game's playback offers a figure MUST be compared with the
  owner's readings, and the difference recorded per recording beside those readings. A difference
  is a measured error, reported by the test, and is not a failure: FR-019's equality applies to
  reconstructed values only. Where the game's figure and the estimate do not measure the same
  thing, the recorded error MUST say how they differ. The register's confidence method for the
  estimate MUST cite those recorded errors once they exist.
- **FR-038**: Identical inputs MUST produce byte-identical estimates. A change to an estimation
  method MUST change the method's version in its register entry and bump the reconstruction version
  (FR-021), so that an analysis published before it still reproduces (FR-022).
- **FR-039**: The register's `participant.units_lost` entry MUST stay non-determinable (006,
  FR-004). In the change that publishes the estimated losses, its approximation MUST name that
  estimate and its approximation-acceptable field MUST become `yes`, on the owner's ruling of
  2026-11-15: an approximation is accepted as a separately named `inferred` datum, never as the
  count.

### Engine 1: only what is certain (added 2026-12-27)

- **FR-041**: This feature MUST publish a value only when the recording states it, or when it follows
  from what the recording states by a proof rule (FR-006). No published value may rest on a candidate
  rule, a hypothesis, an estimate or an interim policy; D-WIN-1 is the only deduction rule admitted.
  What cannot be proven MUST be left out and, where a reader would expect it, said to be unknown.
- **FR-042**: The arrival of an age MUST be the time of the game's own announcement in the recording,
  published as `observed` beside the click and never computed. An announcement counts only when it
  carries the mark the game puts on its own messages, names a participant, and follows that
  participant's click of that age. The recogniser MUST NOT depend on the language of the recording.
  **Amended 2026-12-29.** The age is not in the announcement: it is the participant's one click still
  awaiting one. An announcement that meets two or more such clicks cannot be labelled, since a player
  can click an age only after reaching the one before. It publishes no arrival and is counted, and
  from it on nothing more is labelled for that participant, whatever is clicked later, since
  announcements may still be owed: each later marked message of theirs is counted too. The arrivals
  labelled before it stand. The ages concerned show as clicked with no arrival.
- **FR-043**: From each order, the system MUST publish what it proves at the latest by then: the age,
  the producing building named, and the buildings and technologies the ordered thing requires. Each
  proven state MUST carry the earliest order that proves it and the rule. It is worded "there by",
  never "built at", and the absence of a proof is never published as an absence.
- **FR-044**: What each unit, building and technology requires MUST come from a prerequisites table in
  the knowledge base, per build, each row with its provenance, transcribed one value at a time from a
  source `docs/data-sources.md` §6 admits. The tech tree's display links MUST NOT be read as
  prerequisites. A row that is missing proves nothing and is a gap. A committed recording that
  contradicts a row MUST fail a test.
- **FR-045**: The system MUST publish, per participant, the total of the four stocks at each of the
  game's checkpoints, as decoded from the recording, labelled as one total of four resources. The
  other checkpoint quantities MUST NOT be published until this project has established what they
  count. A recording without readable checkpoints has none, and the rest of its analysis stands.
- **FR-046**: Reading announcements MUST NOT widen what is kept of the chat. Only the participant, the
  time and the age are kept; no message text reaches an event, a document, a log or an error. An
  announcement MUST stop being counted as a chat message sent by the participant.
- **FR-047**: Every value MUST name engine 1 as its source, so that engine 2's values (feature 010)
  can be shown beside it without confusion, and MUST NOT read anything engine 2 produces.
- **FR-048**: The match analysis view MUST show the proven values as certain, the "there by" wording
  included, and MUST NOT show any paused value, using design-system tokens only and covered by visual
  tests in both themes (constitution VI, VII).

### Presentation

- **FR-025**: The match analysis view MUST show each reconstructed datum as one number labelled as
  modelled, apart from observed data, with whether each condition was proven by an order or settled
  by a rule, using design-system tokens only and covered by visual tests in both themes
  (constitution VI, VII).
- **FR-040**: The match analysis view MUST show each estimate apart from the observed and the
  modelled values, labelled as an estimate, with its confidence shown and its non-claim reachable,
  using design-system tokens only and covered by visual tests in both themes (constitution VI,
  VII). An estimated loss MUST NOT be worded as units lost.

### Key Entities

- **Order**: a command the recording attributes to a participant at a match-clock time: a unit
  queued (with its producing building and count), a unit cancelled, a research or age-up queued
  (with its building), a building placed. Read from 006's canonical stream, never re-parsed.
- **State proof**: one fact the recording establishes at a time (an age reached by then, a
  technology researched by then, a building standing then), with the order that proves it and the
  proof rule that licenses it.
- **Deduction rule**: a written rule that settles a condition no order proves (an age-up counted
  reached or not, a refund, a cancellation's building), with the owner's ruling or evidence behind
  it and the playback readings that checked it.
- **Starting state**: per participant, the units, buildings, resources and age at the start, derived
  from the lobby settings and civilisation, or verified by the owner.
- **Reconstructed value**: one exact value, carrying the orders and deduction rules that settled each
  condition, the snapshot identity and the effects applied.
- **Invariant breach**: which invariant, for which participant and value, recorded when publication
  is refused.
- **Golden reconstruction**: per committed recording, the hand-built expected values and the
  person's reading of the game's own playback that validates them.
- **Town Center idle period**: a stretch of time when a Town Center produced nothing, from an empty
  queue or a housing pause; its method is chosen under FR-012.

- **Estimate**: one published value at the `inferred` tier: its datum, its participant, its value,
  its confidence with its basis, and its non-claim. Never read by a value at a stronger tier.
- **Seen interval**: per participant and object id, the first and last clock at which the object
  was seen (a unit named by a command, a building issuing an order). An exact fact, at `observed`.
- **Estimated loss**: the object, the enemy command that dates it and the owner's last sighting
  before it.
- **Estimated population excess**: a clock and the population by which the estimated living
  population would have passed the lobby's limit. It names no object.
- **Estimated idle period**: a producing building, a start and an end between two of its orders,
  during which its modelled queue is empty.
- **Estimate error**: per recording and estimate, the difference between the estimate and a playback
  reading, and how the two differ in what they measure, recorded beside the reading.

## Success Criteria _(mandatory)_

### Measurable Outcomes

- **SC-001**: For each committed reference recording, every value the game reports on playback
  (FR-019) equals its reconstructed value: zero mismatches.
- **SC-002**: The count of published reconstructed values that are an interval, a midpoint or a
  probability is zero.
- **SC-003**: The count of reconstructed values withheld for uncertainty alone, rather than for a
  missing piece of knowledge, is zero.
- **SC-004**: For every civilisation of every snapshotted build, the synthetic order streams of
  FR-020 price and time every effect at each of its states: zero civilisations untested.
- **SC-005**: Every published reconstructed value traces, without reading code, to the orders and
  deduction rules that settled it and the snapshot that priced it (US3).
- **SC-006**: The same recording analysed twice with identical versions yields byte-identical
  documents, and every analysis published before a version change still reproduces.
- **SC-007**: A document that breaks an invariant is never published: the count of published
  documents failing an invariant check is zero.
- **SC-008**: Analysing a recording takes no more than twice the time it takes today, measured on
  the committed recordings, so that the on-demand path stays within the hosting budget.
- **SC-009**: On the committed recordings, the share of conditions settled by a deduction rule rather
  than proven by an order is measured and recorded with the golden reconstructions, per rule, so that
  how much each rule carries is visible as a number.
- **SC-010**: For each committed reference recording, every Town Center idle time and population
  figure the playback lets the owner read equals the reconstructed one: zero mismatches.

- **SC-011**: The count of estimates published outside the document's inferred data, or without a
  confidence and a non-claim, is zero.
- **SC-012**: For each committed reference recording, the reconstructed values are byte-identical
  with the estimates computed and without them.
- **SC-013**: For each committed reference recording, every participant has published seen data,
  estimated losses and estimated idle periods; an estimated living population is absent only where
  a knowledge gap, FR-031 (unknown starting units) or FR-034 withholds it.
- **SC-014**: Every estimate that has a playback reading has its error recorded beside that reading:
  zero estimates with a reading and no recorded error.
- **SC-015**: The estimates are inside SC-008's bound: analysing a recording with them takes no more
  than twice the time it takes today.

- **SC-016**: On the committed recordings, all 22 age-ups have an arrival, each equal to the game's
  announcement, and no message other than an announcement gives one.
- **SC-017**: The count of published values resting on a hypothesis, an estimate or an interim policy
  is zero.
- **SC-018**: On the committed recordings, the count of proven states contradicted by another fact of
  the same recording is zero.
- **SC-019**: For every proven state shown, a reader reaches the order that proves it without reading
  code.

## Assumptions

- **006's Phase 8 lands first, or in parallel.** Until a civilisation is modelled, its values are
  withheld by the knowledge base's blocking gaps, which this feature honours and does not work
  around. This feature does not wait for Phase 8 to start; it waits for it to call itself done.
- **Resources are committed at the moment an order is accepted, and the recording holds orders
  that were not.** The recording keeps commands the game refused (FR-003b, measured); which recorded
  commands were executed is settled by gate G1 of the plan before anything is published.
- **The game's own playback is an authoritative oracle and lawful to read.** Watching a recording in
  the game reads what the game shows; it extracts nothing from the game's files (006, research D3,
  amended 2026-10-18).
- **The owner verifies what the recording leaves in doubt.** Starting states the lobby settings do
  not settle (FR-026) and candidate deduction rules (FR-012) are checked by the owner in the game,
  each requested with the exact values to read.
- **The committed reference recordings are enough to start.** More may be committed under 006's
  register basis for committed recordings if a proof rule needs a case the three do not exercise.
- **Only the current scope of civilisations.** "Every civilisation" means what 006's Phase 8 means;
  the Chronicles civilisations follow 006's T776 arbitration.

- **An estimate is useful before it is calibrated.** The owner accepts (2026-11-15) that the
  estimates of US6 are published before any playback reading has measured their error, at the
  lowest confidence that honestly describes them, and that the readings then say how far off they
  are.
- **A command that targets an object is the only trace of an attack.** Damage, automatic target
  acquisition, patrols, attack-moves and fire from buildings leave no command that names their
  target, so most losses are identified by nothing (research R16).

## Out of Scope

- The starting-object-table decoder (006, research D1 tier B), and every datum blocked on it:
  exploration coverage, map control. The starting-attributes decoder (tier A) is in scope
  (contracts/canonical-events-amendment.md, data-model §3); the income model stays out, blocked on an
  income method no feature specifies.
- The prerequisite order check, blocked on a lawful source of the game's prerequisites.
- Any analytics, strategic inference or coaching built on these values.
- Combat simulation and army value. The count of units lost stays non-determinable (006); US6
  publishes an estimate of it under its own name and nothing more.
- Any estimate per unit type: an object id carries no unit type in the recording, and no method
  that gives it one has been measured (research R16).
- Idle Villagers: a gather command has no end event, so the time a Villager stood idle is not in
  the recording.
- Housing pauses, buildings that produce nothing, and explicit deletions (006, FR-014), in the
  estimates.
- Changes to capture, retention or the parse-once pipeline (003, constitution I).
- Re-specifying the knowledge base: 006 owns it, including Phase 8's coverage of every civilisation.

## Dependencies

- **006** — the canonical stream, the knowledge base and its query surface with `context`, the
  register and its validator, the analysis identity, and the deletion decoder (`object-deleted`,
  `planned` in 006) that FR-003a reads. Phase 8 (PR #179) supplies every civilisation
  and the `controlled` condition this feature resolves.
- **003** — the on-demand analysis path and its versioned document seam.
- **006, for the estimates** — the `inferred` tier, its confidence levels, the document's inferred
  data and the validator rules that already confine them, and the register's
  `participant.units_lost` entry that FR-039 amends.

## Important unresolved decisions

- **What the checkpoints' object count counts** (engine 1). A drop in it would prove that something was
  lost, but it moves before any fight and its content is not established. Unpublished until it is
  (FR-045).
- The decisions below concern paused parts, except the one on which orders the game refuses before an
  age. They are asked again only if the pause is lifted.

- **Does a recorded queue command prove the order was paid?** **Settled 2026-11-06: no.** The
  committed recordings keep commands the game refused (FR-003b, research R2). What remains open is
  the rule that tells an executed command from a refused one, which the plan's gate G1 settles from
  the owner's readings of each age-up's queue; if no observed fact distinguishes them, the owner
  arbitrates what is published (plan.md, Complexity Tracking).
- **Which orders the game refuses before an age.** FR-006's first proof rule needs, per build, which
  entities have an age requirement. That is 006's `age_requirement` field, informational until now
  because no published datum required it; this feature makes it required, so its gaps become
  blocking where they touch a proof (006, research D7).

- **How population and Town Center idle time are made exact.** FR-012 requires the analysis of
  deduction strategies before a method is chosen. Deaths, house completions and housing pauses are
  absent from the recording, so the analysis decides which observed facts can settle them, and the
  owner's playback readings decide which candidate rules hold.
- **What D-REFUND-1 can compute.** The observable ruled on 2026-11-18 needs a command shown to come
  from a villager, which the canonical stream cannot show (T983).
- **How a deletion is tied to the building it removes.** A deletion names an object; a placement
  names a building type and a position. FR-003a needs the link; the plan establishes whether the
  recording supports it.
- **Which spending figures the game's playback reports.** Its end-of-match statistics are known to
  report age-up times; whether any figure there equals resources spent, rather than resources
  gathered, is not established. Until it is, spending is validated by the hand-built goldens and the
  synthetic streams, and FR-019 validates the age-up arrivals.

- **Whether object ids are allocated in order of creation.** If they are, an object named late is
  known to have existed before any higher id was seen, which would date units far better than their
  first command does (research R16). It is not established, and no estimate rests on it until a test
  asserts it.
- **How an object id gets a unit type.** Without it the estimates count units, never Villagers or
  soldiers. The plan files the question as research, not as a method.
- **Whether 006's FR-014 should be lifted for the estimated living population.** The estimates do
  not read deletions (FR-036), which keeps a deleted unit alive in them. Reading them would be more
  accurate and is forbidden by 006 as written; lifting it is the owner's decision, not this
  feature's.
- **How far the interim methods are off.** Until G1 closes, the estimates count commands the game
  refused (FR-031). The first playback readings of FR-037 measure it.

## Risks

- **A proof or deduction rule that is not true of the game.** Each rule carries a ruling or
  evidence, and FR-019's playback readings exist to catch a wrong one; a single mismatch fails the
  suite.
- **An exact figure resting on a rule that is often wrong.** A deduction rule gives one value where
  the recording is silent; SC-009 measures how much each rule carries, so a rule that carries much
  and fails a playback reading is visible at once.
- **The owner's playback readings are a dependency on a person.** They are few (one pass per
  committed recording) and are requested with the exact values to read.
- **An estimate read as a count.** The estimated losses find only what a command identifies or the
  population limit forces; a reader who takes them for units lost is misled. The name, the
  non-claim, the confidence and FR-040's wording exist for that, and 006's validator keeps the
  estimates out of every stronger tier.
- **An estimate whose error nobody measured.** Nothing in a recording scores these estimates
  (research R16), so until the owner's readings exist they are published at the lowest confidence.
