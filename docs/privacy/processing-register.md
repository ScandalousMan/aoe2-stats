# Processing register

Constitution principle IX requires that any PR introducing a new category of personal data updates
this file in the same change. A PR that adds personal data without a row here is rejected.

Controller: the project owner. Contact and DPO details go here before the first real user is
onboarded.

This register is wrong in **both** directions, and both matter: a category collected without a row
here is a breach, and a row for a category that is not collected misdescribes the processing to
whoever reads it, with no way for them to tell. So a row is removed as carefully as it is added.

A verified Steam sign-in is the sole credential. There is no password and no email address anywhere
in the system, which is why neither appears in the table below.

## Processing activities

| #   | Purpose                                                                           | Data subjects                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Categories of data                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Legal basis                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | Source                                                                                                                                                                                          | Retention                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | Recipients                                                                                                                                                                                                                                                                          |
| --- | --------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Account and authentication                                                        | registered users                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | steamid64 (extracted from the Steam OpenID claimed identifier, which is verified but never itself stored — constitution III), Relic profile_id, opaque session identifier, sign-in timestamps, beta allowlist admission timestamp                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | contract performance (Art. 6-1-b)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | the user, via Steam OpenID                                                                                                                                                                      | until account deletion                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | none                                                                                                                                                                                                                                                                                |
| 2   | Displaying stats and match history                                                | registered users                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Relic profile_id, alias, country, per-leaderboard rating / rank / wins / losses / streak / highest rating, daily rating-history snapshots enabling a rating curve (FR-009), match metadata. **Amended 2026-08-31, feature 004 (T427)**: `avatar_hash` too — a Steam avatar image hash, never a URL (`specs/004-visual-parity/research.md` D6) — read straight off `aoe_profiles.avatar_hash` and served on this same `GET /api/players/{profile_id}` response when a registered user views their own profile; that route makes no companion call itself (T419). The column has one writer, `persist_avatar_hashes` (T426), called only from the player-name search route (activity 7) whenever the searched profile turns up in a genuine companion page — so a user's own hash is populated only if that profile was itself searched by someone at some point, never by anything this activity does on its own; `null` otherwise. Carried, never used to link or merge profiles; nulled in place, not masked, on the account's own erasure (`_pseudonymise_profile_ids`, `routers/privacy.py`, alongside where `alias`/`country` are masked). The browser loads the Steam-hosted image directly from the hash; this service makes no call to Steam's content delivery network (FR-015)                                                                                                                                                                                                                                                                                                                                                                                           | contract performance (Art. 6-1-b) — the basis this row already carries alias and country under; avatar_hash is carried alongside them, not under a separate basis                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Relic API                                                                                                                                                                                       | until account deletion (rating snapshots are append-only history, never overwritten, until then). **T427**: `avatar_hash` on that same `aoe_profiles` row is retained the same as `alias`/`country` there — until account deletion, overwritten only when a later player-name search (activity 7) observes a fresher hash, never actively refreshed by this activity itself                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | none                                                                                                                                                                                                                                                                                |
| 3   | Replay archival                                                                   | registered users                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | the `.aoe2record` recording of their own matches, containing their actions, alias and in-game chat; the timestamp an objection to archival was made, if one was                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | legitimate interest (Art. 6-1-f) — see the balancing test below. Changed from explicit consent (Art. 6-1-a) by constitution IX 4.0.0, 2026-08-25                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | aoe.ms; the user, for the objection timestamp                                                                                                                                                   | indefinite, until erasure is requested                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | none                                                                                                                                                                                                                                                                                |
| 4   | Third-party players appearing in a user's matches                                 | other AoE2 players                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Relic profile_id, public alias, country, civilisation, team and colour choice, match result, rating and rating change; and, inside a replay this service holds or fetches, their in-game actions and chat. **Amended 2026-08-31, feature 004 (T427)**: `avatar_hash` too, on the same terms activity 2's own T427 amendment states for it — a Steam avatar image hash, never a URL (`specs/004-visual-parity/research.md` D6), read straight off `aoe_profiles.avatar_hash` and served on `GET /api/players/{profile_id}` (this activity's own FR-008a widening, above) whenever a third party's profile has turned up in a genuine companion page through the player-name search route (activity 7)'s `persist_avatar_hashes` (T426) — no new capture path of its own, since a third party's alias and country already reach this activity through the Relic API independently of whether their avatar was ever observed. `null` until then. Carried, never used to link or merge profiles; nulled in place, not masked, by the third-party objection route (activity 6's handling procedure), through the same `_pseudonymise_profile_ids` (`routers/privacy.py`) a departing user's own erasure already uses for it. Under the same legitimate-interest basis (Art. 6-1-f) this row already carries alias and country under, not a separate one. The browser loads the Steam-hosted image directly from the hash; this service makes no call to Steam's content delivery network (FR-015)                                                                                                                                                                                      | legitimate interest (Art. 6-1-f) — the data is already public through the official leaderboards and stats page. **Amended 2026-08-29, feature 003 US3**: archival (activity 3) still captures only the linked user's own point of view, so a third party's actions and chat enter this service's own storage only inside a match the linked user played in — that half of this sentence is unchanged. It no longer describes the whole of this activity: `GET /api/matches/{game_id}/replay/{profile_id}`'s `obtainable` and `beyond_window` states (003 FR-023, FR-025–FR-028) fetch any participant's point of view of any match this service holds and streams it to the requesting signed-in user, whether or not that caller played in it, without storing it (FR-027). See the balancing test's 2026-08-29 amendment below.                                                               | Relic API, aoe.ms                                                                                                                                                                               | same as the replay it belongs to, for a point of view this service stores. A point of view fetched only to stream through is retained nowhere — FR-027 forbids storing it; the request leaves only a `provider_calls` row (endpoint, status, timing — no `game_id`, `profile_id` or requester) and, on a 404, a `replay_fetch_misses` row naming the pair but not the requester (activity 8). **T427**: a third party's `avatar_hash`, where present, is retained on their `aoe_profiles` row the same as `alias`/`country` there — until overwritten by a later player-name search (activity 7) or nulled by the third-party objection route (activity 6), not by anything this activity does itself                                                                                                                                                                      | none, for a replay this service stores. **Amended 2026-08-29**: not `none` for a point of view fetched live and streamed through without storage — the recipient is the requesting signed-in user (`obtainable` and `beyond_window` states above), the one exception to every other `none` in this table |
| 5   | Logging access to archived replay files (FR-040)                                  | registered users, for a row carrying `replay_capture_id` (the archive's owner; a replay is only ever opened by the user who owns the capture, per the download endpoint's ownership check) — and, for a row carrying `retained_recording_id` instead, no registered user at all: those rows are `apps/analyzer`'s own system reads of a third party's recording retained under activity 9, one per first analysis and one per every later recompute, and are never downloads (`data-model.md`'s `replay_access_log` section, R8)                                                                                                                                      | which archived replay or retained recording was accessed, by whom (or, for a system read, that no user requested it directly), when, and for what purpose (`download`, or, for a `retained_recording_id` row, `analysis` / `recompute` — `apps/analyzer/src/aoe2stats_analyzer/run.py`'s own two purpose values)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | legitimate interest (Art. 6-1-f) — see the balancing test below                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | generated by the system itself, at request time                                                                                                                                                 | same as the replay it describes; deleted with the capture, including on erasure                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | none                                                                                                                                                                                                                                                                                |
| 6   | Handling data-subject rights requests (export, erasure, third-party objection)    | registered users, and non-user third parties who submit an objection                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | request kind, the account or profile the request concerns, when it was requested, when and how it was resolved                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | legal obligation (Art. 6-1-c) — GDPR Articles 15-21                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | the requester, via the export / erasure / objection endpoints                                                                                                                                   | indefinite — the row is the accountability record for the request and survives an erasure it may document; only `subject_user_id` is cleared, not the row (SC-008)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | none                                                                                                                                                                                                                                                                                |
| 7   | Player-name search, including a player who appears in nobody's match              | any AoE2 player whose name is searched — not only the opponents and teammates a linked user has played, which is the class activity 4's necessity argument is built around and does not cover here                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Relic profile_id, alias, country, clan, games played — and the source's `steamId` claim as a sixth field. Constitution IX 3.0.0 (2026-08-24) retired FR-004b's strip and 003's T396 to T399 landed it: **this activity processes the field today** — the row described a decided change until then and describes a running one now. It is named `unverified_steam_id`, is shown to the user as an assertion this service has **not** verified, and is never used to link or merge profiles (001 FR-045). The identifier itself is rendered beside that label, so a viewer can read the claimed value and not only that a claim exists. `shared`, `sharedHistory` and `hidden` are not carried, for the reasons `specs/003-player-search-match-analysis/contracts/providers.md` gives; the normalised query text itself, which is `profile_search_cache`'s primary key and is typically a searched player's name; the degraded fallback (FR-004d) returns the same shape read from `aoe_profiles`, already covered by activity 4 and adds no category of its own. **Amended 2026-08-31, feature 004 (T426)**: `avatarhash` is carried too, as `avatar_hash` — a Steam avatar image hash, never a URL (`specs/004-visual-parity/research.md` D6). It is opportunistically persisted into `aoe_profiles` alongside `alias`/`country`, not into `profile_search_cache`, and served on `GET /api/players/{profile_id}` and `GET /api/profiles` from that column directly — those two routes make no call to `data.aoe2companion.com` themselves. Erasure nulls it in place rather than masking it: unlike `alias`/`country`, there is no plausible substitute value to compute for it | legitimate interest (Art. 6-1-f) — see the balancing test below                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | `data.aoe2companion.com`'s public search endpoint (`GET /api/profiles?search=`, `docs/data-sources.md` §3); the degraded fallback is a read of `aoe_profiles`, sourced under activity 4         | `profile_search_cache`: a row is _served_ only while younger than `PLAYER_SEARCH_CACHE_TTL_SECONDS` (`.env.example`); it is _physically deleted_ opportunistically on the next successful cache write — any query's, not necessarily its own — never on a schedule (FR-044); see `data-model.md`'s `profile_search_cache` section for the mechanism. The TTL bounds what is served, not what is stored: a row can outlive it if no later search succeeds. Degraded answers (FR-004d) are cached too, under a separate short TTL fixed in code (`_FALLBACK_CACHE_TTL_SECONDS`) rather than the configured one, so writes — and therefore pruning — continue while the source is down. `aoe_profiles.avatar_hash` (T426) has no TTL of its own and is retained the same as `alias`/`country` on that row — until overwritten by a fresher search result or nulled by erasure | none                                                                                                                                                                                                                                                                                |
| 8   | Recording that the source has no recording for one exact point of view (003 T337) | any AoE2 player whose point of view of a match was asked for and the source answered 404 — most often another participant, but a linked user's own not-yet-archived point of view can land here too, since `GET /api/matches/{game_id}/replay/{profile_id}` does not distinguish caller from subject                                                                                                                                                                                                                                                                                                                                                                  | `game_id`, `profile_id` and the timestamp the 404 was observed — no gameplay content, since none was ever returned; not the identity of the requester, which this row does not carry at all                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | legitimate interest (Art. 6-1-f) — see the balancing test below                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | the source's own 404 response (`aoe.ms`), observed by this service itself at fetch time                                                                                                         | indefinite; never swept — `specs/003-player-search-match-analysis/spec.md` FR-044 forbids a scheduled sweep, and R8 in that feature's `research.md` gives the reason: unlike a computed `obtainable`/`expired` label, "the source has no recording for this pair" does not become false with the passage of time                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | none — read only by this service's own availability derivation, never served to a caller as a row; a caller sees the derived `never_recorded` or `expired` state, not this table                                                                                                                 |
| 9   | Retention of analysed third-party recordings (FR-033, FR-045)                     | any AoE2 player whose recorded game was retained because a person deliberately asked for that match to be analysed — **not** activity 3's class: activity 3 is the linked user's own captured point of view, while a subject here need never have played against, or be known to, the requester at all. Includes the requester's own match, retained here too, a second time and under this activity's own basis, even where activity 3 already holds their point of view (`data-model.md`'s `retained_recordings` section: "a row is written for every published analysis, including one whose point of view this service already holds as a `replay_captures` row") | the `.aoe2record` recording of the analysed match — every participant's actions and in-game chat, not only the requester's — held byte-for-byte with a checksum (`zip_sha256`) recorded at retention and verified on every retrieval; which user's request caused the _first_ retention of the pair (`requested_by_user_id`, nullable — a later analysis or recompute of the same pair causes no second row and no second write here)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | legitimate interest (Art. 6-1-f) — see the balancing test below. **Not** activity 3's basis, though both now cite Art. 6-1-f: activity 3 retains the linked user's own point of view so it is not lost before the source purges it (its own 4.0.0 amendment, replacing consent); this activity retains an already-public recording — public at the source on the same footing this register already treats alias/country (activities 2, 4) and the unverified `steamId` claim (activity 7) as public under legitimate interest, and never used to link or merge profiles beyond a verified sign-in (constitution IX) — because a person deliberately asked for that match to be analysed. The subject did not consent, and none was asked: this is constitution IX's public-recording basis (2.0.0), carried forward and never retired the way activity 3's consent gate was | aoe.ms, fetched once per `(game_id, profile_id)` pair, at first analysis or first recompute (`apps/analyzer/src/aoe2stats_analyzer/retain.py`); the requesting user, for `requested_by_user_id` | **never deleted and never modified, for any reason** — not a recompute, not a parser version change, not the cap being reached, not an erasure or objection by the requester or by anyone appearing in the recording (constitution IX, 2026-08-24 amendment; FR-033). Erasure of the requester clears only `requested_by_user_id`; the object and row stand. Erasure or objection by a person appearing in the recording rewrites, from their `profile_id` to the placeholder `pseudonymise_profile` computes, their `match_players` rows (001's own mechanism, FR-046), `retained_recordings.profile_id` and `match_analyses.point_of_view_profile_id` (T843; T845 makes an analysis in flight write the placeholder too, unless a later sighting has written the original's `match_players` row again — the T459h residue, owner's ruling of 2026-11-10 — in which case it writes the original id to both columns, as for any person who is not a user), and sets the original `aoe_profiles` row's `alias` and `country` to masked values and its `avatar_hash` to null. It does not rewrite a published analysis document, which carries in every version of it each participant's `profile_id`, the point of view and `source_recording.object_key`, all served to every signed-in viewer by `GET /api/matches/{game_id}/analysis`, and it does not touch `replay_fetch_misses (game_id, profile_id)`. The object and its key stay as they are (the key embeds the original id and renaming it deletes the original; the key is served in that document and is read by the API's staleness verdict as well as by `apps/analyzer`) — principle IV is ordered above the deletion half of principle IX here, deliberately, as the balancing test below states                                                                                                                                            | none for the bytes — they are never served to anyone and are read only by `apps/analyzer` itself, on the first analysis and on every later recompute, logged as a system read rather than a download (activity 5, corrected above); the object key is served inside the published analysis document to every signed-in viewer                                                                                |
| 10  | Reference recordings of public matches committed to this repository (006 T608) | any AoE2 player who took part in a match whose recording is committed under `tests/fixtures/replays/` — today three archives, two ranked 1v1s (2 participants each) and a ranked 2v2 (4 participants); the participants are strangers to this service, not its users, and never asked for their game to be committed | the `.aoe2record` recording of each such match, byte-for-byte inside its original publisher zip — every participant's in-game name, profile identifier, actions and in-game chat text. The chat is inside the committed bytes and cannot be removed without destroying the fixture. No other column of this table's data is added by this activity | legitimate interest (Art. 6-1-f) — see the balancing test below. **No existing basis wording fits exactly and this row is flagged for the controller's review**: the closest is the public-recording basis of constitution IX (activity 9), but that basis is justified by principle IV recomputability and by safeguards (never served, read only by the analyzer) that a public repository does not have. The interest here is test evidence, not analysis publication | aoe.ms, the publisher's own download endpoint, fetched once by the maintainer; the matches themselves are public in the game's public match history | indefinite, and not bounded by this service: a committed file lives in the git history of a public repository, is not deleted by any erasure, export or objection route in `apps/api`, has no expiry, and would stay in any fork or clone already taken even if later removed from history | anyone who can read the repository, and every fork or clone of it — the one activity in this table whose recipient is the public |
| 11 | Completing the erasure of stored replays when a writer dies between its write and its cleanup (004 T459s, T459t; FR-037) | users who erased their account — the key names the profile they had linked | `erased_recording_keys`: one object key `replays/{game_id}/{profile_id}.zip` per match of the erased user this service held, which an erasure deleted or left for after its commit, each with the time it was recorded and the time the sweep last examined it. A key carries the erased profile's id and a match id; nothing else about the user (no user id, no name) | legal obligation (Art. 6-1-c) — the erasure FR-037 and Art. 17 require, stored files included; the record exists only so that an object a killed writer left behind is removed | written by `erase_account` in the erasure's own transaction, so a rolled-back erasure writes none | kept at least the capture budget (`CAPTURE_BUDGET_DAYS`) and until the ingester's sweep next examines it; dropped by the first examination that does not fail once the record is older than the budget, by the database clock, and a key whose read or delete fails on every run is kept; the budget is the longest a capture can still be in flight, which is what the record exists to cover. A manual upload deletes its own key's record and commits before it writes, so an upload of a game whose erased object is still held answers 409 `replay_held` and leaves that object with no record, and so does any failure after the record delete | none — read and deleted only by `apps/ingester`'s sweep; never served, exported or logged (the sweep's log lines carry a count, never a key) |
| 12 | Examination recordings for the simulation engine (010 FR-022) | any AoE2 player who took part in a match chosen for the set — 37 1v1 matches fetched on 2026-12-27, two participants each, 40 at most | the `.aoe2record` recording of each such match, byte-for-byte inside its publisher zip: every participant's in-game name, profile identifier, actions and in-game chat text; and numbers read from a participant's own public broadcast of the match, with the video's address, position and reading date | legitimate interest (Art. 6-1-f) — see the balancing test below | aoe.ms, the publisher's own download endpoint, one deliberate request per match; the broadcast platform's own player | kept whole, never modified or deleted (constitution IV, IX); an objection removes the match from the set and ends its use | the recordings: none — held on the owner's machine only, outside this repository, the deployed service and its storage. The match id and the figures derived from it are public in this repository |

## Balancing test for activity 3

Added 2026-08-25, when constitution IX 4.0.0 moved this activity from explicit consent (Art. 6-1-a)
to legitimate interest (Art. 6-1-f). A basis under Art. 6-1-f requires this test; the previous basis
did not, which is why the section did not exist before.

- **Interest pursued**: archiving a player's own recorded games before the publisher deletes them.
  The source purges a recording on a rolling window (`docs/data-sources.md` §2), so the interest is
  time-limited and the loss it prevents is permanent.
- **Necessity**: the recording cannot be obtained again once the window closes, and no less intrusive
  means exists — there is no partial or summarised form the source offers instead. Only the linked
  user's own point of view is fetched, which is the smallest unit the source serves.
- **Impact on the data subject**: low, and lower than under the retired basis in one respect worth
  stating plainly: the subject here is the linked user themselves, who obtained an account precisely
  to have this done. The recording is their own game, already published by the game publisher for
  a limited time, and this service neither indexes it publicly nor serves it to anyone but a
  participant. In-game chat is the most sensitive element and is never displayed or indexed publicly.
- **Why consent was the wrong basis**: it was not freely given in any meaningful sense — a user links
  a profile _in order to_ have their replays archived, so the "choice" was a formality attached to
  the one action the product exists for. Worse, the gate as implemented withheld the public match and
  rating metadata too, so declining a question about _recordings_ silently disabled the rest of the
  service. Art. 6-1-f with a real objection route gives the user the same control without pretending
  the decision was optional.
- **Safeguards**: archival is limited to the linked user's own point of view, never another
  participant's (001 FR-016, constitution IX); a standing objection (Art. 21) stops all further
  capture and is recorded with its timestamp; export and erasure reach the stored objects
  (001 FR-036, FR-037); access to stored replays is logged. An objection stops capture only — public
  match and rating metadata continues under activities 1 and 4, which do not depend on this basis.
- **Outcome**: the interest is not overridden. The data subject is the account holder, the data is
  their own already-public game, the retention prevents an irreversible loss, and the objection route
  gives them a one-action way out that the retired consent gate did not improve upon.

## Balancing test for activity 4

- **Interest pursued**: letting a player analyse their own matches, which inherently involve
  opponents and teammates.
- **Necessity**: a replay cannot be split per player. Analysing one's own game requires the file
  that contains everyone in it. No less intrusive means exists.
- **Impact on the data subject**: low. The identifiers and results are already published by the game
  publisher on a public leaderboard and stats site. In-game chat is the most sensitive element and is
  never displayed or indexed publicly.
- **Safeguards**: only the linked user's point of view is captured, never the opponents' own
  replay files; no public indexing of third-party profiles; no cross-user aggregation of a
  third-party's behaviour beyond what the official leaderboards already show; an objection form
  pseudonymises a third party's `profile_id` on request without breaking match integrity; access to
  stored replays is logged. `GET /api/players/{profile_id}` (FR-008a, superseding 001's rule that a
  caller must have played against the profile) widened _who inside the service_ may view this row to
  any signed-in, allowlisted user, without widening what is collected or from where; the impact
  finding above does not depend on which signed-in user is looking, because the source is already
  public. A `profile_id` this service has never itself observed still answers `404` — that boundary
  is what keeps this widening inside activity 4 rather than reaching the wider class activity 7
  covers.

**Amended 2026-08-29, feature 003 US3 (`GET /api/matches/{game_id}/replay/{profile_id}`'s
`obtainable` and `beyond_window` states).** This route widens who may see the recording itself, not only who may see the
row describing it — a bigger step than FR-008a's widening above, and stated separately rather than
folded into it.

- **Necessity**: the source (`aoe.ms`) already serves the identical bytes, unauthenticated, to
  anyone who supplies a real `(gameId, profileId)` pair — `docs/data-sources.md` §2 measured "no
  ownership check" at the source itself. This route adds a Steam-verified sign-in, a per-user rate
  limit (003 FR-028) and never stores what it fetches (003 FR-027), three constraints the source
  does not impose on the same bytes today.
- **Impact on the data subject**: a real widening, stated plainly rather than minimised. Chat and
  actions — the categories this activity's own Impact finding above calls "the most sensitive
  element" — are now disclosed to a caller who need not have played the match, which the previous
  reading of this activity did not cover. It is bounded rather than open-ended: the caller must
  already be a signed-in, allowlisted user of this service, not the public the source already
  exposes the same bytes to; the `(game_id, profile_id)` pair must name a match this service already
  holds a record of, so this route cannot be used to enumerate arbitrary pairs against the source the
  way a caller already could directly; and nothing fetched this way is retained, indexed or displayed
  anywhere in this service beyond the single response (FR-027) — this service keeps no copy for a
  later, unaccountable read to reach.
- **Safeguards**: the per-user rate limit (FR-028); the boundary-race fetch-miss record (activity 8)
  so a repeat request reads a stored fact instead of probing the source a second time; the route
  never overrides what `derive_availability` already decided from rows and a clock
  (`specs/003-player-search-match-analysis/research.md` R8) — it only carries out the state's own
  action, never a stranger's.
- **What this amendment does not claim**: unlike the `archived` state above, this state writes no
  `replay_access_log` row (`specs/003-player-search-match-analysis/contracts/http-api.md`) — FR-029's
  own text scopes that duty to "a recorded game this service **holds**", and a streamed point of view
  is, by FR-027, never held. Activity 5's balancing test states why that omission is judged
  acceptable rather than restating it here.

## Balancing test for activity 5

- **Interest pursued**: being able to demonstrate, to the third parties whose gameplay and chat an
  archived replay contains, that access to it is limited to the match's own participant and is
  auditable — the same accountability the balancing test above leans on as a safeguard for
  activity 4.
- **Necessity**: an access trail cannot be reconstructed after the fact from any other table; it has
  to be written at request time or it does not exist.
- **Impact on the data subject**: low. The subject of this log entry is the registered user
  accessing their own file; the entry records that they looked at something they are already
  entitled to see, not new information about them.
- **Safeguards**: written only by the download endpoint itself, never editable by the user; erased
  together with the capture it describes, including on erasure of the account that owns it.

**Amended 2026-08-29, feature 003 US3 — scope stated plainly rather than left to imply more than it
covers.** The Interest-pursued bullet above is written against "an archived replay" — a recording
this service itself holds — and that scope is now load-bearing rather than incidental.
`GET /api/matches/{game_id}/replay/{profile_id}`'s `obtainable` and `beyond_window` states (activity
4's own 2026-08-29 amendment) fetches a third party's recording from the source and streams it to any signed-in caller,
with no ownership check, and writes **no** row here.

Two ways of making the register honest about that gap were weighed, per this remediation's own
instruction to pick one rather than leave it ambiguous. Extending this log to the `obtainable` and `beyond_window` states
was rejected: the accountability this log buys is that a persisted copy inside this service's own
infrastructure — one that could otherwise be opened repeatedly, silently, by anyone with access to
the database or the object store, with no trace left anywhere — was opened only by the person
entitled to it. FR-029's own text draws that boundary deliberately: it requires a log for "a recorded
game this service **holds**", both served and merely read, and a streamed point of view is, by
FR-027, never held — there is no persisted copy inside this service for a later, unaccountable read
to reach, because nothing survives past the single request/response cycle that already names the
recipient in every application log of the request itself. Logging it here would record a fact this
log's own necessity argument does not need recorded — an access trail exists so that a _later_ look
at something already at rest can be found; a stream that is fetched once and immediately discarded
does not create the thing this log audits.

**Conclusion**: this activity's safeguard is accurate for the `archived` state and does not extend to
the `obtainable` and `beyond_window` states — the register now says so rather than implying one audit trail covers both.
The disclosure itself — that any signed-in caller, not only a participant, now sees a third party's
chat and actions at all — is a real and separate widening, and it is weighed on its own terms in
activity 4's 2026-08-29 amendment, not smuggled into this log's absence.

## Handling procedure for activity 6's third-party objection (FR-039)

Activity 6 above is a legal obligation (Art. 6-1-c), not legitimate interest, so it carries no
balancing test — this section is the launch-item commitment the "Open items" list below names,
written once implementation existed to describe rather than promised in advance of it.

**Where an objection lands.** `POST /api/privacy/object`
(`apps/api/src/aoe2stats_api/routers/privacy.py`, T092) is the one unauthenticated write in this
system — the person objecting is, by definition, not a user and carries no session. The call
records one `data_requests` row (`kind = third_party_objection`, `subject_profile_id` set to the
profile named, `subject_user_id` null, `requested_at` set, `completed_at` null) and acts on
nothing else. It is rate limited — counted against `data_requests` itself, in a single window
shared by every caller, rather than per caller, since there is no caller identity here to key a
limit to the way every other write in this API can (`privacy.py`'s own module docstring) — closing
the denial-of-service surface an unthrottled anonymous write would otherwise open.

**Who resolves it, and within what delay.** The controller (the project owner, named at the top
of this file) — there is no second role or admin console to name at this stage of the project, and
inventing one here would describe a process that does not exist. Resolution is due within 30 days
of `requested_at`, the same period GDPR Article 12(3) gives a controller to act on a data-subject
rights request generally: this row is the one deferred request that needs a delay stated (export
and erasure act inside their own `POST`; a refused erasure, `erasure_too_large`, is recorded and
left uncompleted, and a retry updates that row's outcome, never its `requested_at`).

**The mechanism, named rather than left implied.** `resolve_third_party_objection`
(`apps/api/src/aoe2stats_api/routers/privacy.py`) is the instrument: a plain function, not a
route, that the controller calls directly — from a one-off script or a database shell against the
production database, naming the unresolved `data_requests.id` — never through any unauthenticated
path, which is the exact vector the rate limit above exists to close. It looks the row up,
pseudonymises `subject_profile_id` through `_pseudonymise_profile_ids`, the identical mechanism
`POST /api/privacy/erase` (T091) already calls over a departing user's own linked profiles
(`specs/001-steam-link-replay-ingestion/data-model.md`'s own phrase: "the same mechanism FR-039
gives third parties"), and then sets `completed_at` and `outcome` on the same row — the row is
this procedure's own trace, readable afterwards without needing to trust that anything happened.
Recording an objection is not pseudonymising one; this is the sentence that used to be missing,
naming the actor, the delay and the instrument together rather than leaving a human the first two
with no way to carry out the third.

**What this procedure does not yet cover.** No route or script surfaces the _list_ of unresolved
`data_requests` rows of this kind to the controller — today that means a direct query against
`data_requests WHERE kind = 'third_party_objection' AND completed_at IS NULL`. A dashboard for
this is a legitimate future improvement, not a gap in the obligation itself: the row exists, the
instrument to resolve it exists, and the delay is stated, which is what this launch item asked
for. Publishing a form a non-user can actually reach — the front end this JSON endpoint is not by
itself, per the "Open items" list below — is T095's, not this procedure's.

## Balancing test for activity 7

- **Interest pursued**: letting a user find a player by name without already knowing a numeric
  profile id (FR-001), and see enough alongside each result to tell same-named players apart
  (FR-002).
- **Necessity**: matching by name needs a source indexed on name; nothing this service holds is
  indexed that way for a player it has not itself seen in a match, which is why FR-004 accepts an
  external source for this at all rather than serving it from data already captured under activity 4.
  `GET /api/players/{profile_id}` is not part of this necessity and not part of this activity: see the
  boundary noted in activity 4's own Safeguards, above.
- **Impact on the data subject**: higher than activity 4's, and stating the difference plainly is the
  point of this being a separate row rather than an amendment to that one. Activity 4's low-impact
  finding rests on capture being limited to matches the linked user played in — true of archival
  (activity 3) and, per activity 4's 2026-08-29 amendment, not true of the streamed `obtainable`
  and `beyond_window` fetch, which still requires the match to be one this service already holds a record of. Neither
  constraint applies here: a subject here may never have played against the searching user, or against
  anyone this service has ever recorded, and is processed anyway, the moment their name is typed. What
  keeps the impact bounded rather than open-ended is the narrowness of the categories (alias, country,
  clan, games played — no chat, no in-match actions, nothing FR-004b strips) and that the same data is
  already returned by the source's own public search endpoint to anyone who queries it directly; this
  activity does not disclose anything the source was not already disclosing.
- **Safeguards**: FR-004b strips every account-linking field the source returns before anything
  reaches storage or the response; no public indexing of a search result or a profile page (FR-010); a
  per-user rate limit (FR-005, bucket `search`) so this service cannot be used to enumerate the source
  at volume; `profile_search_cache` rows are keyed only by the normalised query text, never by the user
  who searched, so this table cannot answer "who searched for this player" any more than it answers
  "who is this player" beyond what the source's own public endpoint already would; what a query is
  served is TTL-bounded, and the table is self-pruning on a later write, per the retention column
  above — the two are not the same guarantee, and the paragraph below states the difference.

**What erasure and objection can reach here, stated plainly rather than left implied.** No row in
`profile_search_cache` is keyed to a user, so a _searching_ user's own export or erasure never touches
it (`data-model.md`'s `profile_search_cache` section). For the _subject_ of a cached row — the player
who was searched — neither the export/erasure endpoints (activity 6) nor 001's third-party objection
route reach it either: FR-039 scopes that route to "a non-user appearing in archived matches," and a
cached search result does not describe an archived match. Nothing in this system removes a subject's
row on request, and nothing removes it on a schedule either: the TTL only stops a stale row from being
_served_, per the retention column above; the row is _deleted_ only opportunistically, on a later
successful cache write, which is not guaranteed to happen at all. That is a genuine limit on this
activity's rights coverage, not a gap this paragraph is smoothing over: a subject who notices
themselves cached has no way to ask for it to be removed sooner, and — absent some later search
succeeding — no guarantee it is ever removed at all.

**Amended 2026-08-24, constitution IX 3.0.0.** This activity now carries an account-link claim it
previously stripped, so the impact finding changes with it and is stated here rather than inherited
from the version above. This service republishes an identifier the source already serves publicly
beside the same profile: it adds no capability that did not exist, it is shown as unverified, and no
route, query or feature acts on it. It is recorded as the product decision it is, and **not** as a
claim that the identifier is not personal data — `docs/data-sources.md` §3 measured the public search
projection serving `steamId` beside `profileId`, which is exactly what makes the pseudonym
re-identifiable. The same amendment removes the deletion half of erasure and objection for recordings
retained under IX's public-recording basis; that ordering of principle IV above deletion belongs to
the retention activity, added as activity 9 by `specs/003-player-search-match-analysis` T369 in the
same change that implements the retention, and stated in that activity's own balancing test rather
than restated here.

## Balancing test for activity 8

Added 2026-08-29, feature 003 US3, T337 — remediating a review finding that this table (`replay_fetch_misses`) shipped without a row here, alongside the `obtainable` streaming
operation activity 4 gained the same day.

- **Interest pursued**: getting the download route's own displayed state right, and not repeating a
  fetch the source has already answered "no" to. FR-025 forbids presenting an unobtainable download
  as an action that then fails; without this table, the second click on the same point of view would
  either lie about the state or repeat the exact fetch that already disclosed the recording once
  (activity 4) for no gain.
- **Necessity**: the fact — "the source has no recording for this exact pair" — can only be learned
  by asking the source, and it can only be learned once profitably; asking again would be a second,
  needless disclosure attempt of the same third party's data with the identical, already-known
  answer. Storing the one bit that avoids repeating it is the least intrusive way to keep the page
  honest.
- **Impact on the data subject**: negligible. The two identifiers this row carries (`game_id`,
  `profile_id`) are already processed for the same match under activity 4; this row adds no new
  category and states only that a recording does not exist, which is already learnable by anyone who
  makes the identical unauthenticated request against `aoe.ms` directly (`docs/data-sources.md` §2).
  It carries no gameplay content, because none was ever returned.
- **Safeguards**: insert-only, `ON CONFLICT DO NOTHING` (data-model.md), so no caller can overwrite
  or infer anything about a concurrent request; read only by this route's own availability derivation
  (`derive_availability`, R8), never returned to a caller as a row — a caller sees the derived
  `never_recorded` or `expired` state, not this table; carries no requester identifier at all, so it cannot answer
  "who asked" any more than it answers "who is this player" beyond what activity 4 already processes.
- **Outcome**: the interest is not overridden. The category is already governed and low-impact under
  activity 4, the row adds no new one, and indefinite retention without a sweep (FR-044) is justified
  by the fact recorded never becoming false with time — unlike a cached availability label, which
  would (`research.md` R8).

## Balancing test for activity 9

Added by `specs/003-player-search-match-analysis` T369, in the same change that creates
`retained_recordings` and the `apps/analyzer` code that writes it (FR-033, FR-045). This activity is
**not** activity 3 and the difference is stated once here rather than left to the table above:
activity 3 is the consenting — now legitimate-interest — capture of the _linked user's own_ point of
view, automatic and never speculative about a third party; this activity retains an _already-public_
recording of a specific match, and only because a person deliberately asked for that match to be
analysed. A row that treated the two as one basis would misdescribe which of them a third party's
gameplay and chat sit under, which is exactly the direction this register's own opening paragraph
warns a wrong row is a breach in.

- **Interest pursued**: publishing an analysis that stays recomputable, for a match a person
  deliberately asked to have analysed — the same principle IV interest activity 3's own retention
  serves, applied here to a recording activity 3 never captures on its own (constitution IX's
  point-of-view limit: only the linked user's own point of view is ever captured automatically,
  never another participant's).
- **Necessity**: an analysis published to every later viewer of the match must stay checkable against
  the recording it was derived from (constitution IV), and the source purges that recording on a
  rolling window (`docs/data-sources.md` §2). Past that window, keeping no copy would leave the
  published analysis an unfalsifiable conclusion nothing can ever again verify or correct — the exact
  outcome constitution IV forbids. No less intrusive means exists: the analysis cannot be recomputed
  from anything less than the full recording. Retention is triggered only by a deliberate human
  request, never by traffic or a sweep (FR-044), and is capped and rate-limited (FR-047) so stored
  volume tracks demand rather than growing on its own.
- **Impact on the data subject**: the categories this activity shares with activity 4 —
  identifiers already public through the official leaderboards and stats site — carry the same low
  impact activity 4's own finding gives them. This activity is wider in one respect, stated plainly
  rather than minimised: unlike activity 4, which enters this service's storage only inside a match
  the _linked_ user played in, this activity's subject need never have played against the requester,
  or against anyone this service has otherwise processed, and is retained anyway the moment a match
  they appear in is analysed. What keeps the impact bounded: retention happens only for a match a
  named person deliberately asked to have analysed, never speculatively (FR-044); the bytes are never
  publicly indexed, never served to anyone, and read only by `apps/analyzer` itself, logged as a
  system read every time (activity 5, corrected above); and the third-party objection route rewrites
  the subject's `match_players` rows, the retained row's `profile_id` and the analysis's point of
  view, and masks the original `aoe_profiles` row (the Safeguards bullet below lists them and what
  stays), even though — stated below — it cannot reach the bytes themselves.
- **Why the recording is not deleted on objection, stated rather than left implied**: constitution IX's
  2026-08-24 amendment orders principle IV above the deletion half of principle IX here, deliberately.
  A `.aoe2record` cannot be pseudonymised without being modified, and modifying it destroys both its
  checksum and the recomputability principle IV requires; deleting it instead would make the published
  analysis unfalsifiable, which is precisely the failure this activity's retention exists to prevent.
  This is recorded as the product decision it is, not as a claim that pseudonymising the identifiers
  held elsewhere makes the recording itself anonymous — it does not; the pseudonym is re-identifiable,
  and `docs/data-sources.md` §3 measured the public search projection serving `steamId` beside
  `profileId`.
- **Safeguards**: capped and rate-limited so stored volume is a function of deliberate human requests
  and never of traffic (FR-047); a checksum recorded at retention and verified on every retrieval, so
  a tampered or corrupted copy is never handed back silently (`RecordingIntegrityError`,
  `apps/analyzer/src/aoe2stats_analyzer/retain.py`); the bytes are never publicly indexed and never served to
  anyone, and are read only by `apps/analyzer`, on the first analysis and on every recompute; a distinct
  object-storage prefix and a distinct table from activity 3's captures, so the two bases are never
  counted or reasoned about together by accident (FR-048); every read is logged as a system read,
  distinct from a download (activity 5, corrected above); the third-party objection route
  rewrites, on request (FR-046), the subject's `match_players` rows, `retained_recordings.profile_id`
  and `match_analyses.point_of_view_profile_id` to their placeholder (owner's ruling 2026-11-10,
  T843, T845), and sets the original `aoe_profiles` row's `alias` and `country` to masked values and
  its `avatar_hash` to null. What stays: every published analysis document, which carries each
  participant's `profile_id`, the point of view and `source_recording.object_key` in every version
  of it, all served to every signed-in viewer by `GET /api/matches/{game_id}/analysis`;
  `replay_fetch_misses (game_id, profile_id)`, which the route does not touch; and the object and
  its key, which embeds the original id because renaming it is a copy and a delete of the original,
  which constitution IV forbids. The key is served in that document and is read by the API's
  staleness verdict as well as by `apps/analyzer`.
- **Outcome**: the interest is not overridden. The recording is already public at its source,
  retention is triggered only by a deliberate human request and bounded by a cap and a rate limit, the
  safeguards above keep exposure to what publishing a recomputable analysis requires, and the
  objection route gives the subject the same reach into their own identifiers that activity 4 already
  gives one. The one thing it does not give is deletion of the recording itself — constitution IV
  forbids that here for the reason this test states above, not because the impact was judged too low
  to act on.

## Balancing test for activity 10

Added by `specs/006-replay-analysis-foundations` T608, in the same change that commits the recordings
(T601). This activity is **not** activity 9 and must not be read as an extension of it: activity 9's
safeguards are that a recording is never served to anyone and is read only by `apps/analyzer`, and a
file in a public repository meets neither. It covers every committed recording, the first fixture
included, which had no entry before.

- **Interest pursued**: parser and analysis tests that read a real recording rather than a fabricated
  one, so that what this project claims a replay contains can be re-measured by anyone from bytes the
  source actually produced (constitution IV). The source purges a recording on a rolling window
  (`docs/data-sources.md` §2), so a measurement that names a recording not kept somewhere cannot be
  repeated.
- **Necessity**: a recording cannot be pseudonymised, trimmed of chat or stripped of names without
  modifying it, and modifying it destroys the very bytes the parser tests exist to read; a fabricated
  or scrubbed substitute would make those tests pass without exercising the real format. That
  establishes that this exact artifact is needed for the stated purpose. It does not establish that
  committing it to a public repository is the only way to hold it: a private store the tests fetch
  from would be less exposed, at the cost of tests any contributor or CI run cannot reproduce. That
  trade is a product decision, recorded here as one.
- **Impact on the data subject**: real, and higher than activity 9's, stated plainly rather than
  minimised. Participants' in-game names and profile identifiers, and the text of their in-game chat,
  sit in the history of a public repository. No erasure or export endpoint reaches them; no expiry
  bounds them; and removing the files from history later would not reach any fork or clone already
  taken. A subject who objects cannot be given deletion by this service. What moderates the impact:
  the names, identifiers and match are already public at the source, on the same footing activities 2
  and 4 treat them under; the archives are unmodified publisher output, not this service's derivative
  of them; and the recordings are used only by tests, never displayed, indexed or served by the
  running service. Chat text is the most sensitive element and it is committed nonetheless, because it
  cannot be separated from the bytes.
- **Safeguards**: few and stated as few. Only recordings of public matches, only what the tests need
  (two archives today, of 2 and 4 participants); the fixtures README records provenance and
  checksums; no player name is repeated in this register, the specs or the README beyond what the
  bytes themselves carry; nothing in the running service reads these files. An objection from a
  participant is handled by the controller directly and can, at most, remove the file from the current
  tree and rewrite history — it cannot reach a copy already taken, and this section does not claim
  otherwise.
- **Outcome**: the interest is not overridden, narrowly, and this is the weakest outcome in this
  register. The data is already public at its source, the purpose cannot be met with a substitute, and
  the recordings are inert in the running service. The exposure is not mitigated so much as accepted:
  it is permanent in effect, and the accepting is the controller's to confirm. **This is the same class
  of exposure the last item under "Open items before public launch" weighs for a committed provider
  fixture, and this section does not close that item.** It stays open, unticked, and now has a second
  member: the decision whether committed real-player data needs scrubbing from git history before
  public launch covers these recordings as well as that fixture.

## Balancing test for activity 12

Added by feature 010 (`specs/010-exact-simulation-engine/spec.md`, FR-021 and FR-022).

- **Interest pursued**: checking a simulation of the game against matches the game really ran. The
  recording holds the game's own checkpoints; a participant's public broadcast of the same match
  shows the figures the checkpoints only sum.
- **Necessity**: the check needs recordings of one precise build, and none of the recordings
  committed under activity 10 is of that build. A recording cannot be pseudonymised without being
  modified, which would destroy what is being checked.
- **Impact on the data subject**: lower than activity 10's. The matches and names are public at the
  source and the broadcast was published by the participant; the opponent did not choose the
  broadcast. The files stay on one machine and are neither displayed nor published. The chat they
  contain is not read.
- **Safeguards**: the matches are a fixed list, 32 of the 37 drawn once by a script from
  the recent public histories of ten players for variety of map and civilisation; no player is followed
  and nothing is collected on a schedule; the number is
  capped at 40 by the owner; no image or sound of a broadcast
  is kept; results name the match, never the participants. An objection removes the match from the set
  and ends its use, but does not delete the file: figures published here rest on it, and constitution
  IX keeps a recording that a published result depends on.
- **Outcome**: the interest is not overridden, for a private and bounded set.

## Technical and organisational measures

- All compute and storage regions are in the EU (constitution principle IX).
- Encryption in transit and at rest; object storage is private, never publicly readable.
- Secrets only in environment variables; never in the repository or in logs.
- Full export and erasure endpoints, covering database rows **and** object-storage blobs — with the
  single exception constitution IX 3.0.0 creates: a recording retained under its public-recording
  basis is not deleted by erasure or objection. Those routes rewrite a person's `match_players`
  rows, `retained_recordings.profile_id` and `match_analyses.point_of_view_profile_id` to a
  placeholder and mask the original `aoe_profiles` row; they do not rewrite a published analysis
  document or touch `replay_fetch_misses` (activity 9 lists what stays).
- Access to a recording this service holds is logged (activity 5). **Amended 2026-08-29**: a point
  of view fetched live from the source and streamed through without storage is not — activity 5's
  2026-08-29 amendment states why that is judged acceptable rather than a gap in this line.

## Open items before public launch

Every item below names the task that delivers it, or says it is out of scope and why. This list is
a set of commitments rather than a description, and an unowned commitment is how three of them came
to be promised here and built nowhere. `scripts/checks/spec_lint.py` enforces the convention.

- [ ] Publish the privacy policy page and link it from the footer — T093, T095, T098a. **T093 and
      T095 done**: the notice has its own component spec and `apps/web/src/routes/privacy-notice.tsx`
      builds and serves it, reachable today from the privacy route. This item stays open for T098a:
      the site has no footer yet for that page to be linked from.
- [x] Publish the third-party objection form and document its handling procedure — T092 writes the
      procedure and the endpoint, T094 specifies the form, T095 builds it on a route outside the
      session. The endpoint alone would not be a way for a non-user to object. **T092 done**: the
      endpoint (`POST /api/privacy/object`) and the handling procedure above (who resolves it,
      within what delay, and the `resolve_third_party_objection` instrument that carries out the
      pseudonymisation) both exist now. **T094 and T095 done too**: the form has its own component
      spec, and `apps/web/src/routes/object.tsx` builds it on a route outside the session, reachable
      today from the privacy notice (`PrivacyNoticeContainer`'s own link to `/object`) — the
      unauthenticated JSON endpoint now has a way for the person it exists for, who has no reason to
      know it exists otherwise, to actually reach it. A second path in from the footer is still
      pending on T098a, tracked by the item above rather than restated here.
- [ ] Publish a dashboard over unresolved third-party objections — out of scope for any task in
      feature 001; today's procedure above names the direct `data_requests` query in its place. A
      legitimate future improvement, not a gap in the obligation itself: the row, the delay and
      the resolving instrument all already exist.
- [ ] Record controller identity and contact details above — out of scope for any task: an act of
      the controller, not of the code. Blocks public launch, not implementation.
- [ ] Define and document the breach-notification procedure — out of scope: nothing in feature 001
      defines one, and inventing it in passing would be worse than leaving it visibly open.
- [ ] Decide whether real players' identifiers committed in `packages/providers/fixtures/companion_profiles_search.json` need scrubbing from git history before public launch — out of scope here: no
      task in this feature closes it, and it is an act on the repository's history, not on running
      code. The fixture holds twenty real players' `profileId`, `name`, `country`, `clan`, `games`,
      `avatarhash`, and, deliberately, the very account-linking fields FR-004b requires stripped at
      the boundary (`steamId`, `shared`, `sharedHistory`), plus a handful of social-media handles.
      The fixture is correct as engineering: T312 asserts those fields are dropped before anything
      downstream sees them, and a fixture that had already stripped them would make that assertion
      pass without exercising the code path it exists to guard. That correctness does not make the
      fixture free of consequence — it sits in the history of a public repository, outside every
      table this register or `apps/api` governs, reachable by no erasure or export endpoint and
      bounded by no TTL, and removing it from history later would not reach a fork or clone already
      taken. FR-004b's prohibition is written against the running service acting on these fields;
      nothing currently extends it to what the repository commits as a fixture, and this item is
      that gap, weighed but not yet closed.
