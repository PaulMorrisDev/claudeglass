"""Frozen data-model and table contract for claudeglass.

This module is the frozen contract referenced throughout the project plan
(Appendix A1). Every dataclass and enum here is what every later work
package (parsing, pricing, RE-CACHE, TTL, classification, rendering, the
service store, profiles) builds on top of. To keep that possible:

- Later work packages MAY add new fields, as long as they carry a default
  so existing call sites keep constructing valid instances.
- Later work packages MUST NOT rename or remove an existing field, or
  change its meaning, without a coordinated ``SCHEMA_VERSION`` bump in
  ``__init__.py`` (a bump invalidates the on-disk digest cache).
- This module imports only the standard library. It must never import
  from any other ``claudeglass`` submodule, so that every later
  package can depend on it without a cycle.
- No field here may ever hold message text, tool result content, a full
  file path, or a full shell command. See SECURITY.md; ``cmd_prefix`` and
  ``preceding_cmd_prefix`` are capped at 40 characters for this reason.

Deviations from the plan's Appendix A1 that were necessary to make it a
concrete, constructible contract (proposed here, not silently changed):

- ``ReportModel.meta`` is specified in the plan as a nested structure
  ``(tool_version, generated_at, window, projects, pricing {path,
  version, sha8, currency, coverage_pct}, thresholds, billing_mode)``
  without naming the nested dataclasses. Two small dataclasses,
  ``PricingMeta`` and ``ReportMeta``, are introduced to hold that
  structure so ``ReportModel`` can be constructed with defaults like
  every other contract type.

WP1 (parse.py, events.py, jsonl.py, discovery.py) additions, all with
defaults so every existing call site keeps working:

- ``Event.size_chars: int | None`` — length of the text an attachment
  line puts in front of the model: its ``rendered`` blocks, else its own
  content fields (``events._rendered_size_chars``). Requested by the WP1
  brief for CONTEXT_INJECT/REMINDER/CACHE_SIGNAL/HOOK_OUTPUT/ATTACHMENT
  sizing. ``None`` for ``prompt_snapshot``, whose sizes are in ``detail``.
- ``Event.detail: dict`` — small numeric/short-string detail a kind needs
  beyond kind/subkind (API_ERROR's ``status``/``retryAttempt``,
  MODEL_FALLBACK's ``originalModel``/``fallbackModel``, and the three
  delta attachment types' ``added``/``removed`` counts). Never message
  text, a full path, or a command.
- ``Turn.inference_geo: str | None`` — from ``usage.inference_geo``,
  needed for the documented 1.1x geo multiplier (plan Pricing section).
- ``Diagnostics.oversized_lines: int`` — lines ``jsonl.iter_lines`` skips
  for exceeding ``MAX_LINE_BYTES`` (8 MB), counted without being parsed.
  Not in Appendix A1's ``Diagnostics`` list; added because the WP1 brief
  requires counting them somewhere and no existing field fits.

- ``ReportMeta.assumptions`` (``list[str]``, default empty) is added by
  WP9 (renderers). The plan's Markdown/HTML layout requires an
  ``## Assumptions`` block (e.g. the TTL simulation's stated
  assumptions), and analytics packages (TTL, RE-CACHE, ...) need a place
  to push that text onto the report without the renderers inventing it.
  Defaulting to ``[]`` keeps every existing call site valid.

Independent-review follow-up fixes (post-WP1/WP2/WP7), all with defaults:

- ``Diagnostics.trailing_events: int = 0`` — events observed after the
  last finalised turn in a transcript (nothing left to attach them to).
  See ``parse.py``'s two-buffer rewrite.
- ``Diagnostics.replayed_lines: int = 0`` — non-blank lines skipped
  because their ``uuid`` was already seen earlier in the same file
  (transcripts replay whole blocks on rewind/resume).
- ``Diagnostics.copied_lines: int = 0`` (``PARSER_VERSION`` 26) — lines
  in a top-level transcript skipped because their ``sessionId`` names
  another session whose own file sits beside it (``/clear`` in a web or
  mobile session copies the new session into the earlier one's file).
- ``Diagnostics.timestamp_parse_failures: int = 0`` — a priced turn's
  ``timestamp`` field was present but could not be parsed.
- ``TranscriptMeta.tool_use_id: str | None = None`` — a subagent's
  ``.meta.json`` ``toolUseId``, linking the subagent back to the parent
  turn that spawned it (topology/workstyle, plan Appendix A1).
- ``Diagnostics.agent_settings: dict``, ``Diagnostics.modes: dict`` —
  ``agent-setting``/``mode`` lines stay ignored as ``Event``s (too
  harness-plumbing to attach to a turn) but their *value* is carried as a
  counter instead of being dropped outright, since it's evidence for
  archetype detection (which persona/mode a session ran under).
- ``Diagnostics.attachment_catch_all: dict`` — attachment types that
  fell into the generic ``ATTACHMENT`` kind, counted by type, so a new
  attachment type shows up in Diagnostics the moment it's seen rather
  than only via a manual scan of ``TranscriptResult.events``.

Batch C additive fields (all with defaults, per this module's own rule):

- ``Turn.tool_use_ids: tuple[str, ...] = ()`` — the ``id`` of every
  ``tool_use`` content block in this turn, in encounter order. Lets
  ``topology.py``'s skill roll-up join a subagent back to its parent turn
  from already-parsed ``Turn``s instead of re-scanning the raw JSONL (see
  ``topology.index_tool_use_ids``, now a fallback for transcripts parsed
  before this field existed).
- ``WorkflowRun.status: str | None = None`` — the run file's own
  ``status`` (``"completed"``/``"killed"`` observed), filled by
  ``workflows.parse_workflow_file``.
- ``WorkflowRun.phase_titles: tuple[str, ...] = ()`` — each phase entry's
  ``title`` only, never its ``detail`` (workflow source/prompt text) —
  filled by ``workflows.parse_workflow_file``.
- ``SessionRecord.entrypoint: str | None = None`` — carried through from
  ``top.meta.entrypoint`` by ``classify.build_session_record``; previously
  a caller-supplied ``extract_features`` keyword with no real data source
  (see ``classify.py``'s module docstring).
- ``TranscriptMeta.provider: str | None = None`` — the API surface a
  transcript's turns were billed through (``"anthropic"`` | ``"bedrock"``
  | ``"vertex"`` | ``"foundry"``), derived from model-id form.
- ``TranscriptMeta.entrypoint: str | None = None`` — the first non-empty
  ``entrypoint`` field seen anywhere in the transcript's raw lines
  (``cli``/``sdk-python``/... observed), set by ``parse.parse_transcript``
  alongside the existing ``claude_version`` field (also first-seen, from
  each line's own ``version`` field — previously declared but never
  populated by any module).

Discovery fix (workflow-nested subagents), also additive:

- ``TranscriptMeta.workflow_run_id: str | None = None`` — the run id of
  the ``<session_id>/subagents/workflows/<run_id>/agent-*.jsonl``
  directory a workflow-nested subagent lives under (see
  ``workflows.py``'s module docstring on this layout), set by
  ``discovery.load_meta`` along with ``kind="workflow-agent"`` (from
  ``PARSER_VERSION`` 24). ``None`` for every other transcript kind.

Capture-improvements batch (all additive, all defaulted -- see
``parse.py``'s module docstring for how each is computed):

- ``Turn.tool_wait_s: float | None = None`` / ``Turn.model_latency_s:
  float | None = None`` -- timing either side of this turn's own tool
  calls: ``tool_wait_s`` is how long the harness/tool took to answer
  (last tool_result timestamp minus this turn's own), ``model_latency_s``
  is how long the model then took to respond (the next turn's timestamp
  minus that same last tool_result timestamp). Both ``None`` when this
  turn made no tool calls, or the relevant timestamp is missing/
  unparsable, or (for ``model_latency_s``) there is no next turn.
- ``Turn.tool_result_chars_by_tool: dict = {}`` -- tool name -> total
  chars of tool_result content answering *this* turn's own tool_use_ids
  (a per-turn breakdown of the same lengths ``TranscriptResult.
  tool_result_chars`` totals for the whole transcript), so per-turn
  context composition is computable.
- ``Turn.agent_brief_chars: int | None = None`` -- total length of the
  ``prompt`` input string(s) of every ``Agent``/``Task`` tool_use block
  in this turn (the brief handed to a spawned agent) -- never the prompt
  text itself. ``None`` when this turn spawned no agent.
- ``Turn.tool_input_chars_by_tool: dict = {}`` -- tool name -> total
  chars of every tool_use block's JSON-encoded ``input`` in this turn
  (size only, via ``json.dumps`` on the already-parsed input -- the
  input itself is never retained).
- ``Turn.read_target_hashes: tuple[str, ...] = ()`` -- one salted HMAC-
  SHA256 hash (16 hex chars) per ``Read`` tool_use's own target path in
  this turn (``Edit``/``Write``/``NotebookEdit`` too before
  ``PARSER_VERSION`` 15), via
  ``parse.set_salt``/``parse.load_or_create_salt`` -- never the path
  itself, and empty for every turn until a salt has been set in this
  process (see ``parse.py``'s docstring on why the salt is threaded
  through a module-level setter rather than a ``parse_transcript``
  parameter).
- ``Turn.human_prompt_chars: int | None = None`` / ``Turn.
  human_prompt_has_paste: bool = False`` -- on the turn that follows a
  HUMAN_TEXT event: the summed length of that event's (or events') own
  text content, and whether any of it looks pasted (>2,000 chars, or
  contains a ``[Pasted text`` marker). ``human_prompt_chars`` is
  ``None`` when no HUMAN_TEXT event precedes this turn.

Usage-limits batch (v3-limits, all additive, all defaulted -- see
``events.py``/``parse.py``/``limits.py``'s module docstrings for how each
is detected and used):

- ``EventKind.LIMIT_HIT`` -- a synthetic assistant line (``model:
  "<synthetic>"``, ``isApiErrorMessage: true``) reporting "You've hit
  your session limit" (or "5-hour limit", from Claude Code 2.1.312),
  "...weekly limit", or the Fable models' weekly limit. ``subkind`` is
  ``"session_limit"`` or ``"weekly_limit"``. Ranked above ``INTERRUPT``
  in ``events.PRECEDENCE`` (a usage-cap pause is a stronger explanation
  for a gap than a plain interrupt).
- ``EventKind.LIMIT_RESUME`` -- the desktop app's automatic resume
  prompt after a pause ("I hit my usage limit while you were working,
  but it has reset now"): a ``type=user`` line with ``promptSource:
  "sdk"`` and ``origin.kind == "human"``. Also ranked above
  ``INTERRUPT``. Marks the end of a limit-induced pause.
- ``EventKind.AGENT_TERMINATED`` -- a ``type=user`` task-notification
  line reporting a subagent killed mid-task ("Agent terminated early due
  to an API error: ..."). ``subkind`` is ``"rate_limit"`` when the
  reported reason is a usage-limit 429, else ``"other"``.
- ``Turn.synthetic_kind: str | None = None`` -- for a synthetic assistant
  turn (``is_synthetic=True``), which of the six known synthetic texts it
  is: ``"session_limit"``, ``"weekly_limit"``, ``"overloaded"``,
  ``"unsupported_model"``, ``"autocompact_thrash"``, or
  ``"other_api_error"``. ``None`` for a non-synthetic turn, or a
  synthetic turn whose text didn't match any of the six.
- ``Turn.gap_cause: str | None = None`` -- ``"limit"`` when the gap to
  the previous turn spans a ``LIMIT_HIT``/``LIMIT_RESUME`` pair (the
  harness was paused by a usage cap, not idle), else ``None``. Read by
  ``recache.py``/``ttl.py``/``classify.py`` to keep a limit pause from
  being counted as behavioural idle time.
- ``Event.detail`` additions for ``LIMIT_HIT``: ``reset_minutes_of_day``
  (``int | None``, minutes since local midnight the window resets),
  ``reset_tz`` (``str | None``, an IANA zone name only when it matches
  the single-slash form ``^[A-Za-z_]+/[A-Za-z_]+$`` -- a multi-part name
  like ``America/Argentina/Buenos_Aires`` is deliberately left as
  ``None`` rather than guessed at), and ``reset_ts`` (``str | None``, UTC
  ISO -- from the line's own ``quotaLimits.resetsAt`` epoch when present,
  else reconstructed from the parsed local time (and, for the weekly form,
  its "Oct 3," date) in that zone, which falls back to the machine's own
  zone when the name can't be resolved, e.g. missing tzdata on a bare
  Windows install; ``None`` when the line has neither source, or names no
  single-slash zone).
- ``Event.detail`` additions for ``API_ERROR``: ``source`` (``str |
  None``, the ``system.subtype=api_error`` line's own ``request_retry``/
  ``connection_retry`` value) alongside the existing ``status``/
  ``retryAttempt``, plus ``retryInMs`` (``int | None``).
- ``Diagnostics.limit_hits: int = 0`` / ``Diagnostics.limit_resumes: int
  = 0`` / ``Diagnostics.agents_terminated: int = 0`` -- corpus-wide
  counts of the three new event kinds, for the Diagnostics section.

Wasted-turns batch (v4-wasted-turns, additive, see ``parse.py``'s module
docstring for how each is computed and ``waste.py`` for how they are
used):

- ``Turn.tool_error_count: int = 0`` -- how many of this turn's own
  ``tool_use_ids`` came back with a ``tool_result`` block carrying
  ``is_error: true``. Counted only for tool_use ids belonging to this
  turn, mirroring ``tool_result_chars_by_tool``'s own attribution.
- ``Turn.tool_error_chars: int = 0`` -- the summed length of those
  erroring tool_result blocks' content (via the existing
  ``_tool_result_length`` helper). The LENGTH only -- never the error
  text itself, per this module's own rule against storing tool result
  content.

Context-files addition:

- ``Turn.skills_invoked: tuple[str, ...] = ()`` -- the ``skill`` input of
  each ``Skill`` tool_use in this turn: the skill's name, a label like
  ``attribution_skill``, never its arguments.

Quality-signals addition (see ``quality.py`` for how these are used):

- ``Turn.stop_reason: str | None = None`` -- the API's ``stop_reason``
  for this reply (``end_turn``, ``tool_use``, ``max_tokens``,
  ``stop_sequence``, ...): the last non-null value across the message's
  lines. A transcript whose last reply stopped on ``tool_use`` was cut
  off before it could answer.
- ``Turn.tool_calls_by_tool: dict = {}`` -- tool name -> how many
  ``tool_use`` blocks this turn made with it (``tool_names`` lists each
  name once).
- ``Turn.tool_errors_by_tool: dict = {}`` -- tool name -> how many of
  ``tool_error_count`` came from that tool.
- ``Turn.tool_errors_by_kind: dict = {}`` -- why each of
  ``tool_error_count`` failed, from the start of its error text (only
  the kind is kept): ``blocked`` (a hook or a Claude Code guard stopped
  it), ``denied`` (you or the permission classifier said no),
  ``failed`` (a command ran and reported failure: a failing test or
  build, a timeout) or ``misfire`` (it couldn't run as written: a wrong
  path, a malformed command, an edit whose text wasn't found). Empty on
  a digest from before this field existed. From ``PARSER_VERSION`` 33,
  an auto mode classifier that gave no verdict is ``denied``, and a
  known token saver's redirect is ``blocked`` however it is worded.
- ``Turn.edit_target_hashes: tuple[str, ...] = ()`` -- the salted hashes
  of the files this turn edited: Edit/Write/MultiEdit/NotebookEdit
  targets and the files its Bash/PowerShell commands wrote with content
  they authored (``shell_writes.py``: ``sed -i``, ``Set-Content``, a
  heredoc redirected to a file; not a program's output captured to a
  log), so a file edited again later can be counted as a re-edit without
  keeping any path. An edit whose tool call failed, or a shell command
  that was blocked or denied, is left out (from parser version 14; before
  that, Edit/Write/NotebookEdit targets only, failed or not).
- ``Turn.human_correction: bool = False`` -- on the turn that follows a
  human message: whether that message looks like it corrects Claude
  ("that's wrong", "still broken", "why did you ..."). A yes/no from a
  fixed phrase list; the text is never kept.
- ``Event.detail`` on ``TASK_NOTIFICATION``/``AGENT_TERMINATED`` (and on
  a ``QUEUE_OPERATION`` that queues a task notification) gains
  ``task_id`` and ``status`` (``completed``/``failed``/``stopped``) from
  the notification's own tags, and on ``TOOL_RESULT`` gains ``agents``
  (``[[agent_id, status]]``) for a synchronous agent's result. A
  background agent's transcript is ``agent-<task_id>.jsonl``, so its
  outcome joins to ``TranscriptMeta.agent_id``.
- ``TranscriptMeta.workflow_agent_state: str | None = None`` -- for a
  workflow agent, its own end state from the run file's
  ``workflowProgress`` (``done``, ``error``, or ``progress`` when the
  workflow was killed while it ran), read by ``discovery.load_meta``
  only once the run has finished; ``None`` otherwise. Workflow agents
  get no task notification, so this is their only recorded outcome.

Fast-mode addition (three-pricing-fixes batch, ``PARSER_VERSION`` bump --
see ``parse.py``/``pricing.py``'s own module docstrings):

- ``Turn.speed: str | None = None`` -- the turn's own
  ``usage.speed`` (``"standard"`` or ``"fast"``, observed today; any
  other/missing value is kept verbatim or left ``None``). Drives
  ``pricing.price_turn``'s fast-mode rate multiplier for the handful of
  models that document one.
- ``CostBreakdown.fast_applied: bool = False`` -- whether ``price_turn``
  actually applied a fast-mode multiplier (the turn's ``speed`` was
  ``"fast"`` *and* the resolved model carries a ``[.fast]`` table). A
  turn with ``speed == "fast"`` and ``fast_applied is False`` was priced
  at standard rates because its model has no fast-mode rates on file --
  see ``PricingCoverage.fast_priced_as_standard``.
- ``Diagnostics.pricing_closest_match_turns`` / ``pricing_fast_priced_as_standard_turns``
  -- corpus-wide totals mirroring ``PricingCoverage.closest_matches``/
  ``fast_priced_as_standard`` (see ``pricing.py``), set once by
  ``report.build_report`` from the finished ``PricingCoverage``
  accumulator rather than merged per-transcript like the other
  ``Diagnostics`` fields (this data only exists once every turn has
  been priced against the rate card, not at parse time). Surfaced on
  the Data quality tab/``report --explain`` via the same generic
  ``dataclasses.fields(Diagnostics)`` walk every other counter here
  already gets.

Quality-markers addition (``PARSER_VERSION`` 14 -- see
``quality.MARKER_LINES`` for the CLAUDE.md lines that ask Claude for
them). Only the word is kept, never the text around it:

- ``Turn.retry_marker: str | None = None`` -- on the turn that follows
  a human message (for a subagent, its brief) starting
  ``[retry: model|brief|tools|other]``: the agent was started again
  because its last run's work wasn't good enough, and why. Also
  ``Event.detail["retry"]`` on that ``HUMAN_TEXT`` event.
- ``Turn.result_marker: str | None = None`` -- ``done``, ``partial`` or
  ``blocked`` when the turn's last text block ends ``[result: ...]``: a
  subagent's own account of whether it finished.

Metrics-capture addition (``PARSER_VERSION`` 15 -- see
``capture_catalogue.py`` for the vocabularies and ``capture_tags.py`` for
how tags are read). Every value is a word from a closed list, a count or
a flag, never text:

- ``CaptureTag`` / ``Turn.cap: CaptureTag | None = None`` -- the
  ``[cg: ...]`` tag (and the ``[result: ...]`` extras ``fit``, ``rules``,
  ``brief``, ``missing``) ending this turn's last text block. ``why``
  and ``admit`` (``PARSER_VERSION`` 38) ride on ``shift``; ``found`` and
  ``fit`` are no longer asked for but are still read from older
  transcripts. Unknown keys and words are dropped; ``skill_name``
  survives only when it names a skill the transcript listed or used.
  ``chars`` is the tag's own length, for pricing the output it cost.
  While Claude Haiku writes the tags (``[capture] tagger = "haiku"``),
  the parser finds none; ``haiku_tags`` sets ``cap`` on the tagged
  reply's turn after the parse instead, with ``judged`` set and
  ``judge_usd`` what the call cost. ``grounded`` (``PARSER_VERSION`` 38)
  lists what the hook put right in Haiku's words, ``key:from>to``, read
  from the tag row's ``g`` field; ``capture.Cycle.settled`` adds what the
  parsed transcript puts right, and leaves ``cap`` as written.
- ``Turn.cap_note_chars: int = 0`` -- characters of capture notes (a
  ``hook_additional_context`` attachment carrying ``cg-cap v``) put in
  front of the model just before this turn, measured from ``rendered``.
  From ``PARSER_VERSION`` 25 it counts coaching notes (``cg-coach v``)
  too: an ``Event`` of subkind ``coaching_note`` whose ``detail`` holds
  ``v``, ``kind`` (a ``capture_catalogue.COACHING_HINTS``,
  ``FEEDBACK_HINTS`` or ``RETIRED_COACHING_HINTS`` word; from ``PARSER_VERSION`` 39
  ``feedback_facts`` for the facts line a /cg-feedback run starts with,
  ``cg-fb-facts v``; else "other") and ``hook``; a capture note sharing an attachment with one
  carries ``detail["coach"]``/``["coach_chars"]`` and sizes only its own
  part.
- ``Turn.spawn_marker: str | None = None`` -- on the turn that follows a
  brief starting ``[spawn: parallel|isolate|cheaper|specialist|review]``:
  why the work was handed to an agent. ``retry_marker`` also takes
  ``scope`` now.
- ``Turn.agent_result_chars: dict = {}`` -- Agent/Task tool_use id ->
  characters of the report that agent handed back to this turn.
- ``Turn.prompt_flags: tuple[str, ...] = ()`` -- what the preceding human
  message (for a subagent, its brief) contained, as words from
  ``PROMPT_FLAGS``: a file path, a code block, an error or stack trace, a
  URL, done criteria, numbered steps, a cap on the report's length.
- ``PlanStats`` / ``Turn.plan_stats`` -- an ``ExitPlanMode`` call's plan:
  step and file counts, length, and whether it was approved or rejected.
- ``Turn.commands_run: tuple[str, ...] = ()`` -- the names of the slash
  commands you ran just before this turn (``compact``, ``grill-me``), so
  a skill you invoked can be told from one Claude invoked
  (``skills_invoked``). Also ``Event.detail["command"]`` on the
  ``SLASH_COMMAND`` event, and on the ``HUMAN_TEXT`` event of a skill run
  with a slash (written ``<command-message>`` first, since
  ``PARSER_VERSION`` 16). Names only, never arguments.
- ``Turn.read_target_hashes`` now covers ``Read`` only: an edit is not a
  read, and counting edits made every edited file look re-read. Edits
  stay in ``edit_target_hashes``.
- ``TASK_NOTIFICATION`` events are sized (``size_chars``): a background
  agent's notification carries the report it hands back.

Feedback addition (``PARSER_VERSION`` 16):

- ``Feedback`` / ``Turn.feedback: Feedback | None = None`` -- your
  /cg-feedback answers: outcome, what slowed the work, whether it was
  worth the tokens and what would have helped, as words from
  ``capture_catalogue.FEEDBACK_VOCAB``. Read from the skill's
  ``[cg-fb: ...]`` line ending this turn's reply (``source`` "tag"), or
  from the answers to its AskUserQuestion call made in this turn
  ("answers"); "skipped" when you declined the questions. Labels
  are matched to words, so free-text "Other" answers are never kept.
- ``TranscriptMeta.cap_version`` / ``cap_metrics`` / ``cap_injections``
  -- the capture note format version seen, the metric codes the notes
  asked for, and how many notes were injected.

Feedback redesign addition (``PARSER_VERSION`` 39). What ``/cg-feedback``
asks and keeps. Words from ``capture_catalogue.FEEDBACK_VOCAB`` only; what
you type under "Other" is read in memory to pick the closest word, then
dropped:

- ``Feedback.why`` (what your follow-ups were mostly), ``missed_in``,
  ``plan``, ``tip`` and ``tip_hint`` (the id of the tip rated). All have
  defaults. ``slow`` stays: older runs asked it, and a run that did gets
  ``why`` from it (``unclear`` is ``left_out``, ``none`` is ``none``;
  ``rework`` says nothing about who caused it, so it adds nothing) with
  ``why_older`` set.
- ``Feedback.other`` -- the keys you answered with your own words, read
  from the AskUserQuestion result. ``Feedback.from_text`` -- the keys whose
  word came from the tag rather than a ticked label. A word counts as
  picked from your note only when ``other`` shows a non-label answer for
  that key, and a ticked answer always wins over the tag
  (``capture_tags.settle_feedback``).
- A /cg-feedback run with no work since the previous one replaces that
  run's answers (``capture.feedback_spans``).
- ``Turn.plan_check`` -- your answer to the plan check, the one question a
  hook note has Claude ask before it acts on a message that fixes work
  built from a plan you approved (``PlanCheck``): the id of that plan's
  ``ExitPlanMode`` call and one word of
  ``capture_catalogue.PLAN_CHECK_WORDS``, ``""`` when you declined or
  answered in your own words. It rates no piece of work and cuts none. On
  the turn that made the call. All defaults.
- ``Turn.coach_reminder`` -- this reply's last text block carries the
  /cg-feedback reminder line a hook note asked for
  (``capture_catalogue.FEEDBACK_REMINDER_LINE``), so ``capture.usage``
  prices it. Yes or no; the reply's words are never kept.

Your-hooks addition (``PARSER_VERSION`` 22). Hook labels are a
script's file name (``quarantine-guard.ps1``), or a hook command's first
40 characters with paths redacted (the same rule as ``cmd_prefix``), or
``built-in`` for context Claude Code itself adds -- never a path or a
whole command:

- ``Event.detail`` on a hook ``HOOK_OUTPUT`` event gains ``script`` (the
  label), ``cause`` on an error (``not-found``, ``timeout`` or
  ``failed``), ``relative`` (only when ``True``: the command names its
  script by a relative path, which works only from the project root) and,
  from ``PARSER_VERSION`` 23, ``unexpanded`` (only when ``True``: the
  command uses a Windows ``%VAR%`` variable, which the shell a hook runs
  in leaves as it is). From ``PARSER_VERSION`` 32, a failed run of a
  tool hook also gains ``tool``: the tool it ran for when that is one of
  Claude Code's own (``Bash``), else ``mcp``, never an MCP tool's name.
- ``Turn.hook_context_chars: dict = {}`` -- label -> characters of
  context your hooks added just before this turn (``hook_additional_
  context``). ClaudeGlass's own capture note stays in ``cap_note_chars``.
- ``Turn.hook_blocks: dict = {}`` -- label -> this turn's tool calls a
  hook blocked (the ``<Event>:<Tool> hook error: [...]`` result).
- ``Turn.hook_resends: dict = {}`` -- label -> this turn's tool calls
  that repeat, with the same input, a call that hook blocked earlier in
  the transcript. Only a hash of the input is kept, in memory, while
  parsing.

Tool-search addition (``PARSER_VERSION`` 26). Claude Code lists deferred
tools by name (``deferred_tools_delta``) and records each definition it
loads (``deferred_tools_record``). Tool names and sizes only, never a
description or schema:

- ``Turn.deferred_tools_by_server: dict = {}`` -- MCP server, or
  ``built-in`` for Claude Code's own tools, -> tools listed by name only
  (definition not loaded) when this reply was requested.
- ``Turn.deferred_list_chars: int = 0`` -- characters of the name list
  sent in their place.
- ``TranscriptResult.tool_definition_chars: dict = {}`` -- tool name ->
  characters of the full definition loaded for it.

Compaction-call addition (``PARSER_VERSION`` 27). Claude Code bills the
request that writes a compaction's summary but never logs it as a reply,
so ``parse.py`` adds one estimated turn per ``compact_boundary``, right
after the reply before it (see that module's docstring for the sizing):

- ``Turn.estimated: str | None = None`` -- ``"compaction"`` on such a
  turn, else ``None``. The turn is priced (``turn_index > 0``) and also
  ``is_synthetic``, so every spend total counts it and every analysis of
  replies leaves it out, the same way it leaves out a synthetic reply.
- ``Diagnostics.compaction_calls: int = 0`` -- compactions priced this
  way; ``Diagnostics.compaction_calls_unsized: int = 0`` -- compactions
  left out because no earlier reply or summary size was recorded.
- ``Event.size_chars`` on a ``COMPACT_SUMMARY`` event (``PARSER_VERSION``
  31) -- the summary's length, which sizes that compaction's output.

Cost-record addition (``PARSER_VERSION`` 27). A ``cost-state`` line is a
running total written now and then, not at the end, so a comparison has
to stop where it stops (``reconcile.claude_code_reported_costs``):

- ``TranscriptMeta.cc_cost_as_of: str | None = None`` -- the latest
  timestamp of any line before the last ``cost-state`` line.
- ``TranscriptMeta.cc_cost_by_model: dict = {}`` -- model id -> that
  line's ``modelUsage[model].costUSD``. Model ids and numbers only; an id
  outside the model-id alphabet is dropped.
- ``TranscriptMeta.cc_cost_since: str | None = None`` (``PARSER_VERSION``
  30) -- that line's ``startTime`` as an ISO time: when the Claude Code
  process whose total it is started. A resumed session's total counts
  from its resume, not from the session's first line.

Prompting-habits addition (``PARSER_VERSION`` 28). What the "How you
prompt" section (``prompting.py``) and the coaching hints' after-the-fact
counts need about each message you typed and each reply, worked out by
``prompt_shape`` while the line is read. Counts and yes/no only; never
the words:

- ``Turn.prompt_steps: int = 0`` -- how many separate changes the
  preceding message asked for (``prompt_shape.plan_steps``), when two or
  more. They are counted in your own prose, without a fenced block, a
  quoted line or pasted log lines, and need a change verb: 0 for a message
  that mentions a plan (it follows one), opens by asking to review or
  explain, or is a plan already (1,500 characters or more with a heading,
  or five listed items; since ``PARSER_VERSION`` 37 also 2,000 characters or more
  whatever its formatting). Since 37 it is 0 too for a message with pasted
  code or a pasted log, and for one that asks to merge or release.
- ``Turn.prompt_plan_mode: bool = False`` -- it was sent in plan mode
  (its line's ``permissionMode``).
- ``Turn.human_vague: bool = False`` -- it was a short correction that
  names nothing specific (``prompt_shape.is_vague_fix``); since
  ``PARSER_VERSION`` 37 it needs a correction or bad-outcome phrase and
  is never a question, a go-ahead, a thank-you or an image message.
- ``Turn.human_ack: bool = False`` -- it only acknowledged ("thanks").
- ``Turn.human_repeat: bool = False`` -- it was much the same request as
  one Claude answered earlier in the same transcript, within the
  ``repeat_window_minutes`` threshold (compared in memory while parsing).
  Since ``PARSER_VERSION`` 37 never a poll, a go-ahead or a thank-you.
- ``Event.detail["replaced"]`` -- on a message you sent again before
  Claude answered it (you pressed Esc before any reply, and Claude Code
  put it back to edit; the new copy has the same parent line). Its turn
  counts the copy that was answered, not both.
- ``Turn.reply_asked: bool = False`` -- this reply ends on a question, so
  your next message answers it (since ``PARSER_VERSION`` 37,
  ``prompt_shape.ends_on_question``: a question mark in one of the last
  two sentences or in a closing list item, not in code, a URL, a quoted
  question, a tip, the feedback reminder or a tag).
- ``Turn.coach_tip: bool = False`` -- this reply showed a ClaudeGlass tip
  (``capture_catalogue.TIP_LABEL``).

Savers addition (``PARSER_VERSION`` 33). Who stopped each blocked tool
call, so a token saver's redirect isn't counted as waste and a Claude
Code guard isn't mistaken for a hook of yours. Labels and counts only;
the block's text is read and dropped:

- ``Turn.saver_redirects: dict = {}`` -- known token saver
  (``known_savers.KNOWN_SAVERS``, found by a phrase of its redirect
  message) -> this turn's tool calls its hook turned away.
- ``Turn.guard_blocks: dict = {}`` -- label -> this turn's tool calls
  blocked by one of Claude Code's own guards ("Claude Code's worktree
  guard", "a Claude Code guard"), or by a hook that denied with JSON,
  which Claude Code records without its command ("a hook that doesn't
  give its name"). ``hook_blocks`` keeps the hooks that name their
  command, as before.

MCP-servers addition (``PARSER_VERSION`` 35). Each MCP server's own
cost and use, keyed by its name as its tools carry it
(``parse.mcp_name``), for ``tool_search.py``'s unused-server check.
Names, lengths and counts only, never an instruction or a definition:

- ``Turn.deferred_list_chars_by_server: dict = {}`` -- each server's
  share of ``deferred_list_chars``.
- ``Turn.mcp_instruction_chars_by_server: dict = {}`` -- characters of
  each server's instructions in context when the reply was requested.
- ``Turn.mcp_resource_servers: dict = {}`` -- server -> calls reading its
  resources.
- ``TranscriptResult.mcp_tool_suffixes_by_server: dict = {}`` -- server
  -> its tools' names after the ``mcp__<server>__`` prefix (at most 64
  characters each), so two names for one server can be matched.
- ``TranscriptResult.upfront_definition_chars_by_server: dict = {}`` --
  characters of each server's tools sent in full: a ``prompt_snapshot``
  shows them, and an ``api-request-shape`` line, where the transcript has
  one, gives the size of each (see ``upfront_tool_chars``). A server with a
  tool sized from the request is the sum of its tools' sizes.
- ``TranscriptResult.mcp_connection_status: dict = {}`` -- the last
  connection problem reported per server.

``Turn.deferred_tools_by_server`` no longer counts a tool named in
``surfacedNames``: it is listed, and also sent in full.

Agent-roles addition (``PARSER_VERSION`` 36). What telling an agent that
writes code from one that decides needs, for the check on agents that run
on a model by accident. A closed word, a yes/no and a count; never a
phase, label, description or path:

- ``TranscriptMeta.role_word: str | None = None`` -- the canonical word
  (``agent_roles.role_word``) for what the agent is: its ``workflowPhase``
  first, then a named ``agentType``, then the first words of its
  ``description``. ``None`` when none of them names a role. Read by
  ``discovery.load_meta``, which drops the text at once.
- ``TranscriptMeta.model_recorded: bool = False`` -- the meta file has a
  ``description`` or ``workflowPhase`` key (whatever its value), so it is
  the newer shape, where an absent ``model`` means the call chose none.
- ``Turn.shell_write_count: int = 0`` -- how many write targets this
  turn's Bash/PowerShell commands named outside the temp dir
  (``shell_writes.write_targets``, the same call ``edit_target_hashes``
  uses, but counted with or without the salt). Repeats are kept, so a
  file written twice counts twice. A target is temp when, normalised like
  the path hashes (``..`` resolved, case and slashes folded, ``/c/`` read
  as ``c:``), it sits under the reading process's own temp folder
  (``tempfile.gettempdir()``) or at the root of a path of a system temp
  shape (``parse._TEMP_SHAPE_RE``): a Windows user's ``AppData/Local/Temp``,
  ``Windows/Temp`` or ``Windows/SystemTemp`` (also as ``/mnt/c/...`` or
  ``/cygdrive/c/...``), macOS ``/var/folders/<xx>/<id>/t`` and
  ``/private/tmp``, ``/tmp`` and ``/var/tmp``; a folder only named ``temp``
  or ``tmp`` inside a project is not. Taken back for a command that was
  blocked or denied. A count only, never a path.
- ``Turn.shell_code_write_count: int | None = None`` -- the part of
  ``shell_write_count`` aimed at code: not a document (a
  ``capture_catalogue.DOC_SUFFIXES`` file, a ``.log``, ``.csv``, ``.tsv``
  or ``.jsonl`` file wherever it is, a ``.json``, ``.html`` or ``.htm``
  file under ``plans/``, ``reports/`` or ``docs/``, a report or ledger
  ``.json``) and not under ``scratchpad/``. Those folders are the ones
  below the deepest folder the target shares with the transcript's first
  ``cwd`` (inside it, the folders below it: a repository kept under a
  folder named ``docs`` has no ``docs`` folder of its own; outside it, a
  worktree agent's write into the main checkout's ``docs/`` is still a
  document). The known miss: a project under a ``docs``-named folder that
  shares no parent with the working folder reads as a document. With no
  absolute ``cwd`` the folder the target sits in decides alone. Taken back
  like ``shell_write_count``. Only
  the ``agent-decide-apply`` verdict reads it. ``None`` in a digest an
  older parser wrote: not measured, which is not 0. Nothing can measure
  it once the transcript is gone, so the verdict leaves that run out.
  The rule for every field a parser version adds: a default of ``None``
  where the key is missing, and a reader that leaves the run out of that
  figure (a field a version redefines needs the digest's
  ``TranscriptResult.parser_version`` as well). ``measured.FIELD_VERSIONS``
  names each such field and the version its meaning dates from.
- ``Turn.edit_code_count: int | None = None`` -- how many of this turn's edit-tool
  calls (Edit, Write, MultiEdit, NotebookEdit) were aimed at code: outside
  the temp dir and not a document, by the same test as
  ``shell_code_write_count``. Counted whether or not the path is under a
  ``.claude`` folder (a worktree there holds code). Taken back for a call
  that failed or was denied. The ``agent-decide-apply`` verdict reads it
  with ``shell_code_write_count``.

The same bump puts ``Turn.edit_kind`` on that temp test: an
Edit/Write/MultiEdit/NotebookEdit target in any of those forms is
"scratch". Before it, only the temp dir's own spelling matched, so a
forward-slash path on Windows counted as a "real" edit.

Parser-signals addition (``PARSER_VERSION`` 37). What the prompting
counts need about messages the transcript carried but no counter saw, and
about how each message reads. Counts and yes/no only; the text of a
message is read in memory and dropped:

- ``Turn.human_adjust``, ``human_go``, ``human_status``, ``human_remind``
  (all ``bool = False``) -- the preceding message you typed tweaked the
  work ("rename it", "a bit smaller"), only said to carry on ("continue",
  "implement the plan"), only asked how it was going, or repeated
  something you had said ("I told you"). ``prompt_shape.is_adjust``,
  ``is_go``, ``is_status`` and ``is_remind``, patterns in
  ``capture_catalogue``, kept apart from ``CORRECTION_PATTERN``.
- ``Turn.queued_prompts: int = 0`` -- how many messages you typed while
  Claude was working (Claude Code queues them and attaches each as a
  ``queued_command``) arrived since the previous reply. ``queued_chars``
  is their total length. ``queued_steps`` is the most separate changes any
  of them asked for, when two or more. ``queued_correction``,
  ``queued_adjust``, ``queued_go`` and ``queued_status`` (``bool =
  False``) say whether any of them read that way. Only a message with
  ``commandMode`` "prompt", a human or missing origin and no ``isMeta`` is
  one; a replayed record (same ``uuid``) and a copy of a message also
  written as a user line within 60 seconds are dropped. A queued message
  is a ``QUEUE_OPERATION``, never ``HUMAN_TEXT``, so it never starts a
  cycle. Its ``Event.detail`` is ``{"origin": "human"}`` with the same
  flags a typed message gets (``has_paste``, ``correction``, ``adjust``,
  ``go``, ``status``, ``remind``, ``has_image``, ``steps``, ``vague``,
  ``ack``, ``flags``), or ``{"origin": "peer"}``; a flag is present only
  when true. The attachment's own ``timestamp`` is when you typed it.
- ``Event.detail["has_image"]`` -- the message holds an image block. A
  desktop image message carries no "[Image #" placeholder, so ``vague``
  no longer fires on one.
- Lines you didn't type are one list now
  (``capture_catalogue.NOT_TYPED_PREFIXES``, shared with the hook and the
  status line), with ``<cross-session-message``, the desktop app's
  usage-limit resume and app-quit notes, and a ``turnOrigin`` of
  ``task_notification``, ``peer`` or ``scheduled`` ruling a line out
  (``human`` never rules one in). Such a line is a ``META`` event with
  subkind ``not_typed``, or ``resume`` for the usage-limit resume and
  app-quit notes, which carry on your last message's work.
- An ``output_style`` attachment is a ``REMINDER`` unless the style
  changed from the last one in the transcript, when it is the
  ``CACHE_SIGNAL`` it was. A ``permission-mode`` line and a system
  ``informational`` line are ignored.

Live-coaching addition (``PARSER_VERSION`` 37). What the small-requests
check (``drip_feed``: the live hint and the report's count in
``prompting.py``) needs to tell a request from what isn't one, and a change
to your work from one to Claude's own folders. A yes/no and counts only:

- ``Turn.human_question: bool = False`` -- the preceding message you typed
  only asked something: it ended in a question mark or opened with a
  question word (``prompt_shape.is_question``). Like ``human_go`` and
  ``human_status``, a question asks for no change.
- ``Turn.human_change: bool = False`` -- the preceding message you typed
  asked Claude to change something: a change verb opened a sentence
  ("make it bigger", "now move the logo"), and it was no go-ahead,
  thank-you, status check, question or explain request
  (``prompt_shape.is_change_request``). Any of the messages you typed
  before the reply, unlike ``human_go`` and ``human_question``. A
  statement, a report ("it does not load") and an explain request are
  none, so none joins a run of small changes.
- ``Turn.preceding_not_typed: bool = False`` -- a line you didn't type
  (a ``META`` event of subkind ``not_typed``: a shell command you ran
  with ``!``, another session's message) came between the previous reply
  and this one. The reply to it is nobody's answer to the message of yours
  before it (``prompting._own_reply``), as the hook's ``_untyped_start``
  reads it. A resume note (subkind ``resume``) carries on that message's
  work and sets nothing.
- ``Turn.config_edit_count: int = 0`` -- how many of this turn's edit
  calls and shell write targets sat inside a ``.claude`` folder
  (``prompt_shape.is_config_path``): Claude's memory, plans and scripts, or
  a project's agents and skills. Taken back for an edit that failed and a
  command that was blocked or denied, as ``shell_write_count`` is. A reply
  that only changed such files didn't change your work.
- ``Turn.agent_edit_files: int = 0`` -- the files this turn's subagents
  changed (``toolUseResult.toolStats.editFileCount`` of each synchronous
  ``Agent`` result that wasn't an error): their own edits aren't main-chain
  tool calls. They are credited to the turn whose call launched the agent.

Plan-feedback addition (``PARSER_VERSION`` 37). How each tool call that
didn't run was answered, and what became of each plan. Closed words and
counts only; feedback and answer text is read in memory and dropped:

- ``Event.detail["bucket"]`` on every ``TOOL_DENIAL``, a word from
  ``events.DENIAL_BUCKETS``: ``plan_rejected`` (the plan dialog sent
  back), ``question_declined`` (an ``AskUserQuestion`` you declined),
  ``hook_blocked`` (a hook or guard block, also a known token saver's
  redirect), ``auto_blocked`` / ``auto_unavailable`` (the auto mode
  classifier), ``aborted`` (a dialog closed or cancelled with no answer)
  and ``refused`` (a call you or a deny rule turned down). Only
  ``refused`` is a denial in the habits, waste, quality and prompting
  counts. ``events.denial_bucket_of`` reads it, falling back to the
  ``toolDenialKind`` for an event built without one.
- ``INTERRUPT`` keeps its kind and gains a subkind: ``tool_refusal`` (the
  "for tool use" line after a call turned down) or ``shutdown`` (the
  session's end). A refusal carries ``detail["after"]``, the bucket of the
  denial before it. ``events.is_stop`` is true for you stopping a reply:
  not a shutdown, and not a refusal after a plan or question you
  answered or a call a hook or the classifier blocked.
  ``capture.py``'s exclusion of interrupts from the typed-message count
  still holds, as the kind is unchanged.
- ``EventKind.PLAN_FEEDBACK`` -- the answer to a rejected plan had
  feedback in it. ``size_chars`` is its length and ``subkind`` one word
  from ``capture_catalogue.PLAN_FEEDBACK_CLASSES`` (``question``,
  ``critique``, ``unsure``, ``other``; ``prompt_shape.plan_feedback_class``).
  It never opens a cycle and ranks below ``HUMAN_TEXT`` in
  ``events.PRECEDENCE``. A plan or question answer is not a tool error:
  ``ExitPlanMode`` results add nothing to ``Turn.tool_error_count``,
  unless a hook or auto mode blocked the call.
- ``PlanStats.outcome`` is ``approved`` (the dialog), ``approved_by_message``
  (the dialog sent it back, then a go-ahead message came before the next
  ``ExitPlanMode`` call, or ``permissionMode`` left ``plan``) or
  ``rejected``. ``PlanStats.rejected`` stays True once you sent a plan back,
  and ``feedback_chars`` / ``feedback_class`` hold the feedback's length
  and word. ``handoff._approved`` and the hook's ``plan_before`` and
  ``plan_fresh`` read the first two.
- ``Turn.ask_rounds: int = 0`` -- clarifying ``AskUserQuestion`` round
  trips you answered in the turn's own calls. A declined one is not a
  round. ``Turn.preceding_denials: dict[str, int]`` -- the denial buckets
  among the events folded into the turn (``waste`` reads it to tell a
  stop from a plan answer), empty when there were none.
- ``capture.Cycle`` adds ``plan_rounds`` (plans), ``rejected_rounds``
  (plans you sent back), ``feedback_rounds`` and the class of each
  (``plan_feedback_classes``), and ``ask_rounds``.

Assistant-and-tool-signals addition (``PARSER_VERSION`` 37). What a reply
said about its own work, and what its tool calls read and ran. Yes/no,
closed words and counts only; a reply's text and a command are read in
memory and dropped:

- ``Turn.admit_candidate: bool = False`` -- a text block of the reply owns
  a mistake ("I was wrong", "my mistake", "I misread", "I should have
  checked", "you're right"; ``capture_catalogue.ADMIT_PATTERN``, read in
  the block's first characters, outside code, URLs and a ClaudeGlass quote
  block). "Good catch" counts only through an admission that follows it. A
  candidate, not a verdict: the capture tag's ``admit`` word confirms one.
  ``Turn.admit_caught: str = ""`` is, with a candidate, ``user`` when the
  message you typed last was a correction, an adjustment, a reminder or a
  question (words typed into a plan's dialog count, when a critique or a
  question), else ``self``; empty without one.
- ``Turn.tip_disowned: bool = False`` -- the reply carries a ClaudeGlass
  tip and says, near "ClaudeGlass" and outside the tip's quote block, that
  it misfired, was a false positive or doesn't apply
  (``capture_catalogue.MISFIRE_PATTERN``).
- ``Turn.coach_disowned: bool = False`` -- the same words, with or without
  a tip in the reply: how Claude disowns a note that asks for no tip.
- ``Turn.read_target_chars: tuple[int, ...] = ()`` -- the size of each
  ``Read`` result, in the order of ``read_target_hashes``; 0 for a read
  that failed. A result Claude Code saved to a file and answered with a
  ``<persisted-output>`` note counts as that note's preview: what stayed
  in context.
- ``Turn.shell_read_count: int = 0`` and ``shell_read_chars: int = 0`` --
  the commands of the turn's shell calls that read files and the size of
  their results (``shell_reads``: grep, rg, ``sed -n``, cat, head, tail,
  find, git log/show/diff/grep, ``git ls-files | xargs grep``, Get-Content,
  Select-String, ``Get-ChildItem -Recurse | Select-String``; not a heredoc
  write, ``sed -i``, ls, wc or git status). A call that was blocked or
  denied is taken back, like ``shell_write_count``.
- ``Turn.tests_run: str = ""`` -- ``full`` when a shell call ran a whole
  test suite, ``targeted`` when it ran chosen tests only, else empty
  (``testrun.run_scope``, the one matcher the parser, the purpose rules
  and the capture hook share). A call that was blocked or denied is taken
  back. ``classify._matches_test_tool`` asks the same matcher.
- ``Turn.reply_asked`` reads the reply's closing sentences instead of any
  question mark in its last 300 characters (see above).

Cost-centres addition (``PARSER_VERSION`` 42). How each agent call ran,
for the cost-per-spawn split into background, foreground and workflow. A
workflow agent's ``.meta.json`` always says foreground (relative to its
script), so it is never read for this:

- ``Turn.agent_launches: dict[str, str] = {}`` -- ``Agent``/``Task``
  tool_use id -> ``"background"`` when the call set ``run_in_background``
  or its result was an async launch message, else ``"foreground"``.
  ``topology`` joins a direct agent to its parent call by
  ``TranscriptMeta.tool_use_id``; one with no such call is counted as
  foreground, the way a call with no flag runs.

Plan-approval addition (``PARSER_VERSION`` 43). When a plan was approved,
and whether a message opened with the plan itself, so a build that started
fresh can be told from one that carried the planning on. A time and a
yes/no only; the message is read in memory and dropped:

- ``PlanStats.approved_ts: str = ""`` -- the time of the line that approved
  the plan: the dialog's answer, the go-ahead message you typed, or the
  line that left plan mode. ``""`` for a plan nobody approved, and for a
  digest from before 43.
- ``Turn.human_plan_handoff: bool = False`` -- the preceding message you
  typed opened with the wording Claude Code writes when you approve a plan
  and clear the context ("Implement the following plan:", then the plan):
  ``prompt_shape.is_plan_handoff``, a pattern in ``capture_catalogue``. Any
  of the messages you typed before the reply, unlike ``human_go``. It
  reads the opening only; the plan after it is never kept.

Workflow-agents addition (``PARSER_VERSION`` 37). A workflow agent's
``.meta.json`` has no ``toolUseId`` or ``parentAgentId`` (none of 682 did),
so nothing tied it to the message that started its run. Ids only:

- ``Turn.workflow_runs: dict[str, tuple[str, str]] = {}`` -- ``Workflow``
  tool_use id -> ``(runId, taskId)`` of the run the call launched, read
  from its result (``toolUseResult.taskType == "local_workflow"``). The
  ``runId`` is the run's directory name, so it joins to
  ``TranscriptMeta.workflow_run_id``; the ``taskId`` is what the run's
  task notification names. A resumed run keeps its ``runId`` (and its
  directory), so one ``runId`` can have several calls. A call that failed
  or whose result has no ``runId`` records nothing.
  ``capture.WorkflowLaunches`` joins each workflow agent (keyed on
  ``TranscriptMeta.kind == "workflow-agent"``, never on its agent type) to
  the latest call for its ``runId`` at or before its first priced reply,
  else to the reply before ``WorkflowRun.started``, else to none.
  ``capture.prompt_cycles`` and ``habits`` use it for the cycle and the
  spawning reply.
- ``capture.Cycle`` takes the tag of a reply to a background agent's (or
  workflow's) report from the cycle whose call launched it, not the cycle
  that happened to be open when the report arrived (``Cycle.late_turns``,
  ``Cycle.handed_off``). The reply is the turn that read the report and
  the turns that follow its tool calls, and its cost goes to that cycle
  too (``capture.cycle_spend``). Hand-offs carry through: an agent or
  workflow such a reply starts, and the reply to its report, go to that
  cycle as well. The turns stay where they ran, so the timeline is
  unchanged. ``Cycle.running`` holds the earlier cycles that still had an
  agent or workflow running when the cycle's first reply ran (times only).

Grounding addition (``PARSER_VERSION`` 38). What the transcript says about
what a reply changed, so ``capture_tags.settle`` can put right the words
a tag claims. Counts only; no path or command is kept:

- ``Turn.edit_call_count: int = 0`` -- how many of this turn's edit calls
  (``Edit``, ``Write``, ``MultiEdit``, ``NotebookEdit``) aimed outside a
  ``.claude`` folder: changes to your work. Taken back for an edit that
  failed, as ``edit_target_hashes`` is.
- ``Turn.edit_doc_count: int = 0`` -- how many of those were aimed at a
  documentation file (``capture_catalogue.DOC_SUFFIXES``: ``.md``,
  ``.rst``, ``.txt``, ``.adoc``). All of them, and at least one, means the
  edits were to documentation only.
- ``Turn.shell_change_count: int = 0`` -- how many of this turn's
  Bash/PowerShell commands changed files without authoring their content
  (``shell_writes.changes_files``: ``git merge``, ``mv``, ``rm``; not
  ``git commit``, not a redirection to ``/dev/null``). A command is one,
  however many files it moves. Taken back for a command that was blocked
  or denied. A write the command authored is ``shell_write_count``.

``capture.Cycle`` carries the facts these counts, ``tests_run``,
``skills_invoked``, ``tool_error_count``, ``admit_candidate`` and the
messages' ``human_correction``/``human_adjust`` add up to (``Cycle.facts``),
and ``Cycle.settled`` is the cycle's tag with ``capture_tags.settle``
applied. The tag fields stay as written.

Startup-sizes addition (``PARSER_VERSION`` 41). What a ``prompt_snapshot``
says each tool costs, for the startup breakdown's tool definitions and
the list of tools an agent type is offered and never uses. No new model
field: ``Event.detail`` of the ``prompt_snapshot`` event gains three keys,
all lengths keyed by a plain identifier and never a description or schema:

- ``tools_chars: int`` -- characters of every tool definition in the
  snapshot together.
- ``tool_chars: dict`` -- a built-in tool's name (one ``events.tool_server``
  puts in the built-in bucket) -> the characters of its definition.
- ``server_chars: dict`` -- an MCP server's name -> the characters of all
  its tools' definitions together.

A subagent's transcript writes this snapshot after its first call, so
``context_budget`` takes the first snapshot that lists tools wherever it
sits. A header-only snapshot later on has no ``tools_chars`` and changes
nothing.

Accounting-audit addition (``PARSER_VERSION`` 45). What the cost audit
found the parser was missing, all numbers and closed words:

- ``Turn.output_partial: bool = False`` -- the reply reached the log only
  as mid-stream snapshots: no ``stop_reason`` on any of its lines and no
  ``output_tokens_details``, so its ``output_tokens`` is the count when
  the first block was written, not the reply's. Input and cache counts on
  such a line are right. About half of all subagent replies look like this.
- ``Turn.output_tokens_est: int | None = None`` -- for such a reply with
  a priced reply after it, the output the next request's growth implies
  (``parse._estimate_partial_outputs``), never below ``output_tokens``.
  ``pricing.price_turn`` prices output at this when it is set.
  ``Diagnostics.partial_output_turns`` counts the replies,
  ``partial_output_est_tokens`` the tokens the estimates add to what was
  logged.
- ``Turn.compaction_precomputed: bool = False`` -- on the estimated
  compaction call (``estimated == "compaction"``) of a ``compact_boundary``
  Claude Code 2.1.309 wrote with ``compactMetadata.precomputed``: the
  summary was made in the background beforehand and the boundary only
  applied it. Its ``COMPACT_BOUNDARY`` event carries
  ``detail["precomputed"]``. Such a boundary is not where the harness
  fired by itself, so threshold measures leave it out.
- ``Event.detail["inherited"] = True`` on a ``COMPACT_BOUNDARY`` that sits
  before any reply in its file: a session continued after a compaction
  carries the boundary of the session it came from. It is not this
  session's compaction and gets no estimated call, and, with the
  ``COMPACT_SUMMARY`` after it (also ``detail["inherited"]``), is left out
  of the first reply's ``preceding_event_kinds`` and ``preceding_primary``:
  that reply doesn't follow a summary of this session.
- ``TranscriptResult.upfront_tool_chars: dict = {}`` -- MCP tool name ->
  characters of its definition sent in full. Where the transcript has an
  ``api-request-shape`` line that lists the tool without ``defer_loading``,
  this is the definition Claude Code sent (name, description and
  ``input_schema`` as compact JSON, the keys a ``deferred_tools_record`` is
  measured on; the largest across lines). Otherwise it is the
  ``prompt_snapshot``'s entry (name, description and schema as compact
  JSON; the largest snapshot's), which runs about 1.6 times the request's.
  A server's tools sent in full size its deferred ones when none of them
  was loaded (``tool_search``).
- ``TranscriptResult.upfront_request_tools: list = []`` -- the sorted names
  among ``upfront_tool_chars`` whose size is the request's, not a
  snapshot's. A window holds sessions from before Claude Code logged the
  request as well as after, and ``tool_search`` prefers the request's
  size for a tool wherever any transcript has one: taking the largest
  across transcripts would pick the snapshot's, 1.5 times as large.
- ``Turn.cache_miss_reason: str | None`` / ``cache_missed_tokens: int |
  None`` -- the API's own account of a cache miss
  (``message.diagnostics.cache_miss_reason``): ``messages_changed``,
  ``system_changed``, ``tools_changed``, ``model_changed``,
  ``previous_message_not_found``, ``unavailable``, else ``other``, and
  the tokens it says were missed.
- ``TranscriptMeta.cc_cost_process_start: int | None`` -- the
  ``startTime`` (milliseconds since the epoch) of the ``cost-state`` line
  that supplied ``cc_cost_usd``. The total is a running one for a Claude
  Code *process*, which can move through several session ids, each file
  getting a line with the whole total.
- ``Event.detail["exitCode"]`` on a ``HOOK_OUTPUT`` event of subkind
  ``async_hook_response``: the integer exit code of an async hook (the
  ``hookName`` is the closed hook-event name, as for the other hook
  attachments).
- ``tools_chars`` / ``tool_chars`` / ``server_chars`` on a
  ``prompt_snapshot`` event's ``detail`` are measured from the tool
  definitions in the ``api-request-shape`` line Claude Code logs when
  there is one (``detail["tools_source"] == "request"``): the snapshot's
  entries run about 1.6 times the definitions actually sent.

Coaching-occasions addition (``PARSER_VERSION`` 52). Whether the status-check
hint (``status_poll``) could have fired, for the tuning export and the Capture
page (``hint_occasions``). A yes/no only:

- ``Turn.background_waiting: bool = False`` -- when the message that opens
  this turn was typed, a tool result before it had said that work went to
  the background (the capture hook's ``BACKGROUND_LAUNCH_PATTERN``, read in
  the result's first ``BACKGROUND_SCAN_CHARS`` characters and dropped), and no
  task notification for that call had arrived since. A notification that names
  no call ends every wait, and a subagent's own lines are not the session's
  work. It is the hook's ``_background_pending`` kept as a flag and never as
  text: the typed line's ``Event.detail["waiting"]`` is ``True`` and carries
  it, and the key is left out otherwise.

Parser-signals addition (``PARSER_VERSION`` 19 -- plan SURV-4/5/6/7, see
``events.py``/``parse.py``'s own module docstrings). Every new value is a
count, a closed word (with an "other" fallback) or a raw number off a
``cost-state`` line -- never message text, a path or a command:

- ``EventKind.TASK_STATUS`` / ``EventKind.STRUCTURED_OUTPUT`` -- a
  ``task_status``/``structured_output`` attachment gets its own kind
  instead of falling into the generic ``ATTACHMENT`` catch-all.
  ``Event.detail`` carries ``status``/``task_type`` (closed words, never
  ``description``/``deltaSummary``/``outputFilePath``/``shell``) for the
  former, and ``size_chars`` only (the JSON-encoded length of ``data``,
  never ``data`` itself) for the latter.
- ``thinking_drop`` joins ``events._CACHE_SIGNAL_TYPES`` (a likely
  cache-bust): a model dropped its own prior extended-thinking blocks.
  ``Event.detail`` carries ``reason`` (closed word, else "other"),
  ``blockCount`` and ``turnCount`` -- never the dropped blocks'
  ``first``/``last`` text, ``blockHashes``, ``requestId``,
  ``querySource`` or ``model``.
- ``TranscriptResult.parser_notes: dict[str, dict[str, int]] = {}`` /
  ``ReportModel.parser_notes: dict = {}`` -- a side channel for counters
  that don't fit ``Diagnostics`` (whose field list is pinned 1:1 to
  ``helptext.DIAGNOSTIC_LABELS`` by ``tests/test_help_coverage.py``, and
  which this phase was told not to touch). Two keys so far:
  ``unknown_line_types`` -- top-level line types ``events.classify_line``
  had no rule for at all (kept apart from the long-standing
  ``Diagnostics.ignored_line_types``, which also holds types the parser
  recognises and deliberately drops), by sanitised type name (see
  ``events.sanitize_line_type``: a closed token pattern, capped length,
  else "other" -- a raw ``type`` field is attacker-controlled input, not
  a trusted enum). ``unsized_blocks`` -- ``image``/``document`` content
  blocks (in a tool_result or a human prompt) whose token count this
  parser did not attempt to estimate, by block type, because no
  documented deterministic rule covers them (a PDF page's cost is only
  documented as an approximate per-page range) or the image needs the
  high-resolution tier's downscaling this parser doesn't implement.
  Merged manually alongside (not inside) ``report._merge_diagnostics``,
  and rendered by ``helptext.diagnostics_table``'s own
  ``_PARSER_NOTE_LABELS`` (not ``DIAGNOSTIC_LABELS``).
- ``Event.size_chars`` on an ``image``/``document`` content block this
  parser CAN size (standard-tier image: ``events.image_token_estimate``)
  is the block's token estimate converted back to chars at the project's
  usual ``_CHARS_PER_TOKEN_APPROX`` (4), so it composes with the existing
  char-based totals (``tool_result_chars``, ``human_prompt_chars``)
  without a second unit system. ``parse._tool_result_length`` and
  ``events._human_text_metrics`` both now add this for ``image``/
  ``document`` blocks instead of silently treating them as 0 chars.
- ``TranscriptMeta.cc_cost_usd: float | None = None`` /
  ``cc_cost_has_unknown_model: bool = False`` -- a ``cost-state`` line's
  own ``totalCostUSD`` (numbers only; the last such line seen in the
  transcript, since the field is a running total) and its
  ``hasUnknownModelCost`` flag, so ``reconcile.claude_code_reported_costs``
  can hand P9's later Q1 gap metric "what Claude Code itself thinks this
  session cost" next to this tool's own per-turn pricing for the same
  session. ``cost-state`` joins ``events._IGNORABLE_TYPES`` (it is a
  known, deliberately-ignored-as-an-event type, like ``mode``/
  ``agent-setting`` before it) since its value is read directly in
  ``parse.parse_transcript`` rather than carried as an ``Event``. No
  OTel, no per-model breakdown -- just the one total and its flag.
  (``PARSER_VERSION`` 27 adds the breakdown and the cut-off below.)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class EventKind(StrEnum):
    """Every non-assistant JSONL line becomes one Event of one of these
    kinds. Ordered as in plan Appendix A2's detection table (roughly
    highest to lowest ``preceding_primary`` precedence, with the harness
    plumbing kinds — QUEUE_OPERATION through TOOL_RESULT — in the middle
    and the catch-alls last).
    """

    COMPACT_BOUNDARY = "compact_boundary"
    COMPACT_SUMMARY = "compact_summary"
    API_ERROR = "api_error"
    MODEL_FALLBACK = "model_fallback"
    LOCAL_COMMAND = "local_command"
    HOOK_OUTPUT = "hook_output"
    CACHE_SIGNAL = "cache_signal"
    REMINDER = "reminder"
    CONTEXT_INJECT = "context_inject"
    QUEUE_OPERATION = "queue_operation"
    #: Parser-signals addition (see module docstring): a ``task_status`` or
    #: ``structured_output`` attachment gets its own kind instead of the
    #: generic ATTACHMENT catch-all below.
    TASK_STATUS = "task_status"
    STRUCTURED_OUTPUT = "structured_output"
    ATTACHMENT = "attachment"
    META = "meta"
    TOOL_DENIAL = "tool_denial"
    TOOL_RESULT = "tool_result"
    TASK_NOTIFICATION = "task_notification"
    PEER_MESSAGE = "peer_message"
    SLASH_COMMAND = "slash_command"
    SCHEDULED_TASK = "scheduled_task"
    INTERRUPT = "interrupt"
    HUMAN_TEXT = "human_text"
    UNKNOWN = "unknown"
    #: Usage-limits batch (v3-limits, see module docstring): ranked above
    #: INTERRUPT in events.PRECEDENCE.
    LIMIT_HIT = "limit_hit"
    LIMIT_RESUME = "limit_resume"
    AGENT_TERMINATED = "agent_terminated"
    #: Parser-signals addition (``PARSER_VERSION`` 37, see module
    #: docstring): your answer to a plan Claude put up. Its length and one
    #: class word only; it never opens a cycle.
    PLAN_FEEDBACK = "plan_feedback"


@dataclass(slots=True)
class Event:
    """One non-assistant JSONL line, attached to the next finalised turn."""

    kind: EventKind = EventKind.UNKNOWN
    #: attachment.type | system.subtype | operation | toolDenialKind | None
    subkind: str | None = None
    ts: str | None = None
    # Compaction-only fields (COMPACT_BOUNDARY); None for every other kind.
    pre_tokens: int | None = None
    post_tokens: int | None = None
    dropped_tokens: int | None = None
    duration_ms: int | None = None
    trigger: str | None = None
    #: WP1 addition (plan deviation, see module docstring): length of the
    #: attachment's ``rendered`` field, when present. Never the rendered
    #: text itself.
    size_chars: int | None = None
    #: WP1 addition (plan deviation, see module docstring): small numeric
    #: detail for kinds whose meaning needs more than kind/subkind, e.g.
    #: API_ERROR's ``status``/``retryAttempt``, MODEL_FALLBACK's
    #: ``originalModel``/``fallbackModel``, or the delta attachment types'
    #: ``added``/``removed`` counts. Never message text or full paths.
    detail: dict = field(default_factory=dict)


#: Words ``Turn.prompt_flags`` may hold (see the module docstring).
PROMPT_FLAGS = ("path", "code", "error", "url", "done", "steps", "short")


@dataclass(slots=True)
class CaptureTag:
    """What a metrics-capture tag said (see the module docstring). Every
    field is a word from ``capture_catalogue.TAG_VOCAB`` or ``None``."""

    task: str | None = None
    brief: str | None = None
    level: str | None = None
    shift: str | None = None
    #: Why work was redone or fixed (``left_out|missed|changed|tools``),
    #: and whether the reply admits an earlier mistake of Claude's
    #: (``claim|change|instruction``). Both ride on ``shift``.
    why: str | None = None
    admit: str | None = None
    size: str | None = None
    missing: tuple[str, ...] = ()
    plan: str | None = None
    skill: str | None = None
    skill_name: str | None = None
    #: ``found`` and ``fit`` are no longer asked for: only a transcript
    #: from before they were dropped carries them.
    found: str | None = None
    fit: str | None = None
    rules: str | None = None
    prior: str | None = None
    #: Whether the summary just made left out something the work needed
    #: (``yes|no``): asked once, in the reply after a summary, and read only
    #: from the first reply after one (``capture_checks.summary_answers``).
    lost: str | None = None
    detour: str | None = None
    check: str | None = None
    out: str | None = None
    useful: str | None = None
    #: A ``[cg: ...]`` tag was written, not only a ``[result: ...]``.
    has_tl: bool = False
    #: Length of the tag text, for pricing the output it cost.
    chars: int = 0
    #: Claude Haiku wrote it after the turn (``[capture] tagger =
    #: "haiku"``, ``haiku_tags.py``), not Claude in its reply, and what
    #: that call cost, in USD. Its ``chars`` are 0: no reply carried it.
    judged: bool = False
    judge_usd: float = 0.0
    #: What grounding put right in this tag, ``key:from>to`` (``to`` empty
    #: for a word dropped): the hook's changes to Haiku's words (the tag
    #: row's ``g`` field), then what ``capture_tags.settle`` changed.
    grounded: tuple[str, ...] = ()


@dataclass(slots=True)
class Feedback:
    """Your /cg-feedback answers (see the module docstring). Every value is
    a word from ``capture_catalogue.FEEDBACK_VOCAB``, except ``from_text``
    and ``other``, which are keys. ``slow`` is the older run's question,
    read but no longer asked."""

    outcome: str | None = None
    slow: tuple[str, ...] = ()
    worth: str | None = None
    helped: tuple[str, ...] = ()
    #: Whether the build could have started fresh from the plan: asked
    #: only after an approved plan.
    handoff: str | None = None
    #: "tag" | "answers" | "skipped".
    source: str = "tag"
    #: Feedback redesign addition (``PARSER_VERSION`` 39, see module
    #: docstring). What your follow-up messages were mostly: words from
    #: ``capture_catalogue.FEEDBACK_VOCAB["why"]``.
    why: tuple[str, ...] = ()
    #: Where the thing Claude missed was: asked only when ``why`` has
    #: ``missed``.
    missed_in: str | None = None
    #: After an approved plan: whether it covered what you then fixed.
    plan: str | None = None
    #: Whether a tip ClaudeGlass showed was right, and the id of that tip
    #: (``capture_catalogue.TIP_HINT_TITLES``).
    tip: str | None = None
    tip_hint: str | None = None
    #: The keys whose word Claude picked from a note you typed under
    #: "Other", and the keys you answered that way. Keys only: the note
    #: itself is read in memory and dropped.
    from_text: tuple[str, ...] = ()
    other: tuple[str, ...] = ()
    #: ``why`` was read from an older run's ``slow`` answer.
    why_older: bool = False


@dataclass(slots=True)
class PlanCheck:
    """Your answer to the plan check (see the module docstring):
    ``plan_tool_use_id`` is the id of the ``ExitPlanMode`` call of the
    plan you had approved (an id only), ``word`` one of
    ``capture_catalogue.PLAN_CHECK_WORDS``: ``covered`` (the plan said it),
    ``gap`` (the plan left it out), ``new`` (you thought of it later) or
    ``none`` (not a fix). ``""`` when you declined the question or
    answered in your own words, which are read in memory and dropped."""

    plan_tool_use_id: str = ""
    word: str = ""


@dataclass(slots=True)
class PlanStats:
    """An ``ExitPlanMode`` call's plan, as counts (see the module docstring)."""

    steps: int = 0
    files: int = 0
    chars: int = 0
    #: "approved" | "approved_by_message" | "rejected" | None (no answer
    #: seen). Approved by message: you typed a go-ahead, or left plan
    #: mode, instead of answering the dialog.
    outcome: str | None = None
    #: Parser-signals addition (see module docstring): you rejected this
    #: plan in the dialog. It stays True when a go-ahead message later
    #: turns ``outcome`` into "approved_by_message".
    rejected: bool = False
    #: Length of the feedback you gave a rejected plan, 0 when you gave
    #: none.
    feedback_chars: int = 0
    #: Parser-signals addition: how that feedback reads, a word from
    #: ``capture_catalogue.PLAN_FEEDBACK_CLASSES``; None when none given.
    feedback_class: str | None = None
    #: Plan-approval addition (``PARSER_VERSION`` 43): when the plan was
    #: approved, the time of the line that approved it (see the module
    #: docstring); "" when it wasn't.
    approved_ts: str = ""


@dataclass(slots=True)
class Turn:
    """One priced assistant turn: assistant lines grouped by ``message.id``
    (fallback ``request_id``, then ``uuid``), with the events that preceded
    it since the previous finalised turn.
    """

    message_id: str = ""
    request_id: str = ""
    #: 1-based index over priced turns in this transcript.
    turn_index: int = 0
    ts: str = ""
    gap_s: float | None = None
    model: str = ""
    service_tier: str | None = None
    is_synthetic: bool = False
    effort: str | None = None
    per_turn_effort: str | None = None

    input_tokens: int = 0
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    web_search_requests: int = 0
    web_fetch_requests: int = 0
    #: cache_creation.ephemeral_5m_input_tokens / ephemeral_1h_input_tokens
    cc_5m: int = 0
    cc_1h: int = 0
    ctx: int = 0

    tool_names: tuple[str, ...] = ()
    cmd_prefix: str | None = None  # <= 40 chars
    #: "real" | "scratch" | None: "real" when an Edit/Write/MultiEdit/
    #: NotebookEdit call in this turn targeted a file outside the temp dir,
    #: "scratch" when every one targeted a file inside it, None when the
    #: turn made no such call. The temp dir is matched like a shell write
    #: target (see ``shell_write_count``), so a forward-slash path counts.
    edit_kind: str | None = None

    attribution_mcp_server: str | None = None
    attribution_mcp_tool: str | None = None
    attribution_skill: str | None = None

    #: "Bash" | "PowerShell" | <tool name> | "none" | "n/a"
    preceding_tool: str = "none"
    preceding_cmd_prefix: str | None = None  # <= 40 chars
    preceding_event_kinds: tuple[EventKind, ...] = ()
    preceding_attachment_types: tuple[str, ...] = ()
    preceding_primary: EventKind = EventKind.UNKNOWN

    is_recache: bool = False
    #: "full-expiry" | "prefix-invalidated" | "post-compaction" |
    #: "limit-expiry" | None
    recache_signature: str | None = None

    #: WP1 addition (plan deviation, see module docstring): from
    #: ``usage.inference_geo``. Drives the documented 1.1x geo multiplier.
    inference_geo: str | None = None

    #: Batch C addition (see module docstring): every ``tool_use`` block's
    #: ``id`` in this turn, in encounter order. Ids only — never the tool
    #: input or result content.
    tool_use_ids: tuple[str, ...] = ()

    #: Coordinator follow-up (WP12a diversity fixtures): set when this
    #: turn's ``usage`` had no nested ``cache_creation`` object at all
    #: (older, pre-5m/1h-split Claude Code JSONL) - ``cc_5m``/``cc_1h``
    #: are both 0 even though ``cache_creation_tokens`` may be nonzero,
    #: because the write's TTL split was never recorded, not because
    #: nothing was written. ``ttl.py``'s simulation functions normalize
    #: this by attributing the flat total to the transcript's own
    #: ``dominant_ttl`` (or "5m" when that's "mixed"/"none") before
    #: replaying any policy - see ``ttl.normalize_ttl_split``.
    ttl_split_unknown: bool = False

    #: Capture-improvements addition (see module docstring): timing either
    #: side of this turn's own tool calls.
    tool_wait_s: float | None = None
    model_latency_s: float | None = None
    #: Capture-improvements addition (see module docstring): tool name ->
    #: total chars of tool_result content answering this turn's own
    #: tool_use_ids.
    tool_result_chars_by_tool: dict = field(default_factory=dict)
    #: Capture-improvements addition (see module docstring): total length
    #: of this turn's Agent/Task tool_use ``prompt`` input string(s).
    agent_brief_chars: int | None = None
    #: Capture-improvements addition (see module docstring): tool name ->
    #: total chars of this turn's own tool_use ``input`` (JSON-encoded
    #: size only; the input itself is never retained).
    tool_input_chars_by_tool: dict = field(default_factory=dict)
    #: Capture-improvements addition (see module docstring): salted
    #: HMAC-SHA256 hashes (16 hex chars each) of this turn's own Read
    #: target paths - never the paths themselves. See
    #: ``parse.set_salt``/``parse.load_or_create_salt``.
    read_target_hashes: tuple[str, ...] = ()
    #: Capture-improvements addition (see module docstring): set on the
    #: turn that follows a HUMAN_TEXT event.
    human_prompt_chars: int | None = None
    human_prompt_has_paste: bool = False
    #: Usage-limits addition (see module docstring): which of the six
    #: known synthetic texts this turn is, when ``is_synthetic`` is True.
    synthetic_kind: str | None = None
    #: Usage-limits addition (see module docstring): "limit" when the gap
    #: to the previous turn spans a usage-cap pause, else None.
    gap_cause: str | None = None
    #: Wasted-turns addition (see module docstring): tool_result blocks
    #: with ``is_error: true`` answering this turn's own tool_use_ids.
    tool_error_count: int = 0
    #: Wasted-turns addition (see module docstring): summed length of
    #: those erroring tool_result blocks' content. Length only.
    tool_error_chars: int = 0
    #: Context-files addition (see module docstring): names of the skills
    #: this turn invoked with the ``Skill`` tool.
    skills_invoked: tuple[str, ...] = ()
    #: Quality-signals addition (see module docstring): why the API
    #: stopped this reply.
    stop_reason: str | None = None
    #: Quality-signals addition (see module docstring): tool name ->
    #: tool_use count.
    tool_calls_by_tool: dict = field(default_factory=dict)
    #: Quality-signals addition (see module docstring): tool name ->
    #: erroring tool_result count.
    tool_errors_by_tool: dict = field(default_factory=dict)
    #: Why each erroring tool_result failed, kind -> count (see module
    #: docstring). The kind only, never the error text.
    tool_errors_by_kind: dict = field(default_factory=dict)
    #: Quality-signals addition (see module docstring): salted hashes of
    #: the files this turn edited, by edit tool or shell command.
    edit_target_hashes: tuple[str, ...] = ()
    #: Agent-roles addition (see module docstring): how many write targets
    #: this turn's Bash/PowerShell commands named outside the temp dir (a
    #: file written twice counts twice). A count only, never a path.
    shell_write_count: int = 0
    #: ``None`` in a digest from before ``PARSER_VERSION`` 47: not measured,
    #: never 0 (the key is missing there, so the default shows).
    shell_code_write_count: int | None = None
    edit_code_count: int | None = None
    #: Quality-signals addition (see module docstring): the preceding
    #: human message looks like a correction. Flag only.
    human_correction: bool = False
    #: Fast-mode addition (see module docstring): from ``usage.speed``
    #: ("standard" | "fast", as observed today). Drives pricing.py's
    #: fast-mode rate multiplier for the models that document one.
    speed: str | None = None
    #: Quality-markers addition (see module docstring): why the preceding
    #: brief said this agent run is a retry. The word only.
    retry_marker: str | None = None
    #: Quality-markers addition (see module docstring): what this reply
    #: said at its end about finishing. The word only.
    result_marker: str | None = None
    #: Metrics-capture addition (see module docstring): the capture tag
    #: ending this reply.
    cap: CaptureTag | None = None
    #: Metrics-capture addition (see module docstring): characters of
    #: capture notes injected just before this turn.
    cap_note_chars: int = 0
    #: Metrics-capture addition (see module docstring): why the preceding
    #: brief said the work was handed to an agent. The word only.
    spawn_marker: str | None = None
    #: Metrics-capture addition (see module docstring): Agent/Task
    #: tool_use id -> characters of the report it handed back.
    agent_result_chars: dict = field(default_factory=dict)
    #: Metrics-capture addition (see module docstring): what the preceding
    #: human message or brief contained, as ``PROMPT_FLAGS`` words.
    prompt_flags: tuple[str, ...] = ()
    #: Metrics-capture addition (see module docstring): this turn's
    #: ``ExitPlanMode`` plan, as counts.
    plan_stats: PlanStats | None = None
    #: Metrics-capture addition (see module docstring): slash commands
    #: (and skills) you ran just before this turn, by name.
    commands_run: tuple[str, ...] = ()
    #: Feedback addition (see module docstring): your /cg-feedback answers.
    feedback: Feedback | None = None
    #: Feedback redesign addition (``PARSER_VERSION`` 39, see module
    #: docstring): your answer to the plan check, and whether this reply
    #: carries the /cg-feedback reminder line.
    plan_check: PlanCheck | None = None
    coach_reminder: bool = False
    #: Your-hooks addition (see module docstring): hook label -> characters
    #: of context your hooks added just before this turn.
    hook_context_chars: dict = field(default_factory=dict)
    #: Your-hooks addition (see module docstring): hook label -> this
    #: turn's tool calls that hook blocked.
    hook_blocks: dict = field(default_factory=dict)
    #: Your-hooks addition (see module docstring): hook label -> this
    #: turn's tool calls that repeat, unchanged, a call that hook blocked.
    hook_resends: dict = field(default_factory=dict)
    #: Savers addition (see module docstring): known token saver -> this
    #: turn's tool calls its hook turned away, pointing Claude at its own
    #: tools instead.
    saver_redirects: dict = field(default_factory=dict)
    #: Savers addition (see module docstring): label -> this turn's tool
    #: calls blocked by one of Claude Code's own guards, or by a hook that
    #: doesn't give its name.
    guard_blocks: dict = field(default_factory=dict)
    #: Tool-search addition (see module docstring): MCP server (or
    #: ``"built-in"``) -> tools listed by name only, their definitions not
    #: loaded, when this reply was requested.
    deferred_tools_by_server: dict = field(default_factory=dict)
    #: Tool-search addition: characters of the name list sent in place of
    #: those definitions.
    deferred_list_chars: int = 0
    #: MCP-servers addition (see module docstring): MCP server (or
    #: ``"built-in"``) -> its share of ``deferred_list_chars``.
    deferred_list_chars_by_server: dict = field(default_factory=dict)
    #: MCP-servers addition: MCP server -> characters of its instructions
    #: in context when this reply was requested.
    mcp_instruction_chars_by_server: dict = field(default_factory=dict)
    #: MCP-servers addition: MCP server -> this turn's calls reading its
    #: resources (``ReadMcpResourceTool``/``ListMcpResourcesTool``).
    mcp_resource_servers: dict = field(default_factory=dict)
    #: Compaction-call addition (see module docstring): ``"compaction"``
    #: when this turn is the estimated request that wrote a compaction's
    #: summary, not a reply Claude Code logged.
    estimated: str | None = None
    #: Prompting-habits addition (see module docstring): what the
    #: preceding message asked for and how, as counts and flags.
    prompt_steps: int = 0
    prompt_plan_mode: bool = False
    human_vague: bool = False
    human_ack: bool = False
    human_repeat: bool = False
    #: Prompting-habits addition: this reply ended on a question, and
    #: whether it showed a ClaudeGlass tip.
    reply_asked: bool = False
    coach_tip: bool = False
    #: The hints whose own tip words (``capture_catalogue.TIP_FRAGMENTS``)
    #: any text block of that reply, or the plan it submitted, holds, in
    #: the order met and each once.
    coach_tips: tuple[str, ...] = ()
    #: Parser-signals addition (see module docstring): how the preceding
    #: message you typed reads, and the messages you typed while Claude
    #: was working since the previous reply.
    human_adjust: bool = False
    human_go: bool = False
    human_status: bool = False
    human_remind: bool = False
    #: Plan-approval addition (``PARSER_VERSION`` 43): the preceding message
    #: opened with the wording of a plan handed to a fresh session.
    human_plan_handoff: bool = False
    #: Live-coaching addition (see module docstring): the preceding message
    #: only asked something, and whether it asked for a change.
    human_question: bool = False
    human_change: bool = False
    #: Coaching-occasions addition (``PARSER_VERSION`` 52, see module
    #: docstring): background work was out when the message that opened
    #: this turn was typed.
    background_waiting: bool = False
    #: A line you didn't type (a ``META`` event of subkind ``not_typed``)
    #: came between the previous reply and this one.
    preceding_not_typed: bool = False
    queued_prompts: int = 0
    queued_chars: int = 0
    queued_steps: int = 0
    queued_correction: bool = False
    queued_adjust: bool = False
    queued_go: bool = False
    queued_status: bool = False
    #: Parser-signals addition (see module docstring): clarifying
    #: ``AskUserQuestion`` round trips this turn made.
    ask_rounds: int = 0
    #: Parser-signals addition: denial bucket word -> tool calls turned
    #: away since the previous reply (see ``events.DENIAL_BUCKETS``).
    preceding_denials: dict = field(default_factory=dict)
    #: Parser-signals addition (see module docstring): what Claude said
    #: about its own mistakes and a tip, and what its tool calls read and
    #: ran. Yes/no, closed words and counts only.
    admit_candidate: bool = False
    admit_caught: str = ""
    tip_disowned: bool = False
    #: The reply calls a ClaudeGlass note a misfire, whether or not it
    #: carries a tip (:attr:`tip_disowned` needs one): how Claude disowns
    #: a note that asks for none (``quiet_output``).
    coach_disowned: bool = False
    read_target_chars: tuple[int, ...] = ()
    shell_read_count: int = 0
    shell_read_chars: int = 0
    tests_run: str = ""
    #: Live-coaching addition (see module docstring): the edit calls and
    #: shell writes inside a ``.claude`` folder, and the files this turn's
    #: subagents changed.
    config_edit_count: int = 0
    agent_edit_files: int = 0
    #: Grounding addition (``PARSER_VERSION`` 38): see the module docstring.
    edit_call_count: int = 0
    edit_doc_count: int = 0
    shell_change_count: int = 0
    #: Workflow-agents addition (``PARSER_VERSION`` 37): ``Workflow``
    #: tool_use id -> ``(runId, taskId)`` of the run the call launched. Ids
    #: only. A resumed run keeps its ``runId``, so one id can have several
    #: calls.
    workflow_runs: dict[str, tuple[str, str]] = field(default_factory=dict)
    #: Cost-centres addition (``PARSER_VERSION`` 42): ``Agent``/``Task``
    #: tool_use id -> ``"background"`` or ``"foreground"``, from the call's
    #: ``run_in_background`` and then from a result that says it went to
    #: the background. A word per call, never the call.
    agent_launches: dict[str, str] = field(default_factory=dict)
    #: Accounting-audit addition (``PARSER_VERSION`` 45, see module
    #: docstring): the reply was logged only mid-stream, so its
    #: ``output_tokens`` is a partial count; ``output_tokens_est`` is the
    #: estimate from the next request's growth (``None`` when the reply is
    #: complete, or no priced reply follows it).
    output_partial: bool = False
    output_tokens_est: int | None = None
    #: Accounting-audit addition: the estimated compaction call of a
    #: boundary whose summary was computed beforehand.
    compaction_precomputed: bool = False
    #: Accounting-audit addition: the API's own cache-miss account.
    cache_miss_reason: str | None = None
    cache_missed_tokens: int | None = None


@dataclass(slots=True)
class TranscriptMeta:
    """Identity and provenance of one transcript file."""

    path: str = ""
    kind: str = "top-level"  # "top-level" | "subagent" | "workflow-agent"
    session_id: str = ""
    agent_id: str | None = None
    agent_type: str | None = None
    description_len: int = 0
    spawn_depth: int = 0
    parent_agent_id: str | None = None
    agent_model_alias: str | None = None
    request_shape: str | None = None
    worktree_branch_present: bool = False
    stopped_by_user: bool | None = None
    project_slug: str = ""
    claude_version: str | None = None
    mtime_ns: int = 0
    size_bytes: int = 0
    #: Independent-review addition (see module docstring): the subagent's
    #: ``.meta.json`` ``toolUseId``, linking it to the parent turn that
    #: spawned it.
    tool_use_id: str | None = None
    #: Batch C addition (see module docstring): the API surface these
    #: turns were billed through, derived from model-id form.
    provider: str | None = None
    #: Batch C addition (see module docstring): the first non-empty
    #: ``entrypoint`` field seen anywhere in the transcript's raw lines.
    entrypoint: str | None = None
    #: Discovery fix addition (see module docstring): the workflow run id
    #: a workflow-nested subagent lives under.
    workflow_run_id: str | None = None
    #: Quality-signals addition (see module docstring): a workflow
    #: agent's end state in its finished run file.
    workflow_agent_state: str | None = None
    #: Metrics-capture addition (see module docstring): the capture note
    #: format version seen, the metric codes the notes asked for, and how
    #: many notes were injected.
    cap_version: int | None = None
    cap_metrics: tuple[str, ...] = ()
    cap_injections: int = 0
    #: Parser-signals addition (see module docstring): the last
    #: ``cost-state`` line's own ``totalCostUSD``/``hasUnknownModelCost``.
    cc_cost_usd: float | None = None
    cc_cost_has_unknown_model: bool = False
    #: Cost-record addition (see module docstring): when that total was
    #: written, as the latest line time before it, and its cost by model.
    cc_cost_as_of: str | None = None
    cc_cost_by_model: dict = field(default_factory=dict)
    #: When the process that total counts from started (``startTime``).
    cc_cost_since: str | None = None
    #: The same ``startTime`` as milliseconds since the epoch, the key
    #: that tells which sessions share one process's running total
    #: (accounting-audit addition, ``PARSER_VERSION`` 45).
    cc_cost_process_start: int | None = None
    #: Agent-roles addition (see module docstring): the canonical word
    #: ``agent_roles.role_word`` finds in the agent's phase, then its named
    #: type, then the first four words of its description ("implement",
    #: "review"), else None. The word only, never the text it came from.
    role_word: str | None = None
    #: Agent-roles addition: whether the meta file records a model at all.
    #: Only the newer shape (it carries ``description`` or
    #: ``workflowPhase``) leaves ``model`` out exactly when the call set
    #: none; an older meta can't say. Key presence only.
    model_recorded: bool = False


@dataclass(slots=True)
class Diagnostics:
    """Parse-quality counters surfaced in the Diagnostics report section."""

    lines: int = 0
    unparsable_lines: int = 0
    truncated_final_line: bool = False
    assistant_lines: int = 0
    distinct_turns: int = 0
    synthetic_turns: int = 0
    turns_missing_usage: int = 0
    ttl_sum_mismatch: int = 0
    late_duplicate_ids: int = 0
    ignored_line_types: dict = field(default_factory=dict)
    #: WP1 addition (plan deviation, see module docstring): lines skipped
    #: by ``jsonl.iter_lines`` for exceeding ``MAX_LINE_BYTES``, counted
    #: without being parsed.
    oversized_lines: int = 0
    #: Independent-review addition (see module docstring): events observed
    #: after the last finalised turn, attached to no turn.
    trailing_events: int = 0
    #: Independent-review addition (see module docstring): lines skipped
    #: because their ``uuid`` had already been seen earlier in this file.
    replayed_lines: int = 0
    #: ``PARSER_VERSION`` 26 (see module docstring): lines skipped because
    #: they belong to another session whose own file holds them too.
    copied_lines: int = 0
    #: ``PARSER_VERSION`` 27 (see module docstring): compactions whose
    #: summary request was estimated and priced, and those left out.
    compaction_calls: int = 0
    compaction_calls_unsized: int = 0
    #: Accounting-audit addition (``PARSER_VERSION`` 45, see module
    #: docstring): replies logged only mid-stream, and the output tokens
    #: the estimates add to what was logged for them.
    partial_output_turns: int = 0
    partial_output_est_tokens: int = 0
    #: Independent-review addition (see module docstring): a priced turn's
    #: timestamp was present but failed to parse.
    timestamp_parse_failures: int = 0
    #: Independent-review addition: ``agent-setting`` lines are ignored as
    #: events (see events.py) but their ``agentSetting`` value is useful
    #: for archetype detection, so it's counted here instead of dropped
    #: entirely: value -> occurrence count.
    agent_settings: dict = field(default_factory=dict)
    #: Independent-review addition: ``mode`` lines are ignored as events
    #: but their value (normal/plan/auto) is counted here: value -> count.
    modes: dict = field(default_factory=dict)
    #: Independent-review addition: attachment types that fell into the
    #: generic ATTACHMENT catch-all kind (A2's "any attachment type not
    #: listed above" row), counted by type for next-release triage.
    attachment_catch_all: dict = field(default_factory=dict)
    #: Coordinator follow-up (WP12a diversity fixtures): turns whose
    #: usage had no nested ``cache_creation`` object at all (see
    #: ``Turn.ttl_split_unknown``). This is a format difference, not an
    #: invariant breach, so it's counted separately from
    #: ``ttl_sum_mismatch`` rather than folded into it.
    pre_split_turns: int = 0
    #: Usage-limits addition (see module docstring): corpus-wide counts
    #: of the three new event kinds.
    limit_hits: int = 0
    limit_resumes: int = 0
    agents_terminated: int = 0
    #: Fast-mode addition (see module docstring): corpus-wide totals set
    #: once by ``report.build_report`` from the finished
    #: ``pricing.PricingCoverage`` accumulator (pricing-time, not
    #: parse-time, so unlike every other field here it is not merged
    #: per-transcript). Turns priced against another model's rate card
    #: because their own model id only prefix-matched, and turns flagged
    #: ``usage.speed == "fast"`` that were priced at standard rates for
    #: lack of a ``[.fast]`` table, respectively. See
    #: ``PricingCoverage.closest_matches``/``fast_priced_as_standard``.
    pricing_closest_match_turns: int = 0
    pricing_fast_priced_as_standard_turns: int = 0



def agent_type_label(result: "TranscriptResult") -> str:
    """How every per-agent table names a transcript's agent: ``"top-level"``
    for the main conversation, else the recorded agent type, or
    ``"unknown"`` for a subagent that recorded none (never
    ``"top-level"``, so untyped subagent cost is not filed under the main
    session)."""
    if result.meta.kind == "top-level":
        return "top-level"
    return result.meta.agent_type or "unknown"


def scheduled_main_session(result: "TranscriptResult") -> bool:
    """A main session a scheduled or looped task started, with no message
    of yours: usually a check that runs a command or two and stops, a
    different job from the work you steer. Left out of the quality setup
    comparisons, the compaction summary and the compaction replay, where a
    few dozen of them would dilute the per-session figures."""
    return (
        result.meta.kind == "top-level"
        and all(turn.human_prompt_chars is None for turn in result.turns)
        and any(event.kind == EventKind.SCHEDULED_TASK for event in result.events)
    )

@dataclass(slots=True)
class TranscriptResult:
    """The parsed output of one transcript file: its turns and events plus
    parse diagnostics and raw tool-result size accounting.
    """

    meta: TranscriptMeta = field(default_factory=TranscriptMeta)
    turns: list[Turn] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    diagnostics: Diagnostics = field(default_factory=Diagnostics)
    tool_result_chars: dict = field(default_factory=dict)
    tool_result_calls: dict = field(default_factory=dict)
    #: Parser-signals addition (see module docstring): counters that don't
    #: fit ``Diagnostics`` -- ``unknown_line_types``, ``unsized_blocks``.
    parser_notes: dict = field(default_factory=dict)
    #: Tool-search addition (see module docstring): tool name -> characters
    #: of its full definition, for each deferred tool this transcript loaded.
    tool_definition_chars: dict = field(default_factory=dict)
    #: MCP-servers addition (see module docstring): MCP server -> the
    #: sorted names of its tools after ``mcp__<server>__``.
    mcp_tool_suffixes_by_server: dict = field(default_factory=dict)
    #: MCP-servers addition: MCP server -> characters of its tools sent in
    #: full, from the request Claude Code logged where there is one and
    #: from a ``prompt_snapshot`` otherwise (the sum of ``upfront_tool_chars``
    #: for a server with a tool sized from the request).
    upfront_definition_chars_by_server: dict = field(default_factory=dict)
    #: Accounting-audit addition (``PARSER_VERSION`` 45): MCP tool name ->
    #: characters of its definition sent in full: the ``api-request-shape``
    #: line's where there is one, else a ``prompt_snapshot``'s (the largest
    #: one seen).
    upfront_tool_chars: dict = field(default_factory=dict)
    #: Which of ``upfront_tool_chars``' tools are sized from the request
    #: rather than a snapshot (sorted names), so that sizes from different
    #: transcripts can be compared on one scale: a window can hold sessions
    #: from before Claude Code logged the request.
    upfront_request_tools: list = field(default_factory=list)
    #: MCP-servers addition: MCP server -> the last connection problem
    #: reported for it: "pending", "needs sign-in" or "failed to connect".
    mcp_connection_status: dict = field(default_factory=dict)
    #: The ``PARSER_VERSION`` that wrote this digest (from 50). ``0``
    #: (``measured.BEFORE_STAMP``) in a digest from before the stamp, set by
    #: ``cache.result_from_jsonable`` where the key is missing; ``None`` in a
    #: result built in memory and not by the parser, which reads as current.
    #: The store's ``transcripts.parser_version`` column does not say, since
    #: a rate-card change sets it to 0 on every row, including a current one
    #: whose transcript is gone. Only a reader that leaves out what a newer
    #: parser added or redefined needs this (a field a version only adds is
    #: ``None`` where its key is missing).
    parser_version: int | None = None


@dataclass(slots=True)
class WorkflowRun:
    """One ``<session>/workflows/wf_*.json`` run."""

    run_id: str = ""
    session_id: str = ""
    agent_count: int = 0
    phases: int = 0
    started: str | None = None
    finished: str | None = None
    cost: float = 0.0
    #: Batch C addition (see module docstring): the run file's own
    #: ``status`` (``"completed"``/``"killed"`` observed).
    status: str | None = None
    #: Batch C addition (see module docstring): each phase's ``title``
    #: only — never ``detail``, which carries workflow source/prompt text.
    phase_titles: tuple[str, ...] = ()


@dataclass(slots=True)
class Classification:
    """Mode/purpose classification for one session, with the evidence that
    produced it.
    """

    mode: str = ""
    mode_source: str = ""
    mode_evidence: dict = field(default_factory=dict)
    purpose: str = ""
    purpose_source: str = ""
    purpose_evidence: dict = field(default_factory=dict)


@dataclass(slots=True)
class SessionRecord:
    """One top-level session: its own transcript, its subagent and
    workflow transcripts, and the classification derived from them.
    """

    session_id: str = ""
    slug: str = ""
    first_ts: str | None = None
    last_ts: str | None = None
    span_s: float = 0.0
    top: TranscriptResult | None = None
    subs: list[TranscriptResult] = field(default_factory=list)
    workflows: list[WorkflowRun] = field(default_factory=list)
    classification: Classification | None = None
    archetype: str | None = None
    snapshot_id: str | None = None
    profile_id: str | None = None
    #: Batch C addition (see module docstring): carried through from
    #: ``top.meta.entrypoint`` by ``classify.build_session_record``.
    entrypoint: str | None = None
    #: The keys this session's project's config snapshots can carry (see
    #: ``snapshots.snapshot_project_keys``, the canonical one first); set by
    #: the report builder.
    project_key: tuple[str, ...] | str | None = None


@dataclass(slots=True)
class CostBreakdown:
    """Priced cost for one turn or one aggregate, split by token type."""

    input_cost: float = 0.0
    output_cost: float = 0.0
    cache_write_cost: float = 0.0
    cache_read_cost: float = 0.0
    #: ``turn.web_search_requests`` priced at the rate card's
    #: ``[server_tools].web_search_per_1000`` (0.0 when the rate card
    #: sets no rate, or the model didn't resolve). Included in ``total``.
    #: ``web_fetch_requests`` has no documented per-request rate, so it
    #: is counted but never priced (see pricing.toml's ``[server_tools]``
    #: comment).
    server_tool_cost: float = 0.0
    total: float = 0.0
    long_context_applied: bool = False
    model_known: bool = False
    #: Fast-mode addition (see module docstring): the turn's own
    #: ``speed == "fast"`` AND the resolved model carries a ``[.fast]``
    #: rate table, so the fast multiplier was actually applied. A turn
    #: with ``speed == "fast"`` and this False was priced at standard
    #: rates for lack of a fast-mode rate on file.
    fast_applied: bool = False


@dataclass(slots=True)
class Column:
    """One table column: what it is called and how its values render."""

    key: str = ""
    label: str = ""
    #: "str" | "int" | "float" | "pct" | "money" | "tokens" | "secs"
    kind: str = "str"
    align: str | None = None
    #: Readability addition: one plain-English sentence saying what the
    #: column's number means. Empty when none has been written yet.
    help: str = ""


@dataclass(slots=True)
class Help:
    """Readability addition: the "how to read this" block for a table or
    section, in the house style of ``docs/writing-help.md``."""

    #: What the table shows, in one or two sentences.
    shows: str = ""
    #: How to read the numbers.
    read: str = ""
    #: When to act, and what to do. Empty when there is nothing to do.
    act: str = ""


#: ``Table.dashboard`` values: shown on the dashboard, shown collapsed
#: under "Advanced detail", or kept out of the dashboard (still in the
#: CLI/JSON/CSV report).
DASHBOARD_PLACEMENTS = ("keep", "advanced", "report")


@dataclass(slots=True)
class Table:
    """A renderer-agnostic table: columns plus rows of raw values (not yet
    formatted — ``render.tables.format_cell`` does that per-column at
    render time).

    Readability additions (all defaulted): ``help``, ``value_labels``,
    ``row_groups``, ``row_kinds``, ``lead_columns``, ``dashboard`` and
    ``empty_variant``.
    ``value_labels`` maps a raw string cell value (a row
    key such as ``"full-expiry"``) to its display label; it is display
    only -- ``rows`` keep their raw values, which ``recommend.py``'s
    evidence lookups and ``tests/test_recommend_contract.py`` rely on.
    """

    name: str = ""
    title: str = ""
    columns: list[Column] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    help: Help | None = None
    value_labels: dict[str, str] = field(default_factory=dict)
    #: Display only: first-column row key -> the heading of the group the
    #: row starts or belongs to, for a long "metric / value" table whose
    #: rows mix counts, tokens and money. Consecutive rows share a group.
    row_groups: dict[str, str] = field(default_factory=dict)
    #: Display only: first-column row key -> the ``Column.kind`` to format
    #: that row's "str"-kind cells with (a "metric / value" table whose one
    #: value column holds counts, tokens, money and percentages).
    row_kinds: dict[str, str] = field(default_factory=dict)
    #: Display only: column keys, in the order the dashboard shows them
    #: first. A wide table lists at most 7 (the row key first; the rest
    #: stay behind the grid's column chooser); a one-row summary table
    #: lists at most 4 headline values, shown as tiles. Empty means the
    #: grid's own default. The CLI's Markdown and HTML renderers ignore it.
    lead_columns: list[str] = field(default_factory=list)
    #: One of :data:`DASHBOARD_PLACEMENTS`.
    dashboard: str = "keep"
    #: Display only: a word the dashboard keys a different empty-table
    #: sentence on (``name:variant`` in ``grid.js``'s ``EMPTY_TEXT``), for a
    #: table that is empty for a reason its builder knows. Empty means the
    #: table's usual sentence.
    empty_variant: str = ""


@dataclass(slots=True)
class Section:
    """One report section: a heading, its tables, and free-text notes.

    Readability additions (defaulted): ``intro``, a one-line summary shown
    under the heading, and ``help``, its "how to read this" block.
    """

    key: str = ""
    title: str = ""
    tables: list[Table] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    intro: str = ""
    help: Help | None = None


@dataclass(slots=True)
class SettingChange:
    """One concrete edit a recommendation proposes: which key, where, and
    to what. ``target`` is ``"settings"`` (a ``settings.json`` key) or
    ``"agent"`` (a ``.claude/agents/<agent>.md`` frontmatter field).
    ``value`` is ``None`` when the right value needs your judgement (a
    narrower ``tools`` list, say); ``suggested`` then describes what to
    choose. ``unconfirmed`` marks a change whose effect Claude Code's
    docs don't state, so the explainer says so.
    """

    target: str = "settings"  # "settings" | "agent"
    key: str = ""
    agent: str | None = None
    value: object = None
    suggested: str = ""
    note: str = ""
    unconfirmed: bool = False
    #: The value in effect now, from the latest config snapshot (``None``:
    #: not set, or no snapshot).
    current: object = None
    #: ``agent`` is a built-in agent type with no file: the change means
    #: writing a same-named agent file, which needs judgement, so it is
    #: offered as a prompt only.
    new_agent_file: bool = False
    #: Where this one change is made, when it differs from the
    #: recommendation's own ``scope`` (a recommendation that groups
    #: several agents, some user-level and some project-level).
    scope: str = ""
    #: This change's own share of the saving, when the recommendation
    #: groups several changes; the explainer falls back to the
    #: recommendation's ``estimated_saving``.
    saving: str = ""


@dataclass(slots=True)
class Recommendation:
    """One actionable finding, with evidence traceable back into a
    specific report table so a test can assert every value it cites
    actually exists there.
    """

    id: str = ""
    severity: str = "info"  # "info" | "advice" | "action"
    category: str = "workflow"  # "settings" | "workflow" | "data"
    archetypes: tuple[str, ...] = ()
    title: str = ""
    action: str = ""
    lever: str | None = None  # settings key / frontmatter path / None
    #: list of (label, value, source_table, row_key)
    evidence: list = field(default_factory=list)
    #: WP10-merge addition (additive, defaulted): where ``lever`` applies —
    #: "user" (``~/.claude/settings.json``), "repo" (project
    #: ``.claude/settings.json`` / frontmatter, checked in), "project-local"
    #: (COV-01 addition: project ``.claude/settings.local.json``, per-
    #: machine, never checked in — no per-agent-file equivalent), or
    #: "managed" (an org-pushed managed-settings key, which the user
    #: cannot change locally). Replaces the earlier ``"[managed] "``
    #: string prefix on ``title`` that ``recommend.py`` used to encode
    #: the same fact.
    scope: str = "user"
    #: Fix R13 (additive): the agent type this recommendation is about,
    #: e.g. "claude-implementer", or "top-level" for the main session
    #: itself -- None when the recommendation is not agent-scoped (a
    #: corpus-wide rule like baseline-bloat or pricing-coverage).
    #: ``render_patch_set`` uses this to merge every per-agent lever for
    #: the same agent type into a single ``.claude/agents/<type>.md``
    #: stanza instead of guessing the agent type back out of ``lever``'s
    #: text.
    agent_type: str | None = None
    #: Readability additions (defaulted): the concrete edits this
    #: recommendation proposes (``fixes.build_fix`` turns each into an
    #: explainer, a command and a prompt), the estimated saving already
    #: phrased for the billing mode (``units.Units``), and a plain
    #: sentence on why it matters.
    changes: list[SettingChange] = field(default_factory=list)
    estimated_saving: str = ""
    #: How ``estimated_saving`` was worked out, for the explainer.
    saving_basis: str = ""
    #: The saving as a number (USD at list price), used only to order
    #: recommendations of the same severity; ``None`` when not estimated.
    saving_usd: float | None = None
    #: What the saving was priced on, as one number: for a start-context card the tokens it
    #: says leave each start, for a price card the observed cost (USD at list price) its
    #: saving is a share of. ``None`` when the card names no such figure. Unlike
    #: ``saving_basis``, a sentence, it is read by ``outcomes`` to price the same figure on
    #: the sessions after the fix.
    priced_on: float | None = None
    why: str = ""
    #: Picks a variant of this id's workflow prompt/explainer in
    #: ``fixes._WORKFLOW_PROMPTS``/``fixes._WORKFLOW_EXPLAINER`` (looked
    #: up as ``f"{id}:{variant}"`` before falling back to ``id`` alone) --
    #: e.g. ``"tokensave"`` on ``long-context-share`` when
    #: ``known_savers.active_in_report`` found tokensave at work, so the
    #: prompt doesn't tell Claude to send searches to a subagent when a
    #: hook would just block that. Set by ``advice.py``; not part of the
    #: JSON API contract.
    variant: str = field(default="", metadata={"json": False})
    #: What a recommendation with no ``changes`` is about, when that is
    #: more than its rule: e.g. the MCP servers ``mcp-unused-server``
    #: lists. ``ignores.fingerprint`` includes it, so an ignored card
    #: comes back when it names something new. Unlike ``lever``, never
    #: read as a settings key. Not part of the JSON API contract.
    subject: str = field(default="", metadata={"json": False})
    #: ``fixes.build_fix`` output per change, filled by ``report.build_report``:
    #: dicts with ``explainer`` (list of (heading, text)), ``command`` and
    #: ``prompt``.
    fixes: list = field(default_factory=list)
    #: Additive: a deterministic, URL-safe (``[a-z0-9._:-]``) identity for
    #: this recommendation -- ``id`` alone repeats across agent types (the
    #: same rule fires once per subagent type), so ``recommend.recommend``
    #: fills this in as its very last step from ``id`` plus a slug of
    #: ``agent_type`` when one is set. Stable across two runs of the same
    #: corpus; a dashboard link uses it as
    #: ``#/actions/recommendations?id=<key>``.
    key: str = ""


@dataclass(slots=True)
class PricingMeta:
    """Pricing provenance printed in the report header. Not itself named
    in plan Appendix A1 — see the module docstring's deviation note.
    """

    path: str | None = None
    version: str | None = None
    sha8: str | None = None
    currency: str = "USD"
    coverage_pct: float = 0.0


@dataclass(slots=True)
class ReportMeta:
    """``ReportModel.meta``: run identity, window and pricing provenance.
    Not itself named in plan Appendix A1 — see the module docstring's
    deviation note.
    """

    tool_version: str = ""
    generated_at: str = ""
    window: str = ""
    projects: tuple[str, ...] = ()
    pricing: PricingMeta = field(default_factory=PricingMeta)
    thresholds: dict = field(default_factory=dict)
    billing_mode: str = "api"  # "api" | "subscription"
    #: Why ``billing_mode`` has its value (``Config.billing_source``).
    billing_source: str = ""
    #: What amounts mean in this billing mode (``units.Units.basis``):
    #: list price, a share of the weekly limit, or list-price
    #: equivalents when that share can't be worked out.
    amounts_basis: str = ""
    #: UX-1: ``{mode, share_per_usd, period_label, basis}`` -- the same
    #: billing-mode facts as ``billing_mode``/``amounts_basis`` above, in
    #: the shape ``units.Units.money``'s JS mirror (format.js's
    #: ``money()``) needs to phrase an arbitrary amount client-side
    #: without a round trip through a table cell: ``mode`` is
    #: ``billing_mode``; ``share_per_usd`` is the percentage points of
    #: the weekly usage limit one list-price dollar is worth
    #: (``elasticity.express_in_window(1.0, ...)``), or ``None`` when
    #: there's no accepted fit yet; ``period_label`` is what that share
    #: is "of" ("weekly usage limit"); ``basis`` is ``amounts_basis``
    #: again, kept alongside so a consumer of ``meta.units`` alone (no
    #: other ``meta`` field) still has the caveat text.
    units: dict = field(default_factory=dict)
    #: TTL/RE-CACHE/etc. assumption text, rendered as the report's
    #: "## Assumptions" block. See the module docstring's deviation note.
    assumptions: list[str] = field(default_factory=list)
    #: Additive: every priced model's own rates and derived ratios
    #: (``pricing.Pricing.rates_meta``) -- the dashboard's own rate card,
    #: keyed by canonical model id, only models ``pricing.toml`` prices.
    rates: dict = field(default_factory=dict)
    #: Additive: every rate-card alias, and every model id this window
    #: saw that is priced as a different canonical id, mapped to that id
    #: (``pricing.Pricing.model_ids_meta``) -- how the dashboard finds an
    #: observed id's entry in ``rates``. Empty on a report built without
    #: a rate card's view of the window (``cli.py``'s wrapped sections).
    model_ids: dict = field(default_factory=dict)
    #: Additive: characters per token measured on this window's sessions
    #: (``calibration.Calibration.to_dict``: ``tool`` and ``text`` ratios
    #: per model family, and the ``default_family``). Two floats per
    #: family and nothing else; the mod's settings file keeps it.
    calibration: dict = field(default_factory=dict)
    #: Of ``sessions`` (those with a top-level transcript in this window), how
    #: many hold a digest an older parser wrote whose figures the newer ones
    #: leave out (``measured.older_sessions``). 0 when every transcript was read
    #: by this version.
    older_sessions: int = 0
    sessions: int = 0
    #: Set by the CLI's report only (``cli._store_coverage``): how many
    #: sessions of this window the figures leave out, because the dashboard's
    #: store holds them and their transcripts were not found. 0 when none is
    #: missing, with no store, and always on the dashboard, which reads the
    #: store.
    sessions_left_out: int = 0
    #: R11: in a view of one project, the main session's ``model`` setting
    #: its model card, the Models check's fix and the models goal would
    #: change, read as the main-model lever reads it, as ``{"value": ...,
    #: "scope": ...}`` (``scope`` a ``fixes.py`` scope: where the change
    #: goes). Empty in a view of several projects, where the view's own
    #: setting (your user settings) holds, and with no snapshot. Read it
    #: with ``model_swap.main_setting``.
    main_model_setting: dict = field(default_factory=dict)


@dataclass(slots=True)
class ReportModel:
    """The whole assembled report: what every renderer (Markdown, JSON,
    CSV, HTML) consumes.
    """

    meta: ReportMeta = field(default_factory=ReportMeta)
    sections: list[Section] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    diagnostics: Diagnostics = field(default_factory=Diagnostics)
    #: Per-file CLAUDE.md-family and per-skill usage
    #: (``context_files.ContextFileStats.to_dict``): hashes, names, sizes,
    #: counts and estimated costs only.
    context_files: dict = field(default_factory=dict)
    #: Parser-signals addition (see module docstring): corpus-wide totals
    #: of ``TranscriptResult.parser_notes``, merged the same way as
    #: ``context_files`` -- alongside, not inside, ``_merge_diagnostics``.
    parser_notes: dict = field(default_factory=dict)
    #: How amounts are phrased for this report's billing mode
    #: (``units.Units``), for routes that phrase amounts after the fact.
    #: Typed loosely because this module imports nothing from the
    #: package; left out of JSON output.
    units: object = field(default=None, metadata={"json": False})


__all__ = [
    "EventKind",
    "Event",
    "CaptureTag",
    "PlanCheck",
    "PlanStats",
    "PROMPT_FLAGS",
    "Turn",
    "TranscriptMeta",
    "Diagnostics",
    "TranscriptResult",
    "WorkflowRun",
    "Classification",
    "SessionRecord",
    "CostBreakdown",
    "Column",
    "Table",
    "Section",
    "Recommendation",
    "SettingChange",
    "PricingMeta",
    "ReportMeta",
    "ReportModel",
]
