"""The MCP servers the Claude desktop app brings itself.

A desktop session is offered servers nobody added: computer use, the
visualiser, the built-in browser and preview, Claude in Chrome (Claude
Code's Chrome integration, which the app offers without anyone adding
it), the app's own session, window and settings servers, the scheduler,
the terminal, the connector registry and ``easel``, Claude Code's own
chart tool (2.1.330 on). They show up in the transcripts under their own
names, and what they cost every reply is real, but there is no
connector to disconnect and no config entry to delete, so
``tool_search`` shows them with that cost and never marks one for
removal.

The list is closed and written out here, not matched by pattern, so a
server of yours that happens to share a word with one of these is never
taken for a built-in. A name from this list counts as built in only when
a desktop-app transcript offered it and no config snapshot lists it as
yours: ``tool_search`` decides that, and the pages that price the base
(``cost_centres``, ``context_budget``) take its answer
(``tool_search.built_in_names``). Without it they count the name only in a
session that ran in the desktop app. ``easel`` comes with Claude Code
itself, so a terminal session is offered it too, and there this list does
not speak for it.

Nothing here imports the rest of ClaudeGlass.
"""

from __future__ import annotations

#: The built-in servers, by name as their tools carry it
#: (``parse.mcp_name``).
BUILT_IN: frozenset[str] = frozenset({
    "computer-use",
    "visualize",
    "Claude_Browser",
    "Claude_Preview",
    "claude-in-chrome",
    "terminal",
    "scheduled-tasks",
    "mcp-registry",
    # Claude Code's chart tool (2.1.330 on): charts when asked and under
    # MCP metrics results.
    "easel",
})

#: The prefix of the app's own session, window, view and settings
#: servers, each named after the part of the app it drives.
BUILT_IN_PREFIX = "ccd_"

#: Where a built-in's switch is, for the few whose switch is known. Not
#: verified that turning one off stops the server being offered.
SWITCHES: dict[str, str] = {
    "computer-use": (
        "the desktop app's settings have a computer use switch, which may stop this server being offered "
        "(not verified)"
    ),
    # code.claude.com/docs/en/chrome documents "Enabled by default" and says
    # it keeps the browser tools loaded. Not tried in the desktop app.
    "claude-in-chrome": (
        "run /chrome and turn off Enabled by default; Claude Code then loads the browser tools only when "
        "asked (not verified in the desktop app)"
    ),
    # Claude Code 2.1.330's changelog: "turn automatic charts off in /config".
    "easel": (
        "/config has a switch for automatic charts, which may not stop this server being offered "
        "(not verified)"
    ),
}


def is_built_in(server: str) -> bool:
    """Whether ``server``'s name is on the desktop app's list. The name
    alone does not make it the app's: see the module docstring."""
    return server in BUILT_IN or server.startswith(BUILT_IN_PREFIX)


def switch(server: str) -> str:
    """Where to turn ``server`` off, or "" when no switch is known."""
    return SWITCHES.get(server, "")
