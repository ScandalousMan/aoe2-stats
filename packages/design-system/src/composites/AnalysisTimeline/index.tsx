import type { ReactNode } from 'react'
import { Children, useId, useState } from 'react'
import { cx } from '../../lib/cx'
import { useBreakpoint } from '../../lib/useMediaQuery'
import { Badge } from '../../primitives/Badge'
import { Button } from '../../primitives/Button'
import type { CalloutTone } from '../../primitives/Callout'
import { Callout } from '../../primitives/Callout'
import { UnresolvedIdentifier } from '../MatchDetailPanel'
import { Skeleton } from '../../primitives/Skeleton'
import { StatValue } from '../../primitives/StatValue'
import type { TableColumn } from '../../primitives/Table'
import { Table } from '../../primitives/Table'

// packages/design-system/specs/analysis-timeline.md

export type AnalysisState =
  'queued' | 'running' | 'published' | 'failed' | 'unavailable' | 'refused'

export interface AgeUpEventData {
  /** React list key. */
  id: string
  /** `age_up_commands`'s key — 101/102/103. Kept even when `ageName` resolves it, so an unresolved
   * lookup can still render `UnresolvedIdentifier` (§3.1). */
  technologyId: number
  /** Resolved via reference data at the presentation boundary (Feudal/Castle/Imperial Age) — `null`
   * or absent renders `UnresolvedIdentifier` instead of a guess (§3.1, §3.2). */
  ageName?: ReactNode | null
  /** `age_up_commands`'s value — the research *command* time, in `world_time_ms`. `null` for an
   * age with an announcement or a proof and no command (§11.3). */
  timeMs: number | null
  /** The clock of the game's own announcement (§11.3). Read only while `proven`. */
  reachedMs?: number
  /** Read only while `proven` (§11.3, §11.4). */
  proof?: ProofData
}

export type ProofOrderKind = 'unit' | 'research' | 'placement'

export type ProofReason = 'needs-age' | 'issued-from' | 'needs'

/** Why something was certainly there: the earliest order that proves it (§11.4, SC-019). */
export interface ProofData {
  /** The clock by which the thing was there at the latest. */
  timeMs: number
  order: {
    /** `null`, or a `null` `entityId`, is the malformed instance §11.4's fallback words. */
    kind: ProofOrderKind | null
    entityId: number | null
    name?: ReactNode | null
    timeMs: number
  }
  /** `null` for a rule this component has no words for: the rule id is shown instead. */
  reason: ProofReason | null
  rule: string
}

/** A building or technology certainly there (§11.4). */
export interface ProvenEntityData {
  id: string
  entityId: number
  name?: ReactNode | null
  timeMs: number
  proof: ProofData
}

/** One game checkpoint's total of the four stocks (§11.6). */
export interface StockTotalData {
  timeMs: number
  total: number
}

/** A producing building or a unit named by the recording: a number, no known type (§11.7). */
export interface SeenObjectData {
  objectId: number
  firstMs: number
  lastMs: number
  /** Another participant whose commands name the unit later. Units only. */
  namedBy?: { alias: ReactNode; fromMs: number }
}

/** §11.8: a missing figure reads "unknown". */
export interface StartingResourcesData {
  food?: number | null
  wood?: number | null
  stone?: number | null
  gold?: number | null
}

export interface BuildEventData {
  id: string
  buildingId: number
  buildingName?: ReactNode | null
  timeMs: number
}

export interface TrainingEventData {
  id: string
  unitId: number
  unitName?: ReactNode | null
  /** `TrainingEvent.amount` — a `DeQueue` command can queue more than one at a time (§2.1). */
  amount: number
  timeMs: number
}

export interface ResearchEventData {
  id: string
  technologyId: number
  technologyName?: ReactNode | null
  timeMs: number
}

export interface AnalysisParticipantData {
  id: string
  alias: ReactNode
  civId: number | null
  civName?: ReactNode | null
  /** Rounded to the nearest whole number by this component (§2.1) — pass the raw
   * `actions_per_minute` figure. */
  apm: number
  actions: number
  villagersOrdered: number
  /** Chronological, oldest first — this component performs no sorting or deduplication of its own
   * (§3.1). */
  ageUps: AgeUpEventData[]
  builds: BuildEventData[]
  trainings: TrainingEventData[]
  researches: ResearchEventData[]
  /** `null` (or absent) renders no `ResignedLine` at all — never a placeholder (§2.1). */
  resignedAtMs?: number | null
  /** The seven fields below are read only while `proven` (§11.1). An absent one reads as unknown.
   * Lists are given in the order they show. */
  provenBuildings?: ProvenEntityData[]
  provenTechnologies?: ProvenEntityData[]
  /** Ordered by clock. */
  stockTotals?: StockTotalData[]
  buildingsSeen?: SeenObjectData[]
  unitsSeen?: SeenObjectData[]
  startingResources?: StartingResourcesData
}

export interface AnalysisTeamGroupData {
  id: string
  participants: AnalysisParticipantData[]
}

export interface AnalysisTimelineProps {
  /** The match-detail response has not carried an `analysis` object yet (§5 "loading") — a real
   * fact about the page, distinct from `state: "queued" | "running"`, which are facts about a known
   * analysis. Takes priority over every other prop. */
  loading?: boolean
  /** A network failure loading the match-detail response itself (§5 "error") — not any of the six
   * domain states this component otherwise renders. Takes priority over `state`. */
  error?: boolean
  onRetryLoad?: () => void
  state?: AnalysisState
  /** Only meaningful while `state === "published"` (§3.3, §3.4). */
  stale?: boolean
  engineName?: ReactNode
  engineVersion?: ReactNode
  /** Pre-formatted, matching every other date label in this system
   * (`match-history.md`'s own `playedAtLabel`). */
  analysedAtLabel?: ReactNode
  teams?: AnalysisTeamGroupData[]
  /** `state === "published"` only: the document carries engine 1's proven values (§11.1). */
  proven?: boolean
  /** `state === "failed"` only — the failure class `apps/analyzer` recorded, never a traceback
   * (§3.5). */
  errorClass?: string
  /** Fires `POST /api/analyze` — the identical action behind `stale`'s "Recompute" and `refused`'s
   * "Try requesting analysis" (§3.4, §3.5). */
  onRequestAnalysis?: () => void
  /** True while a just-fired `onRequestAnalysis` is in flight — moves the button that fired it to
   * its own `loading` state (§3.4: "Recomputing…"). */
  requesting?: boolean
  className?: string
}

const HEADING_TEXT = 'Match analysis'

// §2.1 "every time value ... renders as m:ss — minutes unpadded, seconds zero-padded, floored from
// world_time_ms (never rounded up, so a row never claims an order happened before it did)".
function formatTime(ms: number): string {
  const totalSeconds = Math.floor(ms / 1000)
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${minutes}:${String(seconds).padStart(2, '0')}`
}

// A measured elapsed-time value (§2.1's own m:ss format), compared down the list — `numeric`
// (research D7, FR-007), never `machine`: the digits are a duration, not a raw string.
function TimeValue({ ms }: { ms: number }) {
  return <span className="type-numeric">{formatTime(ms)}</span>
}

function ResolvedOrUnresolved({
  label,
  id,
  name,
}: {
  label: string
  id: number
  name?: ReactNode | null
}) {
  if (name != null) {
    return <span className="text-text-primary">{name}</span>
  }
  return <UnresolvedIdentifier label={label} id={id} />
}

// §2.1's own format for every clock; totals and resource figures group thousands with a comma (§11.6).
const FIGURE_FORMAT = new Intl.NumberFormat('en-US')

function Figure({ value }: { value: number }) {
  return <span className="type-numeric">{FIGURE_FORMAT.format(value)}</span>
}

// §11.9's two recurring inks. A row's later lines carry the inset (§11.9 "Spacing").
const SUPPORTING_LINE = 'type-supporting text-xs text-text-secondary'
const UNKNOWN_LINE = 'type-supporting text-sm text-text-secondary'
const LATER_LINES = 'flex flex-col gap-1 pl-4'

const ORDER_IDENTIFIER_LABEL: Record<ProofOrderKind, string> = {
  unit: 'Unit',
  research: 'Technology',
  placement: 'Building',
}

type ProvenKind = 'age' | 'building' | 'technology'

function whyItProves(reason: ProofReason | null, state: ProvenKind): string | null {
  if (reason === 'needs-age') return ', which needs this age'
  if (reason === 'issued-from') return ', from this building'
  if (reason === 'needs' && state !== 'age') return `, which needs this ${state}`
  return null
}

// §11.4's proof line: always visible, naming the order and why it proves the state (SC-019). The
// order is read as given, never looked up by its clock: two orders can share one.
function ProofLine({ proof, state }: { proof: ProofData; state: ProvenKind }) {
  const { order, rule } = proof
  const ruleId = (
    <>
      {' '}
      (rule <span className="type-machine">{rule}</span>)
    </>
  )
  return (
    <div className={SUPPORTING_LINE}>
      Proof:{' '}
      {order.kind == null || order.entityId == null ? (
        <>
          an order at <TimeValue ms={order.timeMs} />
          {ruleId}
        </>
      ) : (
        <>
          {/* A resolved name keeps the proof line's own ink and size (§11.9). */}
          {order.name ?? (
            <UnresolvedIdentifier
              label={ORDER_IDENTIFIER_LABEL[order.kind]}
              id={order.entityId}
              inheritSize
            />
          )}{' '}
          {order.kind === 'placement' ? 'placed' : 'ordered'} at <TimeValue ms={order.timeMs} />
          {whyItProves(proof.reason, state) ?? ruleId}
        </>
      )}
      .
    </div>
  )
}

// §3.1's own normative copy: "`<Age name>` ordered — `<m:ss>`". "Reached" is used only for an age
// the game announced (§11.3).
function AgeUpList({ items, proven }: { items: AgeUpEventData[]; proven: boolean }) {
  const labelId = useId()
  return (
    <ListSection
      labelId={labelId}
      label="Age ups"
      emptyText={proven ? 'This player ordered no age up in this recording.' : undefined}
      spacedRows={proven}
    >
      {items.map((item) => {
        const unannounced = proven && item.timeMs != null && item.reachedMs == null
        const reachedMs = proven ? item.reachedMs : undefined
        const proof = proven ? item.proof : undefined
        const hasLaterLines = unannounced || reachedMs != null || proof != null
        return (
          <li key={item.id}>
            <ResolvedOrUnresolved label="Technology" id={item.technologyId} name={item.ageName} />
            {item.timeMs != null && (
              <>
                {' '}
                ordered — <TimeValue ms={item.timeMs} />
              </>
            )}
            {hasLaterLines && (
              <div className={cx('mt-1', LATER_LINES)}>
                {reachedMs != null && (
                  <div>
                    Reached — <TimeValue ms={reachedMs} />, announced by the game
                  </div>
                )}
                {unannounced && (
                  <div className={UNKNOWN_LINE}>No arrival could be read in this recording</div>
                )}
                {proof && (
                  <>
                    <div>
                      There by <TimeValue ms={proof.timeMs} /> at the latest
                    </div>
                    <ProofLine proof={proof} state="age" />
                  </>
                )}
              </div>
            )}
          </li>
        )
      })}
    </ListSection>
  )
}

const PROVEN_LIST_COPY = {
  building: {
    label: 'Buildings certainly there',
    identifierLabel: 'Building',
    note: 'At least one of each was there by the time shown, maybe earlier. Later is unknown.',
    emptyText: 'Unknown. No order in this recording proves a building.',
  },
  technology: {
    label: 'Technologies certainly there',
    identifierLabel: 'Technology',
    note: 'Each was there by the time shown, maybe earlier.',
    emptyText: 'Unknown. No order in this recording proves a technology.',
  },
} as const

function ProvenList({
  items,
  state,
}: {
  items: ProvenEntityData[]
  state: keyof typeof PROVEN_LIST_COPY
}) {
  const labelId = useId()
  const copy = PROVEN_LIST_COPY[state]
  return (
    <ListSection
      labelId={labelId}
      label={copy.label}
      note={copy.note}
      emptyText={copy.emptyText}
      spacedRows
    >
      {items.map((item) => (
        <li key={item.id}>
          <ResolvedOrUnresolved label={copy.identifierLabel} id={item.entityId} name={item.name} />{' '}
          — there by <TimeValue ms={item.timeMs} /> at the latest
          <div className={cx('mt-1', LATER_LINES)}>
            <ProofLine proof={item.proof} state={state} />
          </div>
        </li>
      ))}
    </ListSection>
  )
}

// §11.5: the row's verb and the list's note say that a placement or an order is not a result.
function BuildOrderList({ items, proven }: { items: BuildEventData[]; proven: boolean }) {
  const labelId = useId()
  return (
    <ListSection
      labelId={labelId}
      label="Build order"
      // A wall is its own command, which the recording's analysis does not list as a placement.
      emptyText={
        proven ? 'This player placed no building in this recording, walls not counted.' : undefined
      }
      note={
        proven && items.length > 0
          ? 'Each line is a placement. It does not say that the building was ever there. “Buildings certainly there” lists the types an order proves.'
          : undefined
      }
    >
      {items.map((item) => (
        <li key={item.id}>
          <ResolvedOrUnresolved label="Building" id={item.buildingId} name={item.buildingName} />{' '}
          placed — <TimeValue ms={item.timeMs} />
        </li>
      ))}
    </ListSection>
  )
}

function TrainingOrderList({ items, proven }: { items: TrainingEventData[]; proven: boolean }) {
  const labelId = useId()
  return (
    <ListSection
      labelId={labelId}
      label="Training order"
      // An order that names no producing building is not decoded, so "ordered no unit" would claim
      // more than the data holds.
      emptyText={
        proven ? 'No unit order by this player could be read in this recording.' : undefined
      }
    >
      {items.map((item) => (
        <li key={item.id}>
          {/* A measured count — `numeric` (research D7), not `machine`. */}
          <span className="type-numeric">{item.amount}×</span>{' '}
          <ResolvedOrUnresolved label="Unit" id={item.unitId} name={item.unitName} /> —{' '}
          <TimeValue ms={item.timeMs} />
        </li>
      ))}
    </ListSection>
  )
}

// §2.1: excludes technology ids 101/102/103 — the caller's job (this component renders the list it
// is given), not this component's own filtering.
function ResearchList({ items, proven }: { items: ResearchEventData[]; proven: boolean }) {
  const labelId = useId()
  return (
    <ListSection
      labelId={labelId}
      label="Research"
      emptyText={
        proven ? 'This player ordered no technology in this recording, age ups aside.' : undefined
      }
      note={
        proven && items.length > 0
          ? 'Each line is an order. It does not say that the technology arrived. “Technologies certainly there” lists the ones an order proves.'
          : undefined
      }
    >
      {items.map((item) => (
        <li key={item.id}>
          <ResolvedOrUnresolved
            label="Technology"
            id={item.technologyId}
            name={item.technologyName}
          />{' '}
          ordered — <TimeValue ms={item.timeMs} />
        </li>
      ))}
    </ListSection>
  )
}

// §9: "each list ... is an <ol> — order is the fact being shown". `mt-4` on every instance gives
// both "SummaryStats to AgeUpList" and "between lists" the same §7 step (space-4). §6: list values
// are `text-primary`; set once on the `<ol>` so the connective copy ("ordered —", "—"), every
// `TimeValue` and the training count inherit a token rather than the page's unset ink (dark on dark
// in the dark theme). `UnresolvedIdentifier` overrides it with `type-identifier`'s `text-secondary`.
// §11.2: `note` sits between the label and the list; `emptyText` takes the place of a list with no
// row, so no label ever stands over blank space.
function ListSection({
  labelId,
  label,
  note,
  emptyText,
  spacedRows = false,
  children,
}: {
  labelId: string
  label: string
  note?: string
  emptyText?: string
  spacedRows?: boolean
  children: ReactNode
}) {
  const noteId = useId()
  return (
    <div className="mt-4">
      <p id={labelId} className="font-sans text-sm font-semibold text-text-secondary">
        {label}
      </p>
      {note && (
        <p id={noteId} className={cx('mt-1', SUPPORTING_LINE)}>
          {note}
        </p>
      )}
      {emptyText && Children.count(children) === 0 ? (
        <p className={cx('mt-2', UNKNOWN_LINE)}>{emptyText}</p>
      ) : (
        <ol
          aria-labelledby={labelId}
          aria-describedby={note ? noteId : undefined}
          className={cx(
            'mt-2 flex flex-col font-sans text-sm text-text-primary',
            spacedRows ? 'gap-2' : 'gap-1',
          )}
        >
          {children}
        </ol>
      )}
    </div>
  )
}

// §11.7: the one button that opens a long list in place, used by the units seen and the stock table.
function DisclosureButton({
  label,
  open,
  controls,
  describedBy,
  onToggle,
}: {
  label: string
  open: boolean
  controls: string
  describedBy?: string
  onToggle: () => void
}) {
  return (
    <Button
      variant="secondary"
      size="lg"
      aria-expanded={open}
      aria-controls={controls}
      aria-describedby={describedBy}
      onClick={onToggle}
    >
      {label} <span aria-hidden="true">{open ? '▴' : '▾'}</span>
    </Button>
  )
}

function SeenRow({ object }: { object: SeenObjectData }) {
  return (
    <li>
      <UnresolvedIdentifier label="Object" id={object.objectId} /> —{' '}
      {object.firstMs === object.lastMs ? (
        <>
          once, at <TimeValue ms={object.firstMs} />
        </>
      ) : (
        <>
          first <TimeValue ms={object.firstMs} />, last <TimeValue ms={object.lastMs} />
        </>
      )}
      {object.namedBy && (
        <div className={cx('mt-1 break-words', LATER_LINES, SUPPORTING_LINE)}>
          <span>
            Named by {object.namedBy.alias}'s commands from <TimeValue ms={object.namedBy.fromMs} />
            .
          </span>
        </div>
      )}
    </li>
  )
}

function BuildingsSeenList({ items }: { items: SeenObjectData[] }) {
  const labelId = useId()
  return (
    <ListSection
      labelId={labelId}
      label="Producing buildings seen"
      note="The first and last unit or research order given from each building. Not when it appeared or was lost."
      emptyText="This player gave no unit or research order from a building in this recording."
    >
      {items.map((object) => (
        <SeenRow key={object.objectId} object={object} />
      ))}
    </ListSection>
  )
}

// §11.7: behind a button, because there can be hundreds. Closed rows are not in the DOM.
function UnitsSeenList({ items, headingId }: { items: SeenObjectData[]; headingId: string }) {
  const labelId = useId()
  const noteId = useId()
  const rowsId = useId()
  const [open, setOpen] = useState(false)
  return (
    <div className="mt-4">
      <p id={labelId} className="font-sans text-sm font-semibold text-text-secondary">
        Units seen
      </p>
      <p id={noteId} className={cx('mt-1', SUPPORTING_LINE)}>
        The first and last command that lists each one, among the commands that can be read. Not
        when it appeared or died. Its type is unknown, and some may be buildings.
      </p>
      {items.length === 0 ? (
        <p className={cx('mt-2', UNKNOWN_LINE)}>
          No command that can be read lists a unit of this player.
        </p>
      ) : (
        <>
          <div className="mt-2">
            <DisclosureButton
              label={`Units (${items.length})`}
              open={open}
              controls={rowsId}
              describedBy={headingId}
              onToggle={() => setOpen((was) => !was)}
            />
          </div>
          <div id={rowsId}>
            {open && (
              <ol
                aria-labelledby={labelId}
                aria-describedby={noteId}
                className="mt-2 flex flex-col gap-1 font-sans text-sm text-text-primary"
              >
                {items.map((object) => (
                  <SeenRow key={object.objectId} object={object} />
                ))}
              </ol>
            )}
          </div>
        </>
      )}
    </div>
  )
}

const RESOURCES = ['food', 'wood', 'stone', 'gold'] as const

function StartingResourcesLine({ resources }: { resources?: StartingResourcesData }) {
  const known = RESOURCES.some((resource) => resources?.[resource] != null)
  return (
    <p className="type-body mt-2 text-sm text-text-primary">
      Starting resources:{' '}
      {known
        ? RESOURCES.map((resource, index) => {
            const value = resources?.[resource]
            return (
              <span key={resource}>
                {index > 0 && ', '}
                {value == null ? 'unknown' : <Figure value={value} />} {resource}
              </span>
            )
          })
        : 'unknown'}
    </p>
  )
}

const CHECKPOINT_MARK_MS = 5 * 60 * 1000

// §11.6 "Which rows show": the latest checkpoint at or before each five-minute mark, then the last
// one, never one twice. Choosing rows is display: nothing is added, averaged or interpolated.
function fiveMinuteRows(clocks: number[]): number[] {
  const last = clocks.at(-1)
  if (last === undefined) return []
  const shown = new Set<number>()
  for (let mark = CHECKPOINT_MARK_MS; mark <= last; mark += CHECKPOINT_MARK_MS) {
    const latest = clocks.findLast((clock) => clock <= mark)
    if (latest !== undefined) shown.add(latest)
  }
  shown.add(last)
  return [...shown]
}

// §11.6: one table for the match, so that opponents' totals can be compared.
function StockTotals({ participants }: { participants: AnalysisParticipantData[] }) {
  const headingId = useId()
  const rowsId = useId()
  const [open, setOpen] = useState(false)

  const totals = participants.map(
    (participant) =>
      new Map((participant.stockTotals ?? []).map((point) => [point.timeMs, point.total])),
  )
  const clocks = [...new Set(totals.flatMap((byClock) => [...byClock.keys()]))].sort(
    (a, b) => a - b,
  )
  const last = clocks.at(-1)
  const marked = fiveMinuteRows(clocks)
  const rows = open ? clocks : marked

  // §11.9: with two players or fewer the table fits its frame: a long alias may break anywhere.
  // With more, the table scrolls in its own frame.
  const fits = participants.length <= 2

  const columns: [TableColumn<number>, ...TableColumn<number>[]] = [
    { key: 'checkpoint', header: 'Time', render: (clock) => <TimeValue ms={clock} /> },
    ...participants.map((participant, index): TableColumn<number> => {
      return {
        key: participant.id,
        header: fits ? (
          <span className="wrap-anywhere">{participant.alias}</span>
        ) : (
          participant.alias
        ),
        align: 'numeric',
        render: (clock) => {
          const total = totals[index]?.get(clock)
          return total === undefined ? (
            <span className={UNKNOWN_LINE}>Unknown</span>
          ) : (
            <Figure value={total} />
          )
        },
      }
    }),
  ]

  return (
    <section aria-labelledby={headingId} className="mt-6 flex min-w-0 flex-col">
      <h4 id={headingId} className="type-body text-lg font-semibold text-text-primary">
        Unspent resources
      </h4>
      {last === undefined ? (
        <p className={cx('mt-1', UNKNOWN_LINE)}>
          Unknown. This recording has no readable resource checkpoint.
        </p>
      ) : (
        <>
          <p className={cx('mt-1', SUPPORTING_LINE)}>
            One total per player: food, wood, stone and gold added together by the game. It is not
            split by resource.{' '}
            {rows.length < clocks.length
              ? "One row for each five minutes: the game's last checkpoint at or before it."
              : 'Every checkpoint of the recording.'}
          </p>
          <div id={rowsId} className="mt-3">
            <Table
              caption="Total of the four resources for each player, by game checkpoint"
              captionHidden
              density="dense"
              columns={columns}
              rows={rows}
              getRowKey={(clock) => clock}
              footer={
                <>
                  After <TimeValue ms={last} /> the totals are unknown.
                </>
              }
            />
          </div>
          {marked.length < clocks.length && (
            <div className="mt-3">
              <DisclosureButton
                label={`All checkpoints (${clocks.length})`}
                open={open}
                controls={rowsId}
                onToggle={() => setOpen((was) => !was)}
              />
            </div>
          )}
        </>
      )}
    </section>
  )
}

function ParticipantCivilisation({
  civId,
  civName,
}: {
  civId: number | null
  civName?: ReactNode | null
}) {
  if (civName != null) {
    return <span className="font-sans text-sm text-text-primary">{civName}</span>
  }
  if (civId != null) {
    return <UnresolvedIdentifier label="Civilisation" id={civId} />
  }
  return null
}

// §2.1: "Villagers ordered", never "Villagers trained", never "Villagers" (FR-043b) — the caveat
// line is present in every rendering, not only the first.
const VILLAGERS_ORDERED_CAVEAT =
  'Training commands, net of cancelled orders — not a population count.'

function ParticipantTimelineColumn({
  participant,
  proven,
}: {
  participant: AnalysisParticipantData
  proven: boolean
}) {
  const headingId = useId()

  return (
    <article
      aria-labelledby={headingId}
      className="flex flex-col rounded-panel border border-border p-4"
    >
      <div className="flex flex-col gap-2 md:flex-row md:flex-wrap md:items-start md:justify-between">
        {/* §8, §9: a long alias sends the figures to the next line; one wider than the card breaks. */}
        <div className="min-w-0">
          <h4
            id={headingId}
            className="font-sans text-lg font-semibold wrap-anywhere text-text-primary"
          >
            {participant.alias}
          </h4>
          <ParticipantCivilisation civId={participant.civId} civName={participant.civName} />
        </div>
        <div className="mt-2 flex min-w-0 flex-wrap gap-4 md:mt-0 md:flex-1 md:basis-40">
          <StatValue
            variant="compact"
            label="Actions per minute"
            value={String(Math.round(participant.apm))}
          />
          <StatValue variant="compact" label="Actions" value={String(participant.actions)} />
          <StatValue
            variant="compact"
            label="Villagers ordered"
            value={String(participant.villagersOrdered)}
            secondaryLine={VILLAGERS_ORDERED_CAVEAT}
          />
        </div>
      </div>

      {proven && <StartingResourcesLine resources={participant.startingResources} />}
      {(proven || participant.ageUps.length > 0) && (
        <AgeUpList items={participant.ageUps} proven={proven} />
      )}
      {proven && (
        <>
          <ProvenList items={participant.provenBuildings ?? []} state="building" />
          <ProvenList items={participant.provenTechnologies ?? []} state="technology" />
        </>
      )}
      {(proven || participant.builds.length > 0) && (
        <BuildOrderList items={participant.builds} proven={proven} />
      )}
      {(proven || participant.trainings.length > 0) && (
        <TrainingOrderList items={participant.trainings} proven={proven} />
      )}
      {(proven || participant.researches.length > 0) && (
        <ResearchList items={participant.researches} proven={proven} />
      )}
      {proven && (
        <>
          <BuildingsSeenList items={participant.buildingsSeen ?? []} />
          <UnitsSeenList items={participant.unitsSeen ?? []} headingId={headingId} />
        </>
      )}
      {participant.resignedAtMs != null && (
        <p className="mt-3 font-sans text-sm text-text-secondary">
          Resigned at <TimeValue ms={participant.resignedAtMs} />
        </p>
      )}
    </article>
  )
}

// §8: 375 stacks every column full-width; 768 pairs two columns from the same team; 1280 widens
// with the page — one card per participant at every width, never a `<table>` (§8's own reasoning).
function ParticipantColumns({
  teams,
  proven,
}: {
  teams: AnalysisTeamGroupData[]
  proven: boolean
}) {
  const isTwoColumn = useBreakpoint('md')

  return (
    <div className={cx('flex flex-col gap-6', proven ? 'mt-6' : 'mt-4')}>
      {teams.map((team) => (
        <div
          key={team.id}
          className={cx('flex flex-col gap-6', isTwoColumn && 'grid grid-cols-2 gap-6')}
        >
          {team.participants.map((participant) => (
            <ParticipantTimelineColumn
              key={participant.id}
              participant={participant}
              proven={proven}
            />
          ))}
        </div>
      ))}
    </div>
  )
}

// §3.4: a single inline `Badge` + `Button` — deliberately never a `Callout`, so a stale analysis
// never reads as a warning that hides the result (FR-041).
function StaleRecomputeNotice({
  onRequestAnalysis,
  requesting,
}: {
  onRequestAnalysis?: () => void
  requesting?: boolean
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Badge variant="info">Newer analysis engine available</Badge>
      <Button
        variant="secondary"
        size="lg"
        loading={requesting}
        loadingLabel="Recomputing…"
        onClick={onRequestAnalysis}
      >
        Recompute
      </Button>
    </div>
  )
}

function AnalysisProgress({ state }: { state: 'queued' | 'running' }) {
  const label = state === 'queued' ? 'Waiting to start…' : 'Analysing this match…'
  return (
    <div aria-busy="true">
      <p className="font-sans text-sm text-text-secondary">{label}</p>
      <div className="mt-4 flex flex-col gap-3">
        <Skeleton variant="block" className="h-40 w-full rounded-panel" />
        <Skeleton variant="block" className="h-40 w-full rounded-panel" />
      </div>
    </div>
  )
}

// §3.5's own table — exact copy, never shared between the three shapes.
const FAILURE_COPY: Record<
  'failed' | 'unavailable' | 'refused',
  { tone: CalloutTone; heading: string; body: string }
> = {
  failed: {
    tone: 'danger',
    heading: 'This match could not be analysed',
    body: 'The recorded game could not be parsed.',
  },
  unavailable: {
    tone: 'danger',
    heading: 'Analysis is not available for this match',
    body: "This match's recorded game is no longer available, and it was never analysed. It cannot be analysed now.",
  },
  refused: {
    tone: 'warning',
    heading: 'Analysis is temporarily unavailable',
    body: 'This service has reached its limit for the number of recordings it can keep for analysis right now. Try again later.',
  },
}

/** The one `failed` class that is not a parse failure (`analysis-timeline.md` §3.5): the analyzer
 * ends a row with this class when the attempts bound is spent (`claim.py`'s `ATTEMPTS_EXHAUSTED`),
 * and those attempts may have been lost to a throttled or unavailable source before any parse. */
const ATTEMPTS_EXHAUSTED_ERROR_CLASS = 'AttemptsExhausted'
const ATTEMPTS_EXHAUSTED_BODY = 'The analysis was interrupted and is not retried.'

function AnalysisFailureNotice({
  state,
  errorClass,
  onRequestAnalysis,
  requesting,
  className,
}: {
  state: 'failed' | 'unavailable' | 'refused'
  errorClass?: string
  onRequestAnalysis?: () => void
  requesting?: boolean
  className?: string
}) {
  const copy = FAILURE_COPY[state]
  const body =
    state === 'failed' && errorClass === ATTEMPTS_EXHAUSTED_ERROR_CLASS
      ? ATTEMPTS_EXHAUSTED_BODY
      : copy.body
  // `Callout`'s own tone-to-role mapping (`shared-primitives.md`, `Callout.test.tsx`) gives
  // `role="alert"` to `danger` (`failed`, `unavailable`) and `role="status"` to `warning`
  // (`refused`) — the mapping every other spec in `specs/` cites and the one actually implemented.
  return (
    <Callout
      tone={copy.tone}
      // Occupies the same outline position "Match analysis" would have (h3) — neither of these
      // three states renders that heading (§3's own table), so the Callout's heading takes its
      // place rather than nesting one level deeper.
      headingLevel={3}
      heading={copy.heading}
      className={className}
      actions={
        state === 'refused' ? (
          <Button
            variant="secondary"
            size="lg"
            loading={requesting}
            loadingLabel="Requesting…"
            onClick={onRequestAnalysis}
          >
            Try requesting analysis
          </Button>
        ) : undefined
      }
    >
      <p>{body}</p>
      {/* A raw error class — `machine` (research D7, FR-007): character-level legibility, no
       * `tabular-nums`, because a digit run inside an error class carries no comparable value. */}
      {state === 'failed' && errorClass && (
        <p className="type-machine text-xs text-text-secondary">Error: {errorClass}</p>
      )}
    </Callout>
  )
}

/** The factual, per-participant account of a match once someone has asked for it to be analysed —
 * what they built, trained, researched and ordered, and when. See
 * `packages/design-system/specs/analysis-timeline.md`. */
export function AnalysisTimeline({
  loading = false,
  error = false,
  onRetryLoad,
  state,
  stale = false,
  engineName,
  engineVersion,
  analysedAtLabel,
  teams = [],
  proven = false,
  errorClass,
  onRequestAnalysis,
  requesting = false,
  className,
}: AnalysisTimelineProps) {
  const headingId = useId()

  if (error) {
    return (
      <Callout
        tone="danger"
        headingLevel={3}
        heading="We could not load this match's analysis. Try again."
        actions={
          <Button variant="primary" size="lg" onClick={onRetryLoad}>
            Try again
          </Button>
        }
        className={className}
      />
    )
  }

  // §5 "loading" — the ordinary "the page has not loaded yet" case, not to be confused with the
  // `queued`/`running` domain state below.
  if (loading || !state) {
    return (
      <section aria-labelledby={headingId} className={className} aria-busy="true">
        <h3 id={headingId} className="font-display text-xl font-semibold text-text-primary">
          {HEADING_TEXT}
        </h3>
        <div className="mt-4 flex flex-col gap-3">
          <Skeleton variant="block" className="h-40 w-full rounded-panel" />
          <Skeleton variant="block" className="h-40 w-full rounded-panel" />
        </div>
      </section>
    )
  }

  // §3's table: none of the three failure shapes renders the "Match analysis" heading — the
  // Callout's own heading occupies that position instead (AnalysisFailureNotice, above).
  if (state === 'failed' || state === 'unavailable' || state === 'refused') {
    return (
      <AnalysisFailureNotice
        state={state}
        errorClass={errorClass}
        onRequestAnalysis={onRequestAnalysis}
        requesting={requesting}
        className={className}
      />
    )
  }

  if (state === 'queued' || state === 'running') {
    return (
      <section aria-labelledby={headingId} className={className}>
        <h3 id={headingId} className="font-display text-xl font-semibold text-text-primary">
          {HEADING_TEXT}
        </h3>
        <div className="mt-4">
          <AnalysisProgress state={state} />
        </div>
      </section>
    )
  }

  // state === 'published'
  return (
    <section aria-labelledby={headingId} className={className}>
      <div className="flex flex-col gap-3">
        <h3 id={headingId} className="font-display text-xl font-semibold text-text-primary">
          {HEADING_TEXT}
        </h3>
        {/* §3.4: present only while stale — never rendered-and-disabled otherwise. */}
        {stale && (
          <StaleRecomputeNotice onRequestAnalysis={onRequestAnalysis} requesting={requesting} />
        )}
      </div>
      <p className="mt-1 font-sans text-xs text-text-secondary">
        Analysed with {engineName} {engineVersion} on {analysedAtLabel}.
      </p>
      {proven && (
        <>
          <p className={cx('mt-1', SUPPORTING_LINE)}>
            Every value below is read from the recording, counted in it, or proven by an order in
            it. None is an estimate.
          </p>
          <StockTotals participants={teams.flatMap((team) => team.participants)} />
        </>
      )}
      <ParticipantColumns teams={teams} proven={proven} />
    </section>
  )
}
