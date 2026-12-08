# Report sections, in detail

This file lists every report section at a glance, then every table
each `build_section(...)` function produces today. It also covers the
TTL section's utilisation metrics, the recommendations, and a worked
example against a real, scrubbed transcript. [`cli.md`](cli.md) lists
the commands that print them.

`report.build_report` assembles these sections into one `ReportModel`,
in this order: `overview`, `usage`, `elasticity` (only under
subscription billing with usage-log readings), `sessions`, `recache`, `ttl`,
`limits`, `carry`, `compaction_sim`, `plan_handoff`, `model_swap`, `waste`,
`compactions`, `agent_startup`, `agents`, `run_split`, `hooks`, `quality`, `workstyle`, `habits`,
`rework`, `prompting`, `workflows`, `phases` (CLI only with `--phases`; the dashboard always has it), `config` (only when config
snapshots exist), `context_budget`, `tool_search`, `capture`, `cost_record`, `scorecard`, and
`baseline_comparison` (only with `--baseline`). `claudeglass
report` prints it. This file groups sections by topic, so its order
differs.

These sections are not part of the assembled report: `config_diff`,
`compare`, `reconcile` and `team_report` (each printed by its own
subcommand), and `usage_windows` and `savers` (no subcommand prints
them yet; call their `build_section` directly).

Table names below are the exact `Table.name` values. A table's CSV
export is `<section key>__<table name>.csv`, and a recommendation's
evidence cites it by section key and table name. Each section can also
be produced by calling the named module's own `build_section` function
directly against `TranscriptResult`/`SessionRecord` objects from
`parse_transcript`, which is what the worked example at the end of this
file does.

## Sections at a glance

`python -m claudeglass report` prints every section below, in the
order of this table: Markdown by default, or `--json`, `--html` and
`--csv-dir` for the other formats (see [`cli.md`](cli.md#report)). Each
section is also, on its own, a `build_section(...)` function returning a
`Section` of `Table`s ([`model.py`](../src/claudeglass/model.py)),
fully tested and runnable from a short Python script against your own
transcripts. That is how the [worked example](#worked-example) was made,
and it's still useful when you want one section by itself.

| Section key | Title | Module | What it answers |
|---|---|---|---|
| `overview` | Overview | `report.py` | corpus-wide totals (sessions, transcripts, turns, the four raw token counts, cost, cache-read cost share, cache ROI) plus a per-model breakdown |
| `usage` | Usage | `usage.py` | day/week/month/project/entrypoint cost and token breakdowns, plus five-hour usage blocks (subscription billing only — see [`reference.md`](reference.md#what-it-reads-and-what-it-cant)) |
| `elasticity` | Elasticity | `elasticity.py` | how many percentage points of a subscription's 5-hour/7-day/spend-limit window one million tokens (or one list-price dollar) is actually worth, measured from this machine's own usage-log samples — subscription billing only, and only when a usage log exists (see [`elasticity.md`](elasticity.md)) |
| `sessions` | Sessions | `classify.py` | mode (interactive/long-agentic/overnight/one-shot/mixed) and purpose (docs/refactor/test-triage/...) per session, with the evidence that produced each classification |
| `recache` | Re-cache events | `recache.py` | which turns paid to re-write a prefix that should have been a cache hit, why, and what it cost — see [`concepts.md`](concepts.md#3-cache-rebuild-definitions-and-signatures) |
| `ttl` | Cache TTL break-even | `ttl.py` | per agent type: observed cost vs. simulated 5m-only/1h-only cost, plus the utilisation metrics below |
| `limits` | Usage limits | `limits.py` | usage-cap pauses (5-hour/weekly), harness-forced subagent terminations, and the desktop app's resume pings, as first-class attributable facts instead of behavioural noise — see [`limits.md`](limits.md) |
| `carry` | Context carry cost per tool | `carry.py` | cost of a tool result riding along in the cached prefix on every turn after the one it entered on, by tool and by agent type, plus the saving a truncation cap would have made — see [`carry.md`](carry.md) |
| `compaction_sim` | Compaction-window sweep | `compaction_sim.py` | modelled cost under other `autoCompactWindow` settings, a fidelity check against each session's actually-configured window, and a conservative "at least W" recommendation — see [`compaction-sim.md`](compaction-sim.md) |
| `plan_handoff` | Building fresh after a plan | `handoff.py` | what the replies after each approved plan would have cost in a fresh session started from the plan alone, the same build at Sonnet's prices, and how each approved plan's build began — see [`plan-handoff.md`](plan-handoff.md) |
| `model_swap` | Model-swap counterfactual | `model_swap.py` | ceiling saving from repricing every already-observed turn one model tier down, per agent type and corpus-wide, and the agents that ran on a larger model than their work needed — see [`model-swap.md`](model-swap.md) |
| `waste` | Wasted-turn spend | `waste.py` | spend on turns whose output was never used (tool error, interrupt, tool denial, harness-killed subagent), by cause, agent type and top session — see [`waste.md`](waste.md) |
| `compactions` | Compactions | `compaction.py` | compaction count, trigger mix, pre/post/dropped tokens, and the re-cache cost of the turn right after each compaction |
| `agent_startup` | Subagent startup | `context_budget.py` | what each agent type is given before its first turn, what it was given but never used, and what every agent type receives alike |
| `agents` | Agents and information flow | `topology.py` | downward cost (briefing/system-prompt writes into each agent type), upward cost (`Agent`/`Workflow` tool-result sizes flowing back), skill roll-ups, spawn-depth chains |
| `run_split` | Splitting long subagent runs | `run_split.py` | what long subagent runs would have cost as several shorter runs, each starting fresh from a short note, at several split intervals, and the interval that saves most per agent type — see [`run-split.md`](run-split.md) |
| `hooks` | Your hooks | `hook_costs.py` | whether each hook you set up works (failed runs and why, relative script paths), what the context it adds costs to keep, what the calls it blocks cost and how often Claude sent them again unchanged, and time waited — see [`hooks.md`](hooks.md) |
| `quality` | Quality signals | `quality.py` | whether the work went well: agent runs that didn't finish or likely ran out of turns, failed tool calls and shell commands, denials, corrections, edits redone, per agent type and per model and effort, with a significance test — see [`concepts.md`](concepts.md#7-quality-signals) |
| `workstyle` | Workstyle | `workstyle.py` | one archetype per session, and the corpus's archetype (the one whose sessions cost the most): `overseer-fanout`, `plan-high-implement-low`, `workflow-heavy`, `effort-varied`, `chat-only`, `single-model`, `mixed` (the fallback when none of the other six match), with the evidence features |
| `habits` | Work habits | `habits.py` | the "Weekly pace" digest (titled with the window you picked), habits worth trying with a saving estimate and evidence, per-task and per-agent setup comparisons, and (once you rate sessions or use `/cg-feedback`) cost per piece of work that met its goal |
| `rework` | Rework after delivery | `rework.py` | how often Claude had to change work it had already delivered, what that cost and why (your feedback, Claude's tag, Haiku's tag, or inferred from the transcript), the mistakes Claude admitted and who caught them, and the rework by week and by how hard the work was — pieces of work are drawn from the transcripts alone (`pieces.py`) |
| `prompting` | How you prompt | `prompting.py` | how often each prompting habit happened, whether or not coaching notes were on (small requests sent one at a time, the same request again, asking how it's going, stopping Claude again and again, big tasks without a plan, vague corrections, huge pastes), what each cost, its trend by week, and how often Claude showed the tip a coaching note asked for |
| `workflows` | Workflows | `workflows.py` | per-run agent count, phase count, duration and cost from `<session>/workflows/wf_*.json` |
| `phases` | Phases | `phases.py` | cost split across DISCOVERY (read/search only), IMPLEMENTATION (real edits or an ordinary shell command), VERIFICATION (a test/build tool, or a scratch-file edit), OTHER — in the CLI's report only when `--phases` is given; the dashboard always builds it |
| `config` | Config | `report.py` via `snapshots.py` | one diff table per config key that changed between two snapshots of the same project (capped at 20 keys), then each project's settings in effect and drift — only present when any `snapshot-config` snapshot exists; when none applies to the projects in the report, it has only a note saying so |
| `context_budget` | Context budget | `context_budget.py` | an estimated breakdown of what a session's context window is spent on before any real work (system prompt and tools, skills, memory files, custom agents, MCP tools), plus ground truth where the statusline logged it |
| `tool_search` | What tool search saves | `tool_search.py` | how many tool definitions MCP tool search kept out of each request, by MCP server, what that saved at each reply's own cache rate, and the net after the name list and the replies that only searched; and every MCP server, whether Claude used it and what keeping it cost — see [`tool-search.md`](tool-search.md) |
| `capture` | Capture | `habits.py` | what metrics capture has cost since it was turned on, measured from the transcripts, and what the habits and feedback that depend on it are worth a week — see [`capture.md`](capture.md) |
| `cost_record` | Claude Code's own cost record | `reconcile.py` | whether ClaudeGlass's cost matches what Claude Code itself recorded for the same sessions, over the same span, with the known reasons they differ split out — on Data quality, and `claudeglass check cost-record` |
| `scorecard` | Scorecard | `scorecard.py` | five 1-5 levels (cache efficiency, context hygiene, agent efficiency, config fit, data quality) plus an overall level (the minimum of the first four, never an average) |
| `baseline_comparison` | Baseline comparison | `report.py` via `baseline.py` | before/after the last captured onboarding baseline, plus a per-mode breakdown — only present when `--baseline` resolves one (added unconditionally, even on the single-section subcommands) |

Two more parts of the report aren't sections, so they aren't in the
table. [Recommendations](#recommendations-recommendpy) is its own
`ReportModel.recommendations` list, and [Diagnostics](#diagnostics-reportmodeldiagnostics)
(parse-quality counters) is `ReportModel.diagnostics`, which every
renderer prints directly rather than as a table.

`config-diff --key K` prints one standalone plain-text table from
`snapshots.build_config_diff_table` (see [`config_diff`](#config_diff-snapshotspy)).
It doesn't go through `build_report`, so it isn't the same code as the
report's own `config` section.

## `overview` (`report.py`)

- `totals` — one `metric`/`value` row per corpus-wide total: sessions,
  top-level/subagent transcripts, workflow runs, priced turns, the four
  raw token counts (`input_tokens`, `cache_creation_tokens`,
  `cache_read_tokens`, `output_tokens`), the two derived totals from
  [Concepts section 1](concepts.md#1-the-two-token-totals)
  (`usage_tokens`, `new_tokens`), `total_cost_usd`,
  `cache_read_cost_share_pct` (cache-read cost as a percentage of total
  cost), `cache_roi` (from `ttl.py`'s cache-economy totals — see
  [`ttl_cache_economy`](#ttl-utilisation-metrics) below), and two
  top-level-only context figures: `top_level_median_ctx` and
  `top_level_turns_ctx_ge_200k_pct` (the share of top-level turns at
  200,000 tokens of context or more).
- `by_model` — turns, the four raw token counts and cost, one row per
  model id, sorted by cost descending.

## `usage` (`usage.py`)

Finance/enterprise-facing breakdowns by calendar period, project,
entrypoint, and (subscription billing only) a fixed 5-hour local-calendar
block grid — see [what it reads, and what it can't](reference.md#what-it-reads-and-what-it-cant)
for the billing-mode distinction every money column in this section
respects.

- `by_day` / `by_week` / `by_month` — period x model:
  turns, tokens, cost. The period key is computed in `config.tz` (falling
  back to the machine's own local zone). The dashboard's daily spend chart
  counts the same local days.
- `by_project` — sessions and cost per project slug.
- `by_entrypoint` — transcripts, turns, tokens, cost per
  `entrypoint` (e.g. `claude-desktop`, `claude-code`).
- `five_hour_blocks` — sessions, turns, tokens, cost per fixed
  00:00/05:00/10:00/15:00/20:00-local block, populated only when
  `config.billing == "subscription"` (a genuine per-account rolling
  5-hour window can't be observed from transcripts alone, so this is a
  documented, deterministic proxy grid instead); under `"api"` billing
  the table is empty with a one-line note explaining the skip.
- `pricing_unknown_models` — one row per model id that `pricing.toml`
  has no price for: `model_id`, `turns`, `tokens`. Those replies are
  priced at zero. Built by `pricing.PricingCoverage.as_table` from the
  same coverage count behind `meta.pricing.coverage_pct`, and appended
  onto this section by `report.build_report` only when at least one
  reply was unpriced. The `pricing-coverage` recommendation names these
  model ids. Shown on Spend › Usage under More tables.
- `pricing_closest_match` — one row per model id that resolved only via
  `pricing.Pricing.resolve_model`'s longest-registered-id *prefix* step
  (`ResolvedRates.approximate`; not `"exact"`/`"alias"`/`"strip_1m"`, and
  not a `"cloud_strip"` that itself landed on an exact/alias id):
  `model_id`, `priced_as` (the registered id whose rate was used),
  `turns`, `tokens`. These replies count as priced (`coverage_pct`
  treats them as covered), but only at another, similar model's rate —
  make this visible instead of letting a report read as "every model has
  its own price" when `coverage_pct` is 100%. Built by
  `pricing.PricingCoverage.as_closest_match_table`, appended onto this
  section only when at least one reply matched this way, and named by
  the `pricing-coverage` recommendation alongside (or instead of) any
  unpriced model ids. Shown on Spend › Usage under More tables. An id
  that is a newer minor version of its `priced_as` model
  (`pricing.newer_version_of`: `claude-x-5-5` priced as `claude-x-5`)
  gets a table note of its own, and the recommendation words it as
  "There is no rate of its own for X yet, so it was priced as Y; update
  ClaudeGlass or add a models."X" row to pricing.toml". When every
  closest match is a newer version and no model is unpriced, the card's
  title reads "A newer model is priced at an older model's rate", or
  "Newer models are priced at older models' rates" for several.
- `pricing_fast_priced_as_standard` — one row per model id seen with at
  least one reply flagged `usage.speed == "fast"` whose rate card entry
  has no `[models."<id>".fast]` table, so it was priced at that model's
  standard rate instead: `model_id`, `turns`, `tokens`. Built by
  `pricing.PricingCoverage.as_fast_priced_as_standard_table`, appended
  onto this section only when at least one such reply exists. Shown
  on Spend › Usage under More tables.
- `pricing_fast_applied` (PROF-08) — the mirror image of the table
  above: one row per model id seen with at least one reply *actually*
  billed at its `[models."<id>".fast]` rate: `model_id`, `turns`,
  `tokens`, `cost` (what was actually billed), `standard_cost` (what the
  same replies would have cost at that model's standard rate instead,
  with the flat per-request server-tool fee — never scaled by the fast
  multiplier — added back unscaled on both sides). Built by
  `pricing.PricingCoverage.as_fast_applied_table`, appended onto this
  section only when at least one such reply exists. Shown under
  More tables on Spend › Usage; read by `whatif._fast_mode` to price a
  profile's `fastMode = false` candidate.
- `cache_ground_truth` (S1-exports) — one row per session: `session_id`,
  `rows_logged`, `warm_share` (percentage of *logged rows* — statusline
  refreshes, not wall-clock time — where `statusline.py`'s real,
  non-estimated `prompt_cache.warm` was `true`; refreshes aren't evenly
  spaced in time, so this can diverge from the share of wall-clock
  session time spent warm), `misses` (the peak/max `prompt_cache.misses`
  observed), `top_miss_causes` (a short `cause:count` summary, e.g.
  `ttl:2, tools:1`), and `mean_recache_tokens_if_cold`. Built by
  `statusline.py`'s `build_cache_ground_truth_table` from the usage-log
  CSV's `cache_*` trailing columns and appended onto this section by
  `report.build_report` only when it is given `usage_log_rows` (see
  below) — absent otherwise, same as `context_budget_statusline`.
  `top_miss_causes` (fix for review finding 5) is read from the wire's
  own cumulative `prompt_cache.miss_causes` per-cause counts (persisted
  as the `cache_miss_causes` column) whenever a session's log carries
  that field, rather than counting the sticky `last_miss_cause` once per
  logged row — the old approach re-counted one real miss on every quiet
  subsequent refresh, since `last_miss_cause` stays set until the next
  miss. Logs with no `cache_miss_causes` data at all (old-format rows)
  fall back to counting `last_miss_cause` only on a row where
  `misses` genuinely increased over the previous row for that session.

Every money column's label switches to "Cost (list-price equivalent)"
under subscription billing, and a section note repeats that these are
not real invoice lines.

## `sessions` (`classify.py`)

- `sessions_by_mode` — sessions, turns, subagents, median span and
  median human prompts per `mode`. First match wins, in this order:
  `overnight` (Claude worked for two hours or more inside the local
  22:00-07:00 window while you were away, and at least 30% of its working
  time was at night), `long-agentic` (a self-chained run, or subagents or
  at least 30 turns with at most 10 human prompts), `interactive` (median
  gap between your messages under 5min with at most 2 subagents),
  `one-shot` (you typed at most one message and Claude replied), else
  `mixed`. A section note states the overnight window and the work it
  asks for.

  The stored word stays as it is; the tables and the dashboard show a
  name: "Interactive", "Long autonomous run", "Overnight (unattended)",
  "One-shot", "Mixed" and "Not classified". The help reads: "Overnight:
  Claude worked on its own for two hours or more at night while you were
  away." and "One-shot: one request (yours or a scheduled task's), then
  Claude worked with no more messages from you." The dashboard's
  Sessions list, its override menus and its session chart use the same
  words (`SESSION_WORDS` in `service/static/charts-types.js`, held to
  `helptext.py` by `tests/test_service_static.py`).

  *Working time* is the main session's and every subagent's replies, a
  reply joined to the one before it when they are 10min apart or less
  (`activity_idle_s`); a lone reply adds none. *Away* is the time between
  two of your messages more than an hour apart (`away_gap_s`), once any
  usage-limit pause in the gap is taken out, plus the time after your last
  message. The messages that count are the ones you typed: lines, answers
  to a plan, and messages you typed while Claude was working. A silence of
  4h or more (`dormant_gap_s`) with no work in it is a session you came
  back to another day: it is left out of the longest gap between your
  messages and of the `multi_day` flag, and counted in `resumed_gaps`.
  The thresholds are `overnight_active_s` (7200), `overnight_night_share`
  (0.3), `activity_idle_s` (600), `away_gap_s` (3600), `dormant_gap_s`
  (14400), `overnight_night_start_hour` (22), `overnight_night_end_hour`
  (7) and `multi_day_span_s` (86400), set under `[thresholds.classify.mode]`
  in `config.toml`. The older `overnight_span_s`, `overnight_gap_s` and
  `overnight_night_turn_share` are read and ignored. The night is the
  local one, and a clock change inside it is followed.
- `sessions_by_purpose` — the same columns by `purpose`. First match
  wins, in this order: `local-llm-pipeline`, `workflow-run`, `review`,
  `test-triage`, `planning`, `docs-or-light-edit`, `refactor`,
  `agent-fanout`, else `general-dev`. While metrics capture is on, the
  kind of task Claude reported (`task=`) for at least half of a
  session's tagged messages (two or more) decides the purpose where it
  maps one to one: `review`, `test` (`test-triage`), `plan`
  (`planning`), `docs` (`docs-or-light-edit`) and `refactor`. The two
  structural purposes, `local-llm-pipeline` and `workflow-run`, still
  win.
- `sessions_detail` — the 50 most recently started sessions, one row
  each: project, mode, purpose, sources (whether each came from a
  `sessions.toml` override, the rule engine, or for the purpose, the
  task Claude `reported`), start time, span, turns and subagent count.

Per-session `mode`/`purpose` overrides live in
`<config-dir>/sessions.toml` (`<config-dir>` defaults to
`~/.claude/claudeglass`) and always win over the rule engine
(`config.load_session_overrides`). Tags set in the dashboard's session
drawer (Spend › Sessions) win over `sessions.toml`, in the dashboard and
in the CLI's `report`, `compare` and `config-diff`, which read them from
`<config-dir>/service.db` without writing to it
(`service.store.read_session_marks`).

## `recache` (`recache.py`)

Definitions: [Concepts section 3](concepts.md#3-cache-rebuild-definitions-and-signatures).

- `recache_summary` — transcripts, priced turns, re-cache turns and
  share, cache-creation tokens (re-cache vs. all), avoidable cost, and
  `unavoidable_limit_expiry_cost_usd` (re-cache turns right after a
  usage-limit pause, kept out of avoidable cost).
- `recache_signature_split` — `limit-expiry` (the gap spanned a
  usage-limit pause), `post-compaction` (the first reply after a
  conversation summary), `full-expiry` (the wait reached the cache
  lifetime, or the turn read only the start every session shares) and
  `prefix-invalidated` (part of the session was read, or the API itself
  said the messages, system prompt, tools or model changed, however
  short or long the wait was), classified in that order: turns,
  cache-creation tokens, avoidable cost, median ctx, median gap, and
  `api_cause`, the reasons the API gave
  (`message.diagnostics.cache_miss_reason`, as `tools_changed 3,
  messages_changed 1`; empty when Claude Code logged none). Every
  cause table below leaves `limit-expiry` turns out.
- `recache_gap_buckets` — re-cache turns and their control-group share
  (all priced turns), bucketed by inter-turn gap (`<1m`, `1-5m`, `5-15m`,
  `15-60m`, `>60m`, `unknown`), both by turn count and by cache-creation
  token volume — the control columns are what make an over-representation
  claim evidence rather than noise.
- `recache_preceding_tool` — the same shape, bucketed by the tool that
  immediately preceded the re-cache turn.
- `recache_top_command_prefixes` — the top preceding Bash/PowerShell
  command prefixes (≤40 chars) among re-cache turns.
- `recache_primary_cause` — re-cache turns and cache-creation tokens by
  `preceding_primary` event kind, each row's turn/token share compared
  against its control share, with an explicit
  "over-representation" column (`share - control_share`).
- `recache_primary_cause_prefix_invalidated` — the same, restricted to
  `prefix-invalidated` turns, with shares taken within that subset.
  Full-expiry turns are left out because their cache had fully expired
  whatever preceded them; a prefix-invalidated turn is the one a
  preceding event can actually explain.
- `recache_event_cooccurrence` — every event kind's presence (not just
  the precedence-resolved primary) among re-cache turns vs. control, so
  the precedence order never hides a contributing cause.
- `recache_attachment_subsplit` — attachment `subkind` breakdown for
  `prefix-invalidated` turns specifically.
- `recache_by_agent_type` — priced turns, re-cache turns and share,
  cache-creation tokens, avoidable cost, per agent type (`"top-level"`
  for the main conversation).
- `recache_huge_context` — turns whose context reached 80% of the
  point where their session summarises, and their share of total
  cache-read volume. That point is the session's window less 33,000
  tokens: its auto-compact window, else the window Claude Code picks for
  the model (`pricing.default_compact_window`: from Claude Code 2.1.334,
  400,000 on current 1M-context models, else the model's own context
  window). A turn counts at `huge_ctx` (default 200,000 tokens) when
  neither is known. A context-hygiene metric, not a pricing surcharge
  (current-generation models bill the full context window at standard
  rates).
- `recache_by_group` — only with `report --group-by`: the
  `recache_summary` columns, one row per group.
- `measured_miss_causes` — only when the usage-log CSV carries the
  statusline's cache-miss causes: the main session's cache misses by the
  cause Claude Code itself reported (misses, share, sessions), to set
  beside the causes inferred above.

## `ttl` (`ttl.py`)

Simulation assumptions: [Concepts section 4](concepts.md#4-ttl-simulation-assumptions).

- `ttl_by_agent_type` — per agent type and `"top-level"`: spawns, priced
  turns, observed 5m/1h mix, gaps > 5min, gaps > 60min, limit gaps, gap
  p50/p90, cost observed / all-5m / all-1h, best policy, delta vs. best
  (USD and %), saving if switched, fidelity, unsimulatable and unpriced
  turns, a recommendation string, and the lever (`promptCacheTtl` for
  the top-level row; `subagentPromptCacheTtl` for the `"unknown"` row,
  which has no agent file; otherwise `experimental.cacheTtl` in
  `<agent>.md`, or `subagentPromptCacheTtl` for all subagents). A
  subscription gets the same advice as pay-per-token billing, plus a
  note on what changes while the plan is on usage credits
  ([Concepts section 2](concepts.md#2-how-caching-works-in-claude-code)).
- `ttl_gap_distribution` — inter-turn gap histogram per agent type.

### TTL utilisation metrics

- `ttl_wasted_writes` — per agent type: `writes`, `wasted_writes`
  (never read back before the entry expired), `tokens_written`,
  `tokens_wasted`, `share` (wasted tokens as a percentage of tokens
  written, leaving out each transcript's last write), `usd_wasted`, and
  `terminal_writes` (those last writes, counted separately).
- `ttl_premium_waste` — for turns using a 1h TTL: tokens/USD where the
  extra write premium was never earned back by a hit a 5m TTL would have
  missed (`h1_not_needed_*`) vs. tokens/USD where it was earned
  (`h1_earned_*`) vs. tokens/USD where the 1h entry expired anyway
  (`h1_expired_*`); symmetrically for 5m turns, `m5_fine_tokens` (no
  loss) vs. `m5_loss_*` (expired when a 1h TTL would have survived) and
  `m5_would_expire_tokens` (would have expired under 1h too).
- `ttl_break_even_share` — `premium_all_1h`/`expiry_loss_all_5m` (what
  every write would have cost end to end under each fixed policy),
  `margin` (`expiry_loss_all_5m - premium_all_1h`, positive means 1h
  wins), `in_window_pct` (the prefix-weighted share of gaps between 5
  and 60 minutes) against `break_even_pct` (the share at which 1h starts
  to pay), and a `verdict`: `"marginal"` when the margin is within 5% of
  the larger side or under $1.00, else `"1h pays"` or `"5m pays"`.
- `ttl_near_miss` — turns whose gap fell within `near_miss_window_s`
  (default 60s) of a TTL boundary, on the side that just missed and the
  side that just made it, for both the 5m and 1h boundaries.
- `ttl_addressable_share` — per agent type, re-cache tokens, USD and
  share split by signature: `full_expiry_*` (TTL-addressable: the entry
  expired, so a longer TTL could have kept it) vs.
  `prefix_invalidated_*` (content-addressable: something upstream of
  the cached prefix changed, which no TTL choice fixes). A `full-expiry`
  turn whose wait was shorter than the lifetime the previous call wrote
  (it read only the shared start) counts under `prefix_invalidated_*`,
  since the clock did not expire it.
- `ttl_cache_economy` — per agent type plus an `overall` row:
  `tokens_written`, `tokens_read`, `write_usd`, `read_usd`,
  `uncached_equivalent_usd` (every cache token priced as plain input),
  `net_saving_usd` (uncached-equivalent minus write and read USD), and
  `cache_roi` (net saving divided by write USD) — a standalone "is
  caching worth it at all" number.

Fidelity self-check: `ttl.dominant_ttl`/`ttl.fidelity` replay the
simulation at a transcript's own dominant observed TTL and compare it to
observed cost; `TtlThresholds.fidelity_warn_pct` (default 10.0) is the
flag threshold `build_section` applies per agent type.

## `limits` (`limits.py`)

Full field-by-field contract: [`docs/limits.md`](limits.md#the-limits-report-section).

A usage-cap pause (the harness pausing when the account hits its 5-hour/
weekly limit), a harness-forced early subagent termination, and the
desktop app's resume ping, turned into first-class facts rather than
behavioural noise (see `docs/limits.md`'s module-docstring summary for
why an unattributed pause otherwise misreads as an ordinary long idle
gap in `recache`/`ttl`/`sessions`).

The section counts **stops**, not lines: one stop writes a storm of limit
lines, so lines are kept as "limit messages" (see "Limit stops" in
`docs/limits.md` for the key that groups them).

- `limits_summary` — one "all" row, leading with 5-hour and weekly
  stops (and how many weekly stops stopped work), days covered,
  sessions affected, and agents cut off (direct and workflow, with their
  spend), then limit messages (session + weekly split), resumes, agents
  terminated (and by rate limit specifically), pause count/total time,
  and the cache-creation tokens/write cost paid by the turn immediately
  following each pause. The dollar figures count runs since
  `current_since` (18 Sep 2026 by default).
- `limits_stops_rollup` — one "all" row for the 5-hour stops since
  `current_since` (weekly stops only when no 5-hour stop counts): the
  list-price spend in their windows, the main, direct-agent and
  workflow-agent shares, the largest cost centre, and the share of spend
  that ran while 3 or more agents were active beside the same share
  across all work.
- `limits_stops` — "Your recent limit stops", newest first: kind, reset
  time, minutes before the reset, list-price spend in the limit's window,
  the three shares, the burst share, the top two agent type and model
  family pairs, whether the stop stopped work and the agents it cut off
  (see "Spend before a stop" in `docs/limits.md`).
- `limits_hits_by_kind` — `session_limit`/`weekly_limit` message counts
  and share.
- `limits_agent_terminated` — `rate_limit`/`other` termination counts
  and share.
- `limits_pauses` — corpus-wide pause count/total/mean duration.
- `limits_reset_hour_histogram` — count and share of limit stops by
  local hour of day (0-23), one per stop. Its advice shows only when one
  hour holds 3 or more stops and 30% or more of them.
- `limits_wake_gaps` — what lay between consecutive limit lines in main
  sessions: typed, resume, scheduled, agent notice, only `isMeta` lines,
  other.
- `limits_by_agent_type` — "Who got the limit message": per-agent-type
  roll-up of limit messages received, resumes, terminations, pause
  count/total/median/max, and the post-pause cache-creation tokens/cost.
- `limits_csv_cross_check` — transcript-derived stop counts vs.
  `usage-log.csv`'s own exhaustion-row counts for `five_hour`/
  `seven_day`, appended as an extra table on this section only when
  `<config_dir>/usage-log.csv` holds at least one `five_hour`/`seven_day`
  row for a session in the report (same "extra table bolted on"
  convention `cache_ground_truth` uses for the `usage` section above).
  `build_report` reads those rows from the log file itself
  (`limits.read_usage_log_rows`), because the status-line reader behind
  `usage_log_rows` keeps only context-window rows.

`scorecard.py`'s `cache_efficiency` dimension excludes the portion of
re-cache share already known to be pause-forced
(`ScorecardInputs.limit_recache_share_pct`); `data_quality` notes the
count of sessions with at least one pause
(`ScorecardInputs.limit_pause_sessions`) and, separately, the count of
turns counted as priced above that were only priced by closest match
rather than their own model's rate
(`ScorecardInputs.closest_match_turns`, from
`pricing.PricingCoverage.closest_match_turns` — see the `usage`
section's `pricing_closest_match` table above). Neither note changes
the `pricing_coverage_pct` metric or level itself, which already counts
a closest-match turn as priced. `recommend.py`'s `limit-pressure` rule
fires off this section's own `limits_summary` counts: five-hour stops per
week (`limit_pressure_min_episodes`, default 2), a weekly stop that
stopped work, or an agent cut off by a limit. Its card names the largest
cost centre from `limits_stops_rollup`.

## `carry` (`carry.py`)

Full field-by-field contract: [`docs/carry.md`](carry.md#the-carry-report-section).

Every other section prices a tool result once, at the turn it entered
context. `carry` prices it again for every later turn it keeps riding
along inside the cached prefix — re-read at the flat `cache_read` rate,
or re-written at a `cache_write_5m`/`cache_write_1h` rate on a re-cache
— until a `COMPACT_BOUNDARY` drops it or the transcript ends.

- `carry_by_tool` — per tool name: carried-result count, tokens
  entered, mean turns carried, carry tokens, carry cost, and that
  tool's carry-token share of the corpus's total cache volume (an
  attribution share, not a partition — rows need not sum to 100%,
  since one physical cache read carries every still-live result in
  that turn's prefix at once).
- `carry_by_agent_type` — the same roll-up keyed by agent type
  (`"top-level"` for the main session).
- `carry_top_results` — the single most expensive individual carried
  results corpus-wide: tool name, agent type, tokens, turns carried,
  cost — no content, path, or command.
- `carry_truncation_savings` — for each configured cap in
  `CarryThresholds.truncation_tokens` (default 2,000 and 8,000 tokens):
  how many carried results exceed it and the exact tokens/USD saved had
  every one been capped there, computed by linear scaling rather than
  re-simulation (carry cost is exactly proportional to a result's own
  token size for a fixed run of later turns).
- `carry_output_cap_savings` — the same saving for each output-cap
  setting the tool-output check suggests (`BASH_MAX_OUTPUT_LENGTH` at
  15,000 characters over Bash and PowerShell results,
  `MAX_MCP_OUTPUT_TOKENS` at 10,000 tokens over MCP results), with what
  carrying the results it covers cost. `carry_by_tool` and
  `carry_by_agent_type` also carry `saving_if_capped_usd`, each row's own
  saving at `big_result_tokens`.

`recommend.recommend()` runs the `tool-output-carry` rule
(`carry.RULES`). It fires when a tool's carry-token share of cache
volume is more than `CarryThresholds.carry_share_pct` (default 25%) on
at least `min_sample_results` (default 5) carried results. Its action
names a workflow lever (truncate long Bash/PowerShell output, prefer
`Grep` over `Read`, cap agent report length) and cites that tool's own
`saving_if_capped_usd` (its results capped at `big_result_tokens`,
default 8,000) as the projected saving.

## `compaction_sim` (`compaction_sim.py`)

The `autoCompactWindow` sweep: full write-up and worked example in
[`docs/compaction-sim.md`](compaction-sim.md).

- `compaction_sim_by_window` — top-level sessions only, one row per
  candidate window (100k/150k/200k/250k/300k/400k/500k/600k/700k/800k/
  900k/967k/`none`; the windows above 500k are for the natively
  1M-context models): simulated compactions per session, mean ctx, total
  cost, and delta vs. the observed (`none`) cost in USD and percent —
  **negative delta means cheaper**, the opposite sign convention to
  `ttl`'s own delta columns (see the module docstring for why). A window
  at or above the one a session ran under replays unchanged (a real
  compaction is kept and the context never reaches the candidate's
  trigger), so those rows equal `none`. The last column, `within_limit`,
  says whether the window summarises no more often than
  `max_compactions_per_session` (2): the compaction-window rule, the
  what-if, the dashboard's savings lever and its summary-size chart offer
  only a window within the limit. A window fires 33,000 tokens (Claude
  Code's own buffer) below itself unless the corpus's real automatic
  summaries under a known window say otherwise; precomputed ones do not
  count toward that gap.
- `compaction_sim_by_agent_type` — every agent type's (`"top-level"` and
  each subagent type) sessions, observed cost, best candidate window,
  its cost, the saving vs. observed (0 floor), the delta in percent, and
  a recommendation string naming the window. Only the `"top-level"` row
  says to set it: the window is one setting for the whole session.
- `compaction_sim_by_task` — the same best-window roll-up as
  `compaction_sim_by_agent_type`, keyed by the kind of task metrics
  capture reported (`task=`) instead of agent type, main sessions only.
  A task appears only once at least `MIN_TASK_SESSIONS` (5, mirroring
  `habits.MIN_GROUP`) main sessions reported it (EST-P8).
- `compaction_sim_fidelity` — for each top-level session whose project
  snapshot carries a known configured `autoCompactWindow`: that
  configured window, the simulated cost at it, the observed cost, and
  the fidelity gap in percent. A gap above
  `CompactionSimThresholds.fidelity_warn_pct` (default 10%) says the
  model's assumptions don't hold for that session.

A simulated compaction fires at the window less this corpus's own
trigger reserve (median `window − preTokens` across real auto
compactions under a known window), and resets context to the session's
own starting context plus a summary of this corpus's median `postTokens`.
It charges the summary request (never logged in the transcript, output
at the median of the real ones the parser estimated) and the reply after
it re-caching its whole context, with the share of the starting context
real compactions still read from cache read, not written. Files re-read after a summary aren't charged by the sweep. A
real, already-observed compaction is kept as-is under every candidate
window rather than re-simulated, so a window above the one a session ran
at costs what it did: raising the window can't be tested. Main sessions a
scheduled or looped task started, with no message of yours, are not
replayed (they never compact), and the `compactions` section leaves them
out too.

`recommend.recommend()` runs the `compaction-window` rule (lever
`autoCompactWindow`, category `settings`). It names a floor ("at least
W"), not a single best window: the smallest window with at most 2
simulated compactions per session whose saving, after a rediscovery
cost (this corpus's median post-compaction re-cache write cost per
redundant read in `topology_redundant_reads`), is still more
than 5% of observed cost (`1 - switch_pct`) and more than $1.00
(`switch_usd`). The action says the figure is modelled, not observed.
See [`docs/compaction-sim.md`](compaction-sim.md#the-report-section).
Its change goes to the file that sets the window (a project's local file
too), never a project's in a view of several projects, and it says a
model's own window wins only when that window is in the same file or a
higher one. The Overview compaction check's fix goes to the same file
with the same note; under a managed window it asks your administrator.
When a project or managed file's own window for the main session's model
decides (`goals.main_own_window`), both change that entry there instead.
The note's last sentence says how to change a model's own window in the
file that holds it: /autocompact for your user file, an edit of the entry
for a project file, your administrator for managed settings. A managed
flat window carries no note unless the own window is managed too.
Once the sweep has priced the main sessions, `compaction-churn` is
dropped and `long-context-share` keeps only its workflow advice, whether
or not `compaction-window` fires: the replay is the one answer on the
setting.

## `plan_handoff` (`handoff.py`)

Full write-up: [`docs/plan-handoff.md`](plan-handoff.md). Main sessions
only; scheduled ones are left out.

- `plan_handoff_summary` — one row (`main sessions`): main sessions,
  sessions with an approved plan, sessions where a fresh start pays,
  the median planning context those plans kept, the saving (an upper
  bound) and its share of main-session cost, main-session cost, and
  the replies after approved plans priced as they ran (`build_usd`) and
  at Sonnet's prices (`build_usd_sonnet`, `null` when the rate card has
  no `sonnet` alias).
- `plan_handoff_by_session` — one row per session with an approved plan,
  largest saving first (top `plan_handoff_top_n`, default 20): approved
  plans, the most context any of them would have dropped, replies after
  them, whether any counts, the saving, and its build replies and cost
  at both prices.
- `plan_handoff_approvals` — one row for each way a build began
  (`kept`, `cleared`, `handoff`; a row is left out with no approvals):
  the plans you approved, in the dialog or by typing (a decline you
  answered with a go-ahead counts), how many by typing, the planning
  context the builds carried, their replies, the context a typical reply
  read, the cost per reply and the cost in all. A build is `cleared`
  when a `/clear` came within 60 seconds of the approval and `handoff`
  when a new session of the same project, begun within an hour, opens
  with the plan; any other build is `kept`. Counts and amounts only; the
  opening message is read in memory and only a flag is kept. The
  Builds after a plan check reads it. See
  [`plan-handoff.md`](plan-handoff.md#how-each-build-began). The tuning
  export's `prompting.plans.builds` holds the same counts and list-price
  amounts for each way, and the Overview's **More detail** links here
  as "How the build began".

`recommend.recommend()` runs the `plan-handoff` rule (`handoff.RULES`,
category `workflow`, no lever, no setting change). It fires when at
least `plan_handoff_min_sessions` (default 3) sessions have a plan that
counts and the saving is at least `plan_handoff_min_saving_share_pct`
(default 1%) of main-session cost. Its action says to `/clear` and
carry out the plan file, and that `/branch` saves nothing because it
copies the whole conversation. Its saving overlaps with
`compaction-window`'s, so the Overview's available saving doesn't add
it on top.

## `model_swap` (`model_swap.py`)

Full contract: [`docs/model-swap.md`](model-swap.md).

For each agent type (and the top-level conversation), reprices every
already-observed priced turn at every model `pricing.toml` carries —
same tokens, same observed 5m/1h cache-write split, same `price_turn`
the rest of the engine uses — and reports the ceiling saving from
moving one tier down (fable -> opus -> sonnet -> haiku, via
`workstyle.model_tier` and `Pricing.aliases`, never a hardcoded id).
Every figure is a price ceiling at today's usage shape, not a
prediction: a smaller model may need more turns or fail the task
outright, and neither possibility is priced here. With metrics capture
on, the agent type's `habits_agents` row is cited as evidence (the
share of its work Claude reported easy, the share of its calls that
were a single read-only look, and its calls before the first edit), and
the merged suggestion leaves out an agent whose work was mostly reported
hard, or that was retried for the model (`habits.unfit_agents`, used by
`advice._merge_model_tier` and the Models quick action). None of these
changes a figure.

- `model_swap_by_agent_type` — spawns, priced turns, unpriced turns
  (unknown model), observed model, observed cost, a `Cost at
  <model-id>` column per model in the rate card, the best cheaper
  alternative (model id and label), and the ceiling saving in USD and
  %. A row's alternative is empty and its saving `0.0` whenever the
  observed model is already the cheapest available, its own volumes
  already beat the next tier down, or the family/tier can't be
  determined — the table never implies a saving where none exists.
  Each row also carries the `lever` to change. A subagent's saving and
  alternative cover only the runs its agent file's `model:` line
  decides (`model_swap.model_set_by`): runs a workflow script started,
  or given a model when they started, keep that model whatever the
  file says. Additive columns: `lever_runs`, `lever_priced_turns`,
  `lever_model`, `lever_cost` (those runs), `workflow_runs` and
  `spawn_model_runs` (the rest). Spawns, observed cost and every `Cost
  at` column still cover every run. Two more states: `set_elsewhere`
  (no run followed the file) and `no_lever` (`workflow-subagent`,
  `fork`, `unknown`).
- `model_swap_summary` — `scope`, `agent_types`, `observed_cost_usd`,
  `cost_after_tier_down_usd`, `saving_usd` and `saving_pct`: the
  corpus-wide ceiling if every subagent type whose agent-file runs are
  on Fable or Opus moved one tier down, priced on those runs only
  (excludes top-level and any Fable/Opus type already cheaper than its
  next tier).
- `model_swap_agent_file_runs` (report tier) — per named subagent type
  with agent-file runs: `runs`, `priced_turns`, `observed_model`,
  `observed_cost` and a `cost_<model-id>` column per model, for those
  runs only. The what-if engine prices a subagent's model from it.
- `model_swap_agent_models` — one row per agent type and finding, for
  agents that ran on a larger model than their work needed. Every agent
  a workflow started is one type, `workflow-subagent`; the main session
  is never in it. Columns: `case` (the row key,
  `<agent type>:<verdict>`), `agent_type`, `verdict` (`inherited`,
  `asked` or `decide-apply`), `runs`, `roles` (role words and their
  counts, such as "implement 4, fix 1"; "other" when no word fits),
  `model`, `cost_usd`, `cost_on_sonnet_usd`, `saving_usd`, `saving_pct`
  (these last three empty for `decide-apply`), `write_turns` (replies
  that wrote files; `decide-apply` counts only writes to code, not to reports, plans or ledgers), `workflow_runs`, `first_seen`, `last_seen`,
  `later_compliant` (later writers on Sonnet or
  smaller: the same kind for `inherited`, the same Agent-tool type
  whose call named the model for `asked`; empty when not measured) and `env_var_set` (`yes` or `no`:
  `CLAUDE_CODE_SUBAGENT_MODEL` is among the latest snapshot's
  environment variable names). A last column, `sessions_measured` (`9 of 82`),
  is there only when some, but fewer than half, of the window's sessions were
  read by this version and a `decide-apply` row stands: that row's cell says how many
  were, and the card cites it. It holds agent types, role words,
  counts, models, amounts and dates, and nothing else.

`recommend.recommend()` runs the `model-tier` rule
(`model_swap.RULES`). It fires per qualifying row (real cheaper
alternative, sample and saving thresholds cleared) and names the exact
lever: `settings.json`'s `"model"` key for the top-level conversation,
or the subagent's `.claude/agents/<type>.md` frontmatter `model:` line.
When some runs were set elsewhere, it says the saving covers the runs
started without a model and names how many a workflow script started
or were given a model, with where each is set. A type whose runs were
all set elsewhere gets no `.md` advice. A Sonnet main session never gets Haiku: its row's state is
`main_floor`, with no alternative and no saving. `advice.finish` gives
the main session's card its own id, `model-tier-main`, ranked last
among cards of its severity.

`recommend.recommend()` then runs three rules over
`model_swap_agent_models` (`agent_models.RULES`, category `workflow`,
lever `model`; see
[`model-swap.md`](model-swap.md#agents-that-ran-on-a-larger-model-than-their-work-needed)),
one per verdict. A card is for one agent type, or for all workflow
agents at once, since the script's `agent()` call sets their model. An
agent counts only when its `.meta.json` says whether the call set a
model, it ran on Opus or Fable, and it wrote code: a reply edited or
wrote a file outside the temp dir, with an edit tool or from the
shell. Its role word says whether it writes: one word, read from its
workflow phase, its agent type or the first words of its description,
and the text it came from is never kept. An agent whose word decides
(review, verify, judge) or integrates never counts as a writer, and
one with no word counts once `unknown_min_edit_turns` (default 2)
replies wrote code.

- `agent-model-inherited` (advice) — the call set no model and no agent
  file chose the one it ran on, so it ran on your main session's model
  (or `CLAUDE_CODE_SUBAGENT_MODEL`'s, when that is set). It becomes
  info (`variant` `fixed`) once `later_compliant_for_info` (default 3)
  writers of the same kind, workflow or Agent tool, ran on Sonnet or
  smaller after the latest agent it flags. For a named agent type, a
  quality veto from `model_gate` also makes it info. Its fix is a
  prompt for a "from now on" rule, to set the model on every agent,
  saved where you choose (this session, a project's CLAUDE.md or
  `~/.claude/CLAUDE.md`); no setting changes.
- `agent-model-asked` (info) — the same, but the call named the model.
  It takes `variant` `fixed` once `later_compliant_for_info` later
  calls of the same Agent-tool type named Sonnet or smaller.
- `agent-decide-apply` (info) — an agent whose word decides that also
  wrote code in at least `decide_apply_min_edit_turns` (default 3)
  replies. It has no saving: the fix is two agents, one to decide and
  one to apply.

A saving is the agent's own replies repriced at Sonnet's list rate (same
tokens, same cache-write split), a ceiling like every `model_swap`
figure. The `asked` figure is for information and is never added to the
`inherited` one, and none of them joins `model-tier` or the Savings
levers. A card's `subject` is the date of the latest agent it flags, so
an ignored card shows again when an agent is flagged on a later day.
The three thresholds can be set in `config.toml`'s
`[thresholds.agent_models]` table.

## `waste` (`waste.py`)

Full field-by-field contract: [`docs/waste.md`](waste.md#the-waste-report-section).

Prices the turns whose output the user never actually benefited from —
a failed tool call, a turn the user interrupted, one stopped by a call
the user turned down, or every turn in a subagent transcript the harness killed
before it could report back — and attributes each to a cause with a
lever, so a "recoverable spend ceiling" always points at what to change
to stop paying for it again. Purely a reader of state `parse.py`/
`events.py` already produce (the v4-wasted-turns parser addition,
`Turn.tool_error_count`/`Turn.tool_error_chars`, plus the existing
`EventKind.INTERRUPT`/`TOOL_DENIAL`/`API_ERROR` and `TranscriptMeta.
stopped_by_user`) — it detects nothing new. A turn following a
usage-cap pause (`Turn.gap_cause == "limit"`) is excluded outright,
since `limits.py` already owns that attribution.

- `waste_summary` — one "all" row: total priced turns/cost, wasted
  turns and their share of all priced turns, wasted cost (the
  recoverable spend ceiling) and its share of all priced cost, wasted
  tokens, the limit-pause-excluded count, and the api-error-retry count
  (frequency only, never priced), the turns not counted because a command
  ran and failed, and `failed_command_loops`: how many times, in a main
  session, the same command failed three or more times within one message
  of yours (`waste.command_loops`). The loops are counted and not
  priced or wasted, as the failures are work; this is what the old
  `tool_loops` playbook habit became.
- `waste_by_cause` — one row per cause (`tool-error`, `interrupt`,
  `tool-denial`, `max-turns`, fixed order) plus an `api-error-retry`
  row: turns, share of all priced turns, cost, share of all priced
  cost, tokens, and that cause's own lever text.
- `waste_by_agent_type` — per-agent-type roll-up: turns, share of
  turns, cost, share of cost, tokens; sorted descending by cost.
- `waste_top_sessions` — the 20 sessions with the highest wasted cost:
  a salted, non-reversible session hash, turns, cost, share of cost,
  and a cause-mix string.

Every `share_pct` column here is against the whole corpus's priced
turns/cost, not just the wasted subset, so `waste_by_cause`'s shares
sum to `waste_summary`'s own totals. `recommend.recommend()` runs the
`wasted-turns` rule (`waste.RULES`). It fires when `waste_summary`'s own
`wasted_cost_share_pct` clears `WasteThresholds.share_pct` (default
10%) and the corpus meets the usual minimum-sample gate, naming the
dominant cause and its lever.

## `compactions` (`compaction.py`)

- `compactions_summary` — one metric/value row each: sessions with ≥1
  compaction, total sessions, compactions per session (mean/max),
  compactions per compacting session, pre/post-compaction tokens
  (median), dropped tokens in total, dropped tokens as a share of
  `cache_creation` and of `new_tokens` (`input_tokens +
  cache_creation_tokens`), mean compaction duration, total
  post-compaction write cost, and the part of it on turns flagged as a
  re-cache. Summaries inside agent runs have their own rows
  (`CompactionStats.agent_compactions`): the transcripts of subagents
  and workflow agents are searched for `compact_boundary` records like a
  main session's, and each run's summaries are always automatic. The cost
  of compaction is three rows: the sessions that summarised
  `HEAVY_COMPACTIONS` (3) times or more in their main conversation, the
  cost of those main conversations, and its share of the main-session cost
  of every session in the window. It counts a main conversation's own cost
  only; what its agents cost stays in the agent rows. There is no live
  receipt for it; the compaction check on Actions quotes the sessions and
  their share.
- `compactions_trigger_mix` — trigger value (`auto`/`auto (precomputed)`/
  `manual`/`unknown`) counts and share. `auto (precomputed)` is an
  automatic summary Claude Code (2.1.309 on) made in the background and
  applied later (`compactMetadata.precomputed`): it is counted and priced
  like any other summary, but it lands wherever the session happened to
  be, so it says nothing about the size Claude Code summarises at and is
  left out of the observed threshold, the compaction-window sweep's
  trigger reserve and the auto-compact table's counts.
- `compactions_per_session` — top 20 sessions by dropped tokens:
  session, compaction count, dropped tokens, post-compaction write cost.

The tuning export's `compactions` block holds the summary table's counts and
list-price amounts, the triggers as `auto`, `manual` or `other`, and the
cost of the sessions that summarised 3 times or more as an amount beside
the main-session total (the share is worked out when a summary is read).
The Overview's **More detail** links to the summary table.

A compaction belongs to the window of its session, not to the moment it
happened: a session counts, in full, when it was last active in the
window, so a session that began before the window still counts all its
compactions. The dashboard's compaction list (`GET /api/compactions`)
reads the same way, so it is as long as the report's own count.

Post-compaction
write/recache cost aggregates exclude any join to the next turn that
took longer than 15 minutes (the join is presumed stale, not a genuine
immediate-post-compaction cost).

## `agents` (`topology.py`)

Answers "how do tokens, cost and information flow between a session and
the agents/skills/workflows it spawns" with numbers only:

- `topology_spawn_write` — downward: what a new spawn of each agent type
  starts with, read off its first call. `mean_first_call` is the whole
  first call (P0: uncached input + cache write + cache read), split into
  `mean_shared_prefix` (read from cache: for a subagent, mostly Claude
  Code's own tool definitions), `mean_write` (what the spawn wrote itself:
  the briefing, `CLAUDE.md`, skills list) and `mean_first_prompt` (uncached
  input). `median_write` and the mean `agent_brief_chars` the spawning turn
  handed that agent type stay. Each row averages the spawns on one model
  (`model`, the one most of that agent type's spawns ran on), because the
  same tools are 51.5k tokens on Haiku 4.5 and 69.4k on Sonnet 5; the
  spawns on any other model are in `other_model_spawns` and left out. A
  cache write alone left the shared prefix out, so a warm cache made a big
  agent look small.
- `topology_session_baseline` — the top-level session's own first call
  across sessions, split the same way (`mean_baseline` and
  `median_baseline` are P0; `mean_shared_prefix`, `mean_write`,
  `mean_first_prompt`). The same tools measure differently on each
  model, so a note says to compare it between periods only on one model.
- `topology_upward_tool_result` — upward: `Agent`/`Workflow` tool_result
  sizes, the report that lands back in the parent's context, by agent
  type.
- `topology_report_proxy` — a per-subagent report-size proxy by agent
  type, for transcripts where the parent-side tool_result isn't directly
  available. Workflow agents are left out (their report goes to the
  workflow script, not the main session).
- `topology_skills_rollup` — a skill's own direct cost plus every agent
  (and workflow) it spawned, recursively via `parentAgentId`: invocations,
  direct cost, spawned cost, mean spawns per invocation, mean report
  size.
- `topology_spawn_depth` — spawn-depth histogram. Its note gives the
  sessions seen, the total spawns, the median spawns per session that
  spawns any (not the mean, which the sessions that spawn none pull down)
  and how many sessions spawn none.
- `topology_cost_per_spawn` — cost per run by agent type and how it was
  started (`launch`): a `background` agent or a `foreground` agent, from
  the `run_in_background` of the parent call's `Agent` tool use (a
  tool result that says the agent went to the background also counts as
  background; a direct agent whose call can't be joined counts as
  foreground), or a `workflow` agent. A workflow agent is told apart by
  its transcript kind alone, never by the agent type: its own meta always
  says foreground. Columns: `runs`, `total_cost`, the mean and median
  cost, and the mean `tool_wait_s` (mean tool wait) across those runs'
  priced turns. The tuning export's `agents.launches` holds the agents,
  replies and cost for each launch, so a cost per run is a division, and the
  Overview's **More detail** links to this table.
- `topology_chains_summary` — `stoppedByUser`/`maxTurns` truncation
  signals.
- `topology_reminder_hook_pressure` — attachment/hook-output counts per
  turn, by transcript kind (`top-level`/`subagent`/`workflow-agent`).
- `topology_cache_signal_histogram` — `CACHE_SIGNAL` subkind counts
  (model switches, thinking-stripped, ultra-effort enter/exit, deferred/
  prefix-loaded tool deltas, plan-mode/auto-mode transitions, output
  style changes).
- `topology_mcp_cost` — cost by `attribution_mcp_server`.
- `topology_effort_tokens` — output and thinking tokens by the
  session's `effort` setting.
- `topology_per_turn_effort_tokens` — the same, by `per_turn_effort`.
- `topology_effort_by_agent_type` — output and thinking tokens and the
  thinking share, by agent type.
- `topology_context_composition` — context composition per turn
  (baseline / tool results by tool / assistant output / notifications
  and attachments / compaction summaries), averaged per transcript kind
  (`top-level`/`subagent`/`workflow-agent`).
- `topology_redundant_work` — repeated Bash/PowerShell command prefixes
  and post-compaction rediscovery signals ("how much am I paying to
  re-learn").
- `topology_redundant_reads` — the same file (by salted
  `Turn.read_target_hashes`, never a path) read more than once in a
  session, and how many of those repeats land within a compaction's
  rediscovery window; every count is 0 unless the corpus load wired up a
  hashing salt (see `parse.load_or_create_salt`).

### Spend by cost centre (`cost_centres.py`)

Four more tables on the same section answer "where does the money go, not
just who spent it". Every priced reply is split into the cells of one
matrix, so its rows add up to the Overview's total spend (a test holds this).
Amounts are list-price USD, shown through the dashboard's units like any
other.

- `cost_centres` — rows: `main` (the main session), `direct` (agents the
  main session started), `workflow` (agents a workflow started, told apart
  by transcript kind) and `start` (each main session's first call, the
  "session start (1-hour write)"). Columns: `base_read` (cache read of the
  starting prompt, at most the first call's cache write plus cache read per
  reply), `above_read` (cache read above it, the conversation),
  `growth_write` (new cache writes and uncached input), `rewrite` (the
  cache write of a reply `recache.detect` calls a rebuild),
  `post_compaction` (the write of the reply after a conversation summary,
  and of the estimated call that wrote it), `output` (output, thinking and
  any search fee) and `total`. An agent's own first call is in its own row,
  as growth write.
- `cost_centres_parts` — what three cells are made of. The base read is
  split into the system prompt, built-in tool definitions (the three
  largest by name and always the Artifact tool and PowerShell, the rest
  together), the built-in tools an agent type
  rarely uses (its allowlist), MCP servers, CLAUDE.md files, auto memory,
  skills, hook output, the agent list (`roster`, "Agent list") and what no
  measurement covers (`other`, "Not itemised"). Each part is counted
  once, in the lever that removes it: MCP server tools, names and
  instructions are the connector's even where an allowlist could also drop
  the tool definitions; in a main session the MCP servers built into the
  desktop app (`desktop_servers`) are a harness-fixed part of their own;
  CLAUDE.md and memory are apart. `desktop_servers` applies only to a main
  session from the desktop app, where the tool search table calls them
  built in. A controllable part
  carries the check that covers it (`card`): the agent list shares the
  `tools` check with an agent's allowlist. A harness-fixed part (the
  Artifact tool, PowerShell, the system prompt) says "no setting known".
  `other` has the lever `unmeasured`, shown as "Not measured": it holds
  what nothing measured, such as an agent's brief or a session's first
  prompt, and says nothing about a setting.
  Rewrite and post-compaction cells are split into the starting prompt they
  wrote again (`prefix`) and the conversation. Sizes are estimates from
  characters at the characters per token measured on your own sessions.
- `cost_centres_advice` — each cell with spend, for the whole window and its
  newest 30 and 7 days (counted back from the newest reply), with the
  check that covers it or "No advice". It names a check; it does not say
  that check found a saving.
- `cost_centres_models` — information only, no card: agent type by model
  tier by who chose the model (named in the call, named in the agent file
  or inherited), direct and workflow apart, with runs, cost and a Sonnet
  ceiling (the most a move to Sonnet could save at the same tokens). The
  tuning export's `agents.model_choice` keeps the 60 dearest rows as words
  and list-price amounts: a custom agent type is `custom` and a model is
  its family. The Models check's row on the Overview links to this table.

The `subagent-volume` card names the largest cost centre and cites its row.
The `cost-centres` check (`claudeglass check cost-centres`) is information
and never "worth a look"; it names the largest cell and its covering check.
The tuning export's `cost_centres` block holds the matrix as list-price
amounts and nothing else.

## `run_split` (`run_split.py`)

Full write-up: [`docs/run-split.md`](run-split.md). Subagent runs only;
workflow agents are left out, and so is a run that grew past the
auto-compact window now in force. Every saving is net of what each split
adds back, at list price.

- `run_split_summary` — one row (`subagent runs`): subagent runs, agent
  types where splitting pays, the runs it would split and their splits
  at each such type's best interval, the median context each split
  drops, those runs' cost, the saving and its share of subagent cost, and
  subagent cost. The last two columns count the runs left out because
  their peak context was above the auto-compact window now in force (they
  ran under an older setting) and what they cost; those runs are in no
  other figure.
- `run_split_by_agent` — one row per agent type, largest saving first
  (top `run_split_top_n`, default 20): runs, longest run, the best split
  interval (`every_n`, `null` when none pays), the runs it would split,
  their median length, splits, median context dropped, those runs' cost,
  the saving, its share of the agent type's cost, and its cost.
- `run_split_sweep` — one row per interval tried
  (`run_split_intervals`): runs it would split, splits, the net saving
  across every agent type (below zero when splitting costs more), and
  how many agent types it is the best interval for.

`recommend.recommend()` runs the `run-split` rule (`run_split.RULES`,
category `workflow`, no lever, no setting change, one card per agent
type) after `plan-handoff`. It fires when an agent type has a best
interval and splitting there saves at least
`run_split_min_saving_share_pct` (default 5%) of its cost. Its saving
overlaps with `compaction-window`'s, so the Overview's available saving
doesn't add it on top.

## `hooks` (`hook_costs.py`)

Full write-up: [`docs/hooks.md`](hooks.md). Every transcript in the
window, main sessions and subagents alike. A hook is named by its
script's file name, never by its command or path. A hook Claude Code
records without its command is named by its event and Claude Code's own
name for it (`SubagentStop command hook`).

- `hooks_summary` — one row (`your hooks`): hooks seen, hooks that
  failed, failed runs, time waited on failed runs, calls blocked, calls
  sent again unchanged, the cost of blocks, the context added (tokens)
  and the cost of keeping it.
- `hooks_by_script` — one row per hook, costliest first (top
  `hooks_top_n`, default 20): the events it runs on, failed runs, why it
  failed (`script not found`, `timed out` or `error`, plus
  `(relative path)` or `(%VAR% not expanded)` when a script not found is
  named by one), sessions it
  failed in, when it last failed (UTC), whether it has stopped failing
  (`yes`, `no`, or blank for a hook that never failed; see
  [`hooks.md`](hooks.md#what-it-measures)), runs seen working, calls blocked,
  sent again unchanged, cost of blocks, times it added context, context
  added, the cost of keeping it, and time waited.

The notes give the thresholds and, when there is any, the context
Claude Code's own hooks added (left out of the tables).

`recommend.recommend()` runs `hook_costs.RULES` after `run-split`:
`hook-failures` (severity `action`), `hook-block-resent` and
`hook-context-carry` (severity `advice`). Each is category `workflow`
with no lever and no setting change; see
[`hooks.md`](hooks.md#the-recommendations) for when each fires.

## `quality` (`quality.py`)

Whether the work went well, not only what it cost. One *run* is one
transcript (a main session or one subagent run); every signal is a
ratio of two counts summed over runs. Definitions, the significance
test and privacy are in [concepts](concepts.md#7-quality-signals).

- `quality_by_agent` — per group (the main session, each agent type,
  and all subagents pooled when there are two types or more): runs,
  then as shares didn't finish, likely out of turns, retried on a
  larger model, failed tool calls,
  failed shell commands, denied, stopped by you, corrections, edited
  again and hit the output limit, then replies and cost per run. A
  signal that doesn't apply to the group (corrections for a subagent,
  say) is blank. Denied counts only calls you or a deny rule turned
  down: a plan you sent back, a question you declined and a hook's
  block are not counted, and stopped by you leaves out the line Claude
  Code writes after them.
- `quality_by_setup` — per agent type, model and effort (the model and
  effort most of a run's replies used; runs that never replied are left
  out, and so are main sessions a scheduled or looped task started with
  no message of yours, `Run.scheduled`): the main shares and per-run
  measures, the setup compared with (the one that agent used most), a
  verdict (`only`, `baseline`, `worse`, `mixed`, `possibly_worse`,
  `better`, `possibly_better`, `no_clear_difference`, `too_little_data`,
  `not_comparable`) and the difference in words. `mixed` is clearly worse
  on some signals and clearly better on others. `quality.worse_models`
  keeps a `worse` or `mixed` setup's model out of the model suggestions
  for that agent. `not_comparable` means
  the two setups' mean replies per run are more than
  `quality.COMPARABLE_SIZE` (5) times apart, so no test is run. Setups
  ran at different times on possibly different work. The retried share
  is shown but not compared (the largest model can never be retried on
  a larger one).
- `quality_retried` — per agent type and model with at least one run
  retried on a larger model (`quality.retried_rows`; the rule is in
  [concepts](concepts.md#7-quality-signals)): runs that edited files,
  retried runs and their share, files edited again against files those
  runs edited, how many of the retries said `[retry: model]`, the model
  the retries most often used, and the day of the latest.
  `quality.retried_models` turns it into the
  `{(agent, family): row}` guard the models recommendation, the Models
  quick action and the Profiles models goal check, alongside
  `quality.worse_models`.
- `quality_retry_reasons` — per agent type and model whose runs were
  retried with a brief that said why (`quality.retry_reason_rows`; the
  markers are in [concepts](concepts.md#7-quality-signals)): retries
  that said why, then how many said the model, the brief, tools or
  other, and the day of the latest.
- `quality_failing_tools` (advanced) — agent type, tool, failed calls
  and runs with a failure, top 25.
- `quality_counts` (advanced) — the raw counts behind every share:
  replies, tool calls, failures, denials, messages, corrections, edits,
  summaries, files edited again on a larger model, the recorded
  outcomes (reported done, failure, stopped, other, none recorded), cut
  off, likely out of turns, retried on a larger model, ended early,
  never replied, and runs whose last reply said `[result: done]`,
  `partial` or `blocked`.
- `quality_markers` (advanced) — one row per marker (`[retry: ...]`,
  `[result: ...]`): what it records, agent runs with it, agent runs that
  could have (Explore and Plan, which start without CLAUDE.md, can't
  write a result marker), the share, how many said each word, and about
  how many output tokens writing them took and what that cost at the
  writing model's output price.

## `habits` (`habits.py`)

How the way you work shapes what it costs, and the habits that would
have saved the most in your own sessions. Built per message of yours (a
*cycle*: one message you typed and every reply and agent run that
answered it, `capture.prompt_cycles`) and per subagent run at any
depth. A workflow's agents are agent runs of the message whose reply
started their run (a run that was resumed keeps its run id, so its agents
are split between the resuming replies by when they started), and a tag
Claude wrote in reply to a background agent's or a workflow's report
counts for the message that launched it (and so do the agents and the
report replies that reply leads to). It reads what metrics capture's
tags reported where they are
there, what the parser measures without asking (whether a message
named a file or pasted an error, a command failing again and again, a
skill loaded late), and your ratings from Spend › Sessions. Every table
is always there, empty when there's nothing to show; the notes say when
capture is off or no feedback has been given.

Each session is also drawn into pieces of work (`pieces.pieces_of`), with
no feedback and no tag needed. A piece you rated is a `Piece` with its
outcome; one nothing rated is a `Piece` with no outcome
(`source` is `transcript`), so the tables that need your answer read only
the ones with an outcome (`habits_outcomes`, `cost_per_met`). A message is
*redone* when a redo or fix tag, a correction, or later rework of its piece
followed it (never an aside: a message you sent while background work ran
that changed no files, and never a plan-feedback round: a plan you sent back
or a message in plan mode is planning, whatever its words or tag say), and
`redo_cost` is what the whole chain of rework cost,
counted once on the message that delivered the work. Rates per message
(the trends here and the per-100 rates in `prompting`) divide by the
messages that asked for something (`CycleFact.asks`, `pieces.asks`): a
go-ahead, a status check, a thank-you and a reply to a plan don't count,
and each message you typed while Claude worked does. The percentage
columns of a table still divide by that table's own messages.

- `habits_digest` — "Weekly pace (last N days)": the three habits worth the most (saving
  a week, `top_1` to `top_3`), what the habits you already picked up
  save (`adopted`), the average cost of a piece of work that met its
  goal (`cost_per_met`), and the share of messages Claude tagged
  (`tagged`). The `tagged` share is the Capture banner's: it counts from
  the day capture was turned on (`config.capture.enabled_at`, as
  `Habits.since`), only in sessions capture reached (`capture.is_captured`,
  a capture note or a tag Claude Haiku wrote), and leaves out the messages
  the banner leaves out (a `/cg-feedback` run, a reply cut off by
  `max_tokens`, an interrupted message). Its detail reads "N of M since you
  turned capture on". Every money tile says its period: a habit's saving is
  per week (a plan shows the period beside the list-price equivalent), and
  `cost_per_met` is per piece of work. A habit is in `top_1` to `top_3` or
  in `adopted`, never both (`habits._worth_trying`, `habits._picked_up`).
  The `plan_hard` row ("Already doing this") shows when at
  least `MIN_GROUP` asks Claude reported as hard were mostly planned and
  none of the unplanned ones was redone (`habits.plan_hard_already`): a
  message is planned when it was written in plan mode, called
  `ExitPlanMode`, or came after a plan you approved by typing, until its
  piece of work ends. It is a digest row and not a playbook habit, as
  there is nothing to save. `cost_per_met` averages only the pieces you
  gave feedback on. The monthly report carries the same digest. The
  title names
  the window you picked: `N` is that window's own day count ("last 7
  days" stays 7 even when your messages in it cover 3), and a window with
  no day count reads "Weekly pace (all time)" or "Weekly pace (this
  window)". Weeks start on Monday and a day runs midnight to midnight in
  `config.tz` (the machine's own zone when it sets none), the same local
  days the dashboard's windows count. A saving is only spread into a
  per-week rate once there's a full week of it (`Habits.span_weeks`,
  UX-4/7/F3) -- under 7 days it's the raw total observed so far, not a
  figure stretched by dividing by a fraction of a week.
- `habits_playbook` — one row per habit worth trying (`habits.ITEMS`),
  the largest weekly saving first: theme, saving a week, what your
  sessions show, an example to copy, how the saving is worked out, how
  often it was seen, the source (`reported`, `inferred`, `your
  feedback`), confidence (`high` from 20 cases, `medium` from 8; inferred
  alone is never `high`), trend (`new`, `falling`, `rising`, `steady`,
  `unmeasured`) and the rate per message over the last eight weeks scaled
  to 0-100 (`-` for a week that can't be measured, drawn as an en dash),
  then where trying it
  affects things, its trade-off and how to undo it (`where`,
  `trade_off`, `how_to_undo` -- UX-8, the same three-part shape as a
  recommendation's fix explainer), and `covered_by`: the recommendation
  already reporting this same saving, when one fired this report, in
  which case `saving` is blank rather than double-counted (UX-3,
  `habits.COVERED_BY`/`apply_covered_by`). `saving_total` is the same
  saving over the whole window, before it is spread into weeks, and is
  blank when `covered_by` is set. A fall over at least four
  known weeks counts as picked up, and the saving it implies goes into
  the digest's `adopted` row.

  Trends only say what they can measure (`habits.trend`). A week is `-`
  with fewer than `TREND_MIN_CYCLES` (3) messages that asked for something
  and, for a habit built from tags, fewer than that many tagged ones: the
  rate divides by the tagged messages of the week, so a week Claude wasn't
  tagging reads as unmeasured, not as nothing to fix. A habit whose dollars
  need capture or your answers also reads `-` for the weeks before the one
  capture was turned on. The word is `new` until `TREND_MIN_WEEKS` (3) weeks
  are measured, and `unmeasured` ("Not measured") when every measured week
  is zero: there is nothing to follow.

  The dashboard shows the top 5 habits as
  cards; the rest collapse into a "more habits worth trying" `<details>`
  (UX-4/7).

  Several habits only show when the comparison behind them holds:

  - `brief_clearly` compares partial and vague asks with clear ones like
    for like (`habits.brief_comparison`): within one kind of task, with at
    least `MIN_GROUP` (5) messages on each side, leaving out the messages
    that carried out a plan (their cost is the plan's build, not the ask).
    Each partial or vague ask is set against the median clear ask of its
    level, or of the whole kind of task when fewer than three clear asks
    share the level, at what its own work cost (its cost less re-reading
    the context it began with). The saving is the signed sum of half those
    gaps. The card shows only when a partial or vague ask cost more than a
    clear one in at least 60% of the comparisons (`BRIEF_MIN_PROBABILITY`)
    and the sum is positive, or when your own answers say requests left
    things out. The evidence quotes the median ratio ("the median one cost
    3.6x a clear ask of the same kind"). The `habits_briefs` table carries a
    note that says the same, and that its plain averages mix in plan builds
    and every kind of work, so it never reads the other way unexplained.
    The `/cg-brief` skill is offered in one place, a note under
    `habits_brief_templates` (`habits.BRIEF_OFFER`), and on the rework
    `left_out` card, only while this card shows.
  - `clear_between` skips a thank-you, a go-ahead and a status check
    (`CycleFact.quiet`) and a message after a usage-limit pause
    (`limit_pause`) when it infers a new task from a long break, and a new
    task Claude reported as needing the earlier work (`prior` of `needed`
    or `some`) is no reason to clear.
  - `effort_fit` needs easy work to think at least 10 points more of its
    output than hard work does at the same effort
    (`EFFORT_EASY_OVER_HARD_PTS`), a hard baseline of at least five
    messages, and a saving of at least $1 a week (`MIN_SAVING`).
  - `skip_plan_easy` needs at least `MIN_GROUP` easy asks that went through
    plan mode and $1 of planning between them.

  Your /cg-feedback answers change several rows, and so does a dashboard
  rating of a session no run rated. `brief_clearly`, `name_files` and the
  other habits about briefing Claude cite "N of M follow-ups were things
  your request left out" (`why=left_out`), and the first can stand on
  those answers alone. `check_work` (the "Have Claude check its work
  against what you asked" habit) counts follow-ups you said fixed
  something Claude missed (`why=missed`) and fixes the plan check or plan
  question said the plan already covered; its title and line to paste
  follow where the miss was (`missed_in`: your message, the plan, CLAUDE.md
  or memory, or earlier in the chat), and its saving is half what those
  follow-ups cost. `split_large` takes in large asks you called too costly
  or said smaller pieces would have helped, and lets go of ones you called
  worth it. `plan_hard` counts a plan first would have helped, and
  `plan_first` (prompting) is priced at half the follow-ups' cost where you
  said so. With most hard asks already planned, `plan_hard` has no row
  and the digest's "Already doing this" says so. A follow-up you called
  a change of mind (`why=changed`), new to the plan (`plan=new`), or
  something you told the plan check was not a fix (`none`), is no rework: it is left out of `redone`
  and the waste figures at the source (`CycleFact.excused`), so every
  table below agrees. Answers from `slow` (the older question) count as
  `why`.
- `habits_by_task` — per kind of task Claude reported (`task=`), after
  an `all` row: messages, share, cost, per message, and the shares
  that were clear asks, large asks, redone afterwards (a `shift=redo` or
  `shift=fix` tag or a correction on the next message, or later rework of
  the same piece of work), and met their goal.
  A note says how many messages that looked redone are left out of
  Redone because you called the next message a change of mind, new to
  the plan, or not a fix.
- `habits_briefs` — per brief word (`clear`, `partial`, `vague`):
  messages, per message, redone, met the goal, and the lines most
  often missing. The notes give the like-for-like comparison behind the
  `brief_clearly` card (its median ratio, or how often a partial or vague
  ask cost more) and say the averages above mix in plan builds and every
  kind of work.
- `habits_brief_templates` — per kind of task (the defaults while
  nothing is tagged): the checklist, why those lines (the one most
  often missing from your asks, or a starting point), and the template
  to copy. The `/cg-brief` skill (`capture brief on`) asks for the same
  lines, from `capture_catalogue.BRIEF_CHECKLISTS`; a note offers it only
  while the `brief_clearly` card shows. A message whose
  follow-ups you said were things it left out counts twice when the lines
  are ranked, and the "why" says so.
- `habits_agents` — per agent type (and `top-level` for how hard the main
  session's work was): runs, cost, typical report size, the share
  asked for a short report, finished, retried and retried for the
  model, what the runs did (the share of calls that were a single
  read-only look: one Read, Grep, Glob or file-reading command in a
  message and nothing else, and how many of those were a shell command
  (`probe_shell_pct`); and the typical number of calls before
  the first edit, among runs that made one), what the runs said about
  CLAUDE.md (used, didn't use), the shares of work reported easy and
  hard, files read again that the parent had read, and runs started by
  another agent. A workflow's agents are counted
  here (their agent type is whatever the run named them, `workflow-subagent`
  when it named none) and read "again" against the message that started
  the workflow. The two single-look shares leave out a run, or a main-session
  message, whose digest a parser from before 46 wrote and whose transcript is
  gone: it counted a `||` fallback as two reads. Numerator and replies both come
  from the runs that were measured; the other columns keep every run.
- `habits_effort_fit` — per reported level and effort (`easy:high`):
  messages, per message, thinking share of output, redone, met the
  goal, and for easy work at high effort or above, what lower effort
  would save (half the thinking, or a quarter of the output without
  thinking). The last column, the newest tag, holds the date of the row's
  newest message when that is a week or more before your newest message,
  and is empty otherwise.
- `habits_setups` — per kind of task Claude reported, all levels
  together and then by how hard it said the work was (`all`, `easy`,
  `normal`, `hard`): each model family and effort the main session ran
  on, messages, per message, the share that went well (your feedback's
  `met` where you gave it, otherwise not redone afterwards),
  the messages your feedback covers, and the verdict: `usual` (the most
  used) and `cheaper` (the cheapest with at least 5 messages that cost
  less and went well within 5 points of the usual one), with how much
  cheaper per message. On the `all` rows the two are compared level for
  level on the levels both ran, weighted by the usual setup's mix
  (`habits._like_for_like`), and only when those levels hold at least
  half the usual setup's messages; the per-message and went-well
  columns stay as measured. Shown on Setup › Profiles; the `tasks` profile
  goal drafts from its `all` rows.
- `habits_agents_by_task` — `habits_agents`, split by the kind of task
  Claude reported for the message that spawned each run (for a workflow
  agent, the message whose reply started the workflow): per task and
  agent type, runs, per run, finished, the share of calls that were a
  single read-only look, and the typical calls before the first edit.
  Names a cheaper model only when at least `MIN_GROUP` runs support it,
  the saving clears `CHEAPER_MODEL_MIN_PCT`, `habits.unfit_agents`
  doesn't veto the agent type, and this task's own runs weren't mostly
  hard or retried for the model. Shown on Setup › Profiles; the `tasks` profile goal drafts
  agent candidates from it (vetoed again there by the quality check).
- `habits_outcomes` — per outcome you gave (`met`, `partly`, `missed`,
  ...): pieces of work, messages, cost, per piece, the most common kind
  of task, what slowed it most (your follow-up reasons, `why`, or the
  older `slow` answer), what would have helped most, and where the
  answers came from (`/cg-feedback` or a dashboard rating). A piece of
  work the transcripts alone drew has no outcome and is not a row.
- `habits_by_shape` — main sessions by shape (`handoff.plan_shape`):
  `plan_build` (a plan approved with `ExitPlanMode`, then files edited in
  the same session), `plan_only` (approved, nothing edited after it) and
  `no_plan`. Per shape: sessions, their share, the average cost, the
  median planning context a fresh start would have dropped
  (`handoff.plan_carried`), the pieces of work rated, the share that met
  its goal, the shares worth it and too costly, and the /cg-feedback
  handoff answers (`yes`, `partly`, `no`), and the fixes after a plan:
  `plan_covered` (the plan said it), `plan_gap` (it left it out) and
  `plan_new` (you thought of it later), from the plan check and the plan
  question together. Four columns come from the transcripts and need no
  feedback: `work_pieces` (every piece of work, rated or
  not, once, in the shape of the session it began in: the same pieces the
  Rework section counts), `plans_built` (pieces with an approved plan and work after it),
  `plans_fixed` (of those, the plans with `habits.PLAN_FIXES_MIN`, three,
  or more corrections, adjustments or other rework after them) and
  `plan_fixes` (all of those fixes). Fixes you typed while Claude worked
  count with the ones you typed as a message (`habits.fixes_after_plan`), a
  message in plan mode is a reply to the plan and not a fix, and so is one
  you told the plan check was not a fix, or a message you sent while
  background work ran that changed no files (an aside, never rework). The
  last three are blank
  below `MIN_GROUP` plans. `pieces` stays the pieces you rated. The `plan-handoff`
  card and the suggested profile read the table by column key, and so does
  `coaching.json` (see [coaching.md](coaching.md)).
- `habits_self_report` — Claude's own reports against your feedback: per
  `level` word (`easy`, `normal`, `hard`) and `brief` word (`clear`,
  `partial`, `vague`) it tagged a message with, the messages that carries,
  how many your feedback covers, the shares that met or missed their
  goal, and the share redone afterwards. A
  note says whether work Claude called easy missed its goal more often
  than normal work, once there is enough rated feedback on both sides to
  tell (`habits.MIN_GROUP`); when it does, the habits built from the
  `level` word (`effort_fit` and others in `habits._LEVEL_ITEMS`) are
  capped at low confidence in `habits_playbook`, with a note in their
  evidence explaining why.
- `habits_prompt_flags` — per thing a message contained (a file path, a
  code block, an error, a link, what done means, numbered steps, a
  paste): messages and share, then cost per message and reads and
  searches per message with and without it.
- `habits_skills` — per skill: runs by you, loads by Claude, loads after
  three or more replies and what had been spent before them, and what
  the tags said (helped, wasn't needed, would have helped). The
  `/cg-feedback` skill is left out.
- `habits_tool_output` — per tool with outputs over the large-output
  threshold: how many, their tokens and what carrying them cost. Commands
  that failed three or more times within one message are no longer a row
  here or a habit in `habits_playbook`: they are counted as
  `failed_command_loops` in `waste_summary`.
- `habits_explore_by_model` — what the Explore agents you started cost,
  per model family (`unknown` for a run that logged none): runs, cost,
  cost per run, the context each run read (its replies' context sizes
  added up) and the share of all Explore cost. It stands in for the
  dropped `explore_reads` hint: an Explore run's cost is mostly the
  context it reads again, so the model it runs on matters more than how
  many files it opens. A workflow's agents are left out
  (`AgentFact.direct` is false for them).
- `habits_probes` — per agent type (`top-level` is the main session):
  replies, the single read-only calls among them (a reply that made one
  Read, Grep or Glob, or one shell command that reads files, such as
  `cat`, `head`, `grep` or `git log`, and nothing else; counted by the
  message the call came in, so calls already sent together count once), how many of
  those were a shell command, the runs of two or more such replies in a
  row, and `batch_cost`: the cache reads of the replies after the first of
  each run, at list price. A batched message still writes the tool results
  and names the calls, so those are left out. That is an upper bound, since
  it takes the lookups of a run to be independent. A shell command that
  chains several reads (`grep a x; grep b y`) is already a batch: it is not
  a single lookup, though it neither ends a run nor goes unpriced inside
  one, and a `||` fallback (`cat a || cat b`) counts as one read. A digest a
  parser from before 46 wrote, whose transcript is gone, counted that fallback
  as two: its replies are left out of every column, `calls` included, so the
  columns share one base. Rows with no single lookups are left out, costliest
  first. It feeds `research_split`,
  `explore_research` and `name_files`, "lookups before the first edit", and
  is a measurement only: the `agent-batch-probes` card it once fed was
  dropped because it did not predict batching misses (replayed against a
  control group, it was right less often than wrong). The Overview's
  **More detail** links to it.
- `habits_agent_runs` — what agent runs did, by how they were started
  (`background`, `foreground`, `workflow`; a row is left out with no
  replies). Runs are counted per run (a workflow's agents are all one run,
  and a resumed workflow shares one run folder, so its agents are placed
  by their own timestamps); agents, replies, the share of replies that were
  a single read-only call (`probe_pct`), `start_reads` (what each agent
  started with times its replies: an upper bound on what the starting
  context cost over the run, in tokens), `compactions` and
  `compacted_agents` (summaries made inside the runs, and the agents that
  made one), and `shared_reads`, `shared_tokens` and `shared_cost`: reads
  of the one file that several agents of a group read, the plan or spec
  they were all handed. That file is the most-shared one of the group, so
  these are upper bounds. They are on this table only, never in a card.
  The run-split card and its sweep (`run_split`) count only runs under
  the auto-compact window now in force. The same groups are in the tuning
  export's `agents.launches`: runs, agents, replies, single read-only
  calls, `start_reads`, summaries made, the files siblings had already
  read, and the cost, by launch.
- `habits_report_turns` — the main session's replies to a background
  agent's or a workflow's report, by what each did: `acknowledged` (it
  made no call), `acted` (it made a call of its own) or `respawned` (it
  started more agents). A reply starts at a task notification and runs
  through the calls it made, as the capture module finds a reply.
  Columns: replies, share, cost (all its calls), the typical context its
  first call read, and the replies that came an hour or more
  (`WAKE_GAP_S`) after the main-session reply before (`woke`), with the
  cache-write tokens of those first calls (`woke_tokens`): the context
  written again because the cache had expired. A workflow agent's report
  goes back to its script, so it isn't here; the workflow's own report
  is. A background command finishing isn't a report. A kind with no
  replies is left out. The
  Replies to agent reports check reads it, and `agents.report_turns` in
  the tuning export holds the three counts.
- `habits_plan_rounds` — the asks where Claude put up a plan
  (`handoff.plan_groups`; one ask is every plan from the first to the one
  you approved), as `kind` rows: `all` (every approved plan), `none`
  (no plan sent back), `once`, `twice`, `more` (three times or
  more) and `dropped` (asks whose plan you never approved). A row with
  no plans is left out. Columns: plans, how many approved by typing (a
  go-ahead or leaving plan mode, and a decline answered with a
  go-ahead), plans sent back in the dialog (`rounds`), how many of them
  read as a question, a critique or a doubt (`asked`, from
  `PlanStats.feedback_class`), the plans put up per ask, the steps and
  files of the last plan, and the tokens and cost of the replies after
  the first plan through the approval, which is nothing for an ask with
  one plan. More than 8 replies that change files between two
  plans start another ask. The Plans sent back check and the
  `plan-rounds` card read it, and `prompting.plans` in the tuning export
  keeps the counts (`rounds`, and `asks` for the same kinds with their
  plans, rounds, questions, tokens and cost). The cycle's `plan_cost` now
  runs to the last plan.

## `rework` (`rework.py`)

How often Claude had to change work it had already delivered, why, and what
to change in how you ask. It reads the pieces of work `habits.collect` drew
from the transcripts (`pieces.pieces_in`, a session that opens with a
handoff joined to the piece it carries on only when its first cycle carries
over a file, or a short first message names a path after an approved plan,
kept on `Habits.work_pieces`), so
it needs no `/cg-feedback` answer and no tag: your answers and the tags
only say *why*. Counts, closed words and amounts only; nothing you wrote
reaches it. A piece of work is *delivered* once a cycle in it changed
files, and only a delivered piece can need changes afterwards. Rework, the
causes and where each came from are defined in
[`concepts.md`](concepts.md#9-work-habits). A follow-up you called a change
of mind alone (`why=changed`), or new to the plan (`plan=new`), is no
rework and is not counted here. Nor is an *aside*, a message you sent that
asked for something and changed no files while an agent or workflow an
earlier message of the same piece started was still running
(`WorkPiece.aside_cycles`; most are side questions, some steer
the running work): it never starts a piece, is left out of the requests the
rates divide by, and its cost stays in the piece. Only a settled `redo` or
`fix`, a correction or an adjustment that re-changes the piece's files makes
a follow-up rework. A short message that re-changes the last reply's files
with none of those is not rework, whether or not background work was still
running.

Every amount goes through `Units.money`, so it follows the billing mode and
carries its period ("over the last 30 days"; `period` on the rows below).
Money cells hold list-price USD, and the dashboard phrases them with
`moneyText`.

- `rework_headline` — "Rework after delivery (last N days)" with the
  window you picked. Up to four rows. `pieces`: `text` is "{n} of your
  {total} pieces of work needed changes after Claude delivered them. That
  rework cost {amount}. {u}% came from requests that left something out,
  {c}% from Claude's mistakes, {x}% from changes of mind." then "{o}% came
  from failed tools, plan gaps or a mix of causes." when some rework had one
  of those causes (the shares are left out when no rework had a cause
  reported; with nothing to change it reads "None of your {total}
  pieces of work needed changes after Claude delivered them."), with
  `count`, `total`, `share`, `cost`, `tokens` (the agents' included) and
  `period`. `unknown`: "We couldn't tell
  why for {k}%: run /cg-feedback after a piece of work to say", present
  when some rework cycle has no cause. `requests`: sessions with no start
  inside them can't be cut into pieces, so they are counted by the messages
  that asked for something, in their own sentence with their own cost,
  never mixed into the piece rate, cost or shares above it. `unknown`
  counts the rework cycles of those pieces with no cause reported (or, with
  none reworked, every session's), so it reads beside the shares. `asides`:
  "Not counted as rework: {n} messages you sent while background work ran
  ({amount})." present when a delivered piece has any, with `count` the
  messages and `cost` what they cost (the parenthesis is left out when
  there is no price), and no `total`, `share` or `tokens`.
- `rework_causes` — one row per cause and source: `cause` (`left_out`,
  `missed`, `changed`, `tools`, `plan_gap`, `mixed`, `not_reported`, or
  `plan_fixes`), `source` (`feedback`, `Claude tag`, `Haiku tag`,
  `inferred`: no answer or tag gave the cause, so the follow-up was read
  from your message or the tag's `shift` alone), `pieces` and `sessions` (the pieces with any, and the
  sessions we couldn't cut into pieces with any, kept apart so a session
  is never called a piece), `cycles`, `share` (of all rework cycles),
  `cost`, `tokens`, `detail` (the counts in words; `left_out` also cites "N of M
  follow-ups were things your request left out" once 3 of your answers
  say so, and `missed` names where you said Claude missed it),
  `try` and `paste`. Rows run your feedback first, then Claude's tag,
  Haiku's tag and inferred, the biggest first. The paste lines: `left_out`
  "Here is what I want, the files it involves and what done looks like: <say
  it here>." (`/cg-brief`, with a Try line that names the skill, while Work
  habits shows its `brief_clearly` card); `missed` "Before you finish, re-read my request, check each
  point is done, and run the tests for what you changed." (its `try` line
  is the one `capture_catalogue.MISSED_IN_LINES` gives for where you said
  Claude missed it: the message restated as a checklist, the plan ticked
  off step by step, a rule that is buried, or details lost in a long
  session); `changed` "Plan this first and wait for my go-ahead before
  changing any files."; `tools` none, a link to the checks;
  `plan_gap` asks for the files, the decisions and a done-when line.
  `plan_fixes` ("Fixes after a plan you approved", source `inferred`) is
  added when `habits.fixes_after_plan` has 5 plans (`MIN_GROUP`) and some
  needed `PLAN_FIXES_MIN` or more fixes. `not_reported` reads "Cause not
  reported" and says to run `/cg-feedback`; no row says Claude got it wrong
  unless your answers or a tag did.
- `rework_admitted` — Claude's admitted mistakes. `admitted`: "Claude
  admitted {n} mistakes in {m} pieces: you caught {u}, it caught {s}
  itself. {i} were instructions it had been given. The rework after the
  ones you caught cost {amount}." (singular for one; the instructions
  sentence only when there are some). It counts the settled `admit` words
  (`claim`, `change`, `instruction`) and who found each
  (`Turn.admit_caught`, else your message before it); `cost` is the
  admitting cycle (when it was rework) and the run of rework after it, each
  cycle once. `fix` and `paste` are the `MISSED_IN_LINES` line for where you
  said Claude missed things. `possible`: replies that read like an
  admission nobody tagged (`Cycle.admit_possible`), said apart and never in
  a total; it says "more" and "above" only when confirmed admissions sit
  above it.
- `rework_by_week` — weeks (Monday, in your time zone) from the first piece's
  to the last, a week with no piece kept: `pieces`, `reworked`, `share`
  (empty under 5 reworked pieces), `cost`, `caught` (admitted mistakes you
  caught) and `caught_per_piece` (empty under 5 tagged pieces, and empty
  rather than 0 for a week before capture was on). Pieces we couldn't cut
  are left out of `pieces`, `reworked`, `share` and `cost`; `caught` and
  `caught_per_piece` count every piece, as the admitted-mistakes line does.
- `rework_by_level` — `easy`, `normal`, `hard` and `unknown` (not tagged):
  `requests` (messages that asked for something, messages you sent while
  background work ran that changed no files left out), `rework`, `rate`
  (rework per request) and
  `cost`. Per request, not per piece, as a hard piece has more requests;
  each request counts under its own level.

## `capture` (`habits.py`)

- `capture_usage` — what metrics capture cost while it was on, measured
  from the transcripts (`capture.usage`): the level, since when, note
  and tag tokens, cost and share of spend, how often Claude tagged its
  replies and its agent reports, and the `/cg-feedback` runs and their
  cost; `sessions_with_notes` (main sessions that carried a capture
  note) and `after_compact_notes`/`after_compact_cost` (SURV-3: notes
  landing at or after a real compact boundary, priced at the fuller
  post-compaction rate and broken out as their own line rather than
  folded into a scope's cost); then what it has cost a week since it
  began (`capture.weekly_cost`) next to what the habits worth trying
  that need its reports or your feedback are worth a week
  (`habits.capture_dependent_value`) — a note says so instead of a value
  when nothing measured yet depends on either. The dashboard's Setup ›
  Capture and capture banner show the same figures from `/api/capture`'s
  `roi` field; its per-metric "worth" table (SURV-8) is hidden until at
  least `habits.MIN_GROUP` sessions have a note to measure from.
  `step_down_target`/`step_down_tokens_saved`/`step_down_weekly_saving`
  (CAP-7, `habits.capture_step_down_suggestion`) carry a suggestion to
  step the `[capture] level` down one step (`essentials`/`standard`/
  `deep` only -- `free` asks Claude nothing, so there's no smaller step
  to suggest), blank/zero when there isn't one: every metric the step
  would drop needs enough of its own answers (the per-metric bar
  `capture_view`'s "Enough collected" note also uses) *and*
  `habits.d_level_stability` needs to say the self-report calibration
  signal that evidence backs has settled, not just have enough of it. A
  note spells it out with a runnable `claudeglass capture level
  <lower> --dry-run` command and the command that undoes it -- this
  never changes `config.toml` itself ("no apply button": ClaudeGlass
  never lowers the level on its own). The dashboard's capture banner
  shows a cheaper, unstable-signal-agnostic version of the same command
  (`capture_view._step_down_note`) once the dropped metrics alone have
  enough answers, since checking `d_level_stability` there would need a
  full habits pass the dashboard's poll doesn't already pay for.

## `workstyle` (`workstyle.py`)

- `workstyle_archetypes` — one row per detected archetype
  (`overseer-fanout`, `plan-high-implement-low`, `workflow-heavy`,
  `effort-varied`, `chat-only`, `single-model`, else `mixed`): sessions,
  share of sessions, spend (what those sessions cost, subagents
  included) and a one-sentence description. Rows run by spend, so the
  first row is the archetype that cost the most; a tie goes to the one
  with more sessions, then to the first by name. Each session gets the
  first archetype whose evidence (model by role, effort spread, spawn
  counts, plan-mode-then-lower-model-implementer sequences) it matches,
  in that order. The spawn count is the agents the session started with
  the Agent tool: a workflow's own agents, and agents other agents
  started, are not counted. `recommend.py` conditions
  on the first row's archetype so a chat-only session is never told about
  subagent TTLs, and holds back "stop spawning agents" (`subagent-volume`)
  when overseer-fanout sessions account for 30% or more of the spend
  (`fanout_spend_share_pct`) — see
  [Recommendations](#recommendations-recommendpy) below.

## `prompting` (`prompting.py`)

Counted from what the parser keeps about each message you typed and each
reply (`Turn.prompt_steps`, `prompt_plan_mode`, `human_vague`,
`human_ack`, `human_go`, `human_status`, `human_repeat`, `reply_asked`,
`coach_tip`): counts and flags, never your words. `reply_asked` means a
reply ends on a question to you: a question mark must close one of its
last two sentences or a list item that ends it, after code, links, a
ClaudeGlass tip and the tag are cut. `human_go` and `human_status` mark a
message that only tells Claude to carry on or only asks how it is going;
neither is a repeat or a vague correction. `human_plan_handoff` marks a
message that opens with Claude Code's own plan hand-off ("Implement the
following plan"): only the flag is kept, and it links a build that started
fresh to the plan approved before it (see
[`plan-handoff.md`](plan-handoff.md#how-each-build-began)). Habits with a live hint use that
hint's own rule and default threshold
(`capture_catalogue.COACHING_THRESHOLDS`), so they count whether or not
coaching notes were on. `plan_first`, `vague_fix`, `repeat_ask` and
`stop_loop` no longer have a live hint and use
`capture_catalogue.REPORT_THRESHOLDS`, which `config.toml` does not change.
`context_carried` replaces the dropped `clear_context` hint.

- `prompting_habits` — one row per habit seen in the window, the costliest
  first: `habit` (`drip_feed`, `repeat_ask`, `status_poll`, `stop_loop`, `plan_first`,
  `vague_fix`, `big_paste`, `context_carried`), `times`, `per_100` (per 100 of your
  messages that asked for something: not a go-ahead, a status check, a
  thank-you or a reply to a plan, so `status_poll` can pass 100), `cost` (list-price USD; empty for `plan_first` and
  `vague_fix`, and for any habit with nothing priced, which the page shows
  as "Not priced", never as a zero), `basis`
  (what the cost counts), `trend` (`falling`, `rising` or `steady` over
  the last eight weeks, `new` with fewer than three weeks of three
  messages or more to go on, or `unmeasured` when every week is zero),
  `weeks` (the rate per message by week, the worst week as 100, `-` for a
  week with fewer than three messages), `try` (what to do instead) and
  `period` (what `cost` totals over, as the rework section words it: "over
  the last 30 days"; empty when the caller named no window). Weeks start
  on the Monday of `config.tz`, as everywhere else, not on a UTC Monday.
  Costs: `drip_feed` is what each message after the first in a
  run paid to take in the context (a run is of small change requests,
  each sent within 20 minutes of your message before it and answered, in
  the reply it started, with a change to a file of yours: an edit or a
  shell write outside a `.claude` folder, or a subagent's; a go-ahead, a
  thank-you, a status check, a question, a statement, a report, an
  explain request and an answer to Claude's question neither count nor
  end it); `repeat_ask` the reply before the
  repeat, when it was an answer with a file change that missed (a poll, a
  go-ahead or a thank-you is never a repeat); `status_poll` the reply each
  poll drew, for every message that only asks how the work is going
  (`Turn.human_status`), whether or not work was running in the
  background: it took over the poll cost `repeat_ask` used to show;
  `stop_loop` the replies you
  stopped, counting only bare stops (Esc on a reply: not the tail of a call
  you turned down, and a message stopped before any reply and sent again
  counts as a stop that cost nothing); `vague_fix` counted only, with no
  cost: it needs a correction or bad-outcome phrase and skips a question,
  a go-ahead, a thank-you, a status check, an image and a retry after a
  failed reply; `big_paste` carrying the pasted text (a cache write, then
  a cache read by each later reply until a summary); `context_carried`
  what the replies of a new piece of work paid to read the earlier work
  again (a piece the reply's tag calls new, or one that follows a break of
  over an hour with no tag saying the work went on), when at least 20,000
  tokens of earlier work were in context.
- `prompting_tips` — only once there are coaching notes: one row per hint
  whose note asks Claude to pass a tip on, hints told to pass it on every
  time first, with `notes`, `shown` (replies to that message that hold
  that note's own tip words, `Turn.coach_tips`: those Claude passed on), `shown_pct`, `relay`
  (`relayed N of M` for a hint
  whose note orders the tip every time, so a tip left out was missed;
  `judged relevant N of M` for
  `big_paste`, where Claude decides whether the message calls for it and
  a tip left out is no miss; `no tip asked` for `quiet_output`, a note to
  Claude alone, counted by its notes and by Claude calling it a misfire,
  `Turn.coach_disowned`; empty for a hint the hook wrote no note for),
  `glass` (tips the ClaudeGlass mod showed itself, counted from its sensor
  files, `mod_events`), `where` (the places it showed them, with counts),
  `total` (`shown` plus `glass`: the tips shown by both), `misfires` (notes whose replies called
  the tip a misfire, `Turn.tip_disowned`), and your own answers to the
  tip question: `useful`, `known` (you knew it already) and `wrong`, with
  `trust_pct`, the share of your answers and Claude's misfire calls that
  said it was useful (empty with neither). Two wrong answers or misfires
  raise or mute a hint, and two `known` answers, more than `useful`,
  show it once a session (`coaching.tip_rules`, written to
  `coaching.json` by the daily run). `shown` and its share count the
  sessions this version read: a digest an older parser wrote, whose
  transcript is gone, holds the tip fields in an older meaning, so its
  session is left out of `shown`, `shown_pct`, the `relay` text and the
  `quiet_output` misfires, while `notes` still counts every session.
  Misfires of a hint that asks for a tip come from `Turn.tip_disowned`,
  which no version changed, and still count.

  `prompting_glass` — only once the mod's sensor files hold a session of
  the report: a single row with `sessions` (your sessions with a message of
  yours), `with_glass` (those the mod wrote that it was present in),
  `with_glass_pct`, `where` (the part of Claude Code each used, by count)
  and `tips` (tips the mod showed). Both tables take the mod's events from
  `mod_events` (`Store.read_mod_events`, or the CLI's read-only copy of it)
  for the sessions the report covers.

  `prompting_effect` (`glass_effect.py`) — only when at least one session of
  the report has an event of the mod (a `present`, `note`, `rebuild`,
  `cold_send`, `compaction` or `tweak` event): the effect measurement, one row per
  figure with `with_glass` and `without_glass` (raw values; `row_kinds`
  gives each row's unit), `with_sessions` and `without_sessions` (the
  sessions that have the figure), `difference` and `verdict`. The groups
  are the sessions of the `prompting` section (a message of yours) with and
  without any event of the mod. The rows:

  - `cost_per_reply` — the median over sessions of the session's cost (main
    session and agents, the report's per-session cost) over its replies
    (priced main-session turns, not the estimated compaction call).
  - `end_context` — the median of the last priced main-session turn's
    context, the figure `Store.median_end_context` takes. A `/clear` starts
    a new session, so this is how full the context was when you cleared or
    closed the session.
  - `cold_per_100` — cold-cache sends per 100 replies to a message of
    yours (the same replies the sends are counted among), pooled over the
    sessions: a reply to a message of yours that rebuilt a context of
    `cold_min_tokens` (coaching threshold, 100,000) or more after the cache
    lifetime of the reply before had passed (`recache.detect`, signature
    `full-expiry`, by the clock). Worked out from the transcripts for both
    groups. The mod's `cold_send` events add a note on how many sends it
    warned about, for its sessions only.
  - `compaction_churn` — the share of sessions with two or more
    compactions in the main session (`compaction.compactions_in`).
  - `tips_desktop` — tips shown per Desktop session (transcript entrypoint
    `claude-desktop`, or the mod wrote that it ran on `desktop`): without
    the mod the tips Claude passed on (`SessionPrompting.tips`), with it
    those plus the ones the mod showed (`prompting.glass_tips`).

  Either group under 10 sessions with the figure gives `difference` as "Too
  few sessions with ClaudeGlass yet to compare" (or "without" when that
  group is the short one) and no `verdict`. Otherwise `difference` is the
  relative gap in words ("about 12% lower"), and `verdict` is `Measurable`
  when the 99% interval of a seeded bootstrap of the difference (1,000
  resamples of the sessions, a fixed seed per figure, so the same sessions
  always read the same) leaves zero, else "No measurable difference yet".
  The interval is 99% rather than 95% because five figures are read at once
  (Bonferroni). Non-interactive runs (`entrypoint` `sdk*` or `mcp`) never
  write `present`, so they are left out of both groups. A `claude -p` run
  started inside a Desktop session inherits the desktop app's entrypoint
  and cannot be told from the session itself, so it counts as a Desktop
  session without ClaudeGlass; the table's notes say so. The table's notes
  say the groups may differ in other ways, so a gap is no proof the mod
  caused it, and that most sessions without the mod are from before it was
  added.

  `prompting_tweaks` (`glass_effect.py`) — beside it, when a session of the
  report has a `present`, `tweak` or `compaction` event: one row per kind of
  tweak the mod offers (`summarise`, `readd`, `check`, `hold`) with `pressed`
  (the `tweak` events of that kind). The `summarise` row also has
  `kept_with` and `kept_without`, the kept rate (kept over kept plus
  missing, pooled) of the `compaction` events with `instructed` 1 and 0; an
  event the mod left `instructed` off is in neither. The `readd` row has
  `referenced`, the sum of the `after` counts of the `readd` presses (the
  re-added items later replies used, once the mod has settled the count;
  blank when none has). A `compaction` event's own `referenced` is a
  running count that every later summary repeats, so it is not summed.
  With no tweak and no instructed summary the table has no rows and the
  dashboard shows "No tweaks pressed yet."

  The habit rows above also leave out what you excused: a drip feed, a
  repeat or a vague correction you called Claude's miss (`why=missed`)
  or a change of mind (`why=changed`) is no habit of yours.

## `workflows` (`workflows.py`)

From `<session>/workflows/wf_*.json` run files:

- `workflows_summary` — one metric/value row each: total runs, total
  agents spawned, total cost, mean agents per run, mean cost per run.
- `workflows_status_mix` — run `status` (`completed`/`killed`/other
  observed values) counts and share.
- `workflows_detail` — the costliest runs, one row each: run id,
  session id, status, agent count, phase count (never a phase's
  `detail`, which can carry workflow source or prompt text), cost,
  started/finished.

## `phases` (`phases.py`)

Classification rule (`classify_turn_phase`, first match wins): **OTHER**
if the turn used no tools; **DISCOVERY** if every tool used is one of
Read/Grep/Glob/WebFetch/WebSearch/ListAgents and the turn made no edit;
**IMPLEMENTATION** if the turn made a "real" (non-scratch) edit or ran a
Bash/PowerShell command that isn't a recognised test/build tool;
**VERIFICATION** if the turn ran a recognised test/build tool (`pytest`,
`python -m pytest`, `dotnet test`/`build`, `npm test`, `npx
vitest`/`playwright`, `go test`, `cargo test`, `make`, `mvn`, `gradle`)
or made a scratch (temp-dir) edit; **OTHER** otherwise. A turn that both
edits *and* runs a test/build command in the same turn lands in
IMPLEMENTATION, since DISCOVERY/IMPLEMENTATION are checked first — noted
here since a turn usually does one or the other, not both. A scratch
edit is one to a file in a temp folder, whether its path is written with
backslashes, forward slashes or Git Bash's `/c/`, and in any case. A temp
folder is told by the shape of the path from its root: the Windows user
and system Temp folders (also in long-path, WSL and Cygwin form), macOS's
`/var/folders/.../T/` and `/private/tmp/`, and `/tmp/` and `/var/tmp/`.
The reading machine's own temp folder counts too, so a service, an export
or another machine counts the same edits. A folder named `temp` inside a
project is not one. Parses before `PARSER_VERSION` 51 knew only the
reading machine's temp folder, and parses before 36 matched only its own
spelling, so a forward-slash path on Windows counted as a real edit.

- `phases_summary` — turns, new tokens, cache-read tokens, output
  tokens, cost and cost share per phase.
- `phases_by_transcript_kind` — the same, cross-tabbed by transcript
  kind (`top-level`/`subagent`/`workflow-agent`). A workflow agent is one
  a workflow run started, found under
  `<session>/subagents/workflows/<run_id>/`; it keeps the agent type it
  was started as (`workflow-subagent` when it has no name), so
  `phases_by_agent_type` still files a named one under its type.
- `phases_by_agent_type` — the same, cross-tabbed by agent type.

A DISCOVERY cost share above the module's threshold (default 35%,
evaluated whenever the section is present: with `--phases` on the CLI,
always on the dashboard) feeds the `discovery-share`
recommendation — see [Recommendations](#recommendations-recommendpy)
below.

## `config` (`report.py` via `snapshots.py`) and `config-diff` (CLI-only)

The assembled report's own `config` section renders one
`config-diff-<key>` table per config key that changed between two
snapshots of the same project (the first 20 keys alphabetically —
`report._MAX_CONFIG_DIFF_KEYS`), automatically, with no key to name. A
project's snapshots are read as its own run, so switching between
projects is never a change, and a project filed under both drive-letter
spellings is one project. The snapshots are every one recorded, not only
the window's, and with a project picked the section reads only that
project's. When snapshots exist it also adds:

- `effective-config` — per project, each key's value in the latest
  snapshot and the settings layer it came from.
- `config-layers` — per project and settings layer: whether the layer
  file is present, and its agents, skills, rules, CLAUDE.md bytes,
  commands and MCP servers.
- `config-groups` — projects that share the same effective config
  (hash, project count and list, sessions).
- `config-drift` — only when observed session values exist: sessions
  whose observed value (for example the model) differs from the
  snapshot's. A model alias such as `opus` matches any model of its
  family, `opusplan` matches Opus or Sonnet, `default` always matches,
  and a full model id must match exactly (see
  [config-layers.md](config-layers.md)). A session is read against its
  own project's snapshot, never another project's.

The standalone `claudeglass config-diff` subcommand, described
next, is a separate, narrower consumer of the same underlying table
function for when you want exactly one key (or every changed key)
outside a full report run.

## `config_diff` (`snapshots.py`)

Reads the JSON files `hooks/snapshot-config.py` writes (see
[The SessionStart hook](reference.md#the-sessionstart-hook)).

- `config-diff-<key>` — `config-diff --key KEY` prints one, and
  `config-diff --auto-keys` prints one per changed key (a key that
  changed between two snapshots of the same project). Per distinct
  value of that config key across a window: sessions, turns, cost, cost
  per session, re-cache share, compactions per session, median span. A
  table note lists the keys that also changed in the same project's two
  snapshots, since a before/after comparison across two different
  snapshots can't isolate one key's effect from everything else that
  changed alongside it.

The subcommand prints these tables as plain fixed-width text, with each
table's notes under it.
`snapshots.build_config_section` wraps the same table in a
`config_diff` section for a library caller; nothing in the CLI or the
report calls it.

`snapshot_for(session_first_ts, snapshots, project_key=None)` joins a
session's first timestamp to the latest snapshot at or before it. With
`project_key` (one key, or every key the project goes by, such as its
two drive-letter spellings), only that project's snapshots and the ones
recorded with no project (schema 1) count; with `None`, every snapshot
does. `project_chains`, `diff_keys` and `co_changed_keys` are the
lower-level functions this table is built from.

## `compare` (`compare.py`) — CLI-only

`claudeglass compare --a <spec> --b <spec>` (v0.3 "Feature
expansion" item 6). Not part of `report.build_report`'s fixed section
list — a standalone comparison of two independently-selected arms of
sessions, each named by a `window:<since>..<until>`, `key:<key>=<value>`
(a flattened `snapshots.flatten_snapshot` key), `profile:<id>`, or
`project:<slug>[,<slug>...]` spec (see [`docs/compare.md`](compare.md)
for the full grammar). A session can match both arms, neither, or
exactly one — the specs are independent membership tests, not a
partition.

- `compare_overview` — twelve metrics, one row per metric, Arm A/Arm
  B/delta/delta-%% pre-formatted as display text rather than raw numbers
  (see the module docstring: the `Table` contract's one-`kind`-per-column
  rule can't otherwise fit five different metric kinds in one narrow
  table). The headline nine are per-session means or ratios — sessions,
  priced turns per session, cost per session, new tokens per session,
  cache-read share, re-cache share, compactions per session, median
  session span, mean first-turn cache-creation write — so a delta
  reflects a real behavioural difference rather than one arm simply
  having more sessions than the other (review finding S4: arm *totals*
  used to lead the table, so a bigger arm always showed a large delta
  regardless of any per-session change). The three arm totals (priced
  turns, cost, new tokens) are kept as separate rows labelled "...
  (informational)" further down the table rather than dropped. A
  `sample_ok` column (`yes`/`no`) flags whether *both* arms cleared
  `--min-sessions`.
- `compare_by_stratum` — the same two arms split by `--stratify`
  (`purpose`, `mode`, `task`, or any mix — default `purpose,mode`, plus
  `task` once half of both arms' sessions have a reported one), with a reduced,
  raw-valued metric set (session counts, a `sample_ok` flag, cost and
  new tokens per session, cache-read share, and a note) so this table's
  own CSV/JSON export stays numeric. A stratum
  below `--min-sessions` in either arm shows its session counts only,
  every metric cell blank, and a note explaining the suppression.
- `compare_co_changed` — only populated when *both* arms are
  `key:`-selected: the other flattened config keys that differed between
  each arm's "representative" snapshot (the snapshot most of that arm's
  sessions actually joined to), excluding the arm's own compared key.
  Empty with an explanatory note for any other arm-kind combination.

Every table's notes always carry the plan's "observed, not controlled"
caveat (Risks and gaps item 2: correlation is not causation) plus each
arm's own exact selection rule, so a delta is never presented as
evidence the arm's own setting *caused* it. The `profile:<id>` arm form
is implemented and tested, but nothing copies the `profile_id` the
`snapshot-config` hook records onto `SessionRecord.profile_id`, so it
currently matches zero sessions in any real corpus.

## `reconcile` (`reconcile.py`) — CLI-only

`claudeglass reconcile --admin-csv <file> [--by day|model|day,model]`
(plan "Enterprise use"/"Finance"). Also not part of the assembled
report — an entirely offline comparison of this tool's own per-turn
accounting against a CSV export you already pulled from the Anthropic
Console/Admin API. No network call is ever made.

- `reconcile_by_period` — one row per distinct day (and/or model, per
  `--by`), each token metric (input, cache-creation, cache-read, output)
  and cost as four columns, `<metric>_local`, `<metric>_admin`,
  `<metric>_delta` and `<metric>_delta_pct` (delta is always local
  minus Admin; delta-% is against the Admin figure), plus a fixed
  `TOTAL` row. `--days`/`--since`/`--until` (the same common-parser flags
  every other subcommand uses) restrict both the local and the Admin
  side to the same window before grouping.

The Admin CSV's header row is mapped tolerantly (see
[`docs/compare.md`](compare.md#admin-csv-column-mapping) for the exact
mapping table) — every header spelling and the `_5m`/`_1h`
cache-creation-split convention are this module's own assumption, not
confirmed against Anthropic's published export schema. A column the
mapper can't place is listed, not silently dropped, in a section note;
another note always lists the fixed set of reasons a correct local
figure and a correct Admin figure can still legitimately differ
(subscription usage having no Admin cost, a shared API key used by
other tools, workspace filters on the Admin export, UTC-day-boundary
disagreement, and an unknown model priced at zero locally).

`reconcile.claude_code_reported_costs(corpus, pricing)` (SURV-5,
`PARSER_VERSION` 19) is a second, separate comparison the same module
now offers: one `ClaudeCodeCost` per session whose top-level transcript
carried at least one `cost-state` line (most don't — an infrequent,
apparently version-gated line), pairing Claude Code's own self-reported
running total (`TranscriptMeta.cc_cost_usd`/`cc_cost_has_unknown_model`)
against this tool's own locally-priced total for that same session.
Unlike `reconcile_by_period` above, this needs no Admin CSV and makes no
network call — it is the `cost-state` half of plan P9's later "Q1 gap
metric" (the other half, a statusline ground-truth signal, is separate,
later work); this phase stops at supplying the paired numbers, not the
gap-metric table/note/threshold display itself.

## `usage_windows` (`tools/log_usage.py`)

Not to be confused with the report's own [`usage`](#usage-usagepy)
section above (`usage.py`, day/week/month/project/entrypoint cost from
transcripts) — this section is about your Claude Code *subscription's*
5-hour/7-day plan percentages, from an entirely different data source:
`~/.claude/claudeglass/usage-log.csv` rows appended by the statusline
logger, or by `python -m claudeglass.tools.log_usage` from a
pasted `get_usage` result, deduped by session/reset-time/used
percentage. It has a `build_section` function like every other section
here, but nothing in `report.py`/`cli.py` calls it yet, so it doesn't
appear in `claudeglass report`'s output — call it directly:

- `usage_windows_latest` — per window (`five_hour`/`seven_day`/
  `spend_limit`), the
  latest used percentage, its reset time, and sample count. Comes back
  empty (with a note) when no usage-log rows exist yet.
- `usage_windows_regression` — a simple linear fit of used-percentage
  against cumulative new-token volume within a reset period, per window:
  slope (`% per million tokens`), intercept, sample count, and the reset
  period it was fit against. Requires `token_totals_by_window` to be
  supplied by the caller; skipped with a note when not enough samples
  exist.

## `agent_startup` (`context_budget.py`)

What each subagent type is given before its first turn. Built from each
subagent transcript's events before its first priced turn
(`ContextBudgetStats.add_subagent`); sizes are characters divided by the
characters per token measured on your own first calls (the
`context_budget_calibration` table below; 4.0 until a model has ten). A
dashboard view of one project uses the ratios measured on every project in
its window. A CLI report measures its own sessions. A
fork (its first turn reads most of the parent's context from cache, or its
agent type is `fork`) is counted in `fork_spawns` and kept out of every
average. No tables and one note when nothing was measured.

A subagent transcript writes its tools snapshot (`prompt_snapshot` with
tools), `agent_listing_delta` and `mcp_instructions_delta` after its first
call, not before it. The breakdown takes the first snapshot that lists
tools wherever it sits (a later header-only snapshot does not reset it),
and counts both deltas as startup parts when they arrive before the second
call. The snapshot's per-tool sizes are kept for built-in tools by name
and for MCP tools as a total per server (never a description, a schema or
any other name). An MCP server's deferred tool names and its instructions
are sized the same way, per server, from the first two calls.

A tools list (`tools:` in an agent file) leaves out the tool definitions
an agent type never calls, and the skills list and the agent list go with
the Skill and Agent tools. `agent_startup_diet` and `agent_startup_servers`
price that. Tool definitions are the front of a cached prefix that sibling
spawns share, so only the spawns that wrote it (their first call read
less than half of it from cache) pay the cache-write price for them; every
other part is written by each spawn. Each part is then read on every later
call. The window is the span of the first calls, and at least 7 days, so
`window_days` scales an amount in the window to 30 days.

Every comparison across agent types reads the first call on one model: the
same tools are 51.5k tokens on Haiku 4.5 and 69.4k on Sonnet 5. A row
averages the spawns on the model most of its spawns ran on (`model`),
counts the others in `other_model_spawns` and leaves them out. What needs a
tools snapshot (`removable_tools`, `agent_startup_tools`,
`agent_startup_diet` and `agent_startup_servers`) is read instead on the
busiest model with 5 or more spawns that recorded one (failing that, the
model with the most such spawns), since older transcripts have none and
the busiest model can have no tool data at all. The tools, diet
and servers tables name that model in their own `model` column;
`removable_tools` sits in the breakdown, whose `model` stays the busiest
one.

- `agent_startup_breakdown` — per agent type: `spawns`, `fork_spawns`,
  `model`, `other_model_spawns`, `startup_tokens` (the first turn's whole
  input), the mean per spawn of `task_prompt`, `claude_md`,
  `skills_listing`, `tool_lists`, `hook_context`, `other_attachments`,
  `system_prompt` and `tool_definitions` (the last two only when a
  snapshot was recorded), `not_recorded` (the rest; a spawn with no
  snapshot leaves its tool definitions here, since Claude Code writes the
  snapshot after the first call), `measured_pct`,
  `write_price` (the first turn's model's cache-write list price per
  million tokens, weighted by that call's own 5-minute and 1-hour write
  split, or the 5-minute price when it has none; used to price each part), and
  `claude_md_managed` (PROF-11/F13 — the share of `claude_md` that is
  Managed policy CLAUDE.md, which still loads regardless of
  `omitClaudeMd`; `goals._omit_claude_md`, `whatif._omit_claude_md` and
  recommend.py's `spawn-claude-md` rule all subtract it out before
  pricing what `omitClaudeMd` would save), `read_price` (the same model's
  cache-read list price per million tokens), `later_calls` (the mean number
  of calls after the first) and `removable_tools` (the size of the tool
  definitions and MCP servers the agent type was offered and called in
  fewer than a tenth of the spawns offered them: what a tools list on the
  agent would leave out. Tools Claude Code adds whatever the list says,
  `StructuredOutput`, `SubagentHandback` and `advisor`, are not counted) and
  `largest_tools` (the three largest tool definitions or MCP servers in the
  start on the measured model, each with its average size per spawn
  offered it, like `Bash 4.6k, figma 2.3k` (servers named as above); empty when no spawn
  recorded its tools), `task_prompt_top_share` and `task_prompt_top_run` (the
  share, 0 to 100, of the task prompt tokens that came from the largest single
  workflow run, or session for spawns outside workflows, and its id). The startup chart's "Tool definitions" tooltip
  repeats it.
- `agent_startup_tools` — per agent type, one row per tool (built-in) or
  MCP server it was offered and rarely used (called in fewer than a tenth
  of the spawns offered it): spawns offered, spawns that used it and the
  definition size, largest first.
- `agent_startup_diet` — per agent type (report only): what a tools list
  would take out of a start, on the model with the most spawns that
  recorded their tools. `keep_tools` are the tools and MCP servers (as `mcp__server__*`) called
  in at least a tenth of the spawns offered them, whether sent in full or
  loaded when asked for. `rare_tools` are the rest. For `workflow-subagent`,
  Edit, Write, MultiEdit, NotebookEdit, Bash and PowerShell are never rare
  once any of its spawns, on any model, called them: they go to
  `keep_tools` and the amounts and saving are worked out without them.
  `dropped_definitions`,
  `dropped_deferred` (the deferred tool names of the MCP servers left out),
  `dropped_skills` (the skills list, when Skill is left out) and
  `dropped_roster` (the agent list, when Agent is left out) are tokens per
  spawn; `kept_instructions` are the instructions of MCP servers left out,
  which stay under a tools list and are not counted in the saving. Then the
  `later_calls`, `prefix_write_share` (the share of spawns that wrote the
  tool definitions), the two prices, `saving_usd` across the spawns
  measured (list prices) and `window_days`. `rare_sizes` gives each
  rarely used tool's definition, deferred names and instructions in tokens
  per spawn (`tool=definition/deferred/instructions`), so a card can work
  the amounts out again for the tools the agent's file still lists. `rule_kept_tools` names the tools that write files or run commands which a run of that agent called on any model, so `keep_tools` holds them; the card's why names apart only those still on the line it proposes, so a tool the agent's file no longer offers, or one its `disallowedTools` withholds, is never said to stay. Whether the skills list and the
  agent list really go with their tools is not in Claude Code's docs, so
  the `spawn-tools-list` card asks for a before and after check.
- `agent_startup_servers` — per agent type (report only): one row per MCP
  server it was offered and called in fewer than a tenth of the spawns
  offered it, largest first and at most 12: spawns offered and used, per
  spawn the tool definitions, deferred names and instructions in tokens,
  the cost across those spawns of the definitions and deferred names
  (what a tools list leaves out; the instructions stay under it and are
  not in the cost) and `window_days`.
- `agent_startup_stack` — per agent type (from `context_files.py`): the
  mean first call split in the order it arrives. `system_tools` is the
  first call's whole input less the next two columns (system prompt, tool
  definitions, skills list, hook output and environment notes),
  `auto_files` the CLAUDE.md files Claude Code loads for it (`claude_md`
  above), `standing_reads` the tokens per run of the files this agent type
  reads by habit, `brief` the task prompt, `total` their sum and
  `standing_files` how many files that is. A file counts as read by habit
  when the type read it in 3 or more runs or in 20% or more of them, and
  at least 3 runs of that type were seen. Reads arrive after the first
  call and are carried (and paid for) like the loaded files.
- `agent_startup_unused` — per agent type: spawns measured, the skills
  list size, spawns given it and spawns that called the Skill tool,
  spawns offered MCP tools and spawns that called one, the CLAUDE.md
  size, spawns that only used search and read tools and spawns that edited
  files (called Edit, Write, MultiEdit or NotebookEdit).
- `agent_startup_shared` — parts (CLAUDE.md by source, and the other
  parts) that at least half the agent types receive at about the same
  size, with where they come from and the total across spawns. A
  CLAUDE.md source is averaged over the spawns that loaded it, so spawns
  that took none in don't pull its size down.

## `context_budget` (`context_budget.py`)

Answers the owner question "do we track preloaded skills, the system
prompt, and the autocompact buffer?" A transcript never carries those
sizes directly, so every column ending `(est)` is a clearly labelled
*estimate* built from what is captured (the first call's size, a
HUMAN_TEXT/`skill_listing` attachment's own `size_chars`, a schema-2
config snapshot's `content_layers`), converted from characters to tokens
at the characters per token measured on your own first calls
(`context_budget_calibration`) — Claude Code's own `/context` view
remains the authoritative breakdown; treat every `(est)` figure here as a
rough proxy, never as ground truth. Skipped cleanly (no tables, one note)
when the corpus has no top-level transcripts at all.

- `context_budget_baseline` — per project, plus one `all` row summing
  every project: the measured mean/median top-level first call (P0:
  uncached input + cache write + cache read; the same metric `agents`'
  `topology_session_baseline` reports, computed independently here rather
  than read back off that table), split into `shared_prefix` (read from
  cache), `session_written` (what the session wrote itself) and
  `first_prompt` (uncached input). Next to them, estimated buckets in
  tokens for `human_prompt` (the first HUMAN_TEXT event's `size_chars`, or
  the first turn's own `human_prompt_chars`, over the calibrated
  characters per token), `skills_listing` (every `skill_listing`
  attachment's `size_chars` preceding the first turn), `memory_files` (the
  joined schema-2 snapshot's `content_layers` user and project CLAUDE.md
  bytes + unscoped rules bytes (rules with a `paths:` key and nested
  CLAUDE.md files load only on demand, so they are left out; a snapshot
  without `unscoped_bytes` counts all rule bytes), plus the median auto memory (`MEMORY.md`) the project's first
  calls carried, which Claude Code loads in every session; `null` without
  a snapshot), `custom_agents` (labelled "Your own agents (est)": the
  snapshot's agent count out of the agent types the first calls' agent list
  named, times that list's size; with no list in the first calls, the count
  times a labelled 60-tokens-per-agent-listing constant; `null` without a
  snapshot. Agents from plugins are part of the agent roster but not
  counted here, whereas Claude Code's own Custom agents category includes
  them), `mcp_tools` (the MCP servers the project's sessions
  were offered, counted by what can be done about them, e.g. `"2 offered:
  1 you can turn off, 1 built into the desktop app"`, from the rows
  `tool_search` builds; with none offered, `"present, size unknown"` when
  the snapshot names at least one MCP server, else `null`: a config
  snapshot never carries a tool's size) with `mcp_servers_usd` (what
  offering those servers cost, from the same per-server prices as
  `tool_search`; a built-in desktop server is counted but never
  removable) and `mcp_tools_tokens` beside them (the
  definitions, deferred-tool names and instructions the first call
  carried, when it recorded them; the definitions are at the size of the
  request Claude Code logs, like the built-in tools'), `mcp_removable_tokens` (the same,
  leaving out the servers built into the desktop app),
  `controllable_est` (skills list +
  memory files + `mcp_removable_tokens`: the part a setting can change; most of P0 is
  Claude Code's own tool JSON, which none can), `system_prompt_est`
  ("System prompt (est)") and `builtin_tools_est` ("Built-in tools (est)")
  — Claude Code's own system prompt and built-in tool definitions, sized
  by `startup_sizes` from what the first call recorded (the mean over the
  sessions that recorded each, with the tools at the size of the request
  Claude Code logs; `null` when none did; no setting removes either) —
  and `system_prompt_and_tools_est`, labelled "Everything else (est)" — the
  residual: mean first call minus every other known `(est)` bucket,
  including those two, floored at 0 (`null` when the buckets alone exceed
  the first call). It holds Claude Code's deferred tool names and notes and
  any bucket that couldn't be estimated. The residual keeps its key from
  before the two columns were split out of it, because report JSON and CSV
  consumers read it. The `all` row's snapshot-derived buckets are always
  `null` (they can't be meaningfully combined across different projects'
  own snapshots); its system prompt and built-in tools are not.
- `context_budget_tools` — across every project, one row per built-in
  tool and MCP server the main sessions started with, largest first,
  measured from the request Claude Code logs (the `api-request-shape`
  line's tool definitions as sent), or from the snapshot it records on
  older versions (`startup_sizes`; the snapshot's definitions measure
  about 1.6 times the ones sent, so the request wins whenever the
  transcript has one): `tool` (the built-in's name, or an MCP server as
  `tool_search.server_label` names it), `kind` (`Built-in`, `MCP
  server`, or `Desktop app` for a server the app brings: the tool search
  rows decide, else a listed name that a session in the app offered), the sessions
  that started with it, the share of them that called it (any of a
  server's tools counts) and its size at the start, averaged over the
  sessions offered it (a server's size is its tool definitions, deferred
  names and instructions). A session with no tools snapshot is left out;
  a note says how many of the main sessions recorded theirs. Names and
  sizes only, never a description or schema. Drawn on the page.
- `context_budget_calibration` — one row per model: the characters per
  token measured for tool definitions (tool characters over the shared
  prefix the first call read) and for other text (text characters over
  what the first call wrote and took in uncached). Only first calls with a
  shared prefix and a recorded tools snapshot count, and a call whose ratio
  falls outside 1.5 to 8 characters per token is left out of that figure.
  A model needs ten such calls to get its own figure (the median of those
  calls); until then 4.0 stands in and the figure is left empty, and a
  model with neither figure has no row. Only those two numbers per model
  are kept. A dashboard view of one project shows the ratios measured on
  every project in its window, and a CLI report measures its own sessions,
  so the same project's table and token figures can differ between the two.
- `context_budget_autocompact` — per project: the configured
  `autoCompactWindow` from the latest schema-2 snapshot's effective
  settings (`null` if absent; a project with no snapshot of its own, such
  as a worktree, takes the newest window any snapshot sets, since
  user-level settings cover every project), the model's context window
  size (from a statusline ground-truth row when one is available for the
  project, else the rate card's window for the model setting —
  `context_window_source` names which), the *observed* effective
  autocompact threshold (median `compactMetadata.preTokens` over this
  project's own `trigger == "auto"` compactions that were not precomputed
  — `compaction.effective_autocompact_threshold`), the implied buffer,
  how many automatic summaries that median is drawn from, and whether the
  observed threshold drifted more than 10% from where the configured
  window should summarise. Claude Code summarises a constant 33,000 tokens
  below `autoCompactWindow` (400,000 fires at 367,000), so the implied
  buffer is the configured window minus the observed threshold (about
  33,000). With no window configured it is the window Claude Code picks
  for the model minus the threshold (from Claude Code 2.1.334, 400,000 on
  current 1M-context models) when the summaries fit that window, and the
  model's window minus the threshold otherwise. The configured window
  includes one `/autocompact` saved for the project's main model in
  `modelSettings`. The drift is measured against the window minus 33,000
  (`null` when either figure is unavailable). Only summaries from sessions
  that started under the configured window are compared with it: a
  session that ran under an older setting is not evidence about the
  current one.
- `context_budget_statusline` — one real, non-estimated line per
  session (last reported used tokens, window size, used percentage),
  present only once at least one usage-log row carries `context_window`
  fields (see `statusline.py`'s module docstring for how those columns
  get there — `python -m claudeglass.statusline` appends them to
  the same usage-log CSV `usage_windows` already reads, as three new
  trailing columns old-format rows simply don't have). Empty with a note
  otherwise. When every main session in the report ran in the desktop app
  (`claude-desktop`), which runs no status line, the empty table's note
  says so instead of asking for the logger, and the table carries
  `empty_variant = "desktop"` (`""` otherwise): the dashboard then reads
  "The desktop app doesn't run status lines; first-call sizes come from
  transcripts instead." A window with any session of another kind, or one
  with no recorded entrypoint, keeps the install note. `claudeglass report` (S1-exports) now loads
  `<config_dir>/usage-log.csv`, when present, with a tolerant reader and
  passes the resulting rows into `build_report` as `usage_log_rows` —
  so both this table and `cache_ground_truth` above populate for the
  ordinary CLI report too, not only for a caller that constructs
  `usage_log_rows` itself. These rows are scoped to the report's own
  `--days`/`--since`/`--until`/`--project` window (fix for review
  finding 8) — the usage-log CSV can span a session's entire history, so
  without this scoping a narrow-window report would silently mix in
  ground-truth rows logged long before or after the reported period.

`recommend.py`'s `baseline-bloat` rule (see
[Recommendations](#recommendations-recommendpy) below) fires on the
`controllable_est` column (30k tokens or more), never on the whole first
call or on how many MCP servers or plugins a config names, and cites that and this section's sized buckets as its evidence,
naming the largest one in its action text. Without a `context_budget`
section it does not fire.

## `tool_search` (`tool_search.py`)

Full write-up: [`docs/tool-search.md`](tool-search.md). Every transcript
in the window, main sessions and subagents alike: each gets its own
deferred-tool list.

- `tool_search_summary` — one row (`all replies`): replies requested
  with tools deferred, the most tools deferred in one reply and how many
  of those were MCP tools, definitions measured (loaded, or sent in full
  at the start, as the request Claude Code logged shows, else a
  `prompt_snapshot`) and their average size
  (tokens), tokens kept out of each reply, what keeping them out saved,
  the cost of the name list, replies that only called `ToolSearch` and
  their cost, and the net saving. The token and money figures are blank
  when no definition was loaded or sent in full in the window.
- `tool_search_by_server` — one row per MCP server (`built-in` for
  Claude Code's own tools), largest saving first (top
  `tool_search_top_n`, default 20): the most of its tools deferred in one
  reply, its definitions measured, the size each deferred tool was
  counted at, whether that size came from `its own tools`, from the
  `MCP tools loaded in this window` (a server with no tool of its own
  measured, when at least ten MCP tools were loaded), from a `typical MCP
  tool` (550 tokens, when fewer were) or from `all servers` (Claude
  Code's own tools with none measured), replies, tokens kept out of each
  reply and the saving.
- `tool_search_servers` — one row per MCP server the window's
  transcripts or config snapshots name (never `built-in`), uncapped,
  ordered by status then cost: kind, status, main sessions and subagent
  runs that were offered it, uses, first and last offered (days before
  the window's end; the first is no further back than every reply was
  seen), other names, up to three of its tools, its name in
  your config and the projects that have it, and what keeping it cost
  (its share of the name list, its instructions, its tools sent in full,
  and their sum), at the front-of-prompt rate.

`recommend.recommend()` runs `tool_search.RULES` after `hook_costs.RULES`:
`mcp-unused-server` (severity `advice`, category `workflow`, no lever)
lists every server whose status is `remove`, each with the fix for its
kind, and cites `tool_search_servers` cells; see
[`tool-search.md`](tool-search.md#the-mcp-unused-server-recommendation).
The quick action `tool-search` reads the first two tables and offers
the card's fix.

## `savers` (`savers.py`)

Full field-by-field contract: [`docs/savers.md`](savers.md#the-savers-report-section).

Whether an installed third-party token-saver tool (an MCP server,
plugin, or skill claiming to save tokens) actually nets a saving once
its own overhead is paid for. Detection merges an explicit
`config.toml` `[savers] names = [...]` allowlist with auto-detection: a
case-insensitive regex (`token|saver|savior|optimi[sz]|compress|
context|memory|cache|lean|trim|condens`) over MCP server names
(`Turn.attribution_mcp_server`, `mcp__<server>__<tool>` tool-name
prefixes), config-snapshot `mcp_servers`/`enabled_plugins` entries, and
`Turn.attribution_skill`.

- `savers_detected` — one row per candidate: name, whether it came from
  the explicit `[savers]` list, and every auto-detection source
  matched.
- `savers_overhead` — attributed turns and cost, tool-call count, mean
  result size, and a distinct-tool-name count as a schema/prefix-load
  footprint proxy.
- `savers_effect_by_stratum` — cost/session, new tokens/session,
  cache-creation/turn, mean tool-result tokens/turn, re-cache share,
  compactions/session and turns/session, compared between sessions with
  the saver present versus absent, overall and by purpose/mode stratum,
  gated on a minimum 5 sessions per arm (`SaverThresholds.
  min_sessions_per_arm`).
- `savers_search_substitution` — for the working theory that a saver's
  real job is a code-search replacement: native `Grep`/`Glob`/`Read`/
  shell-search calls per session versus the saver's own calls per
  session, mean result size on each side, and each side's carry-cost
  implication (reusing `carry.compute_carry` per arm).
- `savers_verdict` — net saving per session = (cost/session absent −
  cost/session present) − overhead/session, labelled "observed, not
  controlled", plus any other config key that co-changed between the
  two arms' representative snapshots.

Nothing calls `savers.py` yet: the report, `recommend.recommend()`, the
CLI and the dashboard all leave it out, on purpose. Its name-based
detection treats ordinary tools whose names contain "context", "memory"
or "cache" as savers; a saver configured for every session leaves no
sessions to compare against, and the two groups differ in workload
anyway; and its rule's lever (`mcpServers.<name>`) is not a settings key
the report's fixes can change, with dollar amounts written directly
rather than in the billing mode. Its `saver-tool-roi` rule lives
in `savers.RULES` (same `(report, thresholds, snapshot=None) ->
list[Recommendation]` shape as `model_swap.RULES`). It would fire per
candidate whose verdict row clears the
minimum sample and whose net saving per session clears
`SaverThresholds.net_saving_usd_min` (default $0.01) in either
direction — keep (naming a result-size lever when overhead eats too
much of the gross saving, and citing displaced native search calls plus
smaller mean result size when the search-substitution table supports
it) or disable.

## `elasticity` (`elasticity.py`)

Full field-by-field contract: [`docs/elasticity.md`](elasticity.md).

How many percentage points of a `five_hour`/`seven_day`/`spend_limit`
usage window one million tokens (or one list-price dollar) is actually
worth, fit empirically from consecutive `tools/log_usage.py` CSV samples
paired with the token volume this machine's own transcripts (top-level
and subagent, every project) consumed between them. A weighted (`1/x`)
least-squares fit through the origin — `slope = sum(deltas) /
sum(volumes)` — per window kind and per volume metric (new tokens,
cache-read tokens, list-price USD); a fit below 8 pairs or an R² of 0.5
is refused outright rather than reported with a caveat.

- `elasticity_fit` — one row per window kind × metric: unit, the fitted
  window-percent-per-unit slope (blank when refused), R², pairs used,
  residual spread, whether it was accepted, and the reason when not.
- `elasticity_budget` — one row per window kind: the derived million
  new tokens a full window is worth (`100 / slope`), blank unless that
  window's new-tokens fit was accepted with a positive slope.
- `elasticity_recent_burn` — the last 24h's new-token volume expressed
  as a share of `ElasticityThresholds.weekly_window` (`seven_day` by
  default, "your weekly window").

Under subscription billing with rows in `<config-dir>/usage-log.csv`,
`report.build_report` fits elasticity once (thresholds from
`config.toml`'s `[thresholds.elasticity]`), adds this section right
after `usage`, and hands the same fit to `units.Units`, whose `money`
phrases every amount as "about x% of your weekly usage limit"
(`express_in_window`). Under API billing, or with no readings, the
section is left out. On the dashboard it sits on Spend › Usage:
`elasticity_budget` and `elasticity_recent_burn` are shown, and
`elasticity_fit` is under More tables.

`recommend.recommend()` runs the `window-budget` rule
(`elasticity.RULES`) last, after the other recommendations are
finished. It fires only under subscription billing with an accepted
weekly-limit fit, states how many million new tokens a full weekly
limit holds and the last 24 hours' share of it, and names the most
important other recommendation by its title, never repeating its
numbers.

## `team_report` (`team.py`) — CLI-only

`claudeglass team-report` compares the team documents each
machine saved (see [`docs/team.md`](team.md)). One column per machine,
keyed by its hashed machine id, never a hostname.

- `team_by_archetype` — one row per archetype: each machine's cost per
  session and session count.
- `team_by_agent_type` — the same, one row per agent type.

A cell reads `n<N` when that machine has fewer than `N` sessions for
the row (default 5), and `-` when it has none. The section notes carry
the "observed, not controlled" caveat.

## `cost_record` (`reconcile.py`)

Claude Code writes a running total of a session's cost (a `cost-state`
line) now and then. For every session with one, this compares that
total with ClaudeGlass's own pricing of the same session up to when the
total was last written (`TranscriptMeta.cc_cost_as_of`; subagents
included), from when the Claude Code process it counts started
(`TranscriptMeta.cc_cost_since`: a resumed session's total leaves out
the replies before the resume). A total of zero with no model in it is
a blank record, not a cost, and is skipped. A Claude Code process that
moves through several sessions (a fork or a continue) writes its running
total into each one's log, so it is one row, not one per session: the
largest total, against every one of those sessions' replies.

- `cost_record_summary` — one `all` row: `sessions`, `cc_usd` (Claude
  Code's own), `local_usd` (ClaudeGlass, same span), `difference_pct`,
  then the known reasons: `stopped_usd` (replies stopped mid-stream
  before calling a tool, which ClaudeGlass prices and Claude Code leaves
  out; a subagent's reply logged mid-stream while its tool runs is
  billed, so it isn't one), `unlogged_usd`
  (Claude Code's cost on models with no reply in any transcript, such as
  a request for a session title) and `estimated_usd` (the estimated
  compaction calls both sides count); `unexplained_pct` is what is left
  once the first two are taken out, and `worst_unexplained_pct` the
  largest share in one session. `sessions` counts every session behind
  the rows, not only the one whose log holds each total. Two shares of
  the figures sit beside them, not taken out: `partial_usd`, the output
  ClaudeGlass estimated for replies Claude Code logged only mid-stream
  (it bills them in full), and `safeguards_usd`, the part of
  `unlogged_usd` that is a response stopped by safeguards, which Claude
  Code bills though the log keeps only a placeholder.
- `cost_record_sessions` ("By session") — the 20 newest records, one per
  Claude Code process: `session_id` (the record holding the largest total),
  `as_of`, `cc_usd`, `local_usd`, `difference_pct`, `unexplained_pct`.

Empty when no session in the window has a record (only some Claude Code
versions write one). On three real Claude Code 2.1.283 sessions, $66 in
all, 0.01% was left unexplained.

## `baseline_comparison` (`report.py`)

Only with `report --baseline <id>`: this window against a saved
baseline.

- `baseline_comparison_overview` — `metric`, `baseline`, `current`,
  `delta`, `delta_pct` (pre-formatted text): cost per session, re-cache
  share, compactions per session, session baseline size, the TTL mix and
  mean spawn write per agent type, and each scorecard level.
- `baseline_comparison_by_mode` — per mode: sessions in each window, a
  `sample_ok` flag, and baseline, current and delta-% for cost per
  session, re-cache share and compactions per session. A mode with fewer
  than 5 sessions on either side shows its session counts only. A baseline
  saved under older mode rules (no `mode_rules`, or one below
  `classify.MODE_RULES`) gets a note that a mode's change can come from
  the new rules. A baseline saved under older rebuild rules (no
  `recache_rules`, or one below `recache.RULES`) gets a note on the overview
  table that a rise in the re-cache share can come from the new rules.

## `scorecard` (`scorecard.py`)

Five 1-5 levels (1 poor, 5 excellent) summarising a corpus's cache
efficiency, context hygiene, agent efficiency, config fit and data
quality — see [Sections at a glance](#sections-at-a-glance).

- `dimensions` — one row per scored dimension: `dimension`,
  `level` (1-5), `label` (headed "Rating": `very poor`/`poor`/`fair`/
  `good`/`excellent`, from `LEVEL_LABELS`), the one representative
  `metric` name and its
  `value`, and the `threshold` band it was scored against. A dimension with
  nothing to measure in this corpus (e.g. `agent_efficiency` when no
  session ever spawned an agent) is left out of the table entirely
  rather than guessing a level.
- `overall` — one row (`metric`, `level`, `label`): the minimum level
  across
  `cache_efficiency`/`context_hygiene`/`agent_efficiency`/`config_fit`
  (never an average, and never including `data_quality`, which is
  reported alongside but deliberately excluded from `overall` — a
  low-fidelity measurement shouldn't be conflated with a genuinely poor
  working pattern).

`config_fit` is a proxy for config stability: how many distinct keys
changed between two snapshots of the same project (`changed_config_keys`,
counted once however many projects changed it, from every snapshot
recorded rather than only the window's), not a match against a profile.
A project picked narrows it to that project's own snapshots. With no
snapshot it is rated 5 with a note, rather than marked down.
`agent_efficiency` is similarly a proxy (`agent_cost_variance_ratio`):
the ratio of the costliest agent type's mean cost to the median across
agent types.

Context hygiene bands scale with the auto-compact window in force, or the
model's own window when no setting is recorded: the bands are written for
a 200,000-token window and multiplied by the window covering the most main
session replies, each session's own as it started. A p90 of 316,000 tokens
is level 4 against a 1,000,000 window but level 2 against the 400,000 one
Claude Code actually summarises at. A `[thresholds.scorecard]
context_p90_ctx` of your own is used as written.

## Recommendations (`recommend.py`)

Not a `Section`/`Table` like the others — `ReportModel.recommendations`
is a dedicated `list[Recommendation]` field, rendered by every renderer
in its own way (a Markdown/HTML block per recommendation; a JSON array;
excluded from CSV, which is table-shaped only). `recommend.recommend()`
builds it by reading back cells from the report's own already-rendered
tables — never a raw accumulator — so every recommendation's evidence
is guaranteed to cite a real, checkable number. Each `Recommendation`
(`model.py`) has these fields:

| Field | Meaning |
|---|---|
| `id` | stable identifier for the rule that fired (e.g. `ttl-switch`, `compaction-churn`) |
| `severity` | `"info"` \| `"advice"` \| `"action"` |
| `category` | `"settings"` \| `"workflow"` \| `"data"` |
| `scope` | where the lever named below applies: `"user"` (`~/.claude/settings.json`), `"repo"` (a project `.claude/settings.json` or agent frontmatter path), or `"managed"` (an org-pushed `managed-settings.json` key the user can't change locally — the action text then also says "raise with your administrator") |
| `lever` | the bare settings key or frontmatter path the recommendation would change (e.g. `promptCacheTtl`, `experimental.cacheTtl` in `<agent>.md`), or `None` |
| `evidence` | one or more `(label, value, source_table, row_key)` tuples, each citing a real cell from a table already in the report — a test walks every recommendation this module produces and confirms the value it cites is genuine, not recomputed |
| `why` | one plain sentence on why it matters |
| `estimated_saving` / `saving_basis` | the saving phrased for your billing mode (`units.py`), and how it was worked out |
| `saving_usd` / `priced_on` | the saving as a number, and the one number it was priced on (the tokens a start-context card says leave each start, or the observed cost a price card's saving is a share of); `None` when the card names no single figure. Shown in the JSON report and the dashboard's recommendations route, not in the Markdown, HTML or CSV reports |
| `changes` | the concrete edits proposed: `SettingChange` (`target` `settings`/`agent`, `key`, `agent`, `value` or a `suggested` description when the value needs your judgement, `current`, `note`, `unconfirmed`, `new_agent_file`) |
| `fixes` | per change, from `fixes.py`: a six-part `explainer`, an `apply --set ... --dry-run` `command` (when the value is known), a `command_warning` when the command alone isn't enough, and a `prompt` to give Claude |

The dashboard never changes your Claude Code settings. Each change comes
with the prompt and, for a plain setting, the command. The command's
`--dry-run` shows the diff first, and a real run prints how to undo it.

A plugin's agent (`plugin:agent`) has no file of yours, so a card that would edit its file is information only, and the model card leaves it out.

Rules implemented today, in the order they run. From `recommend.py`'s
own `_rule_*` functions: `ttl-switch`, `long-tool-waits`,
`notification-invalidation`, `batch-instructions`, `subagent-volume`,
`compaction-churn`, `long-context-share`, `cache-read-dominance`,
`baseline-bloat`, `agent-report-size`, `plan-rounds`, `spawn-cost` (for agent types
without `agent_startup` data, and only when the mean first call is over
40k tokens and at least 5k tokens of its tool definitions are rarely or
never used; otherwise the per-part `spawn-tools-list`,
`spawn-claude-md`, `spawn-unused-skills`, `spawn-unused-mcp`,
`spawn-task-prompt` and `spawn-shared-claude-md`), `effort-mismatch`,
`discovery-share` (when the `phases` section is present), `pricing-coverage`,
`data-quality`, `limit-pressure`. Then each module's own rule:
`tool-output-carry` (`carry.RULES`), `plan-handoff` (`handoff.RULES`),
`run-split` (`run_split.RULES`), `hook-failures`, `hook-block-resent`
and `hook-context-carry` (`hook_costs.RULES`), `mcp-unused-server`
(`tool_search.RULES`), `compaction-window`
(`compaction_sim.RULES`), `model-tier` (`model_swap.RULES`),
`agent-model-inherited`, `agent-model-asked` and `agent-decide-apply`
(`agent_models.RULES`) and `wasted-turns` (`waste.RULES`). Last,
`window-budget` (`elasticity.RULES`, subscription billing only). Rules
are gated by archetype (a `ttl-switch` recommendation for a
`chat-only` session's subagents is suppressed, since a chat-only
session barely has any), a minimum-sample size
(`min_sessions`/`min_turns` in `config.toml`'s `[thresholds]` table),
and managed-settings awareness (see
[`team.md`](team.md#settings-for-teams-and-enterprise)).
`report --patch-set` renders the whole set as unified-diff-style text
via `recommend.render_patch_set`, showing the before and after value for
each lever. A managed-scope lever is marked
`# managed by policy -- shown for reference only`. A new Explore.md or Plan.md
gets a comment line and an `omitClaudeMd: true` line, because Claude Code
starts those two without CLAUDE.md files and only that line keeps it so.

The `spawn-tools-list`, `spawn-unused-skills`, `spawn-unused-mcp`, `spawn-claude-md` and `agent-model-inherited` cards for a built-in agent type with no agent file (general-purpose, Explore, Plan, statusline-setup) say a file named like the agent replaces the built-in, so the change goes there, and name the file their fix writes: `~/.claude/agents/<agent>.md`, or `.claude/agents/<agent>.md` for a project fix. The `agent-model-asked` card does not: a model named in the call overrides an agent file's `model:` line. Claude Code starts Explore and Plan without CLAUDE.md files, so for those two the other cards and their prompts say so, say to set `omitClaudeMd: true` in the new file to keep that, and say you can leave it out if you want the agent to follow your CLAUDE.md rules, at the cost of carrying those files on every start.

With metrics capture on, some rules read the `habits` section too. Each
cites the cell it used:

- `effort-mismatch` comes straight from `habits_effort_fit` when five or
  more messages Claude reported easy ran at high effort or above with
  a thinking share over the threshold. Otherwise it falls back to a
  corpus-wide approximation: it fires only when docs-or-light-edit sessions
  are more than half of all sessions (`effort_mismatch_light_share_pct`,
  50, unvalidated) and the thinking share over the high, xhigh and max
  rows together (weighted by output tokens) is over the threshold. It cites
  each of those rows' own thinking share and output tokens, and the card says
  "N of M (P%)" and the pooled percent. The card offers no settings change
  in user settings or while `CLAUDE_CODE_EFFORT_LEVEL` is set: Opus 5.5 and
  later ignore a user `effortLevel`, so it asks for `/effort medium`. In a
  project, local or managed file it changes `effortLevel` there, or the
  model's own entry when that file decides by it (the file
  `goals.main_effort_reading` names, config-layers.md's view rule). Outside the
  variable's case the card closes once the settings already give the main
  session's model `low` or `medium` (`goals.main_effort_reading`): its own
  `modelSettings` entry, matched by canonical id, unless a flat `effortLevel`
  in a higher file wins; a flat level in a project, local or managed file;
  a flat user level only on Opus 5, Fable 5.1, Fable 5 and earlier models.
  A session on two models is read for its first one. In a view of several
  projects a project file's level is not read: the snapshot is one
  project's, so the card reads your user file's level, stays open without
  one and offers the user path. The card is dropped, not shown as fixed, and Your changes
  shows the saved setting as a settings change. The Overview effort check follows the card
  (`quick_actions._main_effort_already_set`). While the variable is set and
  no main-session effort card is open, the check offers no setting for the
  main session and says the variable decides
  (`quick_actions._main_effort_left_to_env`). Under a managed effort level
  above medium and no effort card it says your administrator sets it
  (`quick_actions._main_effort_left_to_managed`).
- `spawn-claude-md` is held back when at least as many of an agent type's
  runs said they used CLAUDE.md as said they didn't (a tie holds it back),
  and cites the ones that didn't. With no runs that said, it still fires.
- `plan-rounds` is one card, from `habits_plan_rounds`, when at least 5
  plans were approved, 30% or more of them were sent back first, 30% or
  more of the rounds read as a question, a critique or a doubt, and the
  saving is $1 or more (`plan_rounds_min_plans`, `_min_share_pct`,
  `_min_asked_pct`, `_min_saving_usd`). The saving is `plan_rounds_saving_factor`
  (default a quarter) of the `all` row's cost, scaled to the `asked` share
  of the rounds. It cites the five cells it used and offers one line for
  your first planning message, CLAUDE.md or a plan skill: "Before you show
  me a plan, critique it for gaps and doubts, then fix them".

The subagent start rules read `agent_startup` and give copyable text only;
none writes a file.

- `spawn-tools-list` gives a `tools:` line for one agent type, from the
  tools called in at least a tenth of its spawns, and names the rest as
  rarely used. It fires for at least 5 spawns that recorded their tools
  and at least 5,000 tokens a start to leave out (`spawn_tools_list_tokens`).
  `Explore`, `Plan` and `claude-code-guide` are left alone. A built-in
  type or an agent with no file gets a prompt to create a same-named
  file; `general-purpose` is warned that a list limits every spawn that
  names no type. Workflow agents get a workflow-script variant: pass an
  `agentType` that names an agent file with the list. It says that
  `StructuredOutput`, `SubagentHandback` and `advisor` are added whatever
  the list says (none is ever on the suggested line or in the rarely used
  list), and asks for one spawn before and one after on the same model.
  Edit, Write, MultiEdit, NotebookEdit, Bash and PowerShell stay on a
  workflow line (and out of the rarely used list) once any workflow agent
  called them, on any model; the saving is for the final list.
  It replaces the old `spawn-read-only-tools`. When the agent's current
  `tools:` line is known (a real list or comma string, with parentheses such
  as `Agent(...)` kept whole), only the rarely used tools still on it are
  left out, the amount is worked out again from each one's size, and the
  card goes if that is under the 5,000-token bar. A tool to keep that the
  line lacks is not added; the card says so. With no snapshot, no `tools:`
  line, a built-in type, a workflow agent or a new agent file, every tool
  counts as present and the card is as it was.
- `spawn-claude-md` for a writer agent (its `tools:` line names Edit,
  Write, MultiEdit or NotebookEdit; with no `tools:` line, its own spawns
  called one. A known read-only line stays read-only after a stray edit) with no run saying it
  didn't use CLAUDE.md is kept at `info`. Its why and fix start with
  "move the rules it needs into its agent file first, then omitClaudeMd",
  and say how many of its spawns edited files. Read-only agents are
  unchanged. Its `saving_usd` is the figure in `estimated_saving`.
- `spawn-task-prompt` is gated and priced on the mean task prompt. When one
  workflow run (or session, outside workflows) holds half or more of the
  task prompt tokens, the why names it ("one workflow run, wf_..." or "one
  session, ...") and its share.
- `spawn-unused-skills` offers the tools list first (leave Skill off it)
  and keeps `disallowedTools: Skill` as the narrow alternative. When the
  tools list card leaves Skill out, its saving is a part of that card's,
  not on top of it. It is skipped when the agent's known `tools:` line has no
  `Skill`, since the skills list is already left out.
- `spawn-unused-mcp` is one card per agent type, naming each MCP server
  that at most 2% of the spawns offered it called
  (`spawn_unused_mcp_use_share_pct`) and that costs at least 5 USD over 30
  days (`spawn_unused_mcp_min_usd_30d`). Its amount counts each server's tool
  definitions and deferred names, a breakdown of the tools list card's
  saving, so it is not added to it. The card's change is a
  `disallowedTools` entry, `mcp__<server>` per server, added to whatever
  the file already lists, and is marked not verified. Claude Code's
  subagent docs give `disallowedTools` as the way to withhold a server's
  tools, whatever its kind; an `mcpServers` list only adds servers. A
  server whose name holds `__` is left off the card, since `mcp__<prefix>`
  would also withhold the servers that share its start. With a known `tools:`
  line, a server with no `mcp__<server>` entry on it (`mcp__X`, `mcp__X__*`
  and `mcp__X__tool` all mean server X) is left off, since the agent never gets it.
- A built-in agent type's `spawn-cost` card no longer says to shorten the
  task prompt: its start is Claude Code's own system prompt and tool
  definitions, which a tools list trims. `Explore`, `Plan` and
  `claude-code-guide`, which the tools list card leaves alone, get no
  `spawn-cost` card unless an agent file of yours defines them. An agent
  whose `tools:` line is already known gets no `spawn-cost` card either: its
  rarely used tools were measured on spawns from before the line. The
  baseline card suggests shortening an agent's `description:` only when
  your own agents add 1,000 tokens or more to every session.
- `spawn-claude-md`, `spawn-unused-skills` and `spawn-task-prompt` are
  priced as each spawn writing the part and every later call reading it
  (`spawn-claude-md` the way the What-if table prices `omitClaudeMd`: the
  cache write at each spawn, or what the Context files section prices
  carrying CLAUDE.md across the rest of each spawn, if that is more).
- `model-tier` cites `habits_agents` (see `model_swap` above).
- `wasted-turns` cites the share of messages redone by the next one and
  the pieces of work you said missed their goal.
- The `sessions` purpose uses the task Claude reported (see `sessions`
  above).

## Diagnostics (`ReportModel.diagnostics`)

Also not a `Section`/`Table` — `Diagnostics` (`model.py`) is a
dataclass of parse-quality counters accumulated across every transcript
in the corpus, exposed as `ReportModel.diagnostics` and rendered
directly by every renderer (a dedicated block, not a table). Fields
include `lines`, `unparsable_lines`, `truncated_final_line`,
`assistant_lines`, `distinct_turns`, `synthetic_turns`,
`turns_missing_usage`, `ttl_sum_mismatch`, `late_duplicate_ids`,
`ignored_line_types` (a count per ignored line type, keyed on the
sanitised type or `other` since `PARSER_VERSION` 20), `oversized_lines`,
`trailing_events`, `replayed_lines`, `copied_lines` (lines of another
session whose own file holds them too, skipped since `PARSER_VERSION`
26; a fork that landed in another project folder, an agent file copied
into a fork and a reply zeroed in a continued session count here too),
`partial_output_turns` / `partial_output_est_tokens` (replies Claude Code
logged only mid-stream, and the output tokens ClaudeGlass estimated for
them beyond the count logged, since `PARSER_VERSION` 45),
`compaction_calls` / `compaction_calls_unsized` (compactions whose
summary request was estimated and priced, and those left out, since
`PARSER_VERSION` 27), `timestamp_parse_failures`,
`agent_settings`, `modes`, `attachment_catch_all`, `limit_hits`,
`limit_resumes`, `agents_terminated`,
`pre_split_turns` (pre-split cache_creation writes are priced at the
5-minute rate; the TTL tables attribute them to the transcript's dominant
lifetime), and `pricing_closest_match_turns` /
`pricing_fast_priced_as_standard_turns` (corpus-wide totals mirroring
the `usage` section's `pricing_closest_match`/
`pricing_fast_priced_as_standard` tables above — unlike every other
field here, these two are set once by `report.build_report` from the
finished `pricing.PricingCoverage` accumulator rather than merged
per-transcript, since they only exist once every turn has been priced
against the rate card, not at parse time). `recommend.py`'s
`data-quality` rule reads this field directly to decide whether its
unparsable-lines/ttl-mismatch clauses additionally fire, alongside the
`scorecard.dimensions` `data_quality` row it cites as evidence.

Parser-signals addition (`PARSER_VERSION` 19): `ReportModel.parser_notes`
is a sibling side channel next to `Diagnostics`, not one of its fields —
kept separate because it holds counters that don't fit the closed
per-field merge `report._merge_diagnostics` already does. Two keys,
each a `dict[str, int]`, rendered the same way as a `Diagnostics` field
directly below it: `unknown_line_types` (a count per sanitised, closed-
shape line-`type` token that no detection rule in `events.classify_line`
recognised at all — distinct from `ignored_line_types` above, which
also covers types the parser *does* recognise and deliberately drops)
and `unsized_blocks` (a count per content-block type — `image`/
`document` — this parser could not size by Anthropic's documented
image-token rule, from either a tool_result's or a human prompt's own
content blocks; see `events.content_block_size`). Both are present only
when non-empty, so a corpus that never saw either carries no side
channel at all.

## Worked example

The tables below are the real output of `recache.build_section` and
`compaction.build_section`, run against
[`tests/fixtures/real/session-a`](../tests/fixtures/real/session-a) — a
genuine Claude Code session (1 top-level transcript, 25 subagent
transcripts) that was put through `tools/scrub.py`'s whitelist rewrite:
every id (including the session id below) is HMAC-rehashed with a random
key, and every string field is either a small documented-safe value or
an `x`-filled, length-preserving placeholder. Nothing here is invented,
and nothing here is the original session's real identifier.

**Re-cache summary** (`recache_summary`):

| Metric | Transcripts | Priced turns | Re-cache turns | Re-cache turn share | Cache-creation tokens (re-cache) | Cache-creation tokens (all) | Cache-creation share | Avoidable cost | Unavoidable cost (limit-expiry) |
|---|---|---|---|---|---|---|---|---|---|
| all | 26 | 2,037 | 7 | 0.3% | 1,003,923 | 10,234,286 | 9.8% | 5.80 USD | 0.00 USD |

**Re-cache signature split** (`recache_signature_split`):

| Signature | Turns | Cache-creation tokens | Avoidable cost | Median ctx | Median gap | API cause |
|---|---|---|---|---|---|---|
| full-expiry | 7 | 1,003,923 | 5.80 USD | 130,555 | 10m 21s | |
| prefix-invalidated | 0 | 0 | 0.00 USD | - | - | |
| post-compaction | 0 | 0 | 0.00 USD | - | - | |
| limit-expiry | 0 | 0 | 0.00 USD | - | - | |

Every re-cache turn in this session was a genuine TTL expiry
(`full-expiry`), not a broken-prefix invalidation or a usage-limit
pause.

**Compaction summary** (`compactions_summary`):

| Metric | Value |
|---|---|
| Sessions with ≥1 compaction | 1 |
| Total sessions | 1 |
| Compactions per session (mean) | 45 |
| Compactions per compacting session (mean) | 45 |
| Compactions per session (max) | 45 |
| Pre-compaction tokens (median) | 121,010 |
| Post-compaction tokens (median) | 17,798 |
| Dropped tokens (total) | 6,370,510 |
| Dropped tokens (share of cache_creation) | 62.2% |
| Dropped tokens (share of new_tokens: input+cache_creation) | 62.2% |
| Mean duration (ms) | 170,334 |
| Total post-compaction write cost (USD) | 18.12 |
| Total post-compaction RE-CACHE-flagged write cost (USD) | 1.87 |

**Compaction trigger mix** (`compactions_trigger_mix`):

| Trigger | Count | Share |
|---|---|---|
| unknown | 45 | 100.0% |

This particular scrubbed fixture's compaction lines didn't carry a
`trigger` value the parser could read (see `tools/scrub.py`'s own
deviation note: `compactMetadata.trigger` isn't on the scrub tool's
keep-list, so a scrubbed fixture's trigger comes back blank/`unknown` by
construction — a property of the scrub tool, not evidence about how
compactions are triggered in general).

To reproduce these tables (or generate your own against a real session),
call the same functions directly:

```python
from pathlib import Path
from claudeglass import discovery, recache, compaction
from claudeglass.model import TranscriptMeta
from claudeglass.parse import parse_transcript
from claudeglass.pricing import load_pricing

fixture_dir = Path("tests/fixtures/real/session-a")
top_path = next(fixture_dir.glob("*.jsonl"))
session_id = top_path.stem
top = parse_transcript(top_path, TranscriptMeta(path=str(top_path), kind="top-level", session_id=session_id))

subs = []
for jsonl_path, _meta in discovery.find_subagents(fixture_dir, session_id):
    meta = discovery.load_meta(jsonl_path.with_name(jsonl_path.stem + ".meta.json"))
    subs.append(parse_transcript(jsonl_path, meta))

pricing = load_pricing()
th = recache.RecacheThresholds()
stats = recache.RecacheStats(th)
for result in [top, *subs]:
    stats.add(result, lambda m: pricing.resolve_model(m))

section = recache.build_section(stats, pricing, th)
for table in section.tables:
    print(table.name, [c.label for c in table.columns])
    for row in table.rows:
        print(row)
```
