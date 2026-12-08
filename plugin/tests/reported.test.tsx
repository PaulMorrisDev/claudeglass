import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'

import { RATES } from '../hooks/generated/rates.js'
import { priceUsage, ratesFor } from '../hooks/lib/pricing.js'
import { faults, measured, prepare, reply, SESSION, START } from './support'
import type { World } from './support'

// What newer Claude Code reports to the mod: the prompt cache's expiry and lifetime (`promptCache`, 2.1.333 on),
// and a session cost that counts the mod's own model calls (2.1.325 on).

type Dollar = Parameters<typeof reply>[0]

const SENSOR = `/cfg/claudeglass/mod/sensor/${SESSION}.json`
const FIRST = { steps: [{ input: 2000, cacheRead: 0, cacheWrite: 118000, output: 0 }], usd: 0.5 }
const AGAIN = { steps: [{ input: 500, cacheRead: 120000, cacheWrite: 500, output: 100 }], usd: 0.1 }
const COLD = { steps: [{ input: 1000, cacheRead: 0, cacheWrite: 120000, output: 200 }], usd: 0.45 }
const SPINNER = { word: 'Thinking', message: null, suffix: '(3s)', mode: 'responding' } as const

function coldSends(world: World): string[] {
  const file = JSON.parse(world.files.get(SENSOR) ?? '{"events": []}') as { events: { event: string; outcome?: string }[] }
  return file.events.filter(one => one.event === 'cold_send').map(one => String(one.outcome))
}

/** Claude Code's measurement of the prompt cache, as 2.1.333 on sends it: it expires `ms` from now and lives `ttl`. */
async function cacheReport($: Dollar, world: World, ms: number, ttl: '5m' | '1h'): Promise<void> {
  const base = measured(120000, world.usd) as unknown as Record<string, unknown>
  const promptCache = { isWarm: ms > 0, expiresAt: world.clock.now() + ms, ttl }
  await $.session.measure({ ...base, promptCache, changed: ['promptCache'] } as never)
}

test('a cache Claude Code says lives an hour keeps a send after a long pause warm', async ($, on) => {
  const world = prepare(on)
  await $.session.start(START)
  await reply($, world, FIRST)
  await cacheReport($, world, 3600 * 1000, '1h')
  // Past five minutes from the reply: the countdown alone would call it cold.
  await reply($, world, { ...AGAIN, gap: 400 * 1000 })
  expect(coldSends(world)).toEqual([])
  expect(faults(world)).toEqual([])
})

test('a cache Claude Code says has expired is cold, though five minutes have not passed', async ($, on) => {
  const world = prepare(on)
  await $.session.start(START)
  await reply($, world, FIRST)
  await cacheReport($, world, 60 * 1000, '5m')
  await reply($, world, { ...COLD, gap: 120 * 1000 })
  expect(coldSends(world)).toEqual(['unwarned'])
  expect(faults(world)).toEqual([])
})

test('a cache report with nothing cached leaves the countdown to the last reply', async ($, on) => {
  const world = prepare(on)
  await $.session.start(START)
  await reply($, world, FIRST)
  const base = measured(120000, world.usd) as unknown as Record<string, unknown>
  await $.session.measure({ ...base, promptCache: { isWarm: false, ttl: '5m' }, changed: ['promptCache'] } as never)
  await reply($, world, { ...AGAIN, gap: 120 * 1000 })
  await reply($, world, { ...COLD, gap: 400 * 1000 })
  expect(coldSends(world)).toEqual(['unwarned'])
  expect(faults(world)).toEqual([])
})

// -- the mod's own model calls ------------------------------------------------------------

const DRAFT = 'Could you please take a careful look at the failing test in the parser and then fix it for me'
const REWRITE = 'Fix the failing parser test'
/** What the tighten call reports: Haiku read 99k tokens (a long draft's prompt) and wrote 50. */
const CALL = { input_tokens: 99000, output_tokens: 50, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 }
const CALL_USD = priceUsage(ratesFor(RATES.models, 'haiku'), CALL, 300)

/**
 * Claude Code `version`, and a Haiku that answers every completion with the call above. Where `counted`, Claude Code's
 * cost takes the call in as it answers, as 2.1.325 on does.
 */
function engine(on: On, world: World, version: string, counted: boolean): void {
  on('session.version', () => ({ value: { version, base: version } }) as never)
  on('model.complete', () => {
    if (counted) {
      world.usd += CALL_USD
      world.figures(120400, world.usd)
    }
    return { value: { isAnswered: true, text: REWRITE, usage: CALL, model: 'claude-haiku-5-5' } } as never
  })
}

/** The reply in progress: one request priced at $0.04, then Claude Code's figure for it so far, $0.10. */
async function midReply($: Dollar, world: World): Promise<void> {
  await $.session.start(START)
  await reply($, world, FIRST)
  await $.turn.start({ text: 'more', turnId: 'turn-live' })
  world.next = { usage: { cacheRead: 120000, cacheWrite: 1000, output: 200 }, tools: [] }
  const stream = $.turn.step({ turnId: 'turn-live', index: 0, model: 'claude-sonnet-4-6', messageCount: 2 })
  for await (const chunk of stream) void chunk
  await stream.result
  world.usd = 0.6
  world.figures(120400, world.usd)
  await $.session.measure(measured(120400, world.usd))
  await world.clock.advance(300)
}

async function suffix($: Dollar, world: World): Promise<string> {
  const mounted = await $.ui.mount({ plugin: 'claudeglass', surface: 'terminal', component: 'Spinner', props: SPINNER as never })
  await mounted.unmount()
  return String(world.seen.Spinner?.suffix)
}

test("a model call of the mod's own while Claude works stays out of the reply's cost", async ($, on) => {
  const world = prepare(on)
  engine(on, world, '2.1.339', true)
  await midReply($, world)
  expect(await suffix($, world)).toBe('(3s) · 60% full · +$0.10')
  // About a cent, enough to show at two decimals.
  expect(CALL_USD).toBeGreaterThan(0.009)

  expect(String((await $.command.run({ command: 'glass', args: `tighten ${DRAFT}` } as never)).text)).not.toBe('')
  expect(await suffix($, world)).toBe('(3s) · 60% full · +$0.10')
  // Claude Code's next measurement holds the call too.
  await $.session.measure(measured(120400, world.usd))
  await world.clock.advance(300)
  expect(await suffix($, world)).toBe('(3s) · 60% full · +$0.10')
  expect(faults(world)).toEqual([])
})

test("before 2.1.325 Claude Code's cost leaves the mod's model calls out, and so the mod takes none away", async ($, on) => {
  const world = prepare(on)
  engine(on, world, '2.1.320', false)
  await midReply($, world)
  await $.command.run({ command: 'glass', args: `tighten ${DRAFT}` } as never)
  await $.session.measure(measured(120400, world.usd))
  await world.clock.advance(300)
  expect(await suffix($, world)).toBe('(3s) · 60% full · +$0.10')
  expect(faults(world)).toEqual([])
})
