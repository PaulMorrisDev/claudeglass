"""claudeglass: config-aware token and prompt-cache analytics for
Claude Code transcripts.
"""

from __future__ import annotations

__version__ = "0.17.0"

#: Bump when transcript-parsing logic changes in a way that could change
#: results computed from a previously cached file.
#:
#: Bumped to 2 by the wp11-cache/wp12a-fixtures merge: parse.py's
#: ttl_split_unknown/pre_split_turns fix (main's 709239a) and
#: workstyle.py's chat-only-before-single-model reorder (main's 0f892e3)
#: both landed on main after wp11-cache branched from 25c68c1 (before
#: PARSER_VERSION existed), so a cache entry written under the old
#: parsing behaviour must not be treated as still valid.
#:
#: Bumped to 3 by f99901f (fix(privacy): redact relative Windows paths
#: and @-tokens at parse time): ``_redact_paths`` in parse.py now catches
#: relative ``Users\``/``home/`` paths and any ``@``-bearing token that
#: previously survived redaction into ``cmd_prefix``, so a digest cached
#: from before that fix reflects a leakier ``cmd_prefix`` and must be
#: treated as stale.
#:
#: Bumped to 4 by the capture-improvements batch: parse.py now derives
#: seven new additive ``Turn`` fields from a transcript's raw lines
#: (``tool_wait_s``/``model_latency_s``/``tool_result_chars_by_tool``,
#: ``agent_brief_chars``/``tool_input_chars_by_tool``,
#: ``read_target_hashes``, ``human_prompt_chars``/``human_prompt_has_paste``
#: -- see model.py's module docstring), none of which a pre-batch digest
#: cache entry ever computed, so it must not be treated as still valid.
#:
#: Bumped to 5 by the v3-limits batch: parse.py now detects usage-limit
#: pauses (LIMIT_HIT/LIMIT_RESUME/AGENT_TERMINATED events,
#: Turn.synthetic_kind, Turn.gap_cause -- see model.py's module
#: docstring), none of which a pre-batch digest cache entry ever
#: computed, so it must not be treated as still valid.
#:
#: Bumped to 6 by the v4-wasted-turns batch: parse.py now derives two new
#: additive ``Turn`` fields, ``tool_error_count``/``tool_error_chars``,
#: from each turn's own tool_result blocks that carry ``is_error: true``
#: (see model.py's module docstring), which no pre-batch digest cache
#: entry ever computed, so it must not be treated as still valid.
#:
#: Bumped to 7 by the readability batch: events.py now measures an
#: attachment's ``Event.size_chars`` from the real ``rendered`` shape (a
#: list of ``{"content": str}`` blocks) or its content fields, where it
#: previously read only a bare string and so recorded ``None``; it also
#: adds per-source ``instructions`` sizes and ``prompt_snapshot``
#: system/tool sizes to ``Event.detail``.
#:
#: Bumped to 8 by the context-files batch: events.py now keeps one record
#: per instruction file (salted path hash, type, path-scoped, size) for
#: ``instructions`` and ``nested_memory``, and one per skill (name, size)
#: for ``skill_listing`` and ``invoked_skills``; parse.py adds
#: ``Turn.skills_invoked``.
#:
#: Bumped to 9 by the quality-signals batch: parse.py adds
#: ``Turn.stop_reason``, ``tool_calls_by_tool``, ``tool_errors_by_tool``, ``edit_target_hashes``
#: and ``human_correction``; events.py records task-notification and
#: agent-result outcomes in ``Event.detail``.
#:
#: Bumped to 10 by the same batch: discovery.py records a workflow
#: agent's end state on ``TranscriptMeta.workflow_agent_state``, which a
#: version-9 digest (already written by a development build) lacks.
#:
#: Bumped to 11: parse.py took a turn's usage from the first line of a
#: streamed reply, whose output_tokens is a partial count and which has no
#: thinking_tokens; it now keeps the most complete snapshot among the
#: reply's lines, so older digests undercount output and thinking tokens.
#:
#: Bumped to 12: parse.py records why each failed tool call failed
#: (``Turn.tool_errors_by_kind``), which waste.py needs to tell a failing
#: test or a hook block from a call that couldn't run.
#:
#: Bumped to 13 by the three-pricing-fixes batch: parse.py now records
#: ``Turn.speed`` from each turn's own ``usage.speed`` (see model.py's
#: module docstring), which pricing.py needs to apply a model's fast-mode
#: rate multiplier. A pre-13 digest has no ``speed`` recorded, so every
#: transcript is re-parsed once to pick it up.
#:
#: Bumped to 14 by the edit-capture batch: ``Turn.edit_target_hashes`` now
#: covers MultiEdit and the files a Bash or PowerShell command writes
#: (``shell_writes.py``), drops edits whose tool call failed, and paths
#: are normalised further before hashing (Git Bash's ``/c/`` form, ``.``
#: and ``..``), so older digests undercount edits and can't match a file
#: written by a shell command to the same file edited with Edit. The same
#: bump adds ``Turn.retry_marker``/``result_marker`` (the quality markers
#: Claude can be asked to write; see ``quality.MARKER_LINES``).
#:
#: Bumped to 15 by the metrics-capture batch: parse.py reads capture tags
#: (``Turn.cap``, ``spawn_marker``, ``retry_marker`` gains ``scope``) and
#: capture notes (``Turn.cap_note_chars``, ``TranscriptMeta.cap_*``), and
#: records ``agent_result_chars``, ``prompt_flags``, ``plan_stats`` and
#: ``commands_run``. Three miscounts are fixed at the same time:
#: ``read_target_hashes`` covered edits as well as reads, so every edited
#: file looked re-read; ``hook_system_message`` lines (shown to you, never
#: to the model) were counted as hook context; and task notifications
#: weren't sized, so a background agent's report had no size.
#:
#: Bumped to 16 by the feedback batch: parse.py reads your /cg-feedback
#: answers (``Turn.feedback``) from the skill's ``[cg-fb: ...]`` line or,
#: failing that, from the AskUserQuestion result itself. ``commands_run``
#: now names skills you ran with a slash too: they are written
#: ``<command-message>`` first, as your message, and were missed.
#:
#: Bumped to 17 by the P2 capture-integrity batch: capture_tags.py now
#: strips the exact reminder sentence before the tail match (a tag glued
#: to a reminder no longer swallows it); a ``[cg-fb: ...]`` line only
#: counts when the cycle's first turn actually ran ``/cg-feedback``, a
#: forged one is ignored; a captured tag key is kept only when the
#: session's note said to ask for it (``cap_injections > 0`` and the key
#: is a requested metric); ``reported_task`` counts once per cycle, not
#: once per line; ``Turn.skills_invoked`` now runs skill names through
#: ``SKILL_NAME_PATTERN`` and drops one whose ``Skill`` call errored, so a
#: skill can no longer self-authorise a capture note by name alone; and
#: capture.py's coverage denominator drops feedback/interrupted/max_tokens
#: cycles, merges a cycle's tags key by key instead of replacing the
#: whole set, sizes ``_big_output`` per call instead of per turn, and
#: ``_WRAP`` carries a ``:Tool`` suffix. None of this is recoverable from
#: an older digest, so every transcript is re-parsed once to pick it up.
#:
#: Bumped to 18 by the P3 hook-lifecycle batch: a HOOK_OUTPUT event's
#: ``Event.detail`` now carries the closed hook-event bucket it ran under
#: (``hookName``, e.g. ``"PreToolUse"``, never the matcher/tool-name
#: suffix -- SURV-HE, G7), its real ``durationMs`` when Claude Code
#: recorded one (CAP-9/F10: this used to be dropped), and, only when
#: ``True``, whether the call ran ClaudeGlass's own capture hook script
#: (``capture``, never the command string itself). ``hook_health.py``'s
#: new ``count_hook_errors``/``measure_hook_overhead`` both read these
#: straight off already-parsed events; a pre-18 digest has none of them,
#: so every transcript is re-parsed once to pick them up.
#: Bumped to 19 by the parser-signals batch (SURV-4/5/6/7): ``thinking_drop``
#: joins the CACHE_SIGNAL family; ``task_status``/``structured_output``
#: attachments get their own ``EventKind``s instead of falling into the
#: generic ATTACHMENT catch-all; ``cost-state`` lines are read for their
#: own ``totalCostUSD``/``hasUnknownModelCost`` (``TranscriptMeta.
#: cc_cost_usd``/``cc_cost_has_unknown_model``) instead of falling
#: through to UNKNOWN; a tool_result's or human prompt's own image/
#: document content blocks are sized by the documented image-token rule
#: instead of silently counting as 0 chars; and a line type no detection
#: rule recognises at all is now counted separately
#: (``TranscriptResult.parser_notes["unknown_line_types"]``) from one
#: this parser knows about and deliberately ignores. None of this is
#: recoverable from an older digest, so every transcript is re-parsed
#: once to pick it up.
#:
#: Bumped to 20 by the docs-and-privacy sweep: ``Diagnostics.
#: ignored_line_types`` now keys on the sanitised line type (or
#: ``"other"``), like ``unknown_line_types`` already did, instead of the
#: raw ``type`` straight off the wire. A cached pre-20 digest still holds
#: the raw keys, so every transcript is re-parsed once to drop them.
#:
#: Bumped to 21: ``capture_tags.filter_tag`` now drops tag keys only the
#: other scope is asked for, and a subagent's ``[cg: ...]`` no longer
#: counts as a tag (it could set a whole prompt cycle's task or level);
#: a subagent's ``out=`` is kept when a large-output note asked for it.
#: A cached pre-21 digest still holds the unfiltered tags.
#:
#: Bumped to 22: hook events now carry the hook's label (its script's file
#: name), why a failing hook failed and whether its script path is
#: relative; turns carry the context your hooks added and the calls they
#: blocked (and any unchanged re-send). None of this is in a pre-22
#: digest.
#:
#: Bumped to 23: a hook event also says whether its command uses a
#: Windows ``%VAR%`` variable, and a quoted script path with a tab in it
#: is no longer read as relative. A pre-23 digest has neither.
#:
#: Bumped to 24: discovery.py gives an agent under a workflow run's folder
#: ``TranscriptMeta.kind == "workflow-agent"``; it was ``"subagent"``, so
#: every table split by kind folded workflow agents into subagents. A
#: pre-24 digest (the parse cache's and the service store's alike) still
#: holds the old kind.
#:
#: Bumped to 25: a coaching note (``cg-coach v``, the capture hook's live
#: hints) is its own ``coaching_note`` event, and counts to
#: ``Turn.cap_note_chars`` but not to ``cap_injections``; a capture note
#: sharing an attachment with one keeps the coaching part apart
#: (``detail["coach"]``/``["coach_chars"]``). Notes on a message you send
#: (``UserPromptSubmit``) keep that hook name. A pre-25 digest counted
#: neither.
#:
#: Bumped to 26: a top-level transcript skips the lines of another
#: session whose own file sits beside it (``Diagnostics.copied_lines``),
#: so a session ``/clear`` copied into an earlier one's file is priced
#: once. A pre-26 digest priced it twice. Each turn also keeps how many
#: tools tool search listed by name only, by MCP server
#: (``Turn.deferred_tools_by_server``, ``deferred_list_chars``), and each
#: transcript the size of every definition it loaded
#: (``TranscriptResult.tool_definition_chars``); a pre-26 digest has none.
#:
#: Bumped to 27: each compaction adds an estimated turn for the request
#: that wrote its summary (``Turn.estimated == "compaction"``), which
#: Claude Code bills but never logs. A pre-27 digest left it out of spend.
#:
#: Bumped to 28: each turn records what the message before it asked for
#: (``Turn.prompt_steps``/``prompt_plan_mode``/``human_vague``/
#: ``human_ack``/``human_repeat``) and whether its reply ended on a
#: question or showed a ClaudeGlass tip (``reply_asked``/``coach_tip``).
#: A pre-28 digest has none of them.
#:
#: Bumped to 29: a message whose reply was an API error, an overload or a
#: usage limit isn't an answered attempt, so sending it again isn't
#: ``human_repeat``. A pre-29 digest counted those resends as repeats.
#:
#: Bumped to 30: a ``cost-state`` line with a zero total and no model in
#: ``modelUsage`` is a blank record, not Claude Code's cost, so it no
#: longer sets ``TranscriptMeta.cc_cost_usd``, and its ``startTime`` is
#: kept (``cc_cost_since``). A pre-30 digest compared those sessions'
#: local pricing against $0. A message that opens with a question word
#: is no longer ``human_vague``.
#:
#: Bumped to 31: an estimated compaction call's output is twice the
#: summary Claude Code keeps, capped at ``postTokens`` (a
#: ``COMPACT_SUMMARY`` event now carries ``size_chars``). A pre-31 digest
#: priced every compaction's output at ``postTokens``.
#:
#: Bumped to 32: a tool hook's failed run keeps the tool it ran for
#: (``detail["tool"]``: a built-in tool's name, else ``mcp``), so the
#: hooks section can tell a hook that has stopped failing from one that
#: hasn't run since.
#:
#: Bumped to 33: a blocked tool call records who blocked it -- a known
#: token saver's redirect (``Turn.saver_redirects``), a Claude Code guard
#: or an unnamed hook (``Turn.guard_blocks``) -- and an auto mode
#: classifier that gave no verdict is ``denied``, not ``misfire``. A
#: pre-33 digest counted a saver's redirect as a plain block and a
#: classifier outage as a tool call that couldn't run.
#:
#: Bumped to 34: a tool-denial event whose denial was a known token
#: saver's redirect has subkind ``known_savers.REDIRECT_DENIAL_KIND``, not
#: Claude Code's own ``permission-rule``, so it no longer counts as a
#: request you turned down.
#:
#: Bumped to 35: each MCP server's share of the deferred name list, its
#: instructions' length, its tools' names, the tools sent in full and its
#: connection problems (model.py's MCP-servers addition), and a surfaced
#: tool no longer counts as kept out by tool search. A pre-35 digest has
#: none of these, so every server would look free.
#:
#: Bumped to 36: each agent's role word (a canonical word from
#: agent_roles.py, never the phase, label or description it came from),
#: whether its meta records a model at all, and the shell writes a turn
#: made outside the temp dir (model.py's Agent-roles addition). A pre-36
#: digest has none of these, so no agent could be told apart. It also
#: tests an edit tool's target against the temp dir the way a shell
#: write target is (a forward-slash or Git Bash path was a real edit
#: before), so a pre-36 digest counts those scratch writes as real
#: edits.
#:
#: Bumped to 37: how each message you typed reads -- a tweak, a repeat of
#: what you said, a bare go-ahead, a status check (``Turn.human_adjust``,
#: ``human_remind``, ``human_go``, ``human_status``) -- and the messages
#: you typed while Claude was working (``Turn.queued_prompts``,
#: ``queued_chars``, ``queued_steps`` and the flags beside them), which
#: no counter saw before. A queued message that is a copy of one also
#: written as a user line is dropped. An image message is no longer a
#: vague fix. Lines you didn't type are one list now, with the desktop
#: app's usage-limit and app-quit notes, another session's message and a
#: ``turnOrigin`` that rules a line out. An ``output_style`` attachment is
#: a reminder unless the style changed, and a ``permission-mode`` or
#: system ``informational`` line is ignored. A pre-37 digest has none of
#: these, counts every ``output_style`` as a cache change, and counts the
#: app's quit note as something you typed.
#:
#: Also in 37, from how each tool call that didn't run was answered
#: (model.py's Plan-feedback addition). Every denial event carries a
#: bucket word in ``detail["bucket"]``: a plan you sent back, a question
#: you declined, a hook's block, an auto mode block (or its being
#: unavailable), a dialog you closed, or a call you or a deny rule turned
#: down. Only that last bucket counts as a denial by habits, waste,
#: quality and prompting. An ``INTERRUPT`` has a subkind
#: (``tool_refusal`` or ``shutdown``) and, for a refusal, the bucket of
#: the denial it follows. A plan you sent back with feedback is a
#: ``PLAN_FEEDBACK`` event holding the feedback's length and one word for
#: how it reads (never its text), and ``ExitPlanMode`` answers no longer
#: add to ``Turn.tool_error_count``. ``PlanStats`` gains ``outcome``
#: ``approved_by_message`` (a go-ahead you typed, or leaving plan mode,
#: before the next plan), ``rejected`` and the feedback's length and
#: class; ``Turn`` gains ``ask_rounds`` and ``preceding_denials``. A
#: pre-37 digest has none of these, so it counts a plan or question you
#: answered as a denial and a stop, and a plan approved by typing as
#: never approved.
#:
#: Also in 37, from what Claude's replies and tool calls said (model.py's
#: Assistant-and-tool-signals addition), each kept as a yes/no, a count or
#: a size, never the words. ``Turn.reply_asked`` now means the reply ends
#: on a question to you: code, URLs, a ClaudeGlass tip and the tag are cut,
#: and the question mark must close one of the last two sentences or a
#: list item that ends it, not sit anywhere in the last 300 characters.
#: ``admit_candidate`` marks a reply that owns a mistake, with
#: ``admit_caught`` saying whether you had pushed back first (``user``) or
#: Claude noticed (``self``), and ``tip_disowned`` marks a reply that calls
#: a ClaudeGlass tip a misfire. ``read_target_chars`` gives the size of
#: each Read result beside ``read_target_hashes``. Reads made through
#: Bash or PowerShell (``grep``, ``sed -n``, ``cat``, ``git log`` and so
#: on) are counted in ``shell_read_count`` with their results' size in
#: ``shell_read_chars``. ``tests_run`` says whether the reply ran the
#: tests, ``targeted`` or ``full``, read from the whole command (an
#: interpreter path, an env or ``timeout`` prefix, a quoted path or
#: PowerShell no longer hides one) by the one matcher the parser, the
#: classifier and the capture hook share (``testrun.py``). A pre-37 digest
#: has none of these, so it reads a question mark anywhere in the last 300
#: characters as a question and finds a test run only by its command's
#: first words.
#:
#: And in 37, the join from a workflow's agents to the message that started
#: them. A ``Workflow`` call's result names the run (``runId``, the run's
#: directory name) and its task (``taskId``); ``Turn.workflow_runs`` keeps
#: the two ids under the call's tool_use id, nothing else of the result.
#: The agents of that run carry the same ``runId`` in their metadata, so
#: ``capture.prompt_cycles`` and ``habits`` now put each in the cycle of the
#: reply that launched (or resumed) its run: overlap, the agent list, a
#: cycle's cost and ``redo_cost`` count them. A resumed run keeps its
#: ``runId``, so its agents are split between the calls by time. A pre-37
#: digest has no ``workflow_runs``, so its workflow agents join the cycle of
#: the reply before the run's ``started`` time, or none. Also, a tag written
#: in reply to a background agent's (or workflow's) report counts for the
#: cycle whose call launched it, not the one open when the report arrived.
#:
#: And in 37, what counts as a vague correction or a repeated request
#: (``Turn.human_vague``, ``human_repeat``). A vague correction needs a
#: correction or bad-outcome phrase ("still failing", "that didn't work"):
#: a bare "fix this", anything ending in a question mark, a go-ahead and a
#: thank-you are no longer one. A poll ("how is it going"), a go-ahead and
#: an acknowledgement are never a repeat. A pre-37 digest from before
#: this change counts them.
#:
#: Also in 37: ``Turn.human_question``, ``config_edit_count`` and
#: ``agent_edit_files`` for the small-requests check, and
#: ``Turn.human_change`` (the message asked for a change: a change verb
#: opens one of its sentences, and it is no go-ahead, question, report or
#: explain request). The window between small requests is timed from your
#: own messages, a turn is credited only with the edits of the reply its
#: message started (a subagent's, with the turn that launched it; a reply
#: that began with a line you didn't type, ``Turn.preceding_not_typed``,
#: is not the message's), a plan is also a message of 2,000 characters or
#: more or one with five listed items, and a pasted log or code, or a merge
#: or release request (a verb that opens a sentence), has no steps. A
#: go-ahead also covers a merge, push, release, commit or run. A resume
#: note is a ``META`` event of subkind ``resume``, the other lines you
#: didn't type ``not_typed``.
#:
#: Bumped to 38: the tag's ``why`` and ``admit`` ride on the ``shift`` switch
#: (``found`` and ``fit`` are no longer asked for), and the transcript
#: settles what the words claim: ``Turn.edit_call_count``,
#: ``edit_doc_count`` and ``shell_change_count`` say what a reply changed
#: (edits to your work, those to documentation, and commands that move or
#: remove files), and ``capture.Cycle.settled`` is a cycle's tag with
#: ``capture_tags.settle`` applied, as the capture hook grounds Haiku's
#: words. A cycle with several tags keeps the highest ``level`` and
#: ``size`` among them.
#:
#: Bumped to 39: ``/cg-feedback`` asks new questions (``capture_catalogue.
#: FEEDBACK_QUESTIONS``) and ``model.Feedback`` gains ``why``, ``missed_in``,
#: ``plan``, ``tip``, ``tip_hint``, ``from_text``, ``other`` and
#: ``why_older``. A word Claude picked from a note typed under "Other"
#: counts only when the AskUserQuestion result shows a non-label answer
#: for that key, and a ticked answer always wins over the tag
#: (``capture_tags.settle_feedback``). An older run's ``slow`` gives
#: ``why``, and a run with no work since the previous one replaces that
#: run's answers (``capture.feedback_spans``). Also in 39, ``Turn.
#: plan_check`` holds your answer to the plan check (``model.PlanCheck``:
#: the id of the plan's ``ExitPlanMode`` call and a word of
#: ``capture_catalogue.PLAN_CHECK_WORDS``), and ``Turn.coach_reminder``
#: says a reply carries the /cg-feedback reminder line a hook note asked
#: for, so ``capture.usage`` prices it.
#: The facts line a /cg-feedback run starts with (``capture_catalogue.
#: FEEDBACK_FACTS_MARKER``) is a ``coaching_note`` event of kind
#: ``feedback_facts``, ClaudeGlass's own hook context, and the plan check's
#: question is no clarifying round (``Turn.ask_rounds``).
#:
#: Bumped to 40: a usage-limit line's reset time (``LIMIT_HIT``'s ``reset_ts``)
#: is read from its "resets 3pm (Europe/London)" text, as it was meant to
#: be, when the line has no ``quotaLimits.resetsAt``. A zone that can't be
#: resolved, which is every named zone on a Windows install with no
#: ``tzdata``, now gives the machine's own zone (``discovery.from_local``)
#: instead of no reset at all, and the weekly form's date ("resets Oct 3,
#: 9am") sets the reset's day. A usage-limit pause ends at the reset when
#: you came back later (``limits.limit_pause_intervals``). A pre-40 digest
#: has no reset for those lines, so its pauses run to your return.
#:
#: Bumped to 41: a prompt snapshot's detail also records each built-in tool's
#: definition size by name and each MCP server's total
#: (``tool_chars``, ``server_chars``). The startup breakdown takes the
#: first snapshot that lists tools, which a subagent's transcript writes
#: after its first call, and counts the agent roster and MCP instructions
#: that arrive before its second call as startup too. A pre-41 digest
#: has no per-tool sizes, and its subagent startup shows tool
#: definitions as 0.
#:
#: Bumped to 42: a turn also records how each agent call ran
#: (``agent_launches``: tool_use id to ``"background"`` or ``"foreground"``,
#: from the call's ``run_in_background`` or an async launch result). A
#: pre-42 digest has none, and its agent runs count as foreground in the
#: cost-per-spawn split.
#:
#: Bumped to 43: the "short" flag on a brief also catches more ways of asking
#: for a short report ("up to about 1,000 characters", "<=150 words", "100
#: words or fewer", "a 50-word summary", "be concise", "keep it short").
#: A length rule for each sentence or each item ("sentences of 25 words or
#: fewer", "50 lines per function") is a style rule and isn't flagged.
#: A pre-43 digest flags only the narrower phrasings, so its share of
#: briefs that ask for a short report is lower. A ``report_reread`` coaching
#: note keeps its own hint, as the parser's list of hint words is the
#: capture catalogue's (``events._KNOWN_HINTS``); a pre-43 digest has such a
#: note as ``other``. Also in 43, a plan records the time you approved it
#: (``PlanStats.approved_ts``) and a message that opens with the plan itself,
#: the wording Claude Code writes when you approve and clear the context, is
#: flagged (``Turn.human_plan_handoff``). A pre-43 digest has neither, so
#: its approvals can't be told from builds that started fresh.
#:
#: Bumped to 44: a test runner named inside a quoted string (a commit
#: message's ``"fix parser; pytest green"``, an ``echo``) no longer counts
#: as a test run. The operators inside quotes are blanked before a shell
#: line is cut into commands (``testrun``,
#: ``capture_catalogue.TEST_QUOTED_PATTERN``), so ``Turn.tests_run``
#: changes for such lines. A string handed to a shell's ``-c``
#: (``sh -c "cd x && pytest"``) is still commands and still counts. A critique or a
#: question typed into a plan's dialog now counts as pushing back
#: (``last_human_challenge``), so an admission in the reply after it is
#: ``admit_caught == "user"``. A pre-44 digest has such commands as test
#: runs and such admissions as ``self``.
#:
#: Bumped to 45: the accounting audit. A reply Claude Code logged only
#: mid-stream (no stop reason on any line, no ``output_tokens_details``)
#: records ``Turn.output_partial`` and, when a priced reply follows,
#: ``Turn.output_tokens_est``, which output is priced at; a compaction
#: boundary marked ``precomputed`` is dated at the reply before it
#: (``Turn.compaction_precomputed``) and a cold compaction prefix is plain
#: input, not a cache write; a boundary before any reply in its file is
#: ``detail["inherited"]``; a reply written with zeroed usage (the
#: preserved copy after a compaction) is no priced turn; lines copied into
#: a fork in another project folder, and agent transcripts copied into a
#: fork, are skipped; the first ``api-request-shape`` line sets the tool
#: sizes of the first prompt snapshot that lists tools; the request-log
#: line types are ignored instead of ``UNKNOWN``; the API's own
#: ``cache_miss_reason`` is kept (``Turn.cache_miss_reason``); a
#: model-refusal fallback takes its cache split from the answering
#: iteration; a ``cost-state`` line's ``startTime`` is kept as
#: ``TranscriptMeta.cc_cost_process_start``; an ``async_hook_response``
#: attachment is a ``HOOK_OUTPUT`` with its exit code; each MCP tool sent
#: in full keeps its size (``TranscriptResult.upfront_tool_chars``), from an
#: ``api-request-shape`` line when one lists it (those names are
#: ``TranscriptResult.upfront_request_tools``) and else from the
#: ``prompt_snapshot``, which runs about 1.6 times larger, and
#: ``upfront_definition_chars_by_server`` follows the request sizes; the summary after an inherited
#: boundary is ``detail["inherited"]`` too, and neither is among the first
#: reply's ``preceding_event_kinds``. A pre-45 digest has
#: none of these, so those replies are priced on their partial output
#: counts and a cold compaction as a cache write, and its copies, UNKNOWN
#: request-log events and zeroed copies are still in it.
#:
#: Bumped to 46: a read after ``||`` is the fallback for the read before it,
#: so ``cat a 2>/dev/null || cat b`` is one ``Turn.shell_read_count``, not
#: two. A pre-46 digest counts it twice.
#: Bumped to 47: ``Turn.shell_code_write_count`` and
#: ``Turn.edit_code_count``, the shell writes and edit-tool calls aimed at
#: code (not documents, reports, ledgers or scratch files), which
#: ``agent-decide-apply`` counts instead of every write. A pre-47 digest has
#: none (``None``: not measured). A transcript still on disk is re-read; one
#: Claude Code deleted keeps its old digest, and that run is left out of
#: ``agent-decide-apply``.
#: Bumped to 48: ``Turn.coach_tips``, the hints whose own tip words the
#: reply holds. A pre-48 digest has none; a transcript still on disk is
#: re-read, and one Claude Code deleted keeps its old digest.
#: Bumped to 49: ``Turn.coach_disowned``, a reply that calls a ClaudeGlass
#: note a misfire with no tip in it (the mute of ``quiet_output``). A
#: pre-49 digest has none; a transcript still on disk is re-read, and one
#: Claude Code deleted keeps its old digest.
#: Bumped to 50: a reply keeps the tips of every text block and plan it
#: wrote (``Turn.coach_tips``), not only the last one's; a log, ``.csv``,
#: ``.tsv`` or ``.jsonl`` file is a document wherever it sits and the folders
#: that make a ``.json`` or ``.html`` file one are those below the deepest
#: folder the file shares with the transcript's first ``cwd``
#: (``Turn.shell_code_write_count``, ``Turn.edit_code_count``);
#: ``Turn.coach_tip`` is true when any text block holds the label; and
#: those two counts are ``None`` where a digest has none; a digest carries
#: the parser version that wrote it (``TranscriptResult.parser_version``,
#: ``0`` where a digest has none, ``measured.BEFORE_STAMP``). A pre-50 digest
#: has the older readings of each. A transcript still on disk is re-read; one
#: Claude Code deleted keeps its old digest. ``measured.FIELD_VERSIONS`` names
#: the fields each figure leaves out of an older digest; a bump that adds or
#: redefines one adds it there.
#: Bumped to 51: a ``||`` fallback that starts on the next line or in a
#: subshell is one shell read, and a commit or pull-request message inside
#: ``"$( ... )"`` is text and not commands, and ``git grep``,
#: ``git ls-files | xargs grep`` and ``Get-ChildItem -Recurse |
#: Select-String`` are reads (``Turn.shell_read_count``; the write targets
#: and ``changes_files`` of such a command move with the quoting); a
#: path in any system's temp folder, found by its shape and not only by the
#: reading process's own temp folder, is temp
#: (``Turn.shell_code_write_count``, ``Turn.edit_code_count``). A pre-51
#: digest has the older readings of each. ``Turn.edit_kind`` and
#: ``Turn.shell_write_count`` (a write under a system temp folder that the
#: reading process's own temp folder did not cover) and
#: ``Turn.shell_change_count`` (a write or change that a stray quote in a
#: ``"$( ... )"`` message hid or invented) changed too and have no row in
#: ``measured.FIELD_VERSIONS``, on purpose: gating them would drop every
#: older session whose transcript is gone from the agent-model cards for a
#: difference no real data shows (0 of 37,438 real write targets moved).
#: Bumped to 52: ``Turn.background_waiting``, whether a tool result before
#: the message that opened the turn had said that work went to the
#: background with no task notification for it since (the capture hook's
#: ``status_poll`` condition, kept as a flag), for the coaching moments of
#: the tuning export and the Capture page. A pre-52 digest has none; a
#: transcript still on disk is re-read, and one Claude Code deleted keeps its
#: old digest, which those figures leave out.
#: Bumped to 53: Claude Code's "Hook script appears to be missing" is read as
#: ``not-found``; a hook recorded under Claude Code's display name
#: (``command hook 2``) is labelled with its event (``SubagentStop command
#: hook 2``); ``tools-used`` and ``session-owner`` lines are ignored and no
#: longer counted as unknown. No row in ``measured.FIELD_VERSIONS``, on
#: purpose: no field was added. A session whose transcript is gone keeps the
#: cause it was read with, and its bare display name is read behind its event
#: where runs are counted (``parse.hook_run_label``), so a hook's older and
#: newer runs share a row.
#: Bumped to 54: ``api-request-route``, ``data-flow-records`` and
#: ``derived-from`` lines are ignored and no longer counted as unknown;
#: the ``PreSkillShellCommand``, ``UserPromptExpansion`` and ``Interrupt``
#: hook events keep their names instead of "other"; a usage-limit stop
#: worded "5-hour limit" (Claude Code 2.1.312 on) is a ``session_limit``
#: and one on the Fable models' weekly limit a ``weekly_limit``, where
#: each was ``other_api_error``. No row in ``measured.FIELD_VERSIONS``, on
#: purpose: no field was added. A session whose transcript is gone keeps
#: the reading it was made with.
PARSER_VERSION = 54

#: Bump when the model.py contract changes in a way that invalidates the
#: on-disk digest cache (see model.py's module docstring for the contract
#: rules: fields may be added with defaults, never renamed or removed
#: without a SCHEMA_VERSION bump).
SCHEMA_VERSION = 1

__all__ = ["__version__", "PARSER_VERSION", "SCHEMA_VERSION"]
