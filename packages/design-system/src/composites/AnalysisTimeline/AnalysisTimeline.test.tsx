import { readFileSync } from 'node:fs'
import path from 'node:path'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { AnalysisTeamGroupData } from './index'
import { AnalysisTimeline } from './index'
import * as stories from './AnalysisTimeline.stories'

// jsdom has no layout engine (vitest.config.ts): `getBoundingClientRect` always returns 0 here, so
// the touch-target assertions below cannot render a real box and measure it. Same precedent as
// `MatchDetailPanel.test.tsx` / `Menu.test.tsx` (T035d): derive the pixel height a `Button`'s
// `h-<n>` utility actually resolves to from `tokens/space.json`, the single source of truth,
// rather than a literal copied into the test.
const SPACE_TOKENS_PATH = path.resolve(__dirname, '../../../tokens/space.json')
const ROOT_FONT_SIZE_PX = 16 // jsdom's default <html> font-size, same as an un-overridden browser.

function spacingUnitPx(): number {
  const { unit } = JSON.parse(readFileSync(SPACE_TOKENS_PATH, 'utf8')) as { unit: string }
  const remMatch = /^([\d.]+)rem$/.exec(unit)
  if (!remMatch) throw new Error(`tokens/space.json "unit" is not a rem value: ${unit}`)
  return Number.parseFloat(remMatch[1]) * ROOT_FONT_SIZE_PX
}

/** Stands in for jsdom's missing layout engine: derives the height a rendered element's own
 * `h-<n>` utility actually resolves to, from the real spacing token, instead of hardcoding a pixel
 * count in the test. An element with no such class measures as 0, so a `Button` that stops setting
 * an explicit height at all fails loudly rather than reading as compliant. */
function mockButtonHeightLayout() {
  const unitPx = spacingUnitPx()
  return vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (
    this: Element,
  ) {
    const match = /\bh-(\d+)\b/.exec(this.className)
    const height = match ? Number.parseInt(match[1], 10) * unitPx : 0
    return {
      height,
      width: 0,
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      x: 0,
      y: 0,
      toJSON: () => {},
    } as DOMRect
  })
}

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
        ageUps: [{ id: 'a1', technologyId: 101, ageName: 'Feudal Age', timeMs: 401_000 }],
        builds: [{ id: 'b1', buildingId: 70, buildingName: 'House', timeMs: 15_000 }],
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
        ageUps: [],
        builds: [],
        trainings: [],
        researches: [],
        resignedAtMs: 1_680_000,
      },
    ],
  },
]

describe('AnalysisTimeline', () => {
  describe('loading (§5)', () => {
    it('shows the "Match analysis" heading and no participant content', () => {
      render(<AnalysisTimeline loading />)
      expect(screen.getByRole('heading', { name: 'Match analysis' })).toBeInTheDocument()
      expect(screen.queryByText('GL.TheViper')).not.toBeInTheDocument()
    })

    it('is the default rendering when no state is given yet', () => {
      render(<AnalysisTimeline />)
      expect(screen.getByRole('heading', { name: 'Match analysis' })).toBeInTheDocument()
    })
  })

  describe('error (§5)', () => {
    it('shows a danger callout distinct from every domain state, with a retry', () => {
      render(<AnalysisTimeline error onRetryLoad={vi.fn()} />)
      expect(
        screen.getByText("We could not load this match's analysis. Try again."),
      ).toBeInTheDocument()
      expect(screen.getByRole('alert')).toBeInTheDocument()
    })

    it('calls onRetryLoad when the retry action is activated', async () => {
      const onRetryLoad = vi.fn()
      const user = userEvent.setup()
      render(<AnalysisTimeline error onRetryLoad={onRetryLoad} />)

      await user.click(screen.getByRole('button', { name: 'Try again' }))

      expect(onRetryLoad).toHaveBeenCalledOnce()
    })
  })

  describe('queued / running (§3, §5)', () => {
    it('renders "Waiting to start…" for queued, with no action offered', () => {
      render(<AnalysisTimeline state="queued" />)
      expect(screen.getByRole('heading', { name: 'Match analysis' })).toBeInTheDocument()
      expect(screen.getByText('Waiting to start…')).toBeInTheDocument()
      expect(screen.queryByRole('button')).not.toBeInTheDocument()
    })

    it('renders "Analysing this match…" for running, with no action offered', () => {
      render(<AnalysisTimeline state="running" />)
      expect(screen.getByText('Analysing this match…')).toBeInTheDocument()
      expect(screen.queryByRole('button')).not.toBeInTheDocument()
    })
  })

  describe('published, not stale', () => {
    it('shows the heading, engine provenance, and no StaleRecomputeNotice', () => {
      render(
        <AnalysisTimeline
          state="published"
          teams={teams}
          engineName="aoe2rec-py"
          engineVersion="0.1.21"
          analysedAtLabel="23 Aug 2026"
        />,
      )
      expect(screen.getByRole('heading', { name: 'Match analysis' })).toBeInTheDocument()
      expect(
        screen.getByText('Analysed with aoe2rec-py 0.1.21 on 23 Aug 2026.'),
      ).toBeInTheDocument()
      expect(screen.queryByText('Newer analysis engine available')).not.toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Recompute' })).not.toBeInTheDocument()
    })

    it('renders one column per participant with alias and civilisation', () => {
      render(<AnalysisTimeline state="published" teams={teams} />)
      expect(screen.getByRole('heading', { name: 'GL.TheViper' })).toBeInTheDocument()
      expect(screen.getByText('Britons')).toBeInTheDocument()
      expect(screen.getByRole('heading', { name: 'Hera' })).toBeInTheDocument()
      expect(screen.getByText('Mayans')).toBeInTheDocument()
    })

    it('worded an age-up as ordered, never reached (FR-043c)', () => {
      render(<AnalysisTimeline state="published" teams={teams} />)
      const viperColumn = screen.getByRole('heading', { name: 'GL.TheViper' }).closest('article')!
      expect(
        within(viperColumn).getByText(
          (_, node) => node?.tagName === 'LI' && node.textContent === 'Feudal Age ordered — 6:41',
        ),
      ).toBeInTheDocument()
      expect(within(viperColumn).queryByText(/[Rr]eached/)).not.toBeInTheDocument()
    })

    it('shows a training amount as "N× Unit"', () => {
      render(<AnalysisTimeline state="published" teams={teams} />)
      const viperColumn = screen.getByRole('heading', { name: 'GL.TheViper' }).closest('article')!
      expect(within(viperColumn).getByText('3×')).toBeInTheDocument()
      expect(within(viperColumn).getByText('Villager')).toBeInTheDocument()
    })

    it('always shows the "Villagers ordered" label with its caveat, never "Villagers"', () => {
      render(<AnalysisTimeline state="published" teams={teams} />)
      const labels = screen.getAllByText('Villagers ordered')
      expect(labels.length).toBeGreaterThan(0)
      expect(
        screen.getAllByText('Training commands, net of cancelled orders — not a population count.')
          .length,
      ).toBe(labels.length)
      expect(screen.queryByText('Villagers trained')).not.toBeInTheDocument()
    })

    it('rounds actions per minute to the nearest whole number', () => {
      render(<AnalysisTimeline state="published" teams={teams} />)
      expect(screen.getByText('143')).toBeInTheDocument()
    })

    it('keeps every <dl> valid even though "Villagers ordered" composes StatValue with a secondaryLine (axe definition-list)', () => {
      // T559 (a11y-allowlist "analysis-timeline"/"definition-list"): the root cause lived in
      // `StatValue` itself, not here — this component only inherited it by composing `StatValue`
      // with `secondaryLine` for "Villagers ordered" (`VILLAGERS_ORDERED_CAVEAT`). Fixed once, in
      // `StatValue`; this is the permanent guard that this composition specifically stays clean.
      const { container } = render(<AnalysisTimeline state="published" teams={teams} />)
      const dls = container.querySelectorAll('dl')
      expect(dls.length).toBeGreaterThan(0)
      for (const dl of dls) {
        const directChildTags = Array.from(dl.children).map((el) => el.tagName)
        expect(directChildTags).toEqual(['DT', 'DD'])
      }
    })

    it('gives every event list, and every time and count inside it, a text-colour token (dark theme: no inherited ink)', () => {
      // Production, 2026-10-08, dark theme: only a resolved name carried `text-text-primary`; the
      // rest of each row ("ordered —", "—"), every `m:ss` time and every `3×` count inherited no
      // token and rendered dark on dark. jsdom has no theme, so the guard is structural: each
      // element's nearest `text-text-*` ancestor (itself included) must exist before the card.
      const inkOf = (el: Element): string | undefined => {
        for (
          let node: Element | null = el;
          node && node.tagName !== 'ARTICLE';
          node = node.parentElement
        ) {
          const ink = Array.from(node.classList).find((c) => /^text-text-/.test(c))
          if (ink) return ink
        }
        return undefined
      }
      render(<AnalysisTimeline state="published" teams={teams} />)
      for (const name of ['Age ups', 'Build order', 'Training order', 'Research']) {
        const list = screen.getByRole('list', { name })
        expect(list, `${name} list`).toHaveClass('text-text-primary')
        const numerics = list.querySelectorAll('.type-numeric')
        expect(numerics.length, `${name} numerics`).toBeGreaterThan(0)
        for (const numeric of numerics) {
          expect(inkOf(numeric), `${name}: ${numeric.textContent}`).toBe('text-text-primary')
        }
      }
    })

    it('shows a ResignedLine only for a participant who resigned', () => {
      render(<AnalysisTimeline state="published" teams={teams} />)
      expect(
        screen.getByText(
          (_, node) => node?.tagName === 'P' && node.textContent === 'Resigned at 28:00',
        ),
      ).toBeInTheDocument()
      expect(
        screen.queryAllByText(
          (_, node) => node?.tagName === 'P' && /^Resigned at/.test(node.textContent ?? ''),
        ),
      ).toHaveLength(1)
    })

    it('renders an unresolved technology, unit and building id distinctly from a resolved name', () => {
      render(
        <AnalysisTimeline
          state="published"
          teams={[
            {
              id: 'team-1',
              participants: [
                {
                  id: 'p1',
                  alias: 'DauT',
                  civId: 5,
                  civName: 'Britons',
                  apm: 100,
                  actions: 100,
                  villagersOrdered: 10,
                  ageUps: [{ id: 'a1', technologyId: 101, ageName: null, timeMs: 401_000 }],
                  builds: [{ id: 'b1', buildingId: 9999, buildingName: null, timeMs: 1_000 }],
                  trainings: [{ id: 't1', unitId: 9998, unitName: null, amount: 1, timeMs: 1_000 }],
                  researches: [
                    { id: 'r1', technologyId: 9997, technologyName: null, timeMs: 1_000 },
                  ],
                  resignedAtMs: null,
                },
              ],
            },
          ]}
        />,
      )
      const unresolvedAge = screen.getByText('Technology ID 101')
      const unresolvedBuilding = screen.getByText('Building ID 9999')
      const unresolvedUnit = screen.getByText('Unit ID 9998')
      const unresolvedResearch = screen.getByText('Technology ID 9997')
      // T531 (research D7): `text-secondary` now comes from `type-identifier`'s own contract
      // rather than a separately written class.
      expect(unresolvedAge).toHaveClass('type-identifier')
      expect(unresolvedBuilding).toHaveClass('type-identifier')
      expect(unresolvedUnit).toHaveClass('type-identifier')
      expect(unresolvedResearch).toHaveClass('type-identifier')
    })
  })

  describe('published, stale (§3.4, FR-041)', () => {
    it('keeps the participant content unchanged and offers Recompute beside it, never a Callout', () => {
      render(<AnalysisTimeline state="published" stale teams={teams} />)
      expect(screen.getByText('Newer analysis engine available')).toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'Recompute' })).toBeInTheDocument()
      expect(screen.getByRole('heading', { name: 'GL.TheViper' })).toBeInTheDocument()
      expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    })

    it('fires onRequestAnalysis when Recompute is activated', async () => {
      const onRequestAnalysis = vi.fn()
      const user = userEvent.setup()
      render(
        <AnalysisTimeline
          state="published"
          stale
          teams={teams}
          onRequestAnalysis={onRequestAnalysis}
        />,
      )

      await user.click(screen.getByRole('button', { name: 'Recompute' }))

      expect(onRequestAnalysis).toHaveBeenCalledOnce()
    })
  })

  describe('failed (§3.5, FR-036)', () => {
    it('shows a danger notice with the error class, and no retry button', () => {
      render(<AnalysisTimeline state="failed" errorClass="MalformedArchiveError" />)
      expect(screen.getByText('This match could not be analysed')).toBeInTheDocument()
      expect(screen.getByText('The recorded game could not be parsed.')).toBeInTheDocument()
      expect(screen.getByText('Error: MalformedArchiveError')).toBeInTheDocument()
      expect(screen.getByRole('alert')).toBeInTheDocument()
      expect(screen.queryByRole('button')).not.toBeInTheDocument()
    })
  })

  describe('failed with AttemptsExhausted (§3.5, T706b)', () => {
    it('says the analysis was interrupted and claims no parse', () => {
      render(<AnalysisTimeline state="failed" errorClass="AttemptsExhausted" />)
      expect(screen.getByText('This match could not be analysed')).toBeInTheDocument()
      expect(
        screen.getByText('The analysis was interrupted and is not retried.'),
      ).toBeInTheDocument()
      expect(screen.queryByText(/could not be parsed/)).not.toBeInTheDocument()
      expect(screen.getByText('Error: AttemptsExhausted')).toBeInTheDocument()
      expect(screen.getByRole('alert')).toBeInTheDocument()
      expect(screen.queryByRole('button')).not.toBeInTheDocument()
    })

    it('keeps the parse sentence for any other class, and for none', () => {
      const { rerender } = render(<AnalysisTimeline state="failed" errorClass="EngineParseError" />)
      expect(screen.getByText('The recorded game could not be parsed.')).toBeInTheDocument()
      expect(screen.queryByText(/interrupted/)).not.toBeInTheDocument()

      rerender(<AnalysisTimeline state="failed" />)
      expect(screen.getByText('The recorded game could not be parsed.')).toBeInTheDocument()
    })
  })

  describe('unavailable (§3.5, FR-034)', () => {
    it('shows a danger notice with no retry button, distinct wording from failed', () => {
      render(<AnalysisTimeline state="unavailable" />)
      expect(screen.getByText('Analysis is not available for this match')).toBeInTheDocument()
      expect(screen.getByRole('alert')).toBeInTheDocument()
      expect(screen.queryByRole('button')).not.toBeInTheDocument()
      expect(screen.queryByText('This match could not be analysed')).not.toBeInTheDocument()
    })
  })

  describe('refused (§3.5)', () => {
    // `Callout`'s own tone-to-role mapping (`shared-primitives.md`, asserted in
    // `Callout.test.tsx`) is `role="status"` for `warning` and `role="alert"` for `danger` only —
    // the same mapping every other spec in this directory cites. `refused` uses `warning`.
    it('is the only failure shape with a retry action, in a warning tone', () => {
      render(<AnalysisTimeline state="refused" />)
      expect(screen.getByText('Analysis is temporarily unavailable')).toBeInTheDocument()
      expect(screen.getByRole('status')).toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'Try requesting analysis' })).toBeInTheDocument()
    })

    it('fires onRequestAnalysis when the retry action is activated', async () => {
      const onRequestAnalysis = vi.fn()
      const user = userEvent.setup()
      render(<AnalysisTimeline state="refused" onRequestAnalysis={onRequestAnalysis} />)

      await user.click(screen.getByRole('button', { name: 'Try requesting analysis' }))

      expect(onRequestAnalysis).toHaveBeenCalledOnce()
    })
  })

  // shared-primitives.md's Button rule: any button reachable on a touch viewport clears the 44px
  // floor. Measured, not matched against a class name (T035d) — see `mockButtonHeightLayout` above.
  describe('touch target floor (shared-primitives.md Button rule)', () => {
    it("the stale-notice 'Recompute' rendered box clears the 44px touch floor", () => {
      const getBoundingClientRect = mockButtonHeightLayout()
      try {
        render(<AnalysisTimeline state="published" stale teams={teams} />)
        const button = screen.getByRole('button', { name: 'Recompute' })
        expect(button.getBoundingClientRect().height).toBeGreaterThanOrEqual(44)
      } finally {
        getBoundingClientRect.mockRestore()
      }
    })

    it("the refused-state 'Try requesting analysis' rendered box clears the 44px touch floor", () => {
      const getBoundingClientRect = mockButtonHeightLayout()
      try {
        render(<AnalysisTimeline state="refused" />)
        const button = screen.getByRole('button', { name: 'Try requesting analysis' })
        expect(button.getBoundingClientRect().height).toBeGreaterThanOrEqual(44)
      } finally {
        getBoundingClientRect.mockRestore()
      }
    })
  })
})

// §11 (008 US7): engine 1's proven values.
type Participant = AnalysisTeamGroupData['participants'][number]
type Proof = NonNullable<Participant['ageUps'][number]['proof']>

const bare: Participant = {
  id: 'p1',
  alias: 'DauT',
  civId: 5,
  civName: 'Britons',
  apm: 100,
  actions: 1000,
  villagersOrdered: 40,
  ageUps: [],
  builds: [],
  trainings: [],
  researches: [],
}

const archerProof = (reason: Proof['reason'], rule: string): Proof => ({
  timeMs: 720_000,
  order: { kind: 'unit', entityId: 4, name: 'Archer', timeMs: 720_000 },
  reason,
  rule,
})

function renderProven(...participants: Partial<Participant>[]) {
  return render(
    <AnalysisTimeline
      state="published"
      proven
      teams={[
        {
          id: 'team-1',
          participants: participants.map((given, index) => ({
            ...bare,
            id: `p${index + 1}`,
            ...given,
          })),
        },
      ]}
    />,
  )
}

/** The text of every `<li>` and `<p>` and proof line, whitespace collapsed. */
const text = (element: Element) => element.textContent?.replace(/\s+/g, ' ').trim() ?? ''

const listItems = (name: string) =>
  within(screen.getByRole('list', { name })).getAllByRole('listitem').map(text)

const points = (...minutes: number[]) =>
  minutes.map((minute) => ({ timeMs: minute * 60_000, total: minute * 1000 }))

/** The clocks of the stock table's rows, in order. */
const rowClocks = () =>
  within(screen.getByRole('table'))
    .queryAllByRole('rowheader')
    .map((header) => header.textContent)

describe('AnalysisTimeline, the proven values (§11)', () => {
  it('words a placement and a research as such in every document (§11.5), with no note', () => {
    render(<AnalysisTimeline state="published" teams={teams} />)
    expect(listItems('Build order')).toEqual(['House placed — 0:15'])
    expect(listItems('Research')).toEqual(['Loom ordered — 0:20'])
    expect(screen.queryByText(/Each line is/)).not.toBeInTheDocument()
  })

  it('renders nothing of §11 without `proven`, the new data included (§11.1)', () => {
    render(
      <AnalysisTimeline
        state="published"
        teams={[
          {
            id: 't',
            participants: [
              {
                ...bare,
                ageUps: [
                  {
                    id: 'a',
                    technologyId: 101,
                    ageName: 'Feudal Age',
                    timeMs: 401_000,
                    reachedMs: 530_000,
                    proof: archerProof('needs-age', 'P1'),
                  },
                ],
                stockTotals: points(5),
                startingResources: { food: 200 },
              },
            ],
          },
        ]}
      />,
    )
    expect(listItems('Age ups')).toEqual(['Feudal Age ordered — 6:41'])
    expect(document.body.textContent).not.toMatch(
      /Unknown|unknown|Reached|There by|Proof|certainly|Unspent|Starting resources|seen|Every value/,
    )
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('states the provenance note and each list note, tied to its list', () => {
    renderProven({
      builds: [{ id: 'b', buildingId: 70, buildingName: 'House', timeMs: 15_000 }],
      researches: [{ id: 'r', technologyId: 22, technologyName: 'Loom', timeMs: 20_000 }],
    })
    expect(
      screen.getByText(
        'Every value below is read from the recording, counted in it, or proven by an order in it. None is an estimate.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Build order' })).toHaveAccessibleDescription(
      'Each line is a placement. It does not say that the building was ever there. “Buildings certainly there” lists the types an order proves.',
    )
    expect(screen.getByRole('list', { name: 'Research' })).toHaveAccessibleDescription(
      'Each line is an order. It does not say that the technology arrived. “Technologies certainly there” lists the ones an order proves.',
    )
  })

  it('says "unknown" or what the recording lacks for every absent value (§11 rule 3)', () => {
    renderProven({})
    for (const sentence of [
      'Unknown. No order in this recording proves a building.',
      'Unknown. No order in this recording proves a technology.',
      'This player gave no unit or research order from a building in this recording.',
      'No command that can be read lists a unit of this player.',
      'Unknown. This recording has no readable resource checkpoint.',
      'Starting resources: unknown',
      'At least one of each was there by the time shown, maybe earlier. Later is unknown.',
      'Each was there by the time shown, maybe earlier.',
      'The first and last unit or research order given from each building. Not when it appeared or was lost.',
      'The first and last command that lists each one, among the commands that can be read. Not when it appeared or died. Its type is unknown, and some may be buildings.',
    ]) {
      expect(screen.getByText(sentence)).toBeInTheDocument()
    }
    expect(screen.getByRole('heading', { name: 'Unspent resources' })).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.queryByRole('list')).not.toBeInTheDocument()
  })

  it('reads each missing resource figure on its own (§11.8)', () => {
    renderProven({ startingResources: { food: 200, stone: 0, gold: 1500 } })
    expect(screen.getByText(/^Starting resources:/, { selector: 'p' })).toHaveTextContent(
      'Starting resources: 200 food, unknown wood, 0 stone, 1,500 gold',
    )
  })

  describe('the order lists with no row (§11.2)', () => {
    const empty = [
      ['Age ups', 'This player ordered no age up in this recording.'],
      ['Build order', 'This player placed no building in this recording, walls not counted.'],
      ['Training order', 'No unit order by this player could be read in this recording.'],
      ['Research', 'This player ordered no technology in this recording, age ups aside.'],
    ] as const

    it.each(empty)('keeps "%s" with its sentence on a proven document', (label, sentence) => {
      renderProven({})
      const paragraph = screen.getByText(sentence)
      expect(paragraph.previousElementSibling).toHaveTextContent(label)
      expect(screen.queryByRole('list', { name: label })).not.toBeInTheDocument()
      expect(screen.queryByText(/Each line is/)).not.toBeInTheDocument()
    })

    it.each(empty)('omits "%s" from a document without `proven`', (label, sentence) => {
      render(<AnalysisTimeline state="published" teams={[{ id: 't', participants: [bare] }]} />)
      expect(screen.queryByText(label)).not.toBeInTheDocument()
      expect(screen.queryByText(sentence)).not.toBeInTheDocument()
    })
  })

  it('sizes an unnamed id in a proof line with the line, and in a row as before', () => {
    const proof: Proof = {
      ...archerProof('needs', 'P5'),
      order: { kind: 'unit', entityId: 9, name: null, timeMs: 720_000 },
    }
    renderProven({
      provenBuildings: [{ id: 'b', entityId: 8, name: null, timeMs: 720_000, proof }],
    })
    expect(screen.getByText('Unit ID 9')).not.toHaveClass('text-sm')
    expect(screen.getByText('Building ID 8')).toHaveClass('text-sm')
  })

  describe('ages (§11.3)', () => {
    const age = (given: Partial<Participant['ageUps'][number]>) => ({
      ageUps: [{ id: 'a', technologyId: 101, ageName: 'Feudal Age', timeMs: 401_000, ...given }],
    })

    it('gives the click, the announcement and the proof, in that order', () => {
      renderProven(age({ reachedMs: 530_000, proof: archerProof('needs-age', 'P1') }))
      expect(listItems('Age ups')).toEqual([
        'Feudal Age ordered — 6:41Reached — 8:50, announced by the gameThere by 12:00 at the latestProof: Archer ordered at 12:00, which needs this age.',
      ])
    })

    it('says that a click has no announced arrival', () => {
      renderProven(age({}))
      expect(listItems('Age ups')).toEqual([
        'Feudal Age ordered — 6:41No arrival could be read in this recording',
      ])
    })

    it('shows the name alone for a proof with no click, and no unannounced line', () => {
      renderProven(age({ timeMs: null, proof: archerProof('needs-age', 'P1') }))
      expect(listItems('Age ups')).toEqual([
        'Feudal AgeThere by 12:00 at the latestProof: Archer ordered at 12:00, which needs this age.',
      ])
    })

    it('words an unresolved age the same way', () => {
      renderProven(age({ ageName: null }))
      expect(listItems('Age ups')[0]).toMatch(/^Technology ID 101 ordered — 6:41/)
    })
  })

  describe('the proof line, for each rule (SC-019)', () => {
    const building = (proof: Proof) => ({
      provenBuildings: [
        { id: 'b', entityId: 87, name: 'Archery Range', timeMs: proof.timeMs, proof },
      ],
    })
    const technology = (proof: Proof) => ({
      provenTechnologies: [
        { id: 't', entityId: 222, name: 'Man-at-Arms', timeMs: proof.timeMs, proof },
      ],
    })

    it.each([
      ['P1', 'needs-age', ', which needs this age'],
      ['P2', 'issued-from', ', from this building'],
      ['P7', 'issued-from', ', from this building'],
      ['P5', 'needs', ', which needs this building'],
    ] as const)('%s under a building', (rule, reason, why) => {
      renderProven(building(archerProof(reason, rule)))
      expect(listItems('Buildings certainly there')).toEqual([
        `Archery Range — there by 12:00 at the latestProof: Archer ordered at 12:00${why}.`,
      ])
    })

    it('P6 under a technology', () => {
      renderProven(technology(archerProof('needs', 'P6')))
      expect(listItems('Technologies certainly there')).toEqual([
        'Man-at-Arms — there by 12:00 at the latestProof: Archer ordered at 12:00, which needs this technology.',
      ])
    })

    it('names a placement as placed and a research as ordered', () => {
      const order = (kind: 'placement' | 'research', name: string): Proof => ({
        ...archerProof('needs', 'P5'),
        order: { kind, entityId: 1, name, timeMs: 570_000 },
      })
      renderProven(building(order('placement', 'Archery Range')), {
        ...technology(order('research', 'Supplies')),
      })
      expect(document.body.textContent).toContain('Proof: Archery Range placed at 9:30, which')
      expect(document.body.textContent).toContain('Proof: Supplies ordered at 9:30, which')
    })

    it('shows the id of any other rule in the machine role', () => {
      renderProven(building(archerProof(null, 'P9')))
      expect(listItems('Buildings certainly there')[0]).toMatch(
        /Proof: Archer ordered at 12:00 \(rule P9\)\.$/,
      )
      expect(screen.getByText('P9')).toHaveClass('type-machine')
    })

    it.each([
      ['no kind', { kind: null, entityId: 4, timeMs: 720_000 }],
      ['no entity', { kind: 'unit' as const, entityId: null, timeMs: 720_000 }],
    ])('falls back to the clock and the rule with %s', (_label, order) => {
      renderProven(building({ ...archerProof('issued-from', 'P2'), order }))
      expect(listItems('Buildings certainly there')[0]).toMatch(
        /Proof: an order at 12:00 \(rule P2\)\.$/,
      )
    })

    it.each([
      ['unit', 'Unit ID 9'],
      ['research', 'Technology ID 9'],
      ['placement', 'Building ID 9'],
    ] as const)('reads an unnamed %s order as an identifier inside the sentence', (kind, shown) => {
      renderProven(
        building({
          ...archerProof('needs', 'P5'),
          order: { kind, entityId: 9, name: null, timeMs: 720_000 },
        }),
      )
      expect(screen.getByText(shown)).toHaveClass('type-identifier')
    })
  })

  describe('seen objects (§11.7)', () => {
    it('words two clocks, one clock and a later naming, always as "Object ID"', () => {
      renderProven({
        buildingsSeen: [
          { objectId: 2210, firstMs: 2000, lastMs: 90_000 },
          { objectId: 2211, firstMs: 61_000, lastMs: 61_000 },
        ],
      })
      expect(listItems('Producing buildings seen')).toEqual([
        'Object ID 2210 — first 0:02, last 1:30',
        'Object ID 2211 — once, at 1:01',
      ])
    })

    it('keeps the units out of the DOM until the button opens them, and closes them again', async () => {
      const user = userEvent.setup()
      renderProven({
        unitsSeen: [
          { objectId: 7, firstMs: 1000, lastMs: 2000, namedBy: { alias: 'Hera', fromMs: 3000 } },
          { objectId: 8, firstMs: 4000, lastMs: 4000 },
        ],
      })
      const button = screen.getByRole('button', { name: 'Units (2)' })
      expect(button).toHaveAttribute('aria-expanded', 'false')
      expect(button).toHaveAccessibleDescription('DauT')
      expect(button).toHaveTextContent('▾')
      const controlled = document.getElementById(button.getAttribute('aria-controls') ?? '')
      expect(controlled).toBeEmptyDOMElement()

      await user.click(button)

      expect(button).toHaveAttribute('aria-expanded', 'true')
      expect(button).toHaveTextContent('▴')
      expect(button).toHaveFocus()
      expect(listItems('Units seen')).toEqual([
        "Object ID 7 — first 0:01, last 0:02Named by Hera's commands from 0:03.",
        'Object ID 8 — once, at 0:04',
      ])

      await user.keyboard('{Enter}')

      expect(button).toHaveAttribute('aria-expanded', 'false')
      expect(screen.queryByText(/Object ID/)).not.toBeInTheDocument()
    })
  })

  describe('the stock table (§11.6)', () => {
    it('shows the latest checkpoint at or before each five-minute mark, then the last', () => {
      renderProven({ stockTotals: points(1, 4, 5, 6, 9, 11, 16, 17) })
      // 5:00 is its own mark; 9:00 serves 10:00; 11:00 serves 15:00; 17:00 is the last.
      expect(rowClocks()).toEqual(['5:00', '9:00', '11:00', '17:00'])
    })

    it('adds no row for a mark with no new checkpoint', () => {
      renderProven({ stockTotals: points(4, 21, 22) })
      // 10:00, 15:00 and 20:00 all find 4:00 again.
      expect(rowClocks()).toEqual(['4:00', '22:00'])
    })

    it('shows the last clock once when it falls on a mark', () => {
      renderProven({ stockTotals: points(3, 5, 8, 10) })
      expect(rowClocks()).toEqual(['5:00', '10:00'])
    })

    it('takes the clocks of all participants, and reads "Unknown" where one has none', () => {
      renderProven(
        { alias: 'DauT', stockTotals: points(5, 10) },
        { alias: 'Hera', stockTotals: points(4, 9) },
      )
      expect(rowClocks()).toEqual(['5:00', '10:00'])
      expect(
        within(screen.getByRole('table'))
          .getAllByRole('row')
          .slice(1, 3)
          .map((row) => within(row).getAllByRole('cell').map(text)),
      ).toEqual([
        ['5,000', 'Unknown'],
        ['10,000', 'Unknown'],
      ])
      expect(screen.getAllByRole('columnheader').map(text)).toEqual(['Time', 'DauT', 'Hera'])
      expect(screen.getByRole('table')).toHaveTextContent('After 10:00 the totals are unknown.')
    })

    // jsdom has no layout: the fit itself is `tests/visual/analysis-timeline-layout.spec.ts`'s.
    it.each([
      [2, true],
      [3, false],
    ])('lets aliases break anywhere with %i players: %s', (count, fits) => {
      renderProven(...Array.from({ length: count }, () => ({ stockTotals: points(5) })))
      const header = screen.getAllByRole('columnheader')[1]!
      expect(header.querySelector('.wrap-anywhere') !== null).toBe(fits)
    })

    it('has no button, and says so, when every checkpoint already shows', () => {
      renderProven({ stockTotals: points(5, 10) })
      expect(screen.queryByRole('button', { name: /checkpoints/ })).not.toBeInTheDocument()
      expect(screen.getByText(/Every checkpoint of the recording\.$/)).toBeInTheDocument()
    })

    it('opens several hundred checkpoints from the rows of §11.6', async () => {
      const user = userEvent.setup()
      // 400 checkpoints, one every 8 seconds, ending at 53:20.
      renderProven({
        stockTotals: Array.from({ length: 400 }, (_, index) => ({
          timeMs: (index + 1) * 8000,
          total: index,
        })),
      })
      expect(rowClocks()).toEqual([
        '4:56',
        '10:00',
        '14:56',
        '20:00',
        '24:56',
        '30:00',
        '34:56',
        '40:00',
        '44:56',
        '50:00',
        '53:20',
      ])
      expect(screen.getByText(/One row for each five minutes/)).toBeInTheDocument()
      const button = screen.getByRole('button', { name: 'All checkpoints (400)' })
      expect(button).toHaveAttribute('aria-expanded', 'false')
      expect(document.getElementById(button.getAttribute('aria-controls') ?? '')).toContainElement(
        screen.getByRole('table'),
      )

      await user.click(button)

      expect(button).toHaveAttribute('aria-expanded', 'true')
      expect(rowClocks()).toHaveLength(400)
      expect(screen.getByText(/Every checkpoint of the recording\.$/)).toBeInTheDocument()

      await user.click(button)

      expect(rowClocks()).toHaveLength(11)
    })
  })

  // §11.4 "The order's name and time are those of its own row in the lists below".
  it.each([
    ['ProvenValues', stories.ProvenValues],
    ['ProvenAgeStates', stories.ProvenAgeStates],
    ['ProvenNothingKnown', stories.ProvenNothingKnown],
    ['ProvenUnresolvedNames', stories.ProvenUnresolvedNames],
    ['ProvenUnitsOpen', stories.ProvenUnitsOpen],
    ['StockEveryCheckpoint', stories.StockEveryCheckpoint],
    ['StockEightPlayers', stories.StockEightPlayers],
  ])('quotes in a proof only orders its lists hold: %s', (_name, story) => {
    const missing = (story.args!.teams ?? [])
      .flatMap((team) => team.participants)
      .flatMap((participant) => {
        const rows = {
          unit: participant.trainings.map((row) => [row.unitId, row.unitName, row.timeMs]),
          research: [
            ...participant.researches.map((row) => [
              row.technologyId,
              row.technologyName,
              row.timeMs,
            ]),
            ...participant.ageUps.map((row) => [row.technologyId, row.ageName, row.timeMs]),
          ],
          placement: participant.builds.map((row) => [
            row.buildingId,
            row.buildingName,
            row.timeMs,
          ]),
        }
        return [
          ...participant.ageUps.map((row) => row.proof),
          ...(participant.provenBuildings ?? []).map((row) => row.proof),
          ...(participant.provenTechnologies ?? []).map((row) => row.proof),
        ].flatMap((proof) => {
          const order = proof?.order
          if (!order?.kind) return []
          const held = rows[order.kind].some(
            ([id, name, timeMs]) =>
              id === order.entityId && name === order.name && timeMs === order.timeMs,
          )
          return held ? [] : [`${order.kind} ${order.name ?? order.entityId} at ${order.timeMs}`]
        })
      })
    expect(missing).toEqual([])
  })

  // A story's data is one recording's, so its figures and lists cannot deny each other. No story
  // needs an exemption: the missing things these show (a proof with no order, an age with no click,
  // an unnamed id, an empty list) break none of these rules.
  it.each([
    ['ProvenValues', stories.ProvenValues],
    ['ProvenAgeStates', stories.ProvenAgeStates],
    ['ProvenNothingKnown', stories.ProvenNothingKnown],
    ['ProvenUnresolvedNames', stories.ProvenUnresolvedNames],
    ['ProvenUnitsOpen', stories.ProvenUnitsOpen],
    ['StockEveryCheckpoint', stories.StockEveryCheckpoint],
    ['StockEightPlayers', stories.StockEightPlayers],
  ])('holds story data that does not contradict itself: %s', (_name, story) => {
    const VILLAGER = 83
    // The building each ordered unit or technology of these stories comes from. 9997 to 9999 are
    // the unnamed ids.
    const PRODUCED_AT: Record<number, number> = {
      4: 87, // Archer, Archery Range
      22: 109, // Loom, Town Center
      63: 209, // Keep, University
      74: 12, // Militia, Barracks
      83: 109, // Villager, Town Center
      222: 12, // Man-at-Arms, Barracks
      716: 12, // Supplies, Barracks
      9997: 12,
      9998: 9999,
    }
    const TOWN_CENTER = 109
    const broken = (story.args!.teams ?? [])
      .flatMap((team) => team.participants)
      .flatMap((player) => {
        const found: string[] = []
        const say = (what: string) => found.push(`${String(player.alias)}: ${what}`)
        const ageClicks = player.ageUps.flatMap((row) => (row.timeMs === null ? [] : [row.timeMs]))
        // The orders a building takes.
        const orders = [
          ...player.trainings.map((row) => row.timeMs),
          ...player.researches.map((row) => row.timeMs),
          ...ageClicks,
        ]
        const seen = player.buildingsSeen ?? []
        const provenBuildings = player.provenBuildings ?? []
        const provenTechnologies = player.provenTechnologies ?? []

        const villagers = player.trainings
          .filter((row) => row.unitId === VILLAGER)
          .reduce((sum, row) => sum + row.amount, 0)
        if (player.villagersOrdered !== villagers) {
          say(`${player.villagersOrdered} villagers ordered, ${villagers} in the training rows`)
        }
        if (orders.length > 0 && seen.length === 0) say('orders, and no producing building seen')
        if (orders.length === 0 && seen.length > 0) say('a producing building seen, and no order')
        for (const building of seen) {
          for (const clock of [building.firstMs, building.lastMs]) {
            if (!orders.includes(clock)) say(`object ${building.objectId} at ${clock}, no order`)
          }
        }
        for (const row of provenBuildings) {
          const placed = player.builds.some(
            (build) => build.buildingId === row.entityId && build.timeMs <= row.timeMs,
          )
          if (row.entityId !== TOWN_CENTER && !placed) say(`building ${row.entityId} never placed`)
        }
        for (const row of provenTechnologies) {
          const ordered = player.researches.some(
            (research) => research.technologyId === row.entityId && research.timeMs < row.timeMs,
          )
          if (!ordered) say(`technology ${row.entityId} never ordered`)
        }
        // An order proves the building it was given from (FR-048, P2 and P7).
        for (const [id, clock] of [
          ...player.trainings.map((row) => [row.unitId, row.timeMs] as const),
          ...player.researches.map((row) => [row.technologyId, row.timeMs] as const),
        ]) {
          const producer = PRODUCED_AT[id]
          const held = provenBuildings.some(
            (row) => row.entityId === producer && row.timeMs <= clock && row.proof,
          )
          if (!held) say(`order ${id} at ${clock}, building ${producer} not proven by then`)
        }
        const rows = orders.length + player.builds.length
        if (player.actions < rows) say(`${player.actions} actions under ${rows} rows`)
        const clocks = [
          ...orders,
          ...player.builds.map((row) => row.timeMs),
          ...player.ageUps.flatMap((row) => (row.reachedMs == null ? [] : [row.reachedMs])),
          ...[...player.ageUps.flatMap((row) => row.proof ?? [])].map((proof) => proof.timeMs),
          ...provenBuildings.map((row) => row.timeMs),
          ...provenTechnologies.map((row) => row.timeMs),
          ...seen.flatMap((row) => [row.firstMs, row.lastMs]),
          ...(player.unitsSeen ?? []).flatMap((row) => [
            row.firstMs,
            row.lastMs,
            ...(row.namedBy ? [row.namedBy.fromMs] : []),
          ]),
          ...(player.stockTotals ?? []).map((row) => row.timeMs),
        ]
        for (const clock of clocks) {
          if (clock < 0 || clock > (player.resignedAtMs ?? Infinity)) say(`a clock at ${clock}`)
        }
        return found
      })
    expect(broken).toEqual([])
  })

  // §11.12: `ProvenNothingKnown` holds every "Unknown" and empty sentence in one frame.
  it('shows every unknown and empty sentence in ProvenNothingKnown, and no table', () => {
    const { container } = render(<AnalysisTimeline {...stories.ProvenNothingKnown.args} />)
    for (const sentence of [
      'Unknown. This recording has no readable resource checkpoint.',
      'Starting resources: unknown',
      'No arrival could be read in this recording',
      'Unknown. No order in this recording proves a building.',
      'Unknown. No order in this recording proves a technology.',
      'This player gave no unit or research order from a building in this recording.',
      'No command that can be read lists a unit of this player.',
      'This player ordered no age up in this recording.',
      'This player placed no building in this recording, walls not counted.',
      'No unit order by this player could be read in this recording.',
      'This player ordered no technology in this recording, age ups aside.',
    ]) {
      expect(container).toHaveTextContent(sentence)
    }
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  describe('over every §11 story', () => {
    const provenStories = [
      stories.ProvenValues,
      stories.ProvenAgeStates,
      stories.ProvenNothingKnown,
      stories.ProvenUnresolvedNames,
      stories.ProvenUnitsOpen,
      stories.StockEveryCheckpoint,
      stories.StockEightPlayers,
    ]

    it.each(provenStories.map((story) => [story.name, story] as const))(
      'uses none of the refused words and marks no certainty: %s',
      async (_name, story) => {
        const user = userEvent.setup()
        const { container } = render(<AnalysisTimeline {...story.args} />)
        for (const button of screen.queryAllByRole('button', { expanded: false })) {
          await user.click(button)
        }
        const shown = (container.textContent ?? '').replaceAll(
          'Not when it appeared or was lost.',
          '',
        )
        expect(shown).not.toMatch(
          /built at|finished|completed|not reached|estimated|\bidle\b|\bspent\b|\blost\b/i,
        )
        expect(shown.match(/Reached/g)?.length ?? 0).toBe(
          shown.match(/Reached — \d+:\d\d, announced by the game/g)?.length ?? 0,
        )
        // No semantic colour and no badge marks a proven, placed or unknown value (§11.2).
        expect(container.innerHTML).not.toMatch(/(text|bg|border)-(success|warning|danger|info)\b/)
        expect(container.querySelector('svg')).toBeNull()
      },
    )
  })
})
