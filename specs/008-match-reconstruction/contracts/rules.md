# Contract — the proof and deduction rules registry

**Covers**: FR-005 to FR-007, FR-010, FR-010a, FR-011, FR-012, FR-003a, FR-003b, US3 | **Model**:
[data-model.md](../data-model.md) §5, §6 | **Research**: R2 to R9

## The file

`packages/reconstruction/src/aoe2stats_reconstruction/rules.toml`, one table per rule keyed by its
id. It is the only place a rule is written. A generated view,
`packages/reconstruction/src/aoe2stats_reconstruction/RULES.md`, is rendered by the loader's own
module, and a test compares it byte for byte with the committed file, exactly as 006's register view
is gated.

```toml
[rule."P1"]
family = "proof"
settles = "age"
statement = "an order of an entity whose age requirement, for the participant's civilisation and team, is N proves that the participant had reached age N by the order's clock"
evidence = "specs/008-match-reconstruction/research.md R3"
readings = []            # gains "511523321.O3" in the change that transcribes that reading
status = "adopted"

[rule."D-AGE-1"]
family = "deduction"
settles = "age"
statement = "an age-up is reached at its computed arrival when a later order proves the new age (P1); without one it is not reached, unless FR-010a's resignation clause holds"
ruling = "specs/008-match-reconstruction/spec.md Clarifications, Session 2026-11-03"
readings = []
status = "candidate"
```

## What the loader guarantees

Loading fails, and the package does not import, when any of these holds:

1. An id is duplicated or outside the two id shapes.
2. `family`, `settles` or `status` is outside its closed set.
3. Any rule with status `adopted` has an empty `evidence`.
4. A rule with status `refuted` has no reading in `readings`.
5. A `readings` entry names no reading in any committed `playback.toml`. The playback files are not
   shipped in the wheel, so the packaged loader does not check this guarantee: a repository test
   loads the registry with the real set of reading ids and fails on any it cannot find.
6. Two adopted rules settle the same condition kind with overlapping statements of applicability;
   each condition kind has exactly one adopted rule per case, so no value can be settled two ways.
   Applicability is the optional text field `applies`: two adopted rules on one kind overlap unless
   both state an `applies` and the two differ.

Whether an adopted deduction's basis is sound is not a loader check. A deduction resting on neither
a `ruling` nor `readings` must carry an `evidence` that states the game's own definition of a
command (D-WIN-1 rests on what resigning means); the loader can only see that `evidence` is
non-empty, which guarantee 3 already requires, so this stays a reviewer's gate, like the absence
demonstration below.

## The initial set

Every rule this feature needs, with the status the plan expects it to enter at. Statuses move only
in the change that earns them (data-model §6).

| Id | Settles | Statement, short | Enters as | Earned by |
| -- | ------- | ---------------- | --------- | --------- |
| P0 | team | the header's team is the team | adopted | 006 canonical-events contract (team) |
| P1 | age | an order requiring age N proves age N | adopted | research R3; O3 |
| P2 | controlled | an order issued from a building proves it stands, of the type the order states | adopted | 006 canonical-events contract (producing building) |
| P3 | alive | a unit commanded with its id is alive then | adopted | research R5 S1 |
| P5 | present | an order proves each building the ordered thing requires | adopted | the help strings, as docs/data-sources.md §6 records them; applies: a building an ordered thing requires |
| P6 | researched | an order proves each technology the ordered thing requires | adopted | the help strings, as docs/data-sources.md §6 records them; applies: a technology an ordered thing requires |
| P7 | present | a research order proves the one building the knowledge base makes that research at, when the civilisation has it and no match state decides either answer | adopted | the knowledge base's producing building (006 knowledge-base contract, `produced_at`, `available_to`); applies: the building a research was ordered from |
| D-AGE-1 | age | FR-010 and FR-010a, as clarified | candidate | the 22 age-up readings (O1) |
| D-HOUSE-0 | housing | no housing pause ahead of an age-up | candidate | the 22 age-up readings |
| D-EXEC-1 | executed | how a recorded order is told executed or refused | **not yet written** | gate G1: O1, O2 |
| D-DIST-1 | distribution | how a command naming several buildings places its items | **not yet written** | O2 |
| D-TECH-1 | researched | an executed research counts completed at its modelled arrival when no observable obstacle occurred: no resignation before it, no owner deletion of the building before it, no enemy command targeting the building between click and arrival unless a later order from it proves it stood (FR-007a) | adopted | the owner's ruling, spec Clarifications 2026-11-06; checked by readings; applies: the completion of a research the participant ordered, at its modelled arrival; settles nothing published (FR-041) |
| D-CONTROL-1 | controlled | a building counts at an order's time when an earlier order from it proves it stood and no enemy command targeted it since; after a targeting, from its next proof; the starting Town Center from 0 | candidate | re-derived in the light of feature 009's findings (owner, 2026-11-10), then the owner's yes to this application of FR-007a (research R9) |
| D-CANCEL-1 | cancellation | the building with the most recently queued unstarted items of that unit, from the end | candidate | a recording that carries a cancellation (O7); synthetic streams until then |
| D-TIE-1 | tie | a deletion is the latest untied placement its owner targeted within a window | candidate | O5 |
| D-REFUND-1 | refund | an unstarted foundation is refunded in full, anything else nothing | candidate | spec Clarifications, Sessions 2026-11-03 (the hypothesis) and 2026-11-18 (the observable: a villager command naming the foundation before its deletion). The canonical stream does not carry which units issued a placement or what any produced unit is, and nothing shows a deleted building was still a foundation, so the rule is adopted only once T983's arbitration states what it computes |
| D-WIN-1 | winner | the team with no resignation, when every other team's members all resigned; otherwise no winner | adopted | the meaning of the Resign command (research R8); limit: a match ended otherwise establishes no winner |

**The kind `present` and the `applies` values (added 2026-12-28, T992).** `present` answers that a
building of a type was there by an order's time. `controlled` does not say it: P2 settles that kind
for the building an order was issued from, and P5 and P7 name a type the order did not come from as
stated. P5 and P7 are both adopted on `present`, and P6 and D-TECH-1 on `researched`, so guarantee 6
has each of the four state an `applies`: "a building an ordered thing requires" (P5), "the building a
research was ordered from" (P7), "a technology an ordered thing requires" (P6) and "the completion
of a research the participant ordered, at its modelled arrival" (D-TECH-1). No statement of a rule
adopted before changes.

**What the proofs withhold (added 2026-12-28, T994).** `rules.json` states one age and one
producing building per entity, the commonest across civilisations, so three rules also ask the
participant's own tree in the vendored pack, or the recording. P1 proves nothing when that tree does
not offer the ordered thing, or gives it, or a same-named thing of its kind, a lower age (the Town
Center placed after the first, building 621, shares its name with a first-age one). P7 proves nothing
unless that tree places the research, its unit line's nodes included, at the one building the
knowledge base answers, nor when an earlier unit order states another type for the object the
research was ordered from. P2 proves nothing unless the match's snapshot names the stated type as a
building, so a build with no snapshot proves nothing by P2 either. Each only removes proofs.

**Contradicted knowledge (added 2026-12-28, T998).** When an order whose P1 reading is age N comes
before its participant's announcement of age N or of a lower one, P1, P5, P6 and P7 prove nothing from
that entity, for anyone, in that match. P2 is unaffected. See
[reconstruction-document.md](./reconstruction-document.md), "Contradicted knowledge".

No proof rule for a technology's line of upgrades exists: research R15 measured that later orders
name the line's base unit after every upgrade, so the candidate was refuted before being written,
and the registry holds no `P4`.

FR-003b's hypothesis is **not** in the set as a usable rule. Research R2 records it refuted by the
recordings themselves, so it could enter only as `refuted`, citing that evidence. D-EXEC-1 replaces
it once G1 closes.

## What the registry does not hold: estimation methods

The estimates of US6 (FR-027 to FR-038) adopt no rule here. An estimation method is neither a proof
nor a deduction, it settles no condition of a reconstructed value, and it carries a confidence,
which this registry refuses. Its method is written in its register entry
([estimates.md](./estimates.md)). The interim policies an estimate uses until G1 closes (research
R17) are likewise not rules, and they are never cited by a settlement.

P3 is unchanged by them: a unit commanded with its id is alive then. The seen data publish the same
fact as an interval (FR-030).

## Every deduction demonstrates absence (FR-007a)

A deduction rule that counts a state as holding enumerates, in its `statement`, every obstacle the
recording could show and asserts each absent, and names in `limits` every obstacle the recording
cannot show. A rule that assumes a state without that enumeration, in either direction, is refused by
review; the loader cannot read prose, so this is a reviewer's gate, written here so it is applied.

## Adoption gate

A rule moves to `adopted` in a change that also: adds its readings to the playback files, or cites
the ruling; makes every golden reconstruction that depends on it agree with every reading; and bumps
the reconstruction version. A reading that disagrees with an adopted rule fails the suite (FR-019),
and the rule is fixed or retired, never toleranced.

## What it must never do

- Hold a rule that names a probability, a band or a confidence. Those belong to `inferred` (006),
  and nothing here publishes at that tier.
- Change an adopted rule in place. A new statement is a new id.
