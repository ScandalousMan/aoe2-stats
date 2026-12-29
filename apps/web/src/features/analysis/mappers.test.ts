import { describe, expect, it } from 'vitest'
import type { ApiMatchParticipant } from '../matches/api'
import type { ApiAnalysisDocument, ApiAnalysisDocumentParticipant, ApiKnowledgeNames } from './api'
import { toAnalysisParticipantData, toAnalysisTeamGroups } from './mappers'

function matchParticipant(overrides: Partial<ApiMatchParticipant> = {}): ApiMatchParticipant {
  return {
    profile_id: 196_240,
    alias: 'GL.TheViper',
    team_id: 1,
    civ_id: 5,
    civ_name: 'Britons',
    color_id: 1,
    result: 'win',
    rating: 1900,
    rating_diff: 12,
    replay: {
      profile_id: 196_240,
      availability: 'obtainable',
      obtainable_until: null,
      download_path: '/api/matches/500546441/replay/196240',
    },
    ...overrides,
  }
}

function docParticipant(
  overrides: Partial<ApiAnalysisDocumentParticipant> = {},
): ApiAnalysisDocumentParticipant {
  return {
    profile_id: 196_240,
    player_number: 1,
    civ_id: 5,
    resolved_team_id: 1,
    builds: [],
    trainings: [],
    researches: [],
    age_up_commands: {},
    villagers_ordered: 68,
    actions: 3821,
    actions_per_minute: 142.7,
    resigned_at_ms: null,
    ...overrides,
  }
}

function document(participants: ApiAnalysisDocumentParticipant[]): ApiAnalysisDocument {
  return {
    schema_version: 1,
    game_id: 500_546_441,
    point_of_view_profile_id: 196_240,
    engine: { name: 'aoe2rec-py', version: '0.1.21', deps: {} },
    source_recording: { object_key: 'k', sha256: 'a'.repeat(64) },
    extracted_at: '2026-08-23T10:00:00Z',
    participants,
  }
}

/** The `identity` a real document carries for the snapshot `block` records (T709a): the server
 * names that snapshot and no other, so the page accepts a block only beside such an identity. */
function identityNaming(block: ApiKnowledgeNames): Record<string, unknown> {
  return {
    knowledge: {
      source: 'aoe2techtree',
      source_version: '3bb43b1439eef88dfe7fe892d7f7dc41ac9dd76f',
      describes_build: block.snapshot.describes_build,
      digest: block.snapshot.digest,
    },
  }
}

function names(overrides: Partial<ApiKnowledgeNames> = {}): ApiKnowledgeNames {
  return {
    snapshot: { describes_build: 185_872, digest: 'sha256:abc' },
    technology: { '101': 'Feudal Age', '102': 'Castle Age' },
    unit: { '83': 'Villager' },
    building: { '70': 'House' },
    ...overrides,
  }
}

describe('toAnalysisParticipantData', () => {
  it('joins alias and civ_name from the matching match-detail participant', () => {
    const data = toAnalysisParticipantData(docParticipant(), matchParticipant())
    expect(data.alias).toBe('GL.TheViper')
    expect(data.civName).toBe('Britons')
    expect(data.civId).toBe(5)
  })

  it('falls back to "Unknown player" and a null civName when no match participant joins', () => {
    const data = toAnalysisParticipantData(docParticipant(), undefined)
    expect(data.alias).toBe('Unknown player')
    expect(data.civName).toBeNull()
  })

  it('renders every technology, unit and building id unresolved when the response carries no names (FR-043a)', () => {
    const data = toAnalysisParticipantData(
      docParticipant({
        builds: [{ building_id: 70, world_time_ms: 15_000 }],
        trainings: [{ unit_id: 83, amount: 3, building_id: 109, world_time_ms: 42_000 }],
        researches: [{ technology_id: 22, world_time_ms: 20_000 }],
        age_up_commands: { '101': 401_000 },
      }),
      matchParticipant(),
    )
    expect(data.builds[0]?.buildingName).toBeNull()
    expect(data.trainings[0]?.unitName).toBeNull()
    expect(data.researches[0]?.technologyName).toBeNull()
    expect(data.ageUps[0]?.ageName).toBeNull()
  })

  it('shows the names the response carries, and leaves an id the snapshot does not name unresolved', () => {
    const data = toAnalysisParticipantData(
      docParticipant({
        builds: [
          { building_id: 70, world_time_ms: 15_000 },
          { building_id: 490, world_time_ms: 16_000 },
        ],
        trainings: [{ unit_id: 83, amount: 1, building_id: 109, world_time_ms: 42_000 }],
        researches: [
          { technology_id: 22, world_time_ms: 20_000 },
          { technology_id: 99_999, world_time_ms: 21_000 },
        ],
        age_up_commands: { '101': 401_000, '102': 720_000, '103': 900_000 },
      }),
      matchParticipant(),
      names({ technology: { '22': 'Loom', '101': 'Feudal Age', '102': 'Castle Age' } }),
    )
    expect(data.builds.map((row) => row.buildingName)).toEqual(['House', null])
    expect(data.trainings[0]?.unitName).toBe('Villager')
    expect(data.researches.map((row) => row.technologyName)).toEqual(['Loom', null])
    // 103 is outside this block: it stays unresolved while its neighbours resolve.
    expect(data.ageUps.map((row) => row.ageName)).toEqual(['Feudal Age', 'Castle Age', null])
  })

  it('carries the amount for a training event straight through (a DeQueue can queue more than one)', () => {
    const data = toAnalysisParticipantData(
      docParticipant({
        trainings: [{ unit_id: 83, amount: 3, building_id: 109, world_time_ms: 42_000 }],
      }),
      matchParticipant(),
    )
    expect(data.trainings[0]).toMatchObject({ amount: 3, timeMs: 42_000, unitId: 83 })
  })

  it('carries villagersOrdered, apm and actions straight through — no reconstruction (FR-043b)', () => {
    const data = toAnalysisParticipantData(
      docParticipant({ villagers_ordered: 68, actions: 3821, actions_per_minute: 142.7 }),
      matchParticipant(),
    )
    expect(data.villagersOrdered).toBe(68)
    expect(data.actions).toBe(3821)
    expect(data.apm).toBeCloseTo(142.7)
  })

  it('carries resignedAtMs through, null when the participant never resigned', () => {
    expect(toAnalysisParticipantData(docParticipant(), matchParticipant()).resignedAtMs).toBeNull()
    expect(
      toAnalysisParticipantData(docParticipant({ resigned_at_ms: 1_680_000 }), matchParticipant())
        .resignedAtMs,
    ).toBe(1_680_000)
  })

  it('orders age-up rows chronologically, oldest first (§3.1)', () => {
    const data = toAnalysisParticipantData(
      docParticipant({ age_up_commands: { '103': 1_200_000, '101': 401_000, '102': 720_000 } }),
      matchParticipant(),
    )
    expect(data.ageUps.map((row) => row.technologyId)).toEqual([101, 102, 103])
  })
})

describe('toAnalysisTeamGroups', () => {
  it('groups participants by resolved_team_id, in first-seen order', () => {
    const teams = toAnalysisTeamGroups(
      document([
        docParticipant({ profile_id: 1, resolved_team_id: 2 }),
        docParticipant({ profile_id: 2, resolved_team_id: 1 }),
        docParticipant({ profile_id: 3, resolved_team_id: 2 }),
      ]),
      [
        matchParticipant({ profile_id: 1, alias: 'p1' }),
        matchParticipant({ profile_id: 2, alias: 'p2' }),
        matchParticipant({ profile_id: 3, alias: 'p3' }),
      ],
    )

    expect(teams.map((team) => team.id)).toEqual(['team-2', 'team-1'])
    expect(teams[0]?.participants.map((p) => p.alias)).toEqual(['p1', 'p3'])
    expect(teams[1]?.participants.map((p) => p.alias)).toEqual(['p2'])
  })

  it('reads the names off the document, for every participant', () => {
    const teams = toAnalysisTeamGroups(
      {
        ...document([
          docParticipant({ profile_id: 1, age_up_commands: { '101': 1000 } }),
          docParticipant({ profile_id: 2, resolved_team_id: 2, age_up_commands: { '102': 2000 } }),
        ]),
        identity: identityNaming(names()),
        knowledge_names: names(),
      },
      [matchParticipant({ profile_id: 1 }), matchParticipant({ profile_id: 2 })],
    )
    expect(teams[0]?.participants[0]?.ageUps[0]?.ageName).toBe('Feudal Age')
    expect(teams[1]?.participants[0]?.ageUps[0]?.ageName).toBe('Castle Age')
  })

  it.each([
    [
      'a digest that differs from the identity',
      { knowledge: { describes_build: 185_872, digest: 'sha256:other' } },
    ],
    [
      'a build that differs from the identity',
      { knowledge: { describes_build: 180_059, digest: 'sha256:abc' } },
    ],
    ['an identity recording no snapshot', { knowledge: { absent: 'no-snapshot-for-build' } }],
    ['an identity with no knowledge component', {}],
    ['no identity at all', undefined],
  ])('shows no name from a block beside %s', (_label, identity) => {
    const teams = toAnalysisTeamGroups(
      {
        ...document([docParticipant({ profile_id: 1, age_up_commands: { '101': 1000 } })]),
        identity,
        knowledge_names: names(),
      },
      [matchParticipant({ profile_id: 1 })],
    )
    expect(teams[0]?.participants[0]?.ageUps[0]?.ageName).toBeNull()
  })

  it('treats a malformed names block as no names rather than failing the page', () => {
    const teams = toAnalysisTeamGroups(
      {
        ...document([docParticipant({ profile_id: 1, age_up_commands: { '101': 1000 } })]),
        identity: identityNaming(names()),
        knowledge_names: { technology: { '101': 42 } },
      },
      [matchParticipant({ profile_id: 1 })],
    )
    expect(teams[0]?.participants[0]?.ageUps[0]?.ageName).toBeNull()
  })

  it('returns one team group per resolved_team_id even for a single-participant document', () => {
    const teams = toAnalysisTeamGroups(document([docParticipant({ profile_id: 1 })]), [
      matchParticipant({ profile_id: 1 }),
    ])
    expect(teams).toHaveLength(1)
    expect(teams[0]?.participants).toHaveLength(1)
  })
})

describe('the engine 1 joins (analysis-timeline.md §11.11)', () => {
  const settled = (rule: string, kind: string, entity: number, clock: number) => [
    {
      rule,
      at_ms: clock,
      facts: { order_kind: kind, order_entity: entity, order_clock_ms: clock },
    },
  ]
  const state = (
    participant: number,
    kind: 'age' | 'building' | 'technology',
    entity: number,
    rule: string,
    order: [string, number],
    value: number,
  ) => ({
    participant,
    state: kind,
    entity,
    value,
    settled_by: settled(rule, order[0], order[1], value),
  })

  function teams(
    states: unknown[],
    first: Partial<ApiAnalysisDocumentParticipant> = {},
    provenance: unknown = { 'reconstruction.proven_state': { engine: 1 } },
  ) {
    const block = names({
      technology: { '101': 'Feudal Age', '102': 'Castle Age', '103': 'Imperial Age', '22': 'Loom' },
      unit: { '4': 'Archer' },
      building: { '70': 'House', '87': 'Archery Range', '12': 'Barracks' },
    })
    return toAnalysisTeamGroups(
      {
        ...document([
          docParticipant({ profile_id: 1, player_number: 1, ...first }),
          docParticipant({ profile_id: 2, player_number: 2, resolved_team_id: 2 }),
        ]),
        identity: identityNaming(block),
        knowledge_names: block,
        provenance,
        reconstructed: { 'reconstruction.proven_state': states },
      },
      [
        matchParticipant({ profile_id: 1, alias: 'DauT' }),
        matchParticipant({ profile_id: 2, alias: 'Hera' }),
      ],
    )
  }

  it('gives each participant its own proven states, by player_number, ordered by time', () => {
    const groups = teams([
      state(1, 'building', 87, 'P2', ['unit', 4], 720_000),
      state(1, 'building', 12, 'P5', ['placement', 87], 605_000),
      state(2, 'technology', 22, 'P6', ['research', 101], 900_000),
    ])
    const [first, second] = [groups[0]!.participants[0]!, groups[1]!.participants[0]!]
    expect(first.provenTechnologies).toEqual([])
    expect(first.provenBuildings?.map((row) => [row.name, row.timeMs])).toEqual([
      ['Barracks', 605_000],
      ['Archery Range', 720_000],
    ])
    expect(first.provenBuildings?.[0]?.proof).toEqual({
      timeMs: 605_000,
      order: { kind: 'placement', entityId: 87, name: 'Archery Range', timeMs: 605_000 },
      reason: 'needs',
      rule: 'P5',
    })
    expect(second.provenBuildings).toEqual([])
    expect(second.provenTechnologies?.[0]).toMatchObject({
      entityId: 22,
      name: 'Loom',
      proof: { order: { kind: 'research', name: 'Feudal Age' }, reason: 'needs' },
    })
  })

  it.each([
    ['P1', 'needs-age'],
    ['P2', 'issued-from'],
    ['P5', 'needs'],
    ['P6', 'needs'],
    ['P7', 'issued-from'],
    ['P9', null],
  ])('reads rule %s as %s', (rule, reason) => {
    const groups = teams([state(1, 'building', 87, rule, ['unit', 4], 1)])
    expect(groups[0]!.participants[0]!.provenBuildings?.[0]?.proof.reason).toBe(reason)
  })

  it('leaves a missing kind or entity null, keeping the clock of the settlement', () => {
    const groups = teams([
      {
        participant: 1,
        state: 'building',
        entity: 9999,
        value: 5000,
        settled_by: [{ rule: 'P2', at_ms: 5000 }],
      },
    ])
    expect(groups[0]!.participants[0]!.provenBuildings?.[0]).toMatchObject({
      name: null,
      proof: { order: { kind: null, entityId: null, name: null, timeMs: 5000 } },
    })
  })

  it('merges the click, the announcement and the proof of each age, and drops the Dark Age', () => {
    const groups = teams(
      [
        state(1, 'age', 1, 'P1', ['unit', 4], 1000),
        state(1, 'age', 2, 'P1', ['unit', 4], 720_000),
        state(1, 'age', 4, 'P1', ['research', 22], 2_000_000),
      ],
      { age_up_commands: { '101': 401_000 }, ages_reached: { '2': 530_000, '3': 1_200_000 } },
    )
    expect(
      groups[0]!.participants[0]!.ageUps.map((row) => [
        row.ageName,
        row.timeMs,
        row.reachedMs,
        row.proof?.timeMs,
      ]),
    ).toEqual([
      ['Feudal Age', 401_000, 530_000, 720_000],
      ['Castle Age', null, 1_200_000, undefined],
      ['Imperial Age', null, undefined, 2_000_000],
    ])
  })

  it('orders stock totals by clock and seen objects by first clock then number', () => {
    const groups = teams([], {
      stock_totals: { '100000': 2, '9000': 1 },
      starting_resources: { food: 200, wood: null },
      producing_buildings_seen: [
        { object: 9, first_order_ms: 5, last_order_ms: 6 },
        { object: 3, first_order_ms: 5, last_order_ms: 5 },
      ],
      units_seen: [
        { object: 40, first_named_ms: 8, last_named_ms: 9 },
        {
          object: 41,
          first_named_ms: 2,
          last_named_ms: 3,
          later_named_by: { participant: 2, from_ms: 7 },
        },
        {
          object: 42,
          first_named_ms: 10,
          last_named_ms: 10,
          later_named_by: { participant: 8, from_ms: 11 },
        },
      ],
    })
    const first = groups[0]!.participants[0]!
    expect(first.stockTotals).toEqual([
      { timeMs: 9000, total: 1 },
      { timeMs: 100_000, total: 2 },
    ])
    expect(first.startingResources).toEqual({ food: 200, wood: null })
    expect(first.buildingsSeen).toEqual([
      { objectId: 3, firstMs: 5, lastMs: 5 },
      { objectId: 9, firstMs: 5, lastMs: 6 },
    ])
    expect(first.unitsSeen?.map((unit) => [unit.objectId, unit.namedBy])).toEqual([
      [41, { alias: 'Hera', fromMs: 7 }],
      [40, undefined],
      [42, { alias: 'Unknown player', fromMs: 11 }],
    ])
  })

  it('reads none of it for a document no provenance entry marks engine 1 (§11.1)', () => {
    const groups = teams(
      [state(1, 'age', 2, 'P1', ['unit', 4], 720_000)],
      { age_up_commands: { '101': 401_000 }, ages_reached: { '3': 1 }, stock_totals: { '1': 1 } },
      {},
    )
    const first = groups[0]!.participants[0]!
    expect(first.ageUps).toEqual([
      { id: 'age-101', technologyId: 101, ageName: 'Feudal Age', timeMs: 401_000 },
    ])
    expect(first).not.toHaveProperty('stockTotals')
    expect(first).not.toHaveProperty('provenBuildings')
  })
})

// analysis-timeline.md §2.1: an age-up is one fact, one row, in "Age ups". The analyzer fills
// `age_up_commands` from the same researches, so nothing is lost by dropping them here.
describe('age-up orders and the research list', () => {
  const participant = docParticipant({
    researches: [
      { technology_id: 22, world_time_ms: 20_000 },
      { technology_id: 101, world_time_ms: 401_000 },
      { technology_id: 99_999, world_time_ms: 500_000 },
      { technology_id: 102, world_time_ms: 720_000 },
      { technology_id: 103, world_time_ms: 900_000 },
    ],
    age_up_commands: { '101': 401_000, '102': 720_000, '103': 900_000 },
  })

  it('keeps 101 to 103 in Age ups only, and every other id, unknown ones included, in Research', () => {
    const data = toAnalysisParticipantData(participant, matchParticipant())
    expect(data.researches.map((row) => row.technologyId)).toEqual([22, 99_999])
    expect(data.ageUps.map((row) => [row.technologyId, row.timeMs])).toEqual([
      [101, 401_000],
      [102, 720_000],
      [103, 900_000],
    ])
  })

  it('never drops an age-up research that Age ups would not show', () => {
    const data = toAnalysisParticipantData(
      docParticipant({ researches: [{ technology_id: 101, world_time_ms: 1 }] }),
      matchParticipant(),
    )
    expect(data.researches.map((row) => row.technologyId)).toEqual([101])
  })

  it.each([
    ['a document from before engine 1', {}],
    ['a proven document', { 'participant.stock_total': { engine: 1 } }],
  ])('filters them on %s', (_label, provenance) => {
    const teams = toAnalysisTeamGroups({ ...document([participant]), provenance }, [
      matchParticipant(),
    ])
    expect(teams[0]!.participants[0]!.researches.map((row) => row.technologyId)).toEqual([
      22, 99_999,
    ])
  })
})
