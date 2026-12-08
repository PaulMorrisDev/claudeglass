# What MCP tool search saves

With tool search on (Claude Code's default on the Anthropic API), Claude
Code sends deferred tools, most of them MCP tools, by name only. When
Claude needs one, it calls `ToolSearch`, and Claude Code loads that
tool's full definition into the conversation. Without tool search, every
definition would sit at the front of every request.

The `tool_search` section (`tool_search.py`) puts a number on that, and
lists every MCP server your sessions were offered, whether Claude used
it and what keeping it cost. It appears on the dashboard under Agents &
context › Context, and in the terminal as the `tool-search` check:

```powershell
python -m claudeglass check tool-search --all-projects
```

## What the transcripts record

Claude Code writes these notes into each transcript:

- `deferred_tools_delta` lists the tools added to, or removed from, the
  deferred list (`addedNames`, `removedNames`). The list shrinks while an
  MCP server reconnects and comes back after, and is sent again in full
  after a conversation summary. `surfacedNames` are listed tools also
  sent with their full definition. `pendingMcpServers`,
  `needsAuthMcpServers` and `failedMcpServers` name the servers still
  connecting, waiting for you to sign in, or failing to connect.
- `deferred_tools_record` lists each full definition Claude Code loaded
  (`entries`: name, description, input schema).
- `mcp_instructions_delta` adds or removes an MCP server's own
  instructions to Claude (`addedNames` with `addedBlocks`,
  `removedNames`).
- `prompt_snapshot` (in the Claude Code versions that write its `tools`)
  lists the tools sent with their full definition: surfaced ones, and
  those of a server loaded up front. Its entries run about 1.6 times the
  definitions Claude Code sends.
- `api-request-shape` (Claude Code 2.1.304 on) lists the definitions of
  the request itself (name, description, input schema), with
  `defer_loading` on a tool that is not sent in full.

`parse.py` keeps, per reply, how many listed tools had no definition
loaded when the reply was requested, by MCP server
(`Turn.deferred_tools_by_server`, surfaced tools left out), the size of
the name list (`Turn.deferred_list_chars`) and each server's share of it
(`Turn.deferred_list_chars_by_server`), the length of each server's
instructions (`Turn.mcp_instruction_chars_by_server`), and the servers
whose resources Claude read (`Turn.mcp_resource_servers`, from the
`server` input of `ReadMcpResourceTool` and `ListMcpResourcesTool`).
Per transcript it keeps each loaded definition's size by tool name
(`TranscriptResult.tool_definition_chars`), each server's tool names
after `mcp__<server>__` (`mcp_tool_suffixes_by_server`, each cut to 64
characters), the size of the tools sent in full, by server
(`upfront_definition_chars_by_server`) and by tool name
(`upfront_tool_chars`), and each server's last connection problem
(`mcp_connection_status`). A tool's size is its definition in the
`api-request-shape` line where the transcript has one (the largest across
lines, measured on the keys a loaded definition is), else its entry in a
`prompt_snapshot`. A server with a tool sized from the request is its
tools' sizes added up, so its total and theirs agree. A loaded definition
is measured on the request's scale too. The tools sized from the request
are named in `upfront_request_tools`, because a window holds sessions from
before the request was logged. Across transcripts a tool takes its
largest size from the request where any transcript has one, and its
largest snapshot size only when none does.

A server's raw name ("claude.ai Claude Docs", "plugin:playwright:playwright")
is keyed the way its tools carry it (`parse.mcp_name`: every character
outside letters, digits, `_` and `-` made `_`, at most 64 characters).
It never keeps a description, a schema or instruction text, and a tool
name outside the API's tool-name alphabet is dropped.

## The model

For each reply requested with tools deferred:

- **Kept out.** Each deferred tool whose definition wasn't loaded is
  counted at the average definition size of its own MCP server, measured
  from its tools that were loaded, or sent in full at the start,
  anywhere in the window (a loaded size wins for a tool that was both).
  A server none of whose tools was measured takes the average of the
  MCP tools loaded through tool search in the window, when at least ten
  were measured. Tools sent in full don't feed it: they are a server's
  small always-load tools (terminal 270, Claude Docs 137 tokens), so they
  size only their own server. With fewer than ten loaded MCP tools it
  takes 550 tokens, the mean over 219 MCP tool definitions that Claude
  Code counted exactly (`get_context_usage`, Claude Code 2.1.309). That
  figure is already in tokens, so no calibration applies. Claude Code's
  own tools are a different kind of definition and never join the
  average. They take their own average, else the average of every tool.
  Sizes are characters
  divided by the characters per token measured on your own first calls
  for that reply's model (`calibration.py`; 4.0 until a model has ten
  first calls). A definition uses the tool-definition figure and the
  name list the text figure. The report's "Characters per token" table
  shows both. A dashboard view of one project uses the figures measured
  on every project in its window; a CLI report measures its own sessions.
- **Priced** at that reply's own rate for the front of the prompt: its
  cache read rate when it read the cache, its cache write rate when it
  wrote the cache from the start, its input rate when it cached nothing.
  Rates come from `price_turn`, so geo and long-context multipliers
  apply.
- **Taken off.** The name list sent in the definitions' place, priced
  the same way. And every reply whose only tool call was `ToolSearch`,
  in full: without tool search, Claude would have called the tool
  directly.

A definition that was loaded counts as sent either way, so it adds
nothing to the saving and nothing to the cost.

## Reading it

- **Net saving** is the headline. It is an estimate: most deferred tools
  are never loaded, so their size comes from the ones that were loaded
  or sent in full.
- **Sized from** says whether a server's size came from its own tools,
  from the MCP tools loaded in this window, from a typical MCP tool (550
  tokens), or (Claude Code's own tools with none measured) from every
  tool. A server none of whose tools was loaded or sent in full is sized
  from the loaded MCP tools, or from the typical tool when fewer than ten
  were loaded.
- When no definition was loaded or sent in full in the window, nothing
  can be sized: the token and money columns stay blank and the check
  reports "no data".

On one real set of cloud sessions (Claude Code 2.1.283, five MCP servers
with up to 154 deferred tools), tool search kept about 57,500 tokens out
of each of 588 replies. That saved $6.77 at list price, less $0.16 for
the name list and $1.03 for 16 replies that only searched: $5.58 net.

## Each MCP server

`tool_search_servers` lists every MCP server the window's transcripts or
your config snapshots name, whatever its status, uncapped. Nothing in
the classifier names a server: what a server is, and whether it was used,
comes from generic evidence only. The one exception is a short closed
list of the servers the desktop app brings itself
([`desktop_servers.py`](../src/claudeglass/desktop_servers.py)).

- **Offered** when a reply's name list, instructions or tools sent in
  full include it. Your config alone never counts, so a server that
  failed to connect can't look unused.
- **Used** when Claude called one of its tools, read one of its
  resources, ran one of its prompts (`/mcp__<server>__<prompt>`), a
  reply is attributed to it (`attributionMcpServer`), or a known token
  saver's hook pointed Claude at its tools.
- **Two names, one server.** The desktop app names a claude.ai
  connector by an ID where Claude Code on its own calls it
  `claude_ai_<name>`. An ID-named server with exactly the same tools as
  a named one is merged into it, and a use under either name counts.
- **Kind**, from positive evidence only: a claude.ai connector (by name,
  and in the desktop app by an ID matched to that name, or an ID-named
  server that only desktop-app sessions and subagent runs ever named), a
  plugin's server (`plugin_...`), a server in a config snapshot's local
  (`~/.claude.json`, per project), project (`.mcp.json`), managed or
  user list, or one of the servers the desktop app brings itself. With
  `managedMcpServers` set, a server only the merged list has may be
  your organisation's, so it counts as managed. Anything else is of
  unknown kind.
- **Built into the desktop app.** A desktop session is offered servers
  nobody added: computer use, the visualiser, the built-in browser and
  preview, Claude in Chrome, the app's own session, window and settings
  servers (`ccd_...`), the scheduler, the terminal, the connector
  registry and `easel`, Claude Code's chart tool (2.1.330 on). A name from
  that closed list counts as built in when a desktop-app session
  offered it and your config doesn't list it. It is shown with its cost
  and the status `built in`, and is never marked `remove`: there is no
  connector to disconnect and no config entry to delete. The table's
  "How to turn it off" cell is filled only where a switch is known (the
  computer use setting, `/chrome` and the automatic charts switch in
  `/config`, each marked as not verified). A terminal session is offered
  `easel` too, and there it is of unknown kind.
- **Priced** per reply at the front-of-prompt rate: its share of the
  name list by length, its instructions, and its tools sent in full.
  That is a lower bound: a reply that rebuilt the cache paid its write
  rate.

Its status is one of: `remove` (the card below), `unused` (not used in
the window, below one of the bars), `all-projects view only` (a server every
project loads, or one the desktop app names by ID, whose claude.ai
name may only show up in another project's sessions: judged only in
the all-projects view), `kind unknown`,
`managed`, `built in` (a desktop-app server, never
removed), `subagents only` (left to `spawn-unused-mcp`), `used`,
`needs sign-in`, `failed to connect`, `pending`, and `configured, not
seen`.

### The `mcp-unused-server` recommendation

One card (severity `advice`, category `workflow`) lists every server
whose status is `remove`: offered in at least 10 main sessions
(`tool_search_unused_min_sessions`), first at least 7 days
(`tool_search_unused_min_age_days`) and last at most 3 days
(`tool_search_unused_max_idle_days`) before the window's end, not used
in the window, of a kind you can turn off, and costing at least $0.50
(`tool_search_unused_min_server_usd`). The card needs $1.00 in all
(`tool_search_unused_min_total_usd`). Each server gets the fix for its
kind; servers whose fix doesn't name them (connectors, plugins) share
one sentence:

| Kind | Fix |
|---|---|
| claude.ai connector in the desktop app | switch it off under + > Connectors, or, if you added it, disconnect it at claude.ai/customize/connectors (which also removes it from claude.ai chat; a connector Anthropic provides itself, such as Claude Docs, has nothing to disconnect there) |
| claude.ai connector | `/mcp` → disable (this project only), or, if you added it, disconnect it at claude.ai |
| plugin | `/mcp` → disable (this project only), or turn off the plugin with `/plugin` |
| user | `claude mcp remove <name> --scope user` |
| local | in the named project, `claude mcp remove <name> --scope local` |
| project | `disabledMcpjsonServers` in `.claude/settings.local.json` (just you); `claude mcp remove <name> --scope project` edits the shared `.mcp.json`, so only if your team agrees |

It has no lever and no setting change; ignoring it holds until the set
of servers changes (`Recommendation.subject`). The saving starts with
your next new session, or once a conversation is summarised: removing a
server doesn't change what a running conversation already holds. The
`tool-search` check offers its fix even when no reply deferred a tool,
since a server loaded up front isn't deferred.

## What it doesn't cover

- Third-party "token saver" MCP servers (compressors, code-search
  replacements, memory servers) save tokens by changing how Claude works,
  not by keeping definitions out. Measuring them needs a comparison of
  sessions with and without them: see [`savers.md`](savers.md).
- When tool search is off (for example behind a proxy that doesn't
  forward `tool_reference` blocks), the transcripts carry no deferred
  list, so there is nothing to measure. The `env-tool-search`
  recommendation covers that case. The servers table still sizes a
  server loaded up front, where the Claude Code version writes a
  `prompt_snapshot` with its tools.
- Uses before the window don't count, so a server you used last month
  can still get the card. The card says how many days it looked back.
  That is no further than every reply was seen. A session is in the window
  when its last reply is, and one that began earlier brings its earlier
  turns. Sessions that ended in those earlier days are not read at all, so
  the count stops at the earliest last reply of a main session.
- A server's `@` resource mentions leave no mark in a transcript, so a
  server you use only that way looks unused.
- In the desktop app, a connector is recognised by an ID when it has also
  appeared under its `claude_ai_<name>`, or when only desktop-app
  sessions (and their subagents) ever named it. An ID-named server that
  a terminal session also named, or that no transcript gave an
  entrypoint for, is of unknown kind and gets no card. A connector
  recognised by its ID alone has no readable name, so its card calls it
  "Connector" and the first eight characters of the ID; the table's
  "Some of its tools" column helps tell which it is.
- Two raw names that normalise to the same key are counted as one
  server.
- "Saved by keeping them out" falls when you turn a server off: there
  is less left to keep out.
