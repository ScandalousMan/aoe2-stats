// T996 regression (visual review): at 375 the two-player stock table was wider than its frame, so
// the second column's figures were cut, and at 768 a long alias pushed `SummaryStats` past its card
// (analysis-timeline.md §8, §9, §11.9, §11.13). Asserted against live layout, as
// `privacy-notice-responsive.spec.ts` does: jsdom has none, and a baseline records an overflow as
// faithfully as a fit.
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures/story-requests'
import { gotoAndWaitForStorySettled } from './story-render'

const STORIES = [
  'published',
  'proven-values',
  'proven-age-states',
  'proven-nothing-known',
  'proven-unresolved-names',
  'proven-units-open',
  'stock-every-checkpoint',
  'stock-eight-players',
]
const WIDTHS = [375, 768, 1280]
const THEMES = ['light', 'dark'] as const

// A real alias can be long and have no space to break at.
const LONG_ALIAS = 'Xx_TheLongestUnbrokenAlias_xX_2026'

/** Every box that does not fit: the page, each column card's content, and the stock table. */
async function overflows(page: Page, tableMayScroll: boolean): Promise<string[]> {
  return page.evaluate((mayScroll) => {
    const found: string[] = []
    const page = document.documentElement
    if (page.scrollWidth > window.innerWidth) found.push(`page ${page.scrollWidth}px`)
    for (const card of document.querySelectorAll('#storybook-root article')) {
      const edge = card.getBoundingClientRect().right
      const right = Math.max(
        ...[...card.querySelectorAll('*')].map((node) => node.getBoundingClientRect().right),
      )
      if (right > edge + 0.5) found.push(`card ends at ${edge}, content at ${right}`)
    }
    const table = document.querySelector('#storybook-root table')
    const frame = table?.parentElement
    if (!mayScroll && frame && frame.scrollWidth > frame.clientWidth) {
      found.push(`table ${frame.scrollWidth}px in a ${frame.clientWidth}px frame`)
    }
    return found
  }, tableMayScroll)
}

/** Puts the hardest content the shape must hold into a two-player render: long unbroken aliases,
 * five-digit totals and "Unknown" in either column. */
async function stress(page: Page, alias: string, other: string): Promise<void> {
  await page.evaluate(
    ([first, second]) => {
      const root = document.querySelector('#storybook-root')!
      root.querySelectorAll('article h4').forEach((heading, index) => {
        heading.firstChild!.textContent = index === 0 ? first : second
      })
      root.querySelectorAll('thead th:not(:first-child)').forEach((header, index) => {
        const leaf = header.querySelector('span') ?? header
        leaf.textContent = index === 0 ? first : second
      })
      root.querySelectorAll('tbody tr').forEach((row, index) => {
        const figures = index % 2 === 0 ? ['12,345', 'Unknown'] : ['Unknown', '12,345']
        row.querySelectorAll('td span').forEach((figure, column) => {
          figure.textContent = figures[column % 2]!
        })
      })
    },
    [alias, other],
  )
}

test.describe('AnalysisTimeline — nothing is cut at any review width', () => {
  for (const story of STORIES) {
    test(story, async ({ page }) => {
      const found: string[] = []
      for (const theme of THEMES) {
        for (const width of WIDTHS) {
          const id = `composite-analysistimeline--${story}`
          await gotoAndWaitForStorySettled(page, id, theme, width, 900)
          const eight = story === 'stock-eight-players'
          for (const problem of await overflows(page, eight)) {
            found.push(`${theme} ${width}: ${problem}`)
          }
          if (eight && width === 375) {
            const frame = page.locator('#storybook-root table').locator('..')
            const scrolls = await frame.evaluate((node) => node.scrollWidth > node.clientWidth)
            expect(scrolls, 'eight players scroll in the table’s own frame').toBe(true)
          }
        }
      }
      expect(found).toEqual([])
    })
  }

  for (const story of ['proven-values', 'stock-every-checkpoint']) {
    for (const [label, alias, other] of [
      ['one long alias', LONG_ALIAS, 'Hera'],
      ['two long aliases', LONG_ALIAS, `${LONG_ALIAS}_two`],
    ] as const) {
      test(`${story} with ${label}`, async ({ page }) => {
        const found: string[] = []
        for (const theme of THEMES) {
          for (const width of WIDTHS) {
            const id = `composite-analysistimeline--${story}`
            await gotoAndWaitForStorySettled(page, id, theme, width, 900)
            await stress(page, alias, other)
            for (const problem of await overflows(page, false)) {
              found.push(`${theme} ${width}: ${problem}`)
            }
          }
        }
        expect(found).toEqual([])
      })
    }
  }
})
