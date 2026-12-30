# AnalysisTimeline

**Component**: `src/components/AnalysisTimeline/` (internal anatomy pieces: `ParticipantTimelineColumn`,
`AnalysisProgress`, `AnalysisFailureNotice` — not separate exports, the same relationship
`ReplayAvailabilityRow` has to `ReplayAvailabilityList` in
[`replay-availability.md`](./replay-availability.md))
**Feature**: 003, US4, and 008, US7 (§11) — consumed by `apps/web/src/features/analysis/` (T372), on the same match page
`MatchDetailPanel` (`match-history.md`) and `ReplayAvailabilityList` (`replay-availability.md`) render
**Requirements**: FR-030, FR-031, FR-032, FR-034, FR-035, FR-036, FR-037, FR-038, FR-041, FR-042,
FR-043, FR-043a, FR-043b, FR-043c, FR-044. SC-006, SC-007, SC-009a, SC-011, SC-013. US4 acceptance
scenarios 1, 2, 3, 4, 5, 7, 8. These are 003's; §11 names 008's.
**Depends on**: [`shared-primitives.md`](./shared-primitives.md) — `Button`, `Callout`, `Badge`,
`Skeleton`, `StatValue`. [`match-history.md`](./match-history.md) §11.2 — the `UnresolvedIdentifier`
treatment (label prefix, `type-identifier` — mono family and `text-secondary` by the role's own
contract, T531/research D7), reused verbatim for a technology, unit or
building id this component's own reference data cannot name (FR-043a), never reinvented for this
component's own three identifier kinds. [`match-history.md`](./match-history.md) §2 — team grouping
order, reused for `ParticipantTimelineColumn` ordering so this component reads as one more section of
the same match page rather than a second, differently-ordered roster.

**Tier**: composite (`src/composites/`).
**Surface class**: `dense` (README's "Surface density" section) — `space-4` between the summary
stats and the first list (§7), the tight rhythm a `dense` surface's within-row pairings use; the
ordered lists inside a column are chronological data, not free prose.

## 1. Purpose

Show, per participant, the factual account FR-043 requires — what they built, trained, researched and
ordered, and when — once a person has asked for that match to be analysed (FR-030), and let every
subsequent viewer read the identical, already-computed result without waiting (FR-031). Report progress
honestly while the analysis is still running, so a wait of up to a few minutes never reads as a frozen
page (SC-007), and state plainly, per failure shape, why a result cannot be shown, without ever
presenting a permanent limit as a button that fails (FR-034, FR-036).

**What this component does not render.** The entry point that exists before any analysis has ever been
requested — a plain "Request analysis" primary `Button`, wired directly in
`apps/web/src/features/analysis/` (T372) — is not part of this component's anatomy or its state
vocabulary. `AnalysisTimeline` renders once `state` is anything other than `absent`; a bare, unstyled
`Button` firing `POST /api/analyze` has no bespoke states beyond `Button`'s own and earns no spec of its
own, the same reasoning `match-history.md`'s own anatomy note gives for leaving `UploadControl` out of
`MatchDetailPanel`'s anatomy. The six states this component does own — `published`, `published` +
`stale`, `queued`/`running`, `failed`, `unavailable`, `refused` — are exactly the six stories T371
builds.

## 2. Anatomy

```
AnalysisTimeline                                        one per match, rendered from the match-detail
│                                                        response's `analysis` object (contracts/http-api.md)
├─ Heading                    h3, "Match analysis" — present in every state below
├─ StaleRecomputeNotice       present only when state="published" and stale=true — §3.4
├─ EngineProvenance           text-secondary, xs — "Analysed with <engine> <version> on <date>."
│                             present only when state="published" (constitution IV traceability)
└─ (state-dependent body, exactly one of:)
   ├─ AnalysisProgress                              state="queued" | "running" — §3, §5
   ├─ ParticipantTimelineColumn ×n                  state="published" — the factual account, §2.1, §11
   └─ AnalysisFailureNotice                         state="failed" | "unavailable" | "refused" — §3

ParticipantTimelineColumn                             one per participant, team-grouped in the same
│                                                      order ParticipantsTable uses (match-history.md §2)
├─ ParticipantHeading         alias, civilisation name (or UnresolvedIdentifier, §3.2)
├─ SummaryStats               ApmStat + ActionsStat + VillagersOrderedStat — StatValue/compact, §2.1
├─ AgeUpList                  one row per age — §3.1, the wording requirement; §11.3, arrival and proof
├─ BuildOrderList             chronological, one row per BuildEvent
├─ TrainingOrderList          chronological, one row per TrainingEvent, with its trained count
├─ ResearchList               chronological, one row per ResearchEvent — excludes the three age-up
│                             technology ids, which appear only in AgeUpList (§2.1)
└─ ResignedLine               present only when resigned_at_ms is not null — §2.1
```

**IP note**: every name rendered — civilisation, technology, unit, building — is factual text in this
system's own typeface. No civilisation emblem, no technology icon, no unit portrait, no building
thumbnail anywhere in this component. Constitution X.

### 2.1 What each row says, and what it deliberately does not invent

The data this component is fed is `MatchTimeline` (`contracts/analysis.md`), and every field name on
the wire is load-bearing there for a reason this component must not undo by choosing a friendlier
label that erases the distinction the contract drew:

- **`AgeUpList`** — see §3.1. This is the one place FR-043c's wording rule applies, and it is the
  reason this component has its own spec section for wording rather than leaving it to whoever writes
  the JSX.
- **`BuildOrderList` / `TrainingOrderList`** — two separate chronological lists, not one merged feed.
  `MatchTimeline` carries `builds` and `trainings` as two separate sequences and this component renders
  them as given; merging them into one interleaved list would require inventing a total order across
  two arrays the contract does not itself merge, which is exactly the kind of derived quantity FR-043b
  forbids for a different field on the same artifact. `TrainingOrderList` shows each `TrainingEvent`'s
  `amount` beside the unit — "3× `<Unit>`" — because a `DeQueue` command can queue more than one at a
  time; it is a command count, the same discipline `VillagersOrderedStat` states below for the whole
  match.
- **`ResearchList`** excludes technology ids 101, 102 and 103 (the three age-up commands) even though
  `ResearchEvent`'s own shape (`technology_id` + `world_time_ms`, first occurrence only) could carry
  them. An age-up command already has its own row, in `AgeUpList`, worded under FR-043c's rule; showing
  it a second time in the research list, whose rows say when a technology was ordered (§11.5), would
  put the same fact on the page twice under two different framings, and leave the reader to work out
  that both rows are one click. One fact, one row, one wording.
- **`VillagersOrderedStat`** is labelled **"Villagers ordered"**, never "Villagers trained" and never
  "Villagers" — FR-043b's own naming rule, restated here because this component is where a shorter,
  friendlier label would otherwise get invented at review time. It always carries a secondary line,
  `text-secondary` `xs`, **"Training commands, net of cancelled orders — not a population count."** —
  present in every rendering, not only the first one a reader sees, because `contracts/analysis.md`
  documents this as "one refactor away at all times" and a label that is only sometimes accompanied by
  its own caveat is a label a later edit silently strips.
- **`ApmStat` / `ActionsStat`** — `StatValue/compact`, "Actions per minute" (rounded to the nearest
  whole number — an activity rate, not a countdown, so the floor-only discipline `describeCaptureCountdown`
  uses for a deadline does not apply here) and "Actions" (the whole-match count, unrounded). Neither
  carries a delta; there is nothing to compare against inside this feature's scope (spec.md's own
  "no benchmark, no comparison" boundary).
- **`ResignedLine`** renders only `resigned_at_ms`, worded **"Resigned at `<mm:ss>`"**, and is entirely
  absent — never a placeholder, never "Still playing" — for a participant who did not resign.
  **`MatchTimeline` carries no separate "defeated" signal** (`contracts/analysis.md`'s dataclass has
  `resigned_at_ms` and nothing else describing how the match ended for a participant), though FR-043's
  own prose names "defeated or resigned" together. This component does not paper over that gap with an
  invented "Defeated" label for a participant who simply has no `resigned_at_ms` — that would be exactly
  the guess-dressed-as-a-fact FR-020/FR-043a forbid for a name, applied here to an outcome instead. A
  participant with no `ResignedLine` is presented with nothing on that subject, which is the honest
  reading of what the artifact actually contains.
- Every time value across every list (`AgeUpList` excepted, worded per §3.1) renders as `m:ss` — minutes
  unpadded, seconds zero-padded, floored from `world_time_ms` (never rounded up, so a row never claims
  an order happened before it did).

## 3. The six states this component renders

Six of the seven values `contracts/http-api.md`'s `analysis` object carries reach this component
(`absent` does not — §1). `queued` and `running` share one rendering, `AnalysisProgress`; `published`
carries a second, independent axis (`stale`) that changes what sits _beside_ the timeline, never what
replaces it.

| `state`                     | Heading region                | Body                                           | Action offered                               |
| --------------------------- | ----------------------------- | ---------------------------------------------- | -------------------------------------------- |
| `queued`                    | plain                         | `AnalysisProgress`, "Waiting to start…"        | none — leave and come back (FR-035)          |
| `running`                   | plain                         | `AnalysisProgress`, "Analysing this match…"    | none — leave and come back (FR-035)          |
| `published`, `stale: false` | plain                         | full `ParticipantTimelineColumn ×n`            | none — there is nothing to do                |
| `published`, `stale: true`  | `StaleRecomputeNotice` — §3.4 | full `ParticipantTimelineColumn ×n`, unchanged | `Button/secondary` "Recompute"               |
| `failed`                    | none                          | `AnalysisFailureNotice`, `danger` — §3.5       | none — a parse is deterministic              |
| `unavailable`               | none                          | `AnalysisFailureNotice`, `danger` — §3.5       | none — permanent (FR-034)                    |
| `refused`                   | none                          | `AnalysisFailureNotice`, `warning` — §3.5      | `Button/secondary` "Try requesting analysis" |

`queued` and `running` render identically apart from that one line of copy — neither carries a
percentage or an ETA, because nothing in `contracts/analysis.md` or `contracts/http-api.md` produces one
(the state column is the only signal), and inventing a progress bar with no real numerator would be the
same fabricated-precision failure `describeCaptureCountdown` was written to avoid for a deadline.

### 3.1 An age-up time is worded as ordered, never as reached (FR-043c) — normative copy

The click line of every `AgeUpList` row reads, exactly (§11.3 adds the arrival and the proof below it):

> **`<Age name>` ordered — `<m:ss>`**

Never "Reached `<Age name>` at `<time>`", never "`<Age name>` at `<time>`" with the verb dropped, and
never a past-tense construction that could be misread as the age having arrived. The reason is stated in
`contracts/analysis.md`: `age_up_commands` is a mapping from a research **command**, not from a
completion event, and the two differ by the age's own research duration — a fact that varies by
civilisation and game speed and that no reference data in this repository holds. "Ordered Feudal Age at
6:41" is true of the recording; "Reached Feudal Age at 6:41" would be false by roughly the research
duration, in the direction that flatters the player, and this component must never say it.

`<Age name>` resolves technology ids 101, 102 and 103 to Feudal Age, Castle Age and Imperial Age
respectively (the order `contracts/analysis.md`'s own comment gives) through the same reference-data
lookup every other technology name in this component uses — this component does not hardcode the three
names itself, and if the lookup ever returns nothing for one of the three, §3.2's `UnresolvedIdentifier`
treatment applies to that row exactly as it would to any other technology id, still worded "`ordered`"
around it: **"Technology ID 101 ordered — 6:41."**

The click line appears only for an age actually ordered — `age_up_commands` carries no zero or placeholder
entry for an age nobody ordered, and this component renders no such line for it: never "Feudal Age — not ordered",
which would assert a negative fact about a game state this artifact cannot see (a match that ended before
Feudal, or a participant defeated before ordering it, look identical to "never asked", and inventing a
distinction between them is not something this data supports). Rows are ordered chronologically, oldest
first, matching every other list in this component.

`age_up_commands` is already deduplicated against a double-click before it reaches this component
(`contracts/analysis.md`: "first occurrence only" / "collapse a command repeated by a double-click to
one event", FR-043c's own second clause) — this component renders the map exactly as given and performs
no deduplication of its own, so there is exactly one place in the whole pipeline responsible for that
rule, not two that could drift.

### 3.2 An unnamed technology, unit or building identifier (FR-043a)

Wherever this component's own reference data cannot name a `technology_id`, `unit_id` or `building_id` —
a new game version, ahead of this service's own naming table — the field renders as an
`UnresolvedIdentifier`, reusing `match-history.md` §11.2's treatment unchanged, generalised from
"Civilisation ID" / "Map ID" to this component's own three kinds:

- **"Technology ID `<n>`"**, **"Unit ID `<n>`"**, **"Building ID `<n>`"** — the label prefix names what
  the number is an id _of_, never the bare number and never the field's own label with nothing marking
  it unresolved.
- `type-identifier` (research D7, FR-007) — `text-secondary`, never `text-primary`, by the role's own
  contract: one step down the same hierarchy a resolved name sits at, exactly as `match-history.md`
  §11.2 states for `Civilisation`/`Map`. The role also carries the mono family: an id is data, a name
  is prose, and this component does not blur the two typefaces any more than `match-history.md` does
  for its own pair.

No icon, no additional colour token, no fourth signal — three (wording, colour step, typeface) already
clear constitution VI's "never colour alone" rule, the identical reasoning `match-history.md` §11.2
states for its own two fields. This treatment reaches every list in §2 that names a technology, unit or
building: `BuildOrderList`, `TrainingOrderList`, `ResearchList`, and `AgeUpList` per §3.1's own note.

### 3.3 `stale` is a fact about the published analysis, not about this component's confidence in it

`stale: true` means the stored `parser_version` differs from the engine currently running
(`contracts/http-api.md`) — it says nothing about whether the numbers on the page are wrong, only that a
newer engine exists and could, in principle, produce a different reading. `StaleRecomputeNotice` (§3.4)
is worded to match that: it never says "This analysis may be inaccurate," which would assert a doubt this
component has no basis for.

### 3.4 A stale published analysis: the facts stay, the recompute sits beside them (FR-041)

**The whole of §2's `ParticipantTimelineColumn ×n` renders exactly as it would if `stale` were `false` —
same rows, same order, same wording, no dimming, no strikethrough, no reduced opacity.** `StaleRecomputeNotice`
is a single inline row, placed between `Heading` and `EngineProvenance` (§2's anatomy), never a `Callout`
and never anything that pushes the timeline below the fold or visually separates it from the rest of the
page as "in question":

```
StaleRecomputeNotice
├─ Badge/info    "Newer analysis engine available"
└─ Button/secondary   "Recompute"
```

This is the concrete answer to FR-041's own prohibition: "never a warning that hides the result." A
`Callout` — this system's own component for "explain an outcome the user did not ask for" — is
deliberately **not** used here, even at `info` tone, because every `Callout` in this system is a full-
width block with its own heading and body that visually announces "something to read before the content
below," and a stale analysis is not that: the content below is exactly as good as it was a moment ago,
and nothing about it needs to be read first. A single `Badge` plus a single `Button`, sitting on one line
above facts that render unchanged, says "an upgrade exists" without implying the facts beneath it are in
doubt.

**Recompute is the identical action a first request or a `refused` retry is** — `Button`'s click fires
`POST /api/analyze` on this match, which re-claims the row and re-derives it from the retained recording,
reaching no source (FR-041, SC-009a, `contracts/http-api.md`). Clicking it does not clear or hide the
current `ParticipantTimelineColumn`s while the recompute runs: the page keeps showing the last published
result, `StaleRecomputeNotice`'s `Button` moves to `Button`'s own `loading` state (label "Recomputing…"),
and the whole component swaps to the new published result only once the recompute itself publishes — at
no point does a reader see less than they saw before clicking.

### 3.5 The three failure shapes, and why they read differently (FR-034, FR-036, FR-047)

None of the three shares the "distinguish and display" reasoning `replay-availability.md` §3 already
states for a different pair — different label, and tone chosen for the same reason that file gives:
`danger` where the door is genuinely and permanently closed, a third tone where it is not.

| `state`       | Heading                                    | Body (exact copy)                                                                                                      | Tone      | Action                    |
| ------------- | ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------- | --------- | ------------------------- |
| `failed`      | "This match could not be analysed"         | "The recorded game could not be parsed." + secondary line `text-secondary`/`type-machine`: "Error: `<error_class>`"    | `danger`  | none                      |
| `unavailable` | "Analysis is not available for this match" | "This match's recorded game is no longer available, and it was never analysed. It cannot be analysed now."             | `danger`  | none                      |
| `refused`     | "Analysis is temporarily unavailable"      | "This service has reached its limit for the number of recordings it can keep for analysis right now. Try again later." | `warning` | "Try requesting analysis" |

**Why `failed` and `unavailable` share `danger` and offer nothing.** Both are closed doors for a reason
that trying again cannot fix right now: `failed` because a parse is deterministic and a second attempt on
the same bytes is a second identical failure that costs another fetch (`contracts/analysis.md`,
FR-036) — this component offers no "Try again" for exactly that reason, not because retrying is
forbidden by policy but because it is known in advance to fail identically; `unavailable` because the
source's own recording is gone and FR-034 explicitly forbids presenting that as "an action that fails."
They differ in heading and body text alone — no icon, no second colour — and a reader converting either
screenshot to greyscale still tells them apart from the words alone, the same acceptance discipline
`replay-availability.md` §11 states for its own pair of permanent states.

**Why `refused` is the one warning, and the one with a button.** `contracts/http-api.md` and
`data-model.md` both say the same thing about this state alone: "it may be asked for again later." That
is a real, structural difference from the other two — the cap is a volume constraint that changes as
other recordings age out or as the operator raises it, not a fact about this match's bytes — and it is
why `refused` gets `warning` rather than `danger` (README's own reading: "something will go wrong if
nothing changes" fits a constraint that can lift; `danger`'s "something failed, or is about to be
irreversible" does not) and the one retry button among the three. Clicking it fires the identical
`POST /api/analyze` §3.4 describes; a still-full cap simply answers `refused` again, and the component
shows the same notice, not a different one for "refused again."

`failed`'s `error_class` is the failure class `apps/analyzer` recorded (constitution V, FR-036), never the traceback, and the API carries it as `analysis.error_class`. `AttemptsExhausted` is the one class that is not a parse failure
(the attempts bound ended the row, T706a, and the attempts may have been spent on source throttles or outages): its body is "The analysis was interrupted and is not retried." — heading kept, the "Error:" line kept,
no claim about parsing, and no attempt count (the bound is configuration, not copy). Every other class, and an absent one, keeps the parse sentence above.

## 4. Variants and sizes

No variant axis. `AnalysisTimeline` takes its entire shape from the `analysis` object and, once
`published`, from `MatchTimeline`'s own content (§2, §3). Sizing is responsive, not independent (§8).

## 5. States

The closed interaction-state vocabulary (README) applies to `AnalysisTimeline` as a whole and,
separately, to `StaleRecomputeNotice`'s and `AnalysisFailureNotice`'s own `Button`s — distinct from the
six domain states tabled in §3, which this vocabulary's `loading`/`error`/`empty` are not.

- **default** — as tabled in §3, for whichever `state` the match-detail response carries.
- **hover / focus-visible / active** — none on `Heading`, `EngineProvenance`, or any list row; all are
  static text. `Button`s (`Recompute`, "Try requesting analysis") follow `Button`'s own states.
- **disabled** — neither `Button` has a disabled form. `Recompute` is offered only while `stale: true`
  (never rendered and disabled otherwise — the same "absent, not disabled" rule
  `replay-availability.md` §5 states for its own `DownloadAction`); "Try requesting analysis" is never
  disabled while shown, because a `refused` state that still forbids asking again would need a reason
  this component has no field for.
- **loading** — before the match-detail response carries an `analysis` object at all: `Heading` renders,
  then one `Skeleton/block` per the smallest known participant count (2, matching
  `replay-availability.md` §5's identical rule), at `ParticipantTimelineColumn`'s own footprint. This is
  the ordinary "the page has not loaded yet" case, and it is not to be confused with the `queued`/`running`
  domain state (§3), which is reached only once the response is known and says `state: "queued"` or
  `"running"` — a real fact about the analysis, not an unloaded page.
- **`AnalysisProgress`'s own refresh** — while `state` is `queued` or `running`, this component polls
  `GET /api/matches/{game_id}` every 5 seconds and re-renders from the response, so the page moves itself
  from progress to a published, failed, unavailable or refused result without a manual reload — the
  concrete mechanism behind FR-035's "let the user leave and come back": leaving means navigating away
  and returning to find the right state already showing, not necessarily watching this page the whole
  time. Polling stops the instant `state` is anything other than `queued`/`running`, and stops entirely
  when the component unmounts. A `queued` summary (an unclaimed analysis; the server also serves a `running` one whose lease expired as `queued`) makes it send one `POST /api/analyze` per page view, not one per poll and never while `running`; if that `POST` is refused, polling stops and the page shows the refusal in a `Callout` with a "Try again". A first request (from `absent`, where there is nothing to keep) shows `AnalysisProgress` at the click, without waiting on its `POST /api/analyze` response; Recompute (§3.4) and the refused retry (§3.5) keep their frame and move their own `Button` to `loading` instead.
  While that `POST` is unsettled, no poll's read (`absent` or any other) is taken as the click's outcome; progress
  or `loading` stays shown. Once it settles, accepted or refused, the page refetches the match once and shows
  that read: a refused first request ends progress and shows the request again, and a refused Recompute leaves
  the published result with Recompute offered again. SC-007's "never a frozen screen" holds: something always
  moves at once (progress, or the clicked `Button`'s `loading` state) and the content never disappears.
- **error** — a network failure loading the match-detail response itself (not any of §3's domain states,
  which are not errors): `Callout/danger` in place of this whole section, "We could not load this
  match's analysis. Try again." with a retry — matching `match-history.md`'s and
  `replay-availability.md`'s identical shape for their own load failures. A poll (above) that fails
  once is retried silently at the next interval rather than surfacing this Callout, so a single dropped
  request during a multi-minute wait never interrupts `AnalysisProgress` with an alarming message; only
  a load failure on the page's own first fetch shows this state. This retry fires the component's own
  `onRetryLoad`, not `onRetry` (FR-032, T557, README's rule 9) — the one deliberate exception to this
  system's usual single retry callback, because this is the one component with two retry-shaped
  actions: reloading this page's own data (`onRetryLoad`, this bullet) and recomputing the analysis
  itself (`onRequestAnalysis`, §3.4/§3.5's `Recompute`/"Try requesting analysis"). A plain `onRetry`
  here would leave a reader of the source unable to tell which of the two it retried.
- **empty** — not applicable in the sense this vocabulary usually means it: there is no participant list
  that can be legitimately empty once `state` is `published` (`contracts/analysis.md`'s
  `MatchTimeline.participants` is never empty for a real match), and the `absent` state that would
  otherwise be "nothing here yet" is out of this component's scope (§1).
- **selection** — not applicable; no participant column or list row marks itself current within a set.
- **expansion** — two buttons open a long list in place: every stock checkpoint, and the units seen
  (§11.7). Every other list always renders in full — there is no "show more" on a build order or a
  research list — and `stale`'s `StaleRecomputeNotice` (§3.4) sits beside the timeline, not behind it.

## 6. Tokens used

Colour: `surface` (page), `surface-sunken` (`Skeleton` fill, `neutral` `Badge` fill via that component),
`surface-raised` (`Callout` fill, tone-variant `Badge` fill, via those components), `text-primary`
(aliases, resolved names, list values), `text-secondary` (labels, `EngineProvenance`, "Analysing this
match…"/"Waiting to start…", `VillagersOrderedStat`'s caveat line, `UnresolvedIdentifier`'s id text,
§2.1), `info` (`StaleRecomputeNotice`'s `Badge`, via that component), `warning` (`refused`'s `Callout`
heading, via that component), `danger` (`failed`/`unavailable`'s `Callout` heading, via that component),
`border-strong` (`Button/secondary`'s boundary), `focus-ring`. No new colour token and no new pair: every
one is already measured in `specs/README.md`'s contrast table and already asserted in
`tokens/build-tokens.test.mjs` via `Badge`'s, `Callout`'s and `Button`'s own use.

Typography (T531, research D7): `type-numeric` for every time value (`m:ss`) and every count
(`StatValue`'s figures) — the mono family with `tabular-nums`, so alignment does not ride on the
family happening to be monospaced; `type-identifier` for every `UnresolvedIdentifier`'s number — the
same reasoning every raw identifier in this system gives, now the mono family and `text-secondary` by
the role's own contract rather than DS-8's shared, undifferentiated `font-mono`; `sans` for every
name, label and sentence. Sizes: `Heading` `xl`
(matching `MatchDetailPanel`'s own panel heading, `match-history.md` §6); participant heading `lg`
`semibold`; list rows and `EngineProvenance` `sm`/`xs`; `StatValue/compact` per that component's own
sizing. Weights `semibold` on aliases, participant headings and figures; `normal` elsewhere.

Radius: `lg` (`Callout`, `ParticipantTimelineColumn` card at 375), `full` (`Badge`), `md` (`Button`).
Elevation `none` throughout — `profile-summary.md`'s reasoning against shadowed cards in a fast-read list
applies identically here. Motion: `duration.fast` + `easing.standard` on `Button`'s own states; **no
motion on any figure or list row** (`StatValue`'s own rule, README rule 1) — nothing counts up, nothing
fades in as it is read, including the moment a poll (§5) turns `running` into `published`. `Skeleton`'s
own pulse, `duration.slow`, stops on its resting frame under `prefers-reduced-motion: reduce`.

Gaps in play: none. **DS-8 closed** (T531) — every time value and count now carries `type-numeric`,
whose `tabular-nums` keeps alignment independent of the mono family.

## 7. Spacing

| Between                                                                       | Step                                                                                                              |
| ----------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| `ReplayAvailabilityList` (above) to `AnalysisTimeline`                        | `space-8` — the same wide gap `replay-availability.md` §8 uses between its own two distinct subjects on this page |
| `Heading` to `StaleRecomputeNotice` (when present)                            | `space-3`                                                                                                         |
| `Heading`/`StaleRecomputeNotice` to `EngineProvenance`                        | `space-1`                                                                                                         |
| `EngineProvenance` to body (progress / timeline / failure)                    | `space-4`                                                                                                         |
| Between `ParticipantTimelineColumn`s                                          | `space-6`                                                                                                         |
| `ParticipantHeading` to `SummaryStats`                                        | `space-2`                                                                                                         |
| `SummaryStats` to `AgeUpList`                                                 | `space-4`                                                                                                         |
| Between `AgeUpList` / `BuildOrderList` / `TrainingOrderList` / `ResearchList` | `space-4`                                                                                                         |
| Last list to `ResignedLine` (when present)                                    | `space-3`                                                                                                         |
| `StaleRecomputeNotice`'s `Badge` to its `Button`                              | `space-3`                                                                                                         |
| `AnalysisFailureNotice`'s body to its `Button` (`refused` only)               | `space-4`                                                                                                         |

## 8. Responsive

- **375** — each `ParticipantTimelineColumn` is a stacked full-width card: `ParticipantHeading`,
  `SummaryStats` wrapping onto its own line, then each list stacked beneath with its own heading. No
  field truncates or ellipsises — `profile-summary.md`'s figure rule extended to a technology, unit or
  building name, the same discipline `favourites-list.md` §8 already states for its own rows.
- **768** — two `ParticipantTimelineColumn`s from the same `TeamGroup` sit side by side, matching
  `match-history.md` §8's identical rule for `ParticipantsTable` at this width; `SummaryStats` sits on
  one line beside `ParticipantHeading`.
- **1280** — columns widen with the page; still one card per participant, never a `<table>` — the lists
  inside a column are prose-shaped (a build order, a research order), not a comparable grid of figures
  the way `ParticipantsTable` or `MatchRow` are, so a column does not gain a table layout at any
  width, the same reasoning `favourites-list.md` §8 and `replay-availability.md` §9 give for keeping one
  shape.

**Do not render both layouts and hide one** — one DOM, restructured at the breakpoint, the rule every
other spec in this directory states identically.

`AnalysisProgress`'s skeleton footprint (§5) matches the loaded `ParticipantTimelineColumn` footprint at
the same viewport, so a poll that turns `running` into `published` does not resize a column (§11.9).

## 9. Accessibility

- `AnalysisTimeline` is a `<section aria-labelledby>` headed by `Heading` (`<h3>`, matching
  `ReplayAvailabilityList`'s own heading level on the same page).
- Each `ParticipantTimelineColumn` is headed by its own `<h4>` (`ParticipantHeading`'s alias); each list
  (`AgeUpList`, `BuildOrderList`, `TrainingOrderList`, `ResearchList`) is an `<ol>` — order is the fact
  being shown, and an unordered list would misstate that a build order and a research order are sequences.
- `UnresolvedIdentifier` (§3.2) carries `match-history.md` §11.5's own rule: the visible label prefix
  ("Technology ID," "Unit ID," "Building ID") is real text inside the row, needing no additional
  `aria-label` because the words already say what the number is.
- `StaleRecomputeNotice`'s `Badge` label is real text, immediately followed by its `Button` in document
  order — never colour alone (constitution VI), matching `capture-state-badge.md` §11's identical rule
  for its own badge-plus-context pairing.
- `AnalysisFailureNotice` uses `Callout`'s own tone-to-role mapping (`shared-primitives.md`'s `Callout`
  accessibility rule): `role="alert"` for `danger` (`failed`, `unavailable`) and `role="status"` for
  `warning` (`refused`). `refused` is a state the user can act on rather than an error thrown at them —
  it carries a "Try requesting analysis" button — so `status` (polite) is the correct live-region
  politeness for it, not `alert` (assertive). The component follows this real mapping.
- The poll (§5) that refreshes a `queued`/`running` page carries no `aria-live` region of its own: the
  transition from progress to a result is a full re-render of this section, not a status line that
  updates in place, so there is nothing here that would double-announce the way `shared-primitives.md`
  warns a first-paint `Callout` with `aria-live` would.
- `Recompute` and "Try requesting analysis" are real `<button>`s, never a `<div>` with a click handler;
  touch target ≥ 44px on both, per `Button`.
- Every figure and every name is selectable text, never an image or canvas — `profile-summary.md`'s rule
  extended here.
- Contrast per `specs/README.md`'s measured table, entirely through `Badge`, `Callout`, `Button` and
  `StatValue`.
- Usable at 200% zoom and 320px logical width without horizontal scrolling; no list item truncates at any
  viewport (§8).

## 10. Visual acceptance criteria

- [ ] The `published`, not-stale story shows every `ParticipantTimelineColumn` from §2's anatomy with no
      `StaleRecomputeNotice` present anywhere in the frame.
- [ ] The `published`-and-`stale` story shows the identical `ParticipantTimelineColumn` content as the
      not-stale story, placed side by side to confirm the two are pixel-identical below the notice — plus
      a `Badge`/`Button` pair above it and nothing dimmed, struck through, or collapsed.
- [ ] An `AgeUpList` click line in any `published` story reads "`<Age name>` ordered — `<m:ss>`" — never
      "Reached," never a bare time with no verb — confirmed against a second story that seeds an
      unresolved age-up technology id and shows "Technology ID `<n>` ordered — `<m:ss>`" with the same
      verb.
- [ ] A story seeded with an unresolved technology, unit and building id each renders that field's
      `UnresolvedIdentifier` form (§3.2) in `type-identifier`, visibly distinct from a resolved
      name in the same story's other rows, placed in one frame.
- [ ] The `VillagersOrderedStat` in every `published` story shows both "Villagers ordered" and its
      secondary caveat line in the same frame — never the label alone.
- [ ] The `running` (progress) story shows `AnalysisProgress`'s skeleton at the same footprint as the
      loaded `published` story's first column, at the same viewport, so the two can be compared for
      reflow.
- [ ] `failed`, `unavailable` and `refused` each render a distinct heading and body string with no two
      sharing wording, and `failed`/`unavailable` (both `danger`) are still distinguishable from each
      other by heading text alone when the frame is converted to greyscale.
- [ ] `refused` is the only one of the three failure stories showing a `Button`; `failed` and
      `unavailable` show none — cross-checked in one combined frame against
      `replay-availability.md`'s equivalent "action present only where it can succeed" criterion.
- [ ] Converting the `refused` story to greyscale still distinguishes it from `failed`/`unavailable` by
      wording and by the presence of the button alone, not by tone (constitution VI).
- [ ] No civilisation, technology, unit or building icon, portrait or thumbnail appears in any frame —
      only text, in this system's own typeface.
- [ ] `ParticipantHeading` (`lg`, `semibold`) is visibly larger than the list rows beneath it (`sm`) —
      a token-correct column that sized a build-order row the same as the participant's own name would
      leave a reader unable to tell whose timeline they are reading without re-scanning upward, and
      fails this criterion (FR-063).

## 11. The proven values (008, US7)

This section covers 008's FR-048 and SC-019, and its US7. In this section, FR, SC and US numbers are
008's. Sections 1 to 10 stay in force; where this section says more, it wins.

The problem it solves: a reader wants to know what certainly happened, and must never take an order
for a result, or missing evidence for a fact.

Four rules decide every word:

1. "Reached" is used only for an age the game announced.
2. A proof is worded "there by `<m:ss>` at the latest". The words "built at", "finished" and
   "completed" never appear. A proof says nothing about any later time.
3. When nothing is known, the page says "unknown", or says what the recording does not contain. It
   never says that something did not happen.
4. No paused value appears: no modelled arrival, spending, idle time, population, loss or estimate,
   and no placeholder for one.

### 11.1 When this section applies

The prop `proven` turns it on. `apps/web` sets it when at least one entry of the document's
`provenance` carries `"engine": 1`.

When `proven` is false or absent, the document was analysed before engine 1. Nothing of this section
renders, no "unknown" line included, because "this recording has no checkpoint" would then be false.
The one exception is §11.5's row wording, which is true of every document. `StaleRecomputeNotice`
already offers the way to the new values.

### 11.2 Anatomy

```
AnalysisTimeline (state="published", proven)
├─ Heading, StaleRecomputeNotice, EngineProvenance        unchanged
├─ ProvenanceNote             one sentence, below EngineProvenance
├─ StockTotals                one per match, above the columns — §11.6
└─ ParticipantTimelineColumn ×n
   ├─ ParticipantHeading, SummaryStats                    unchanged
   ├─ StartingResourcesLine   §11.8
   ├─ AgeUpList               extended — §11.3. No row: "This player ordered no age up in this recording."
   ├─ ProvenBuildingList      "Buildings certainly there" — §11.4
   ├─ ProvenTechnologyList    "Technologies certainly there" — §11.4
   ├─ BuildOrderList          with a note — §11.5. No row: "This player placed no building in this recording, walls not counted."
   ├─ TrainingOrderList       No row: "No unit order by this player could be read in this recording."
   ├─ ResearchList            with a note — §11.5. No row: "This player ordered no technology in this recording, age ups aside."
   ├─ BuildingsSeenList       "Producing buildings seen" — §11.7
   ├─ UnitsSeenList           "Units seen", behind a button — §11.7
   └─ ResignedLine            unchanged
```

The short proven lists come before the long order lists, so that a reader meets them first.

`ProvenanceNote` reads, exactly:

> Every value below is read from the recording, counted in it, or proven by an order in it. None is an estimate.

No new primitive is needed. Lists use the component's own `ListSection`, which gains two optional
props: `note` (a sentence between the label and the list) and `emptyText` (a sentence that takes the
place of the list when it has no row). The stock totals use `Table`. The two long lists use `Button`.

**No badge, no icon and no colour marks certainty.** `success` would say that something went well and
`warning` that something is wrong; neither is meant. The words carry the state.

### 11.3 Ages: ordered, reached, there by

One `AgeUpList` row per age. A row holds up to three facts, always in this order, each on its own
line. A fact the document does not carry has no line, except the second one, as tabled.

| Fact                     | Source                   | Exact copy                                                 |
| ------------------------ | ------------------------ | ---------------------------------------------------------- |
| The click                | `age_up_commands`        | `<Age name>` ordered — `<m:ss>` (§3.1, unchanged)          |
| The arrival, announced   | `ages_reached`           | Reached — `<m:ss>`, announced by the game                  |
| The arrival, not read    | a click and no such key  | No arrival could be read in this recording                 |
| The proof                | `proven_state`, kind age | There by `<m:ss>` at the latest, then a proof line (§11.4) |

- A clicked age with no arrival in the document always shows that line: the recording announced none,
  or none that could be read. It is not worded "not reached": a recording may stop before the arrival.
- An age that has a proof and no click has a row too. Its first line is `<Age name>` alone. It shows no
  arrival line, since there was no click to follow.
- An age with neither a click, an arrival nor a proof has no row.
- A proof of the Dark Age (age 1) is not shown: every participant is at or past it, so it says nothing.
- An announced age keeps its proof line. The two never merge: one is the time, the other a limit.
- Rows are ordered by the earliest clock each one shows.

Ages 2, 3 and 4 are technologies 101, 102 and 103, so a name is resolved as §3.1 says, and an
unresolved one reads "Technology ID `<n>`".

### 11.4 Certainly there: the proven buildings and technologies

Two lists, one row per building type and one per technology, ordered by time. Every row is shown.
There is one row per type at most, so neither list grows with the length of the match.

| Part             | Buildings                                                                          | Technologies                                             |
| ---------------- | ---------------------------------------------------------------------------------- | -------------------------------------------------------- |
| Label            | Buildings certainly there                                                          | Technologies certainly there                             |
| Note             | At least one of each was there by the time shown, maybe earlier. Later is unknown. | Each was there by the time shown, maybe earlier.         |
| Row, line 1      | `<Building>` — there by `<m:ss>` at the latest                                     | `<Technology>` — there by `<m:ss>` at the latest         |
| Row, line 2      | the proof line                                                                     | the proof line                                           |
| When it is empty | Unknown. No order in this recording proves a building.                             | Unknown. No order in this recording proves a technology. |

**The proof line** names the order, in words, for every proven state, ages included (SC-019). It is
always visible: never a tooltip, never behind a button. It is built from three pieces:

> `Proof: <the order> at <m:ss><why it proves it>.`

| Kind of order | `<the order>`                               |
| ------------- | ------------------------------------------- |
| a unit        | `<Unit>` ordered                            |
| a research    | `<Technology>` ordered (an age-up included) |
| a placement   | `<Building>` placed                         |

| Rule of the proof                                 | `<why it proves it>`                                        |
| ------------------------------------------------- | ----------------------------------------------------------- |
| the age an order needs (`P1`)                     | , which needs this age                                      |
| the building an order was given from (`P2`, `P7`) | , from this building                                        |
| what an order requires (`P5`, `P6`)               | , which needs this building / , which needs this technology |
| any other rule id                                 | (rule `<id>`), after a space, the id in `type-machine`      |

Three full examples:

- Feudal Age row: "There by 12:00 at the latest" then "Proof: Archer ordered at 12:00, which needs this age."
- "Archery Range — there by 12:00 at the latest" then "Proof: Archer ordered at 12:00, from this building."
- "Barracks — there by 9:30 at the latest" then "Proof: Archery Range placed at 9:30, which needs this building."

The order's name and time are those of its own row in the lists below, so a reader can find it there.
An unnamed unit, technology or building reads as `UnresolvedIdentifier` (§3.2), inside the sentence.

If the document gives the order's clock but not its kind or its entity, the line reads "Proof: an order
at `<m:ss>` (rule `<id>`)." This is a fallback for a malformed instance. It does not meet SC-019, and no
golden document may need it. The component never finds the order by comparing clocks: two orders can
share one.

### 11.5 Placed or ordered, and not proven

An unproven building or technology is not given a mark on its row. Most rows would carry it, and a
type can have one proven building and one that is only placed. The row's verb and the list's note say it.

| List             | Row, in every document            | Note, only when `proven`                                                                                                                 |
| ---------------- | --------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `BuildOrderList` | `<Building>` placed — `<m:ss>`    | Each line is a placement. It does not say that the building was ever there. “Buildings certainly there” lists the types an order proves. |
| `ResearchList`   | `<Technology>` ordered — `<m:ss>` | Each line is an order. It does not say that the technology arrived. “Technologies certainly there” lists the ones an order proves.       |

So a House placed at 0:15 and proven by nothing reads "House placed — 0:15" and is absent from
"Buildings certainly there". It is never shown as built, and never as "not built".

`TrainingOrderList` keeps its rows and its label, which already say "order". The list labels "Build
order", "Training order" and "Research" do not change.

### 11.6 The stock total

One table for the match, not one list per participant. Opponents' columns are stacked and long, so a
list inside each column could not be compared.

- **Heading**, `<h4>`: "Unspent resources".
- **Note**: "One total per player: food, wood, stone and gold added together by the game. It is not split by resource."
- **Second sentence of the note**, when only some rows show: "One row for each five minutes: the game's last checkpoint at or before it."
  When every row shows: "Every checkpoint of the recording."
- **Table**: `density="dense"`, first column "Time", then one `numeric` column per participant in
  column order, headed by the alias. `captionHidden`, caption "Total of the four resources for each player, by game checkpoint". With one or two players it fits its frame at 375, and a long alias wraps.
- **Footer** of the table: "After `<m:ss>` the totals are unknown." with the clock of the last checkpoint.
  This is true when the match ends there and when the checkpoints stop early.
- **Button**: "All checkpoints (`<n>`)", below the table.

**A row is a real checkpoint, and its first cell is that checkpoint's clock.** The table never shows a
total at a time the game did not give one. A cell is that participant's total at exactly that clock. A
participant with no total at that clock reads "Unknown", never the previous total and never 0.

**Which rows show** before the button is used. Take all checkpoint clocks of all participants. For each
five-minute mark up to the last clock (5:00, 10:00, and so on), show the latest clock at or before it.
Then show the last clock. Never show a clock twice. A mark with no new checkpoint since the previous
row adds no row. Choosing rows is display; the component adds, averages and interpolates nothing.

**All of them.** Pressing the button shows one row per checkpoint, in the same table, in the same
order. The button is absent when every checkpoint already shows.

**None.** When no participant has a checkpoint, the heading stays and one sentence replaces the note,
the table and the button: "Unknown. This recording has no readable resource checkpoint."

Totals are grouped by thousands with a comma ("1,234"). No chart: it would need a new primitive and
colours for up to eight players, and the table gives the exact figures.

### 11.7 First and last seen

Two lists per column. A seen object has a number and no known type, so it reads "Object ID `<n>`",
through `UnresolvedIdentifier` with the label "Object". It is never "Building ID" or "Unit ID", which
§3.2 keeps for types.

| Part             | Producing buildings                                                                                   | Units                                                                                                                                                              |
| ---------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Label            | Producing buildings seen                                                                              | Units seen                                                                                                                                                         |
| Note             | The first and last unit or research order given from each building. Not when it appeared or was lost. | The first and last command that lists each one, among the commands that can be read. Not when it appeared or died. Its type is unknown, and some may be buildings. |
| Row              | Object ID `<n>` — first `<m:ss>`, last `<m:ss>`                                                       | the same                                                                                                                                                           |
| One clock only   | Object ID `<n>` — once, at `<m:ss>`                                                                   | the same                                                                                                                                                           |
| Named by another | does not occur                                                                                        | a second line: "Named by `<alias>`'s commands from `<m:ss>`."                                                                                                      |
| When it is empty | This player gave no unit or research order from a building in this recording.                         | No command that can be read lists a unit of this player.                                                                                                           |
| How it shows     | every row                                                                                             | label, note and the button "Units (`<n>`)"; the rows appear below the button when it is pressed                                                                    |

Rows are ordered by first clock, then by object number. Units are behind a button because there can be
hundreds, and an untyped number is the least useful fact in the column.

**The button that opens a list**, here and in §11.6, is one internal piece used twice:

- `Button/secondary`, size `lg`, at every width.
- Its label is a noun and a count, and never changes. A trailing "▾" when closed and "▴" when open,
  `aria-hidden`, is the glyph `SiteHeader`'s theme control already uses.
- Closed at first paint. Pressing it opens the list, pressing again closes it. The choice survives a
  re-render and is not stored.
- The rows of a closed list are not in the DOM.

### 11.8 Starting resources

One line under `SummaryStats`:

> Starting resources: `<n>` food, `<n>` wood, `<n>` stone, `<n>` gold

Always in that order, as four figures; they are decoded one by one, unlike §11.6's total. A single
missing one reads "unknown food". When none is known the line reads "Starting resources: unknown".

### 11.9 States, layout and tokens

The interaction states of §5, applied to what this section adds:

| State                 | Answer                                                                                                      |
| --------------------- | ----------------------------------------------------------------------------------------------------------- |
| at rest               | §11.2 to §11.8, both long lists closed                                                                      |
| pointer over, press   | only on the two buttons, painted by `Button`; every row is plain text                                       |
| keyboard focus        | the two buttons, painted by `Button`, and the table's scroll region, painted by `Table`                     |
| not available         | neither button is ever greyed; one with nothing to show is absent                                           |
| before the page loads | §5's skeleton, unchanged; no skeleton for the stock table, since the page cannot know yet that there is one |
| load failure          | §5's `Callout`, unchanged                                                                                   |
| nothing known         | the "Unknown" sentences above; a section never disappears without a word                                    |
| partly known          | each fact stands alone: one participant's or one list's unknown never hides another's value                 |
| opened and closed     | §11.7: the rows are present or absent, and the glyph turns                                                  |
| recompute pending     | §3.4: everything stays as it is                                                                             |

**Responsive.** The content and its order are the same at every width.

| Width | Stock table                                                                           | Column                                          |
| ----- | ------------------------------------------------------------------------------------- | ----------------------------------------------- |
| 375   | full width; with many players it scrolls sideways in its own frame, the page does not | one card per row; every line wraps, none is cut |
| 768   | the same                                                                              | two cards side by side for one team (§8)        |
| 1280  | the same; eight players may still scroll                                              | the same, wider                                 |

The stock table stands above the columns, so the columns start lower on a published page than the
skeleton did. This is accepted; a column's own size still matches (§8).

**Spacing.**

| Between                                                    | Step      |
| ---------------------------------------------------------- | --------- |
| `EngineProvenance` to `ProvenanceNote`                     | `space-1` |
| `ProvenanceNote` to `StockTotals`, and that to the columns | `space-6` |
| The stock heading to its note                              | `space-1` |
| The note to the table, and the table to the button         | `space-3` |
| `SummaryStats` to `StartingResourcesLine`                  | `space-2` |
| Each list to the next, the new ones included               | `space-4` |
| A list's label to its note                                 | `space-1` |
| A label or note to its rows, sentence or button            | `space-2` |
| The units button to its rows                               | `space-2` |
| Rows of a list whose rows have one line                    | `space-1` |
| Rows of `AgeUpList` and of the two proven lists            | `space-2` |
| Lines inside one row                                       | `space-1` |
| Inline-start inset of a row's second and later lines       | `space-4` |

The inset is what ties a proof to its row in a still image.

**Tokens.** No new token and no new colour pair.

| Element                                                                   | Role and size                                   | Ink              |
| ------------------------------------------------------------------------- | ----------------------------------------------- | ---------------- |
| Stock heading                                                             | `type-body`, `text-lg`, `semibold`              | `text-primary`   |
| List labels                                                               | as today: `text-sm`, `semibold`                 | `text-secondary` |
| Notes, `ProvenanceNote`, proof lines, "Named by" lines                    | `type-supporting`, `text-xs`                    | `text-secondary` |
| Row first lines, "Reached", "There by", `StartingResourcesLine`           | `type-body`, `text-sm`                          | `text-primary`   |
| "No arrival could be read…", "Unknown…", the empty sentences, "Unknown" cells | `type-supporting`, `text-sm`                    | `text-secondary` |
| Every clock, total and resource figure                                    | `type-numeric`, at the size and ink of its line | inherited        |
| Object numbers and unnamed ids                                            | `type-identifier`                               | by the role      |
| A rule id in the fallbacks                                                | `type-machine`                                  | inherited        |

Radius, border, surface and ring come from `Table` and `Button`. `ParticipantTimelineColumn`'s card is
unchanged. Opening a list has no motion.

A clock is floored to the second, as in §2.1. It names a second of the game clock, not its first
instant, so "by 12:00" and an order "at 12:00" name the same second.

### 11.10 Accessibility

- The new lists are `<ol aria-labelledby>` like the others, and `aria-describedby` points at the note
  when there is one. An empty list renders its sentence as a `<p>` and no `<ol>`.
- A row's lines are elements of the same `<li>`, in reading order, so a screen reader gives the state
  and then its proof. Nothing is only in an `aria-label`, a `title` or a tooltip.
- `StockTotals` is a `<section aria-labelledby>` headed by its `<h4>`. Its order in the outline is
  before the participants' `<h4>`s. The table's region keeps `Table`'s own role and caption.
- Both buttons are real `<button>`s with `aria-expanded` and `aria-controls`. The controlled wrapper is
  always in the DOM, even when closed. The units button has `aria-describedby` on its column's `<h4>`,
  because the same label repeats in every column.
- Pressing a button keeps focus on it. The new rows follow it in reading order; for the table, they are
  just before it. Nothing is announced beyond the state of the button.
- Keyboard order: `Recompute` when present, the table region, the checkpoints button, then one units
  button per column. Enter and Space work as on any button. No other new element takes focus.
- Both buttons clear the 44px touch target through size `lg`.
- Contrast: `text-primary` and `text-secondary` on `background` and `surface`, both themes, already in
  the README's measured table.

### 11.11 What the document must give, and the props

The component receives resolved names and never reads the document. `apps/web`'s mapper joins on
`player_number` where the document says `participant`, and leaves names it cannot resolve as `null`.

| Prop                                        | From                                                                                                                |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `proven`, on the component                  | any `provenance` entry with `"engine": 1`                                                                           |
| `ageUps[].timeMs`, now nullable             | `age_up_commands`                                                                                                   |
| `ageUps[].reachedMs`, optional              | `ages_reached`, age 2 to 101, 3 to 102, 4 to 103                                                                    |
| `ageUps[].proof`, optional                  | `reconstruction.proven_state` with `state: "age"`                                                                   |
| `provenBuildings[]`, `provenTechnologies[]` | the same datum with `state: "building"` or `"technology"`: id, name, `timeMs` from `value`, `proof`                 |
| `stockTotals[]`, optional                   | `stock_totals`, as clock and total, ordered by clock                                                                |
| `buildingsSeen[]`, `unitsSeen[]`            | `producing_buildings_seen` and `units_seen`: object, first and last clock, and for a unit the later alias and clock |
| `startingResources`, optional               | `starting_resources`                                                                                                |

`proof` holds the state's own `timeMs`, and the order: its `kind` (`unit`, `research`, `placement`), its
entity id and name, its clock, its `reason` (`needs-age`, `issued-from`, `needs`, or `null`), and its rule id.
`reason` is mapped from the rule id: `P1`, `P2`, `P5`, `P6`, `P7`; any other id is `null`.

**What T992 and T994 must publish for this.** A settlement's `orders` are stream indices, and the
document does not carry the stream. So each proven state's settlement must also carry, in `facts`, the
kind and the entity id of the order that proves it. Without them no reader can name the order, and
SC-019 is not met.

### 11.12 Stories to add

All are `state="published"` with `proven`, each in both themes at the three review widths. Append them
at the end of the stories file: earlier lines of that file are cited by number.

| Story                   | What it holds                                                                                                                                                                                                                                                                                                        |
| ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ProvenValues`          | Two participants of opposing teams, a match of about 23 minutes. The first has an announced and proven Feudal Age, an announced Castle Age, one proven building by each of `P2` and a prerequisite, one proven technology, a House only placed, seen buildings, seen units, starting resources. The second has less. |
| `ProvenAgeStates`       | One participant, three rows: announced and proven; clicked and unannounced; proven with no click.                                                                                                                                                                                                                    |
| `ProvenNothingKnown`    | Two players: one with orders and buildings seen, one with nothing. Every "Unknown" and empty sentence, no stock table.     |
| `ProvenUnresolvedNames` | A proven building, a proven technology and a proving order whose names are not known, and the other-rule and missing-order fallbacks.                                                                                                                                                                                |
| `ProvenUnitsOpen`       | The units button pressed; about a dozen units, one seen once, one later named by the other participant.                                                                                                                                                                                                              |
| `StockEveryCheckpoint`  | The checkpoints button pressed; about 40 checkpoints; one participant with no total from some clock on.                                                                                                                                                                                                              |
| `StockEightPlayers`     | Four against four with long aliases, at the closed table.                                                                                                                                                                                                                                                            |

The two "open" stories press the button in `play`, then blur it, so that no ring is captured. Fixture
checkpoints may be wider apart than the game's. A unit test, not a story, covers several hundred
checkpoints: the closed table shows the rows §11.6 states and the open one shows them all.

The existing stories keep their data and stay without `proven`: they show a document from before engine 1.
Their build and research rows change wording (§11.5), so their baselines move.

A unit test also asserts, over every new story's data, that the rendered text holds none of "built at",
"finished", "completed", "not reached", "estimated", "idle", "spent" as a whole word, "lost" outside
§11.7's note, and that "Reached" appears only with "announced by the game".

`packages/design-system/specs/README.md` calls `Menu`'s trigger the one shipping case of expansion. T996
corrects that sentence, on its own lines, in the change that ships the second case.

### 11.13 Visual acceptance criteria

- [ ] In `ProvenValues`, the announced age shows three facts in order: "ordered", "Reached — … announced
      by the game", "There by … at the latest", the last two inset under the first.
- [ ] In `ProvenAgeStates`, the clicked row with no arrival reads "No arrival could be read in this
      recording". The words "not reached" appear nowhere.
- [ ] In `ProvenAgeStates`, the row with no click shows the age's name alone on its first line, and no
      "ordered".
- [ ] Every "there by" in every story has a visible proof line directly under it, starting "Proof:", with
      a named order and a time, except the one missing-order fallback in `ProvenUnresolvedNames`.
- [ ] In `ProvenValues`, the House reads "House placed — …" under "Build order" and is absent from
      "Buildings certainly there".
- [ ] In `ProvenNothingKnown`, the stock total, both proven lists and the starting resources each say
      "Unknown" or "unknown" in words. No label stands over blank space, and no 0 or dash stands for a
      missing value.
- [ ] The stock section shows the words "food, wood, stone and gold added together" in the same frame as
      its figures, at every width, and never one figure per resource.
- [ ] In the stock table the figures of a column align on the right, and each row starts with a clock. In
      `ProvenValues` no two rows are less than about five minutes apart, except the last.
- [ ] In `StockEveryCheckpoint`, a missing total reads "Unknown" and does not repeat the figure above it.
- [ ] Set side by side, a closed and an open button differ by the direction of the glyph and by the
      presence of the rows, still clear in greyscale.
- [ ] In `StockEightPlayers` at 375, the table is cut at its own frame and the page does not scroll
      sideways. In every other story at 375, no line is cut and none overflows its card.
- [ ] A row's first line reads as stronger than its proof line, by size and by ink, in both themes. A
      reader scanning the column sees states first and proofs second.
- [ ] No `Badge`, icon, or semantic colour (`success`, `warning`, `danger`, `info`) marks any proven,
      placed or unknown value.
- [ ] No frame shows a modelled arrival, a spending figure, idle time, a population, a loss or an estimate.
