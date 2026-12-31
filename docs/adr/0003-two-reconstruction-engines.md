# ADR 0003 — Two reconstruction engines: what is proven, and what is simulated

- **Status**: accepted (the split and the method); every step of engine 2 is gated
- **Date**: 2026-12-27
- **Deciders**: the owner

## Context

A recording is a command log. What happened, as opposed to what was ordered, exists only in the
game's simulation. Feature 008 answered with one engine mixing three kinds of value: facts the
recording proves, exact values settled by written hypotheses, and estimates. Feature 009 found that
the only running source of true state is the game itself, reached through an interface whose
credential belongs to CaptureAge. The owner wrote to the CaptureAge team and has had no answer.

## Decision

1. **Engine 1 publishes only what is certain** (feature 008, narrowed). It reads facts the recording
   holds and what they strictly imply: an order that needs an age, a building or a technology proves
   it was there by then. What it cannot prove, it does not show. 008's hypothetical rules and
   estimates are paused, not deleted.
2. **Engine 2 re-runs the match** in a simulation of our own (feature 010), without the game. It is
   right for as long as it reproduces the checkpoints the game wrote into the recording, and shows
   nothing past the first difference.
3. **The two share nothing but the recording.** Engine 1 never waits for engine 2 nor reads it.

### The owner's rulings of 2026-12-27

| Question | Ruling |
| --- | --- |
| How may the game be reverse engineered? | Static decompilation of the Mac copy the owner holds. No modification, no injection, no circumvention |
| May the game's data file be read? | For engine 2 only, on the owner's machine, never committed or served. `docs/data-sources.md` §6 otherwise stands |
| What becomes of 008's hypotheses and estimates? | Out of engine 1, paused |
| What is shown when engine 2 departs from the game? | Everything up to the last agreeing checkpoint |
| Who calibrates? | The assistant may, from matches players broadcast, paired with their recordings |

### The owner's rulings of 2026-12-31

| Question | Ruling |
| --- | --- |
| Is the study record confirmed? | Yes. The owner accepts the legal risk and keeps the engine private |
| May an assistant read decompiler output, which reaches its model provider? | Yes, one routine at a time; never the data file's values (010, FR-003) |
| Is a recording played in the Mac game first? | No. Whether the Mac copy computes like the Windows game stays an open risk (010, research R2) |
| Where is the engine meant to run? | Built and examined on the owner's Mac, then on the application's server. The data file's ruling above still forbids that, and is put to the owner again before any deployment |

## Prior art, read on 2026-12-27

**`aoe.jisaksson.com/replay`** is not an exact solution. Read from the code it serves to the browser:

- it parses with `aoe2rec`, the parser this project uses, compiled for the browser;
- it advances fights one second at a time: average damage per second, straight-line walking, no
  pathfinding and no random draws;
- it reads the checkpoints' object count and lets a unit die only when that count has dropped, then
  removes the unit it holds to be the weakest. A unit that should be dead without a drop is kept
  alive at one hit point;
- its own page says that movement and who falls in a fight are estimates.

Two of its observations are worth having, and are taken as facts to verify, not as code: the
recording announces each age reached, and the checkpoints' object count bounds losses. The first is
verified (`specs/008-match-reconstruction/research.md` R18); the second is not yet.

**`librematch/genie`** is a real port of the game's engine, made from decompiled routines, for one
older build. By its own documentation it does not finish its own recordings (feature 009's report,
§4). Its last engine commit dates from 2026-11-15. The owner chose not to build on it.

**`sk8erlucas/aoe2-replays`** states the same limit as jisaksson: orders are exact, movement and
fights are estimates.

## Strategy for engine 2

The order is chosen so that the cheapest failure comes first.

1. **Fix the target.** One build: the copy studied, its data file and an examination set of
   recordings of that build, before an update separates them.
2. **Build the examiner before the engine.** It decodes checkpoints, compares every quantity for every
   player and names the first difference. It must fail on a tampered recording.
3. **Read the code from the outside in**: the starting state, the step loop and the order in which
   things happen in it, the random generator and who draws from it, then movement, then gathering and
   production, then combat. (Corrected 2026-12-30: movement came after production, but units have
   already moved by the first checkpoint; 010, research R4.) Names of classes and commands survive in
   the binary (feature 009) and are the way in.
4. **Describe, then write.** Each mechanism is written down as behaviour in our own words. The
   simulation is written from that description.
5. **Let the checkpoints decide.** The first difference says when, for whom and in which quantity. The
   next thing to read is whatever explains it. Broadcast matches give the parts a sum hides.
6. **Stop at each gate** (010, FR-014) and put the cost to the owner.

Two technical risks dominate. The Mac copy runs on another processor family than the Windows clients
most recordings come from, so the last bit of a calculation may differ. The Mac
version reportedly has no crossplay with Windows, so nothing shows that the two agree; the checkpoints
of recordings from the Windows pool are the test of it (010, research R2). And movement of groups is
where a tiny error spreads to everything else.

## Consequences

- The site can show certain facts soon, and fewer figures than 008 planned: no spending, population,
  losses or idle time until engine 2 verifies them.
- **The legal exposure is real and is not confined to engine 2.** The publisher's Game Content Usage
  Rules, on which this site relies to show game content (constitution X), forbid reverse engineering,
  as do Steam's terms except where the law overrides them. Directive 2009/24/EC allows decompilation
  for interoperability under conditions this use does not clearly meet, and Article 6(2)(c) forbids
  using what is learned to write a program substantially similar in its expression. This is a reading
  of the texts, not legal advice. The owner has accepted the risk for private research; publication is
  a separate decision, with professional advice recommended (010, FR-016).
- **This repository is public.** Nothing derived from the binary enters it before that decision.
- The data file cannot be deployed, so where engine 2 would run for the site is open until then.

## Alternatives rejected

- **Keep waiting for CaptureAge.** No answer, and it would still need the running game.
- **One engine with labels.** It is what 008 was. Proven facts, hypotheses and estimates side by side
  leave the reader to sort them.
- **Observation only, no decompilation.** Recommended to the owner as a first step for its lower legal
  risk; the owner chose decompilation because it is the credible way to exactness.
- **Approximate fights, as the existing viewers do.** Not what was asked, and it already exists.
