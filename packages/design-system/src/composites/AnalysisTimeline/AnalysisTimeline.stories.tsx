import type { Meta, StoryObj } from '@storybook/react-vite'
import { expect, userEvent, waitFor, within } from 'storybook/test'
import type { AnalysisTeamGroupData } from './index'
import { AnalysisTimeline } from './index'

const meta: Meta<typeof AnalysisTimeline> = {
  id: 'composite-analysistimeline',
  title: 'Composites/Match & game data/AnalysisTimeline',
  component: AnalysisTimeline,
  parameters: {
    docs: {
      description: {
        component: `Shows, per participant, what they built, trained, researched and ordered, and when, once a match has been analysed.`,
      },
    },
  },
}

// `queued`/`running` and `loading` all render `Skeleton`, which stays invisible for the first
// `duration.normal` (200ms, `useDelayedVisible`) so a fast-resolving load never flashes a pulse —
// a `setTimeout`, not a wall clock, but a clock all the same (T568, FR-047). Waiting here for the
// pulse to exist, rather than screenshotting whatever frame Storybook happened to reach first, is
// what makes each baseline the same no matter how long mounting that particular story took.
async function waitForPulse({ canvasElement }: { canvasElement: HTMLElement }) {
  await waitFor(() => {
    expect(canvasElement.querySelector('[class*="animate-pulse"]')).not.toBeNull()
  })
}

export default meta
type Story = StoryObj<typeof AnalysisTimeline>

// Matches analysis-timeline.md §3.1's own worked example: a `Research` command for Feudal Age
// (technology id 101) at 6:41 — "ordered", never "reached".
const teams: AnalysisTeamGroupData[] = [
  {
    id: 'team-1',
    participants: [
      {
        id: 'p1',
        alias: 'GL.TheViper',
        civId: 5,
        civName: 'Britons',
        apm: 142.7,
        actions: 3821,
        villagersOrdered: 68,
        ageUps: [
          { id: 'a1', technologyId: 101, ageName: 'Feudal Age', timeMs: 401_000 },
          { id: 'a2', technologyId: 102, ageName: 'Castle Age', timeMs: 720_000 },
        ],
        builds: [
          { id: 'b1', buildingId: 70, buildingName: 'House', timeMs: 15_000 },
          { id: 'b2', buildingId: 12, buildingName: 'Barracks', timeMs: 95_000 },
        ],
        trainings: [{ id: 't1', unitId: 83, unitName: 'Villager', amount: 3, timeMs: 42_000 }],
        researches: [{ id: 'r1', technologyId: 22, technologyName: 'Loom', timeMs: 20_000 }],
        resignedAtMs: null,
      },
      {
        id: 'p2',
        alias: 'Hera',
        civId: 9,
        civName: 'Mayans',
        apm: 118.3,
        actions: 3010,
        villagersOrdered: 61,
        ageUps: [{ id: 'a3', technologyId: 101, ageName: 'Feudal Age', timeMs: 410_000 }],
        builds: [{ id: 'b3', buildingId: 70, buildingName: 'House', timeMs: 16_000 }],
        trainings: [{ id: 't2', unitId: 83, unitName: 'Villager', amount: 2, timeMs: 45_000 }],
        researches: [],
        resignedAtMs: 1_680_000,
      },
    ],
  },
]

// §3.2 — a technology, unit and building id this reference data cannot name, alongside a resolved
// name in the same frame, so the two are visibly distinct.
const teamsWithUnresolvedIdentifiers: AnalysisTeamGroupData[] = [
  {
    id: 'team-1',
    participants: [
      {
        id: 'p1',
        alias: 'DauT',
        civId: 5,
        civName: 'Britons',
        apm: 130.0,
        actions: 3500,
        villagersOrdered: 64,
        ageUps: [
          { id: 'a1', technologyId: 101, ageName: null, timeMs: 401_000 },
          { id: 'a2', technologyId: 102, ageName: 'Castle Age', timeMs: 700_000 },
        ],
        builds: [{ id: 'b1', buildingId: 9999, buildingName: null, timeMs: 15_000 }],
        trainings: [{ id: 't1', unitId: 9998, unitName: null, amount: 1, timeMs: 42_000 }],
        researches: [{ id: 'r1', technologyId: 9997, technologyName: null, timeMs: 20_000 }],
        resignedAtMs: null,
      },
    ],
  },
]

const engineProps = {
  engineName: 'aoe2rec-py',
  engineVersion: '0.1.21',
  analysedAtLabel: '23 Aug 2026',
}

export const Published: Story = {
  name: 'Published, not stale',
  args: { state: 'published', teams, ...engineProps },
}

export const PublishedAndStale: Story = {
  name: 'Published, stale — facts unchanged, Recompute offered beside them (FR-041)',
  args: { state: 'published', stale: true, teams, ...engineProps },
}

export const UnresolvedIdentifiers: Story = {
  name: 'Published — unresolved technology, unit and building ids (§3.2)',
  args: { state: 'published', teams: teamsWithUnresolvedIdentifiers, ...engineProps },
}

export const Queued: Story = {
  args: { state: 'queued' },
  play: waitForPulse,
}

export const Running: Story = {
  args: { state: 'running' },
  play: waitForPulse,
}

export const Failed: Story = {
  name: 'Failed — a parse is deterministic, no retry offered (§3.5)',
  args: { state: 'failed', errorClass: 'MalformedArchiveError' },
}

export const Unavailable: Story = {
  name: 'Unavailable — the recording is gone, permanently (FR-034)',
  args: { state: 'unavailable' },
}

export const Refused: Story = {
  name: 'Refused — the analysis cap is full, but it can lift (§3.5)',
  args: { state: 'refused' },
}

export const Loading: Story = {
  args: { loading: true },
  play: waitForPulse,
}

export const LoadFailed: Story = {
  name: 'Error — the match-detail response itself failed to load (§5)',
  args: { error: true },
}

// FR-044: `ParticipantColumns`'s own doc comment (§8) names `md` as the breakpoint — every column
// stacks full-width below it, two side by side (same team) from it. Pinned toward the narrow shape
// with the declared `reviewWidthNarrow` viewport via `globals.viewport` (see
// `MatchRow.stories.tsx`'s identical rationale for why a declared option rather than a Storybook
// device preset) — `Published` above already reads at the wide, two-column shape.
// visual-equivalence: composite-analysistimeline--published: the reviewWidthNarrow viewport pin is
// overridden by the visual suite's own 375/768/1280 capture axis (T504), and the args are identical
// to Published's, so all six baselines match — README "Contrast-signal and duplicate-baseline gap
// register" row 3/L1.
export const StackedColumnsBelowMd: Story = {
  name: 'Participant columns stacked below md, two-column grid from it (§8)',
  globals: { viewport: { value: 'reviewWidthNarrow' } },
  args: { state: 'published', teams, ...engineProps },
}

// analysis-timeline.md §5 "hover / focus-visible / active — none on `Heading`, `EngineProvenance`,
// or any list row; all are static text. `Button`s ... follow `Button`'s own states."
export const HoverFocusActiveNotApplicable: Story = {
  render: (args) => (
    <div className="flex flex-col gap-2">
      <p className="type-supporting text-sm text-text-secondary">
        The heading, the engine provenance line and every list row are static text — no hover, focus
        or active rendering of their own. The `Recompute` and "Try requesting analysis" buttons
        follow `Button`'s own states.
      </p>
      <AnalysisTimeline {...args} />
    </div>
  ),
  args: { state: 'published', teams, ...engineProps },
}

// §5 "disabled — neither `Button` has a disabled form. `Recompute` is offered only while
// `stale: true` (never rendered and disabled otherwise)... 'Try requesting analysis' is never
// disabled while shown."
export const DisabledNotApplicable: Story = {
  render: () => (
    <p className="type-supporting text-sm text-text-secondary">
      Neither button here has a disabled form — `Recompute` is offered only while the result is
      stale (absent otherwise, never disabled), and "Try requesting analysis" is never disabled
      while shown.
    </p>
  ),
}

// §5 "empty — not applicable in the sense this vocabulary usually means it: there is no
// participant list that can be legitimately empty once `state` is `published`."
export const EmptyNotApplicable: Story = {
  render: () => (
    <p className="type-supporting text-sm text-text-secondary">
      There is no participant list that can be legitimately empty once a match is published — a real
      match's timeline is never empty, so this component has no empty rendering to show.
    </p>
  ),
}

// §11.12: engine 1's stories, appended so the lines above keep the numbers they are cited by.
type ProvenParticipant = AnalysisTeamGroupData['participants'][number]
type Proof = NonNullable<ProvenParticipant['ageUps'][number]['proof']>

const clock = (minutes: number, seconds = 0) => (minutes * 60 + seconds) * 1000

function proof(
  kind: NonNullable<Proof['order']['kind']>,
  entityId: number,
  name: string | null,
  timeMs: number,
  reason: Proof['reason'],
  rule: string,
): Proof {
  return { timeMs, order: { kind, entityId, name, timeMs }, reason, rule }
}

function proven(id: string, entityId: number, name: string | null, by: Proof) {
  return { id, entityId, name, timeMs: by.timeMs, proof: by }
}

// One checkpoint every `stepMs`, from the first, with a total that rises and falls.
function checkpoints(count: number, stepMs: number, seed: number) {
  return Array.from({ length: count }, (_, index) => ({
    timeMs: (index + 1) * stepMs,
    total: 300 + ((index * seed * 137) % 4100),
  }))
}

const provenBase: ProvenParticipant = {
  id: 'p1',
  alias: 'GL.TheViper',
  civId: 5,
  civName: 'Britons',
  apm: 142.7,
  actions: 3821,
  villagersOrdered: 0,
  ageUps: [],
  builds: [],
  trainings: [],
  researches: [],
}

const rangePlaced = proof('placement', 87, 'Archery Range', clock(10, 5), 'needs-age', 'P1')

const firstProvenPlayer: ProvenParticipant = {
  ...provenBase,
  villagersOrdered: 3,
  startingResources: { food: 200, wood: 200, stone: 200, gold: 100 },
  ageUps: [
    {
      id: 'age-101',
      technologyId: 101,
      ageName: 'Feudal Age',
      timeMs: clock(7, 40),
      reachedMs: clock(9, 50),
      proof: rangePlaced,
    },
    {
      id: 'age-102',
      technologyId: 102,
      ageName: 'Castle Age',
      timeMs: clock(18, 20),
      reachedMs: clock(21, 0),
    },
  ],
  provenBuildings: [
    proven(
      'building-109',
      109,
      'Town Center',
      proof('unit', 83, 'Villager', clock(0, 2), 'issued-from', 'P2'),
    ),
    proven('building-12', 12, 'Barracks', { ...rangePlaced, reason: 'needs', rule: 'P5' }),
    proven(
      'building-87',
      87,
      'Archery Range',
      proof('unit', 4, 'Archer', clock(12), 'issued-from', 'P2'),
    ),
  ],
  provenTechnologies: [
    proven(
      'technology-222',
      222,
      'Man-at-Arms',
      proof('research', 716, 'Supplies', clock(14, 30), 'needs', 'P6'),
    ),
  ],
  builds: [
    { id: 'b1', buildingId: 70, buildingName: 'House', timeMs: clock(0, 15) },
    { id: 'b2', buildingId: 12, buildingName: 'Barracks', timeMs: clock(6) },
    { id: 'b3', buildingId: 87, buildingName: 'Archery Range', timeMs: clock(10, 5) },
  ],
  trainings: [
    { id: 't1', unitId: 83, unitName: 'Villager', amount: 3, timeMs: clock(0, 2) },
    { id: 't2', unitId: 4, unitName: 'Archer', amount: 3, timeMs: clock(12) },
  ],
  researches: [
    { id: 'r1', technologyId: 222, technologyName: 'Man-at-Arms', timeMs: clock(13, 10) },
    { id: 'r2', technologyId: 716, technologyName: 'Supplies', timeMs: clock(14, 30) },
  ],
  buildingsSeen: [
    { objectId: 2210, firstMs: clock(0, 2), lastMs: clock(18, 20) },
    { objectId: 3054, firstMs: clock(12), lastMs: clock(12) },
    { objectId: 3301, firstMs: clock(13, 10), lastMs: clock(14, 30) },
  ],
  unitsSeen: [
    { objectId: 2215, firstMs: clock(0, 4), lastMs: clock(20, 11) },
    { objectId: 2216, firstMs: clock(0, 6), lastMs: clock(22, 2) },
  ],
  stockTotals: checkpoints(29, 47_000, 3),
}

const secondProvenPlayer: ProvenParticipant = {
  ...provenBase,
  id: 'p2',
  alias: 'Hera',
  civId: 9,
  civName: 'Mayans',
  apm: 118.3,
  actions: 3010,
  villagersOrdered: 5,
  startingResources: { food: 200, wood: 200, gold: 100 },
  ageUps: [{ id: 'age-101', technologyId: 101, ageName: 'Feudal Age', timeMs: clock(8, 5) }],
  provenBuildings: [
    proven(
      'building-109',
      109,
      'Town Center',
      proof('unit', 83, 'Villager', clock(0, 5), 'issued-from', 'P2'),
    ),
  ],
  provenTechnologies: [],
  builds: [{ id: 'b1', buildingId: 70, buildingName: 'House', timeMs: clock(0, 16) }],
  trainings: [
    { id: 't1', unitId: 83, unitName: 'Villager', amount: 2, timeMs: clock(0, 5) },
    { id: 't2', unitId: 83, unitName: 'Villager', amount: 3, timeMs: clock(17, 45) },
  ],
  buildingsSeen: [{ objectId: 4100, firstMs: clock(0, 5), lastMs: clock(17, 45) }],
  unitsSeen: [],
  stockTotals: checkpoints(29, 47_000, 5),
  resignedAtMs: clock(23),
}

const provenArgs = (...participants: ProvenParticipant[]) => ({
  state: 'published' as const,
  proven: true,
  teams: participants.map((participant) => ({
    id: `team-${participant.id}`,
    participants: [participant],
  })),
  ...engineProps,
})

export const ProvenValues: Story = {
  name: 'Proven values — announced, proven, seen and stock totals (§11)',
  args: provenArgs(firstProvenPlayer, secondProvenPlayer),
}

export const ProvenAgeStates: Story = {
  name: 'Proven ages — announced, unannounced, proven with no click (§11.3)',
  args: provenArgs({
    ...provenBase,
    ageUps: [
      {
        id: 'age-101',
        technologyId: 101,
        ageName: 'Feudal Age',
        timeMs: clock(7, 40),
        reachedMs: clock(9, 50),
        proof: rangePlaced,
      },
      { id: 'age-102', technologyId: 102, ageName: 'Castle Age', timeMs: clock(18, 20) },
      {
        id: 'age-103',
        technologyId: 103,
        ageName: 'Imperial Age',
        timeMs: null,
        proof: proof('research', 63, 'Keep', clock(31, 2), 'needs-age', 'P1'),
      },
    ],
    villagersOrdered: 3,
    provenBuildings: [
      proven(
        'building-109',
        109,
        'Town Center',
        proof('unit', 83, 'Villager', clock(0, 5), 'issued-from', 'P2'),
      ),
      proven(
        'building-209',
        209,
        'University',
        proof('research', 63, 'Keep', clock(31, 2), 'issued-from', 'P7'),
      ),
    ],
    builds: [
      { id: 'b1', buildingId: 87, buildingName: 'Archery Range', timeMs: clock(10, 5) },
      { id: 'b2', buildingId: 209, buildingName: 'University', timeMs: clock(25) },
    ],
    trainings: [{ id: 't1', unitId: 83, unitName: 'Villager', amount: 3, timeMs: clock(0, 5) }],
    researches: [{ id: 'r1', technologyId: 63, technologyName: 'Keep', timeMs: clock(31, 2) }],
    // One building took the villager order and the two age up clicks, another the Keep order.
    buildingsSeen: [
      { objectId: 2210, firstMs: clock(0, 5), lastMs: clock(18, 20) },
      { objectId: 3054, firstMs: clock(31, 2), lastMs: clock(31, 2) },
    ],
  }),
}

export const ProvenNothingKnown: Story = {
  name: 'Proven values — nothing known, every section says so (§11.1)',
  args: provenArgs(
    {
      ...provenBase,
      villagersOrdered: 3,
      provenBuildings: [
        proven(
          'building-109',
          109,
          'Town Center',
          proof('research', 22, 'Loom', clock(0, 20), 'issued-from', 'P7'),
        ),
      ],
      ageUps: [{ id: 'age-101', technologyId: 101, ageName: 'Feudal Age', timeMs: clock(7, 40) }],
      builds: [{ id: 'b1', buildingId: 70, buildingName: 'House', timeMs: clock(0, 15) }],
      trainings: [{ id: 't1', unitId: 83, unitName: 'Villager', amount: 3, timeMs: clock(0, 42) }],
      researches: [{ id: 'r1', technologyId: 22, technologyName: 'Loom', timeMs: clock(0, 20) }],
      buildingsSeen: [{ objectId: 2210, firstMs: clock(0, 20), lastMs: clock(7, 40) }],
    },
    { ...provenBase, id: 'p2', alias: 'Hera', civId: 9, civName: 'Mayans' },
  ),
}

export const ProvenUnresolvedNames: Story = {
  name: 'Proven values — unnamed ids, another rule and a missing order (§11.4)',
  args: provenArgs({
    ...provenBase,
    provenBuildings: [
      proven(
        'building-9999',
        9999,
        null,
        proof('unit', 9998, null, clock(12), 'issued-from', 'P2'),
      ),
      proven('building-12', 12, 'Barracks', proof('unit', 74, 'Militia', clock(13), null, 'P9')),
      proven('building-103', 103, 'Blacksmith', {
        timeMs: clock(14),
        order: { kind: null, entityId: null, timeMs: clock(14) },
        reason: 'needs',
        rule: 'P5',
      }),
    ],
    provenTechnologies: [
      proven(
        'technology-9997',
        9997,
        null,
        proof('research', 716, 'Supplies', clock(14, 30), 'needs', 'P6'),
      ),
    ],
    ageUps: [{ id: 'age-101', technologyId: 101, ageName: 'Feudal Age', timeMs: clock(7) }],
    builds: [
      { id: 'b1', buildingId: 12, buildingName: 'Barracks', timeMs: clock(8) },
      { id: 'b2', buildingId: 103, buildingName: 'Blacksmith', timeMs: clock(9) },
      { id: 'b3', buildingId: 9999, buildingName: null, timeMs: clock(11) },
    ],
    trainings: [
      { id: 't1', unitId: 9998, unitName: null, amount: 1, timeMs: clock(12) },
      { id: 't2', unitId: 74, unitName: 'Militia', amount: 2, timeMs: clock(13) },
    ],
    researches: [
      { id: 'r1', technologyId: 9997, technologyName: null, timeMs: clock(13, 30) },
      { id: 'r2', technologyId: 716, technologyName: 'Supplies', timeMs: clock(14, 30) },
    ],
    buildingsSeen: [
      { objectId: 2210, firstMs: clock(7), lastMs: clock(7) },
      { objectId: 3054, firstMs: clock(12), lastMs: clock(12) },
      { objectId: 3301, firstMs: clock(13), lastMs: clock(14, 30) },
    ],
  }),
}

// The press is blurred, so that no focus ring is captured (§11.12).
function pressAndBlur(name: RegExp) {
  return async ({ canvasElement }: { canvasElement: HTMLElement }) => {
    const button = within(canvasElement).getByRole('button', { name })
    await userEvent.click(button)
    await expect(button).toHaveAttribute('aria-expanded', 'true')
    button.blur()
  }
}

export const ProvenUnitsOpen: Story = {
  name: 'Proven values — units seen, opened (§11.7)',
  args: provenArgs({
    ...provenBase,
    unitsSeen: Array.from({ length: 12 }, (_, index) => ({
      objectId: 2215 + index,
      firstMs: clock(index, 4),
      lastMs: index === 3 ? clock(index, 4) : clock(index + 9, 31),
      namedBy: index === 5 ? { alias: 'Hera', fromMs: clock(19, 8) } : undefined,
    })),
  }),
  play: pressAndBlur(/^Units/),
}

export const StockEveryCheckpoint: Story = {
  name: 'Stock totals — every checkpoint, one participant stopping early (§11.6)',
  args: provenArgs(
    { ...provenBase, stockTotals: checkpoints(40, 40_000, 3) },
    { ...provenBase, id: 'p2', alias: 'Hera', stockTotals: checkpoints(31, 40_000, 5) },
  ),
  play: pressAndBlur(/^All checkpoints/),
}

export const StockEightPlayers: Story = {
  name: 'Stock totals — four against four with long aliases (§11.6)',
  args: {
    ...provenArgs(),
    teams: [0, 1].map((team) => ({
      id: `team-${team}`,
      participants: [
        'TheLongestAliasEver',
        'Mbl.DauT_of_Belgrade',
        'GL.TheViperOfNorway',
        'aM_Hera_from_Toronto',
      ].map((alias, index) => ({
        ...provenBase,
        id: `p${team}-${index}`,
        alias: team === 0 ? alias : `${alias}_two`,
        stockTotals: checkpoints(29, 47_000, team * 4 + index + 1),
      })),
    })),
  },
}
