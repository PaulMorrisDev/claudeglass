// Tests for the mod's logic that has no Python twin: lib/context.js,
// lib/text.js, and the small parts of lib/units.js, lib/rest.js and
// lib/cache.js the shared vectors (mod_vectors.mjs) don't cover.
//
//   node --test tests/js/

import test from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { pathToFileURL } from "node:url";

const staticDir = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "src", "claudeglass", "service", "static");
const lib = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "plugin", "hooks", "lib");
const load = (name) => import(pathToFileURL(join(lib, name)).href);

const { countedCategories, countedRows, readContext, runway, toolGrowth, withCounted } = await load("context.js");
const { fill, joinParts } = await load("text.js");
const { formatTokens, formatAmount, formatAmountCell, amountText, moneySymbol } = await load("units.js");
const { noteAllowed, mayShow, stamp } = await load("rest.js");
const { cacheState, formatClock, resolveTtl, parseTtl } = await load("cache.js");
const { resolveModel, ratesFor, priceUsage, countsModCalls } = await load("pricing.js");

// What the spike saw: a 1M model with compaction set at 300k.
function spikeContext(overrides = {}) {
  return {
    tokens: 45000,
    window: 1000000,
    percent: 4,
    breakdown: {
      maxTokens: 300000,
      rawMaxTokens: 1000000,
      percentage: 15,
      autocompactSource: "settings",
      categories: [
        { name: "System prompt", tokens: 6000, kind: "used", isDeferred: false },
        { name: "System tools", tokens: 12000, kind: "used", isDeferred: false },
        { name: "System tools (deferred)", tokens: 9000, kind: "deferred", isDeferred: true },
        { name: "Custom agents", tokens: 1000, kind: "used", isDeferred: false },
        { name: "Memory files", tokens: 3000, kind: "used", isDeferred: false },
        { name: "Skills", tokens: 2000, kind: "used", isDeferred: false },
        { name: "Messages", tokens: 21000, kind: "used", isDeferred: false },
        { name: "Autocompact buffer", tokens: 33000, kind: "buffer", isDeferred: false },
        { name: "Free space", tokens: 213000, kind: "free", isDeferred: false },
      ],
      ...overrides,
    },
  };
}

test("readContext shows /context's own percentage and the user's compaction point", () => {
  const reading = readContext(spikeContext());
  assert.equal(reading.pct, 15);
  assert.equal(reading.tokens, 45000);
  assert.equal(reading.point, 267000);
  assert.equal(reading.window, 1000000);
  assert.equal(reading.state, "plenty");
  assert.deepEqual(reading.parts, { startup: 24000, conversation: 21000, free: 213000 });
});

test("readContext prefers the threshold Claude Code names over the buffer", () => {
  const reading = readContext(spikeContext({ autoCompactThreshold: 250000 }));
  assert.equal(reading.point, 250000);
});

test("readContext counts MCP tools in the startup context but not deferred tools", () => {
  const context = spikeContext();
  context.breakdown.categories.push({ name: "MCP tools", tokens: 4000, kind: "used" });
  context.breakdown.categories.push({ name: "MCP tools (deferred)", tokens: 7000, kind: "used", isDeferred: true });
  assert.equal(readContext(context).parts.startup, 28000);
});

test("readContext works out the percentage itself when the breakdown has none", () => {
  const context = spikeContext();
  delete context.breakdown.percentage;
  assert.equal(readContext(context).pct, 15);
});

test("readContext falls back to tokens and the window without a breakdown", () => {
  const reading = readContext({ tokens: 100000, window: 200000, percent: 50 });
  assert.equal(reading.pct, 50);
  assert.equal(reading.tokens, 100000);
  assert.equal(reading.point, 200000);
  assert.equal(reading.state, "filling");
  assert.deepEqual(reading.parts, { startup: null, conversation: null, free: null });
});

test("readContext survives nothing at all", () => {
  for (const input of [undefined, null, {}, { breakdown: {} }, { breakdown: { categories: [] } }]) {
    const reading = readContext(input);
    assert.equal(reading.tokens, 0);
    assert.equal(reading.pct, 0);
    assert.equal(reading.state, "plenty");
    assert.deepEqual(reading.parts, { startup: null, conversation: null, free: null });
  }
});

test("readContext names the state by how far to the compaction point", () => {
  const stateAt = (tokens) => readContext({ tokens, window: 100000 }).state;
  assert.equal(stateAt(49999), "plenty");
  assert.equal(stateAt(50000), "filling");
  assert.equal(stateAt(74999), "filling");
  assert.equal(stateAt(75000), "soon");
  assert.equal(stateAt(89999), "soon");
  assert.equal(stateAt(90000), "next");
  assert.equal(stateAt(150000), "next");
});

test("readContext measures the state against the compaction point, not the window", () => {
  // 210k is 21% of the 1M window but 79% of the way to compaction at 267k.
  assert.equal(readContext({ ...spikeContext(), tokens: 210000 }).state, "soon");
  assert.equal(readContext(spikeContext()).state, "plenty");
});

test("readContext takes the tokens from the categories when the usage has none", () => {
  const context = spikeContext();
  delete context.tokens;
  assert.equal(readContext(context).tokens, 45000);
});

test("runway is the headroom over the mean growth of the latest growing steps", () => {
  // Steps 10k each: 70k to go at 10k a reply.
  assert.equal(runway([10000, 20000, 30000, 40000], 110000), 7);
  // Floors.
  assert.equal(runway([0, 10000, 20000], 35000), 1);
});

test("runway uses only the last five growing steps", () => {
  const history = [0, 50000, 51000, 52000, 53000, 54000, 55000];
  // Steps: 50k, then five of 1k. The last five are the 1k steps.
  assert.equal(runway(history, 65000), 10);
});

test("runway leaves drops out: a compaction or /clear is not growth", () => {
  const history = [10000, 20000, 5000, 15000, 25000];
  // Growing steps 10k, 10k, 10k; the drop to 5k is skipped.
  assert.equal(runway(history, 55000), 3);
});

test("runway is null until two steps have grown", () => {
  assert.equal(runway([], 100000), null);
  assert.equal(runway([10000], 100000), null);
  assert.equal(runway([10000, 20000], 100000), null);
  assert.equal(runway([30000, 20000, 25000], 100000), null);
  assert.equal(runway([10000, 20000, 30000], NaN), null);
});

test("runway is never below zero past the point", () => {
  assert.equal(runway([10000, 20000, 30000], 25000), 0);
});

test("toolGrowth is what the tools added after the model's own output", () => {
  assert.equal(toolGrowth(100000, 2000, 112000), 10000);
  assert.equal(toolGrowth(100000, 2000, 101000), 0);
  assert.equal(toolGrowth(100000, 2000, 90000), 0);
});

test("fill replaces placeholders and leaves unknown ones visible", () => {
  assert.equal(fill("{pct} full · {left} replies", { pct: "60%", left: 6 }), "60% full · 6 replies");
  assert.equal(fill("{known} and {unknown}", { known: "yes" }), "yes and {unknown}");
  assert.equal(fill("{a}{a}", { a: "x" }), "xx");
  assert.equal(fill("no placeholders", { a: "x" }), "no placeholders");
  assert.equal(fill("{n}", { n: 0 }), "0");
  assert.equal(fill("{n}", { n: null }), "{n}");
  assert.equal(fill("{toString}", {}), "{toString}");
});

test("fill does not scan inserted values again", () => {
  assert.equal(fill("{a} {b}", { a: "{b}", b: "x" }), "{b} x");
});

test("joinParts skips empty parts and uses the middle dot", () => {
  assert.equal(joinParts(["60% full", "", "$0.38"]), "60% full · $0.38");
  assert.equal(joinParts(["a", null, undefined, false, "b"], " | "), "a | b");
  assert.equal(joinParts([]), "");
  assert.equal(joinParts(["", ""]), "");
  assert.equal(joinParts([0, "x"]), "0 · x");
});

test("formatTokens writes 3 significant figures with a lower-case k", () => {
  assert.equal(formatTokens(0), "0");
  assert.equal(formatTokens(999), "999");
  assert.equal(formatTokens(1000), "1k");
  assert.equal(formatTokens(1234), "1.23k");
  assert.equal(formatTokens(12400), "12.4k");
  assert.equal(formatTokens(178000), "178k");
  assert.equal(formatTokens(999999), "1M");
  assert.equal(formatTokens(1240000), "1.24M");
  assert.equal(formatTokens(-12400), "−12.4k");
  assert.equal(formatTokens(null), "-");
  assert.equal(formatTokens(NaN), "-");
});

test("formatAmount never returns an empty string", () => {
  const api = { mode: "api" };
  assert.equal(formatAmount(0, api), "0.00 USD");
  assert.equal(formatAmount(NaN, api), "0.00 USD");
  assert.equal(formatAmount(Infinity, api), "0.00 USD");
  assert.equal(formatAmount(-1.5, api), "-1.50 USD");
  assert.equal(formatAmountCell(0, api), "none");
  assert.equal(formatAmountCell(NaN, api), "none");
});

test("formatAmount phrases a plan's amounts without a bare dollar sign", () => {
  const plan = { mode: "subscription", share_per_usd: 0.5 };
  assert.equal(formatAmount(0.8, plan), "about 0.40% of your weekly usage limit");
  assert.equal(amountText(2, plan), "about 1.0% of your weekly usage limit (2.00 USD list-price equivalent)");
  assert.equal(formatAmount(0.8, { mode: "subscription", share_per_usd: null }), "0.80 USD list-price equivalent");
  assert.equal(formatAmount(1000, { mode: "subscription", share_per_usd: 0.5 }), "about 5.0 weeks' worth of your usage limit");
});

test("formatAmount can write the dashboard's dollar sign when asked", () => {
  const api = { mode: "api" };
  assert.equal(formatAmount(0.38, api, { symbol: true }), "$0.38");
  assert.equal(formatAmount(45.67, api, { symbol: true }), "$45.7");
  assert.equal(formatAmount(1234.5, api, { symbol: true }), "$1,235");
  assert.equal(formatAmount(0.001, api, { symbol: true }), "<$0.01");
  assert.equal(formatAmount(5, { mode: "api", currency: "EUR" }, { symbol: true }), "5.00 EUR");
});

// The dashboard's own formatting (service/static/format.js), imported as the
// browser runs it, is what the symbol form has to match character for
// character. format.js needs no DOM to load.
const dashboard = await import(pathToFileURL(join(staticDir, "format.js")).href);
const dashboardState = (await import(pathToFileURL(join(staticDir, "core.js")).href)).state;

test("the dollar form is what the dashboard writes, for the same amounts", () => {
  const amounts = [
    0, 0.001, 0.0049, 0.005, 0.0051, 0.01, 0.015, 0.125, 0.375, 0.995, 1.005, 1.015, 2.675, 9.995, 9.9949, 10, 10.05, 12.345,
    45.65, 45.67, 99.95, 99.949, 100, 100.5, 999.5, 1234.5, 1234567.891, 0.1 + 0.2,
  ];
  for (const currency of ["USD", "EUR"]) {
    dashboardState.currency = currency;
    for (const amount of amounts.flatMap((a) => [a, -a])) {
      assert.equal(moneySymbol(amount, currency), dashboard.currencyAmount(amount), `${amount} ${currency}`);
    }
  }
  dashboardState.currency = "USD";
});

test("the dollar form rounds a tie up, as toLocaleString does, and puts a tiny negative's sign where the dashboard does", () => {
  assert.equal(formatAmount(1.005, { mode: "api" }, { symbol: true }), "$1.01");
  assert.equal(formatAmount(2.675, { mode: "api" }, { symbol: true }), "$2.68");
  assert.equal(moneySymbol(-0.001, "USD"), "<$−0.01");
  assert.equal(moneySymbol(-3.2, "USD"), "−$3.20");
});

test("noteAllowed keeps notes at least five replies apart", () => {
  assert.equal(noteAllowed(null, 0), true);
  assert.equal(noteAllowed(undefined, 3), true);
  assert.equal(noteAllowed(10, 11), false);
  assert.equal(noteAllowed(10, 14), false);
  assert.equal(noteAllowed(10, 15), true);
  assert.equal(noteAllowed(10, 12, 2), true);
  assert.equal(noteAllowed(10, 11, 2), false);
});

test("stamp does not change the state it is given", () => {
  const th = { cooldown_minutes: 30, rearm_factor: 1.5, max_backoff: 3 };
  const before = { hints: { a: { ts: 1, stake: 5, n: 1, rest: 1800 } } };
  const frozen = JSON.stringify(before);
  const after = stamp(before, "a", 9, 100, th);
  assert.equal(JSON.stringify(before), frozen);
  assert.equal(after.hints.a.n, 2);
  assert.equal(after.hints.a.rest, 3600);
  assert.equal(mayShow(after, "a", 9, 100, th), false);
  assert.equal(mayShow(after, "a", 14, 100, th), true);
});

test("cacheState counts down and goes cold", () => {
  const state = cacheState(1000, 1000 + 75000, 300);
  assert.equal(state.isWarm, true);
  assert.equal(state.remainingMs, 225000);
  assert.equal(state.fractionLeft, 0.75);
  assert.equal(formatClock(state.remainingMs), "03:45");
  assert.deepEqual(cacheState(1000, 1000 + 300000, 300), { isWarm: false, remainingMs: 0, fractionLeft: 0 });
  assert.deepEqual(cacheState(null, 5, 300), { isWarm: false, remainingMs: 0, fractionLeft: 0 });
  // A reply stamped ahead of this clock never shows more than a full lifetime.
  assert.equal(cacheState(10000, 0, 300).remainingMs, 300000);
});

test("cacheState goes by the expiry Claude Code reports, when it reports one", () => {
  // A fork read the cache after the reply: it lives on past a lifetime from the reply.
  const state = cacheState(1000, 1000 + 400000, 300, 1000 + 500000);
  assert.equal(state.isWarm, true);
  assert.equal(state.remainingMs, 100000);
  assert.equal(formatClock(state.remainingMs), "01:40");
  assert.equal(state.fractionLeft, 100000 / 300000);
  // An hour's cache, with the report and with none.
  assert.equal(cacheState(1000, 1000 + 1800000, 3600, 1000 + 3600000).remainingMs, 1800000);
  assert.equal(cacheState(1000, 1000 + 1800000, 3600).remainingMs, 1800000);
  // Gone at the reported expiry, before a lifetime from the reply has passed.
  assert.deepEqual(cacheState(1000, 1000 + 60000, 300, 1000 + 60000), { isWarm: false, remainingMs: 0, fractionLeft: 0 });
  // A report with no reply seen, and one ahead of this clock: never more than a full lifetime.
  assert.equal(cacheState(null, 0, 300, 60000).remainingMs, 60000);
  assert.equal(cacheState(null, 0, 300, 9000000).remainingMs, 300000);
  // A missing or broken expiry leaves the countdown to the reply.
  assert.equal(cacheState(1000, 1000 + 75000, 300, null).remainingMs, 225000);
  assert.equal(cacheState(1000, 1000 + 75000, 300, NaN).remainingMs, 225000);
  assert.deepEqual(cacheState(1000, 2000, 0, 5000), { isWarm: false, remainingMs: 0, fractionLeft: 0 });
});

test("countsModCalls is true from 2.1.325, the release whose cost counts a mod's own model calls", () => {
  for (const version of ["2.1.325", "2.1.339", "2.1.400", "2.2.0", "3.0.0", "2.1.325-dev.20261201.t101500.sha1a2b3c4", " 2.1.339"]) {
    assert.equal(countsModCalls(version), true, version);
  }
  for (const version of ["2.1.324", "2.1.286", "2.0.999", "1.9.400", "", "dev", "2.1", null, undefined, 2.1]) {
    assert.equal(countsModCalls(version), false, String(version));
  }
});

test("resolveTtl and parseTtl read what the status line reads", () => {
  assert.equal(parseTtl("1h"), 3600);
  assert.equal(parseTtl(true), null);
  assert.equal(resolveTtl({ prompt_cache: { cache_ttl: "1h" } }, 300), 3600);
  assert.equal(resolveTtl({}, "1h"), 3600);
  assert.equal(resolveTtl(null, null), 300);
});

test("pricing resolves a settings-file rate card", () => {
  const models = {
    "claude-sonnet-5-5": { aliases: ["sonnet"], input: 3, output: 15, cache_write_5m: 3.75, cache_write_1h: 6, cache_read: 0.3 },
    "claude-sonnet-5": { aliases: [], input: 3, output: 15, cache_write_5m: 3.75, cache_write_1h: 6, cache_read: 0.3 },
  };
  assert.equal(resolveModel(models, "sonnet"), "claude-sonnet-5-5");
  assert.equal(resolveModel(models, "claude-sonnet-5-5[1m]"), "claude-sonnet-5-5");
  assert.equal(resolveModel(models, "claude-sonnet-5-20261001"), "claude-sonnet-5");
  assert.equal(resolveModel(models, "claude-sonnet-5-10"), "claude-sonnet-5");
  assert.equal(resolveModel(models, "<synthetic>"), null);
  assert.equal(resolveModel(models, "__proto__"), null);
  assert.equal(resolveModel(null, "sonnet"), null);
  assert.equal(ratesFor(models, "nope"), null);
  const cost = priceUsage(models["claude-sonnet-5-5"], { input_tokens: 1000000, cache_creation_input_tokens: 1000000 }, 3600);
  assert.equal(cost, 9);
  assert.equal(priceUsage(null, { input_tokens: 5 }, 300), 0);
});

// What Claude Code gave for a resumed session (7b1258aa), asked twice: the summary breakdown estimates the built-in
// tools at 29,675 tokens where the counted one finds 17,692, and the Messages row takes up the difference. The total,
// the percentage and the threshold are the same in both.
function probeContext(kind) {
  const summary = kind === "summary";
  return {
    tokens: 143004,
    window: 1000000,
    percent: 14,
    breakdown: {
      maxTokens: 400000,
      rawMaxTokens: 400000,
      percentage: 36,
      autoCompactThreshold: 367000,
      isAutoCompactEnabled: true,
      categories: [
        { name: "System prompt", tokens: summary ? 10985 : 10413, kind: "used" },
        { name: "System tools", tokens: summary ? 29675 : 17692, kind: "used" },
        { name: "System tools (deferred)", tokens: summary ? 32048 : 20104, kind: "used", isDeferred: true },
        { name: "Custom agents", tokens: summary ? 1513 : 1603, kind: "used" },
        { name: "Memory files", tokens: summary ? 1506 : 1651, kind: "used" },
        { name: "Skills", tokens: 9942, kind: "used" },
        { name: "Messages", tokens: summary ? 89383 : 101703, kind: "used" },
        { name: "Autocompact buffer", tokens: 33000, kind: "buffer" },
        { name: "Free space", tokens: 223996, kind: "free" },
      ],
    },
  };
}

test("countedRows are the used categories that load before the first message, and nothing else", () => {
  assert.deepEqual(countedRows(probeContext("full")), [
    { name: "System prompt", tokens: 10413 },
    { name: "System tools", tokens: 17692 },
    { name: "Custom agents", tokens: 1603 },
    { name: "Memory files", tokens: 1651 },
    { name: "Skills", tokens: 9942 },
  ]);
  for (const input of [undefined, null, {}, { breakdown: {} }, { breakdown: { categories: [] } }]) assert.deepEqual(countedRows(input), []);
});

test("a summary reading with the counted startup rows has the counted startup and conversation, and the same total", () => {
  const summary = probeContext("summary");
  const full = probeContext("full");
  // As the summary has it, the startup part is 12k high and the conversation 12k low.
  assert.deepEqual(readContext(summary).parts, { startup: 53621, conversation: 89383, free: 223996 });
  assert.deepEqual(readContext(full).parts, { startup: 41301, conversation: 101703, free: 223996 });

  const put = readContext(withCounted(summary, countedRows(full)));
  // The counted split, to the token, and the figures that were right in both stay as they were.
  assert.deepEqual(put.parts, readContext(full).parts);
  const was = readContext(summary);
  assert.equal(put.tokens, was.tokens);
  assert.equal(put.pct, was.pct);
  assert.equal(put.point, was.point);
  assert.equal(put.state, was.state);
  // Without the context's own tokens (right after a summary) the used total is the same, so the figures agree there too.
  assert.equal(readContext({ ...withCounted(summary, countedRows(full)), tokens: undefined }).tokens, 143004);
});

test("a category the counted rows do not name keeps its estimate, and the input is left as it was", () => {
  const summary = probeContext("summary");
  summary.breakdown.categories.splice(6, 0, { name: "MCP tools", tokens: 4000, kind: "used" });
  summary.breakdown.categories.find((one) => one.name === "Messages").tokens = 85383;
  const before = JSON.stringify(summary);
  const put = withCounted(summary, countedRows(probeContext("full")));
  assert.equal(put.breakdown.categories.find((one) => one.name === "MCP tools").tokens, 4000);
  assert.equal(put.breakdown.categories.find((one) => one.name === "Messages").tokens, 97703);
  assert.equal(readContext(put).parts.startup, 45301);
  assert.equal(JSON.stringify(summary), before);
});

test("nothing is put in place when nothing was counted, or when there is no Messages row to take up the difference", () => {
  const summary = probeContext("summary");
  for (const counted of [undefined, null, []]) assert.equal(withCounted(summary, counted), summary);
  assert.equal(withCounted({ tokens: 5 }, countedRows(probeContext("full"))).breakdown, undefined);
  // A fresh session has no Messages row yet: the estimates stand rather than the total moving.
  const fresh = probeContext("summary");
  fresh.breakdown.categories = fresh.breakdown.categories.filter((one) => one.name !== "Messages");
  assert.deepEqual(countedCategories(fresh.breakdown.categories, countedRows(probeContext("full"))), fresh.breakdown.categories);
  // The Messages row never goes below nothing (here the count finds more at the start than the estimate did).
  const small = probeContext("full");
  small.breakdown.categories.find((one) => one.name === "Messages").tokens = 100;
  assert.equal(countedCategories(small.breakdown.categories, countedRows(probeContext("summary"))).find((one) => one.name === "Messages").tokens, 0);
});

test("with auto-compact off Claude Code names no threshold, and there is no summary point", () => {
  // What Claude Code sent for a 1M window with auto-compact off: no threshold, and a buffer of 3,000.
  const off = {
    tokens: 250000,
    window: 1000000,
    breakdown: {
      maxTokens: 1000000,
      rawMaxTokens: 1000000,
      percentage: 25,
      isAutoCompactEnabled: false,
      categories: [
        { name: "System prompt", tokens: 10000, kind: "used" },
        { name: "Messages", tokens: 240000, kind: "used" },
        { name: "Compact buffer", tokens: 3000, kind: "buffer" },
        { name: "Free space", tokens: 747000, kind: "free" },
      ],
    },
  };
  const reading = readContext(off);
  assert.equal(reading.point, null);
  assert.equal(reading.pct, 25);
  assert.equal(reading.state, "plenty");
  // The state follows the window instead: 80% of it is soon.
  assert.equal(readContext({ ...off, tokens: 800000 }).state, "soon");
  assert.equal(readContext({ ...off, tokens: 950000 }).state, "next");
  // No point, no runway.
  assert.equal(runway([100000, 200000, 300000], reading.point), null);
  // The same breakdown with auto-compact on is the old reading: the threshold, or the window less the buffer.
  const on = { ...off, breakdown: { ...off.breakdown, isAutoCompactEnabled: true } };
  assert.equal(readContext(on).point, 997000);
  assert.equal(readContext({ ...on, breakdown: { ...on.breakdown, autoCompactThreshold: 900000 } }).point, 900000);
});

test("with neither a threshold nor a buffer the point is the window less the 33k Claude Code keeps", () => {
  const context = probeContext("full");
  context.breakdown.categories = context.breakdown.categories.filter((one) => one.kind !== "buffer");
  delete context.breakdown.autoCompactThreshold;
  assert.equal(readContext(context).point, 367000);
  // A window too small to hold the buffer is its own point.
  assert.equal(readContext({ tokens: 10, window: 20000, breakdown: { maxTokens: 20000, categories: [] } }).point, 20000);
});
