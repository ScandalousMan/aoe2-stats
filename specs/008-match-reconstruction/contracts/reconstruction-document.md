# Contract — the reconstruction in the published analysis document

**Covers**: FR-001, FR-001a, FR-003, FR-008, FR-014 to FR-017, FR-021, FR-022, SC-002, SC-005 to
SC-007 | **Model**: [data-model.md](../data-model.md) §5, §7, §8 | **Research**: R2, R12

This amends 006's document (`specs/006-replay-analysis-foundations/contracts/analysis-document.md`)
through the same versioning seam, and only additively. It re-specifies nothing about requesting,
fetching, retaining or naming an analysis.

## Engine 1 (added 2026-12-27)

The paused data of the shape below are not published. What engine 1 publishes (FR-041 to FR-047):

| Datum | Path | Instance |
| --- | --- | --- |
| `participant.age_reached` | `participants[].ages_reached.*` | a mapping `{ "2": 0 }` from the age to its clock, one entry per announcement that can be labelled, none after a participant's first unlabelled one (FR-042); absent when there is none |
| `participant.stock_total` | `participants[].stock_totals.*` | a mapping `{ "8684": 0 }` from the checkpoint's clock to the total |
| `reconstruction.proven_state` | `reconstructed["reconstruction.proven_state"]` | `{ "participant": 1, "state": "age", "entity": 2, "value": 0, "settled_by": [ "…" ], "effects": [] }`: `state` is `age`, `building` or `technology`, `entity` the age or the knowledge base's id, `value` the clock by which it was there at the latest, and `settled_by` one proof rule with its order |

The one settlement of a proven state names its order in `facts`, since the document does not carry the
event stream that `orders` indexes: `order_kind` (`unit`, `research` or `placement`), `order_entity`
(the knowledge base's id of the thing ordered) and `order_clock_ms`, which equals `value`. Without them a
reader could not reach the order from the document (SC-019). Added 2026-12-27 from T995.

The two mappings follow `participants[].age_up_commands.*`: one integer leaf per key, so that every leaf
resolves to its one register entry (rule 1), with both paths added to the validator's wildcard values.
Each of the three, the seen data and `participants[].starting_resources` have their `provenance` entry
carry `"engine": 1`.

**Added 2026-12-28 (T994).**

- **The seen data are one register datum per leaf**, as `participant.builds.*` is:
  `participant.units_seen.object`, `.first_named_ms`, `.last_named_ms`,
  `.later_named_by.participant`, `.later_named_by.from_ms`, and
  `participant.producing_buildings_seen.object`, `.first_order_ms`, `.last_order_ms`. No entry keeps
  the two parent ids.
- **Absent or empty.** `units_seen` and `producing_buildings_seen` are present for every participant
  the match start lists, empty when nothing was named: every participant is folded, so the empty
  list states a fact about the commands. `ages_reached` and `stock_totals` are absent with no entry:
  the recording states nothing, which is a missing datum. A proven state with no instance leaves no
  key in `reconstructed`.
- **`stock_checkpoints_stopped_at_ms`** is a top-level integer outside the register, as
  `knowledge_gaps` is: the clock from which the checkpoints could not be read (FR-045). Absent when
  the reading did not stop. Rule 1 exempts it and refuses any other type under it.
- **P1 is read only from a snapshot that carries a prerequisites table.** The older snapshots have no
  recording check over their age requirements, and one states a requirement a recording contradicts.

**Amended 2026-12-28.** The `participant.units_seen.*` leaves are at the `decoded` tier, and
`participant.producing_buildings_seen.*` at `observed`. The commands they read are listed in FR-030.
The `orders` positions of a proven state index the canonical stream, which
now holds `research-repeated` events: the positions move, the values do not.

## Shape

`schema_version` becomes 3. One block is added, `reconstructed`, and the identity's
`reconstruction_engine` slot is filled. Every field of version 2 stays at its path with its type.
T984 adds one participant field, `participants[].starting_resources`, at `decoded`.

```json
{
  "schema_version": 3,
  "identity": {
    "reconstruction_engine": "aoe2stats-reconstruction@1+rules:sha256:…",
    "…": "… unchanged …"
  },
  "reconstructed": {
    "reconstruction.resources_spent": [
      { "participant": 1, "resource": "wood", "value": 0,
        "settled_by": [ { "condition": "age", "at_ms": 0, "by": "rule", "rule": "D-AGE-1",
                          "orders": [0], "facts": { "computed_arrival_ms": 0 } } ],
        "effects": [ { "civilisation": "…", "source_key": "…" } ] }
    ],
    "reconstruction.age_up_modelled_arrival_ms": [
      { "participant": 1, "age": 2, "reached": true, "value": 0, "settled_by": [ "…" ], "effects": [] }
    ],
    "reconstruction.untied_deletions": [
      { "participant": 1, "order": 0, "could_change": "reconstruction.resources_spent",
        "candidates": [ { "placement": 0, "refund": { "wood": 0 } } ] }
    ]
  },
  "provenance": { "reconstruction.resources_spent": { "tier": "reconstructed", "method": "…", "inputs": [] } }
}
```

- **One value per instance.** `value` is an integer. The block's types admit no pair, range, list of
  alternatives, float share or probability, so SC-002 is a property of the schema and a test asserts
  it by walking every instance type (as 006 asserts the knowledge base's union by introspection).
- **`reached`** appears on the age-up datum only. An age-up counted not reached publishes its
  computed arrival as `value` with `reached: false`, so the reader sees what the rule decided and on
  what; every order after it is priced at the previous age.
- **`settled_by`** is the data-model's Settlement list. Every rule id resolves to an adopted rule of
  the registry shipped with the reconstruction version the identity names.
- **`effects`** are the knowledge base's applied effects, by civilisation and source key, so the
  reader can find each in the snapshot the identity names.
- **`reconstruction.untied_deletions`** is FR-003a's report: a deletion no adopted rule ties to one
  placement, the datum it could have changed, and the refund each candidate placement would have
  given. It is a datum with a register entry of its own, at `reconstructed`, so it sits inside the
  block like every other. Its instances carry no `value` and no `settled_by`: they report what was
  not settled, which is why rule 13 checks each datum against its own declared shape.
- **A value withheld by a knowledge gap** is absent, and 006's `knowledge_gaps` says why (FR-009,
  006 FR-037). A value is never withheld for uncertainty (SC-003).

## Identity and version (FR-021, FR-022)

`reconstruction_engine` is the package's version and the digest of its rules registry. A change to
a rule's status or statement changes the digest. A change to an invariant or the arithmetic MUST
bump the package version; review enforces this, no test can detect it. Either way the identity
digest changes, the staleness test recomputes, and the old document stays at its own key
(006 FR-042). The reproduce path stops refusing every non-`not-applicable` value and refuses only one
whose engine is not the installed one, naming what differs (006 contract, Reproduction).

## Validation — new rules beside 006's ten

Run before the object is written, like the first ten.

| # | Rule | Requirement |
| - | ---- | ----------- |
| 11 | Every datum inside `reconstructed` is a `published` register entry at `reconstructed` or `derived`; no such datum appears anywhere else, and no datum of another tier appears inside it. | FR-014, FR-015 |
| 12 | Every `settled_by` entry names a rule that exists in the registry the identity's engine names, with status `adopted`, and of the family its `by` states. | FR-006, FR-007, SC-005 |
| 13 | Every instance carries exactly its datum's declared keys, and every `value` is an integer. | FR-008, SC-002, FR-003a |
| 14 | `reconstruction_engine` is not `not-applicable` when `reconstructed` or any datum of [estimates.md](./estimates.md) is present, and is `not-applicable` when none is. | FR-021, FR-038 |
| 17 | No settlement names a deduction rule but D-WIN-1, no estimate is present, and `inferred` holds no datum but 006's group silence (added 2026-12-28, T994; 15 and 16 are [estimates.md](./estimates.md)'s). | FR-041, SC-017 |

Rule 13 also checks that a proven state carries one settlement whose `facts` are exactly
`order_kind`, `order_entity` and `order_clock_ms`, the last equal to `value`. It refuses a proven
state whose `state` is not `age`, `building` or `technology`; whose `entity` is not a non-negative
integer, or an age outside 2 to 4; whose `participant` the document does not list; whose settlement's
`at_ms` differs from `value`, or whose rule settles something that does not prove that `state` (read
from the rules registry); that states the same participant, state and entity twice; or whose
`effects` is not empty, since no proof states one. It also refuses an `ages_reached` key outside 2 to
4, a `stock_totals` key that is not a clock in digits, and a negative value under either (added
2026-12-28, T994).

Rule 11 is tested the way 006 tested rule 6: a reconstructed value placed at an observed path, and
an observed value placed inside `reconstructed`, each rejected.

## Invariants (FR-017, SC-007)

The reconstruction checks the data-model's closed invariant set on its own output before the
document is built. A breach raises; the analyzer's existing barrier turns it into a refusal with the
breach as the message (a first analysis fails, a recompute keeps the prior document). A test plants
one breach per invariant in a synthetic stream and asserts nothing is published.

For engine 1 (added 2026-12-28, T994): no age is proven before that participant's announcement of it
(`proof-not-contradicted`), nothing is proven or seen after a resignation (`nothing-after-exit`), no
seen interval ends before it starts (`interval-ordered`), and no key has two instances
(`one-instance-per-key`).

### Contradicted knowledge (added 2026-12-28, T998)

The clock of the game's announcement is the recording's word. The age it names is not: it is read
from the participant's clicks (canonical-events-amendment.md). A proven age is the knowledge base's
reading of an order. When the two disagree, the contradiction points at the knowledge row but does not
prove it wrong (amended 2026-12-29).

- **Detection** covers every order, not only the earliest that proves a state. An order whose P1
  reading is age N is contradicted when its clock is before that participant's announcement of age N
  or of any lower age.
- **Withdrawal** covers the ordered entity, by kind and id, in the whole match and for every
  participant: its P1, P5, P6 and P7 proofs are all withdrawn. P2 stays, because the order itself
  states that building. A state another entity's order also proves stays, settled by that order.
- **Record.** `contradicted_knowledge` is a top-level list outside the register, as `knowledge_gaps`
  is, absent when there is none. One entry per entity, ordered by kind then id, from its earliest
  contradicted order: `entity_kind` (`unit`, `technology` or `building`), `entity`, `claimed_age`,
  `participant`, `order_clock_ms`, `announced_age` and `announced_at_ms`, the last two naming the
  earliest announcement that contradicts it. Rule 1 exempts the key and refuses any other shape.
- **Signal.** The analyzer logs one warning per entry, with the build and the entry's entity and
  ages, and no participant.
- **Limits.** Without a contradicting announcement nothing is detected: a wrong row can still be
  published from a match in which no announcement contradicts it. An announcement recorded late would
  withdraw a sound row for the match. Withdrawal is by id: a same-named entity with another id keeps
  its proofs. The game is assumed never to announce one age twice: a repeat that follows the
  next age's click would be read as that next age.

## Estimates are not in this block

The estimates of US6 are `inferred` data and sit under the document's `inferred` key, specified in
[estimates.md](./estimates.md). The two seen data they read are `observed` and sit under each
participant, beside 006's own participant data. Rule 11 keeps both kinds out of `reconstructed`. Rule 14 was amended on 2026-11-15 to count them: they are computed by
the reconstruction package, so `reconstruction_engine` names that package's version as soon as any
of them is present, and a changed estimation method bumps it (FR-038).

## The reader

`apps/web/src/features/analysis/api.ts` accepts version 3 structurally, as it accepted version 2.
US4's view reads `reconstructed` through new typed assertions, renders each value labelled as
modelled, and shows whether each condition was proven or settled by a rule. That rendering needs a
design-system spec first (constitution VI) and is planned in its own phase.
