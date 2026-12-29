import type {
  AgeUpEventData,
  AnalysisParticipantData,
  AnalysisTeamGroupData,
  BuildEventData,
  ProofData,
  ProofOrderKind,
  ProofReason,
  ProvenEntityData,
  ResearchEventData,
  SeenObjectData,
  TrainingEventData,
} from 'design-system'
import type { ApiMatchParticipant } from '../matches/api'
import { isProvenDocument, provenStatesOf, readDocumentNames } from './api'
import type {
  ApiAnalysisBuildEvent,
  ApiAnalysisDocument,
  ApiAnalysisDocumentParticipant,
  ApiAnalysisTrainingEvent,
  ApiKnowledgeNames,
  ApiProvenState,
} from './api'

// `ApiAnalysisDocument` (`api.ts`) to `AnalysisTimeline`'s own props (packages/design-system) —
// the same "one place the wire shape becomes what the component expects" rule
// `features/matches/mappers.ts` documents for `ApiMatchDetail`.

/**
 * FR-043a, T709: the page never invents a name. A name is shown only when the response carries one
 * for that id (`GET /api/matches/{game_id}/analysis` serves them beside the stored document,
 * resolved from the knowledge snapshot the document's own identity names); an id the snapshot does
 * not name, a document whose identity names no snapshot, and a response with no names at all
 * render unresolved, as every id did before names were served. This function substitutes nothing
 * and tries no other kind's table for an id.
 */
const UNRESOLVED_NAME = null

function nameOf(table: Record<string, string> | undefined, id: number): string | null {
  return table?.[String(id)] ?? UNRESOLVED_NAME
}

/** Ages 2, 3 and 4 are technologies 101, 102 and 103 (`analysis-timeline.md` §11.3). The Dark Age
 * has no entry, so its proof is not shown. */
const AGE_TECHNOLOGY: Record<string, number> = { '2': 101, '3': 102, '4': 103 }

/** One row per age with a command, an announcement or a proof. `proven` is `undefined` for a
 * document from before engine 1, whose rows are its commands alone. */
function toAgeUps(
  participant: ApiAnalysisDocumentParticipant,
  names: ApiKnowledgeNames | null,
  proven: ProvenContext | undefined,
): AgeUpEventData[] {
  const rows = new Map<number, AgeUpEventData>()
  const row = (technologyId: number): AgeUpEventData => {
    let found = rows.get(technologyId)
    if (!found) {
      found = {
        id: `age-${technologyId}`,
        technologyId,
        ageName: nameOf(names?.technology, technologyId),
        timeMs: null,
      }
      rows.set(technologyId, found)
    }
    return found
  }
  for (const [technologyId, timeMs] of Object.entries(participant.age_up_commands)) {
    row(Number(technologyId)).timeMs = timeMs
  }
  if (proven) {
    for (const [age, timeMs] of Object.entries(participant.ages_reached ?? {})) {
      const technologyId = AGE_TECHNOLOGY[age]
      if (technologyId !== undefined) row(technologyId).reachedMs = timeMs
    }
    for (const state of proven.states) {
      const technologyId = AGE_TECHNOLOGY[String(state.entity)]
      if (state.state === 'age' && technologyId !== undefined) {
        row(technologyId).proof = toProof(state, names)
      }
    }
  }
  // §3.1, §11.3: ordered by the earliest clock each row shows — sorted explicitly rather than
  // relying on the host engine's own object-key iteration order for integer-like keys.
  const earliest = (item: AgeUpEventData) =>
    Math.min(item.timeMs ?? Infinity, item.reachedMs ?? Infinity, item.proof?.timeMs ?? Infinity)
  return [...rows.values()].sort(
    (a, b) => earliest(a) - earliest(b) || a.technologyId - b.technologyId,
  )
}

const ORDER_NAMES: Record<ProofOrderKind, 'unit' | 'technology' | 'building'> = {
  unit: 'unit',
  research: 'technology',
  placement: 'building',
}

/** `packages/reconstruction`'s proof rules. P7 is a research and the building it was ordered from,
 * so it reads as P2 does. */
const PROOF_REASONS: Record<string, ProofReason> = {
  P1: 'needs-age',
  P2: 'issued-from',
  P5: 'needs',
  P6: 'needs',
  P7: 'issued-from',
}

function toProof(state: ApiProvenState, names: ApiKnowledgeNames | null): ProofData {
  const [settlement] = state.settled_by
  const facts = settlement.facts ?? {}
  const kind =
    facts.order_kind === 'unit' ||
    facts.order_kind === 'research' ||
    facts.order_kind === 'placement'
      ? facts.order_kind
      : null
  const entityId = typeof facts.order_entity === 'number' ? facts.order_entity : null
  return {
    timeMs: state.value,
    order: {
      kind,
      entityId,
      name: kind && entityId !== null ? nameOf(names?.[ORDER_NAMES[kind]], entityId) : null,
      timeMs: typeof facts.order_clock_ms === 'number' ? facts.order_clock_ms : settlement.at_ms,
    },
    reason: PROOF_REASONS[settlement.rule] ?? null,
    rule: settlement.rule,
  }
}

function toProvenEntities(
  states: readonly ApiProvenState[],
  kind: 'building' | 'technology',
  names: ApiKnowledgeNames | null,
): ProvenEntityData[] {
  return states
    .filter((state) => state.state === kind)
    .sort((a, b) => a.value - b.value || a.entity - b.entity)
    .map((state) => ({
      id: `${kind}-${state.entity}`,
      entityId: state.entity,
      name: nameOf(names?.[kind], state.entity),
      timeMs: state.value,
      proof: toProof(state, names),
    }))
}

function byFirstThenObject(a: SeenObjectData, b: SeenObjectData): number {
  return a.firstMs - b.firstMs || a.objectId - b.objectId
}

/** Engine 1's values for one participant (`analysis-timeline.md` §11.11). */
function toProvenData(
  participant: ApiAnalysisDocumentParticipant,
  names: ApiKnowledgeNames | null,
  proven: ProvenContext,
) {
  return {
    provenBuildings: toProvenEntities(proven.states, 'building', names),
    provenTechnologies: toProvenEntities(proven.states, 'technology', names),
    stockTotals: Object.entries(participant.stock_totals ?? {})
      .map(([clock, total]) => ({ timeMs: Number(clock), total }))
      .sort((a, b) => a.timeMs - b.timeMs),
    buildingsSeen: (participant.producing_buildings_seen ?? [])
      .map((seen) => ({
        objectId: seen.object,
        firstMs: seen.first_order_ms,
        lastMs: seen.last_order_ms,
      }))
      .sort(byFirstThenObject),
    unitsSeen: (participant.units_seen ?? [])
      .map((seen): SeenObjectData => {
        const later = seen.later_named_by
        return {
          objectId: seen.object,
          firstMs: seen.first_named_ms,
          lastMs: seen.last_named_ms,
          namedBy: later
            ? { alias: proven.aliasOf(later.participant), fromMs: later.from_ms }
            : undefined,
        }
      })
      .sort(byFirstThenObject),
    startingResources: participant.starting_resources,
  }
}

/** What one participant of an engine 1 document needs from the rest of it. */
export interface ProvenContext {
  /** This participant's own proven states. */
  states: readonly ApiProvenState[]
  /** The alias of the participant with this `player_number`. */
  aliasOf: (playerNumber: number) => string
}

function toBuilds(
  builds: readonly ApiAnalysisBuildEvent[],
  names: ApiKnowledgeNames | null,
): BuildEventData[] {
  return builds.map((event, index) => ({
    id: `build-${index}`,
    buildingId: event.building_id,
    buildingName: nameOf(names?.building, event.building_id),
    timeMs: event.world_time_ms,
  }))
}

function toTrainings(
  trainings: readonly ApiAnalysisTrainingEvent[],
  names: ApiKnowledgeNames | null,
): TrainingEventData[] {
  return trainings.map((event, index) => ({
    id: `training-${index}`,
    unitId: event.unit_id,
    unitName: nameOf(names?.unit, event.unit_id),
    amount: event.amount,
    timeMs: event.world_time_ms,
  }))
}

/** The research list leaves out the age-up orders, which `AgeUpList` shows (analysis-timeline.md
 * §2.1). Only an id `age_up_commands` holds is left out, so no order can drop from both lists. */
function toResearches(
  participant: ApiAnalysisDocumentParticipant,
  names: ApiKnowledgeNames | null,
): ResearchEventData[] {
  const ageUps = new Set(
    Object.values(AGE_TECHNOLOGY).filter((id) => String(id) in participant.age_up_commands),
  )
  const researches = participant.researches.filter((event) => !ageUps.has(event.technology_id))
  return researches.map((event, index) => ({
    id: `research-${index}`,
    technologyId: event.technology_id,
    technologyName: nameOf(names?.technology, event.technology_id),
    timeMs: event.world_time_ms,
  }))
}

/**
 * One `ApiAnalysisDocumentParticipant` (`api.ts`) as `AnalysisTimeline`'s `AnalysisParticipantData`
 * — `alias` and `civName` are not on this artifact at all (`contracts/analysis.md`'s own "carries
 * no name of any kind"); both are joined in from the match-detail participant of the same
 * `profile_id`, `matchParticipant`, exactly as `features/replays/availability.ts` joins its own
 * rows against the same list. `matchParticipant` is `undefined` only for a participant this
 * match's own roster does not carry — should not happen for a real match, but never trusted
 * blindly either (T037a), so it falls back the same way every other mapper in this app does.
 */
export function toAnalysisParticipantData(
  participant: ApiAnalysisDocumentParticipant,
  matchParticipant: ApiMatchParticipant | undefined,
  names: ApiKnowledgeNames | null = null,
  proven?: ProvenContext,
): AnalysisParticipantData {
  return {
    id: String(participant.profile_id),
    alias: matchParticipant?.alias ?? 'Unknown player',
    civId: participant.civ_id,
    civName: matchParticipant?.civ_name ?? null,
    apm: participant.actions_per_minute,
    actions: participant.actions,
    villagersOrdered: participant.villagers_ordered,
    ageUps: toAgeUps(participant, names, proven),
    builds: toBuilds(participant.builds, names),
    trainings: toTrainings(participant.trainings, names),
    researches: toResearches(participant, names),
    resignedAtMs: participant.resigned_at_ms,
    ...(proven ? toProvenData(participant, names, proven) : {}),
  }
}

/**
 * Groups `document.participants` by `resolved_team_id`, in the order each team is first seen —
 * mirrors `features/matches/mappers.ts`'s `toTeamGroups`, adapted to the analysis document's own
 * field (`resolved_team_id`, always present here — `contracts/analysis.md`: "From `zheader.
 * game_settings.players`" — unlike `ApiMatchParticipant.team_id`, which can be `null`). Reusing
 * that exact ordering rule is what `analysis-timeline.md`'s own dependency note asks for: "so this
 * component reads as one more section of the same match page rather than a second,
 * differently-ordered roster."
 */
export function toAnalysisTeamGroups(
  document: ApiAnalysisDocument,
  matchParticipants: readonly ApiMatchParticipant[],
): AnalysisTeamGroupData[] {
  const names = readDocumentNames(document)
  const byProfileId = new Map(
    matchParticipants.map((participant) => [participant.profile_id, participant] as const),
  )
  const order: number[] = []
  const byTeam = new Map<number, ApiAnalysisDocumentParticipant[]>()
  for (const participant of document.participants) {
    const teamId = participant.resolved_team_id
    if (!byTeam.has(teamId)) {
      order.push(teamId)
      byTeam.set(teamId, [])
    }
    byTeam.get(teamId)?.push(participant)
  }

  const provenDocument = isProvenDocument(document)
  const states = provenDocument ? provenStatesOf(document) : []
  const aliasOf = (playerNumber: number) => {
    const named = document.participants.find((entry) => entry.player_number === playerNumber)
    return (named && byProfileId.get(named.profile_id)?.alias) ?? 'Unknown player'
  }

  return order.map((teamId) => ({
    id: `team-${teamId}`,
    participants: (byTeam.get(teamId) ?? []).map((participant) =>
      toAnalysisParticipantData(
        participant,
        byProfileId.get(participant.profile_id),
        names,
        provenDocument
          ? {
              states: states.filter((state) => state.participant === participant.player_number),
              aliasOf,
            }
          : undefined,
      ),
    ),
  }))
}
