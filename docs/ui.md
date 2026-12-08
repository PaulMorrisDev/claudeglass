# The dashboard

The dashboard is the service's web page: `static/index.html`, `app.css`
and a set of native ES modules with `app.js` as the entry point. The
same `http.server` process serves it and the JSON API in
[`docs/api.md`](api.md), on `http://localhost:8765` by default.

This document says what the dashboard is for, the rules every file under
`static/` keeps, and how each part works. The code is the final word:
where this page and the code disagree, fix this page.

## Purpose and constraints

The dashboard answers one question first: what should I change next to
spend fewer tokens? Every page after the Overview is the evidence behind
that answer. It reads your Claude Code history on this machine and never
changes Claude Code itself.

### Constraints (binding on every file under `static/`)

- **Desktop only.** The dashboard is built for a desktop browser window,
  1280px wide or more. There is no phone or tablet layout and none is
  planned, so don't add narrow-screen breakpoints or report sideways
  scrolling on a narrow screen as a bug.
- **No framework and no build step.** Plain DOM APIs
  (`document.createElement`, `fetch`, `addEventListener`), no bundler or
  transpiler. `static/` is served as it is in the repo.
- **Native ES modules.** `index.html` loads the classic `theme-boot.js`
  in `<head>`, then `<script type="module" src="/static/app.js">`.
  Imports are static only (the scan rejects `import()`) and never form a
  cycle: a module opens another view through `core.js`'s `goTo`, which
  `app.js` wires to its router. `.js` is sent as `text/javascript`, as a
  module needs under `nosniff`.
- **A strict Content Security Policy.** Every response carries
  `default-src 'self'; img-src 'self' data:; style-src 'self'
  'unsafe-inline'; script-src 'self'`. So there are no inline script
  bodies and no code built from strings.
- **No external reference.** No off-origin `<script src>` or
  `<link href>`, no `@import`, and no bare `http://` or `https://`
  literal in a first-party file. `url(...)` names only a vendored font
  or an in-page `#` fill. The CLI's HTML report keeps the same rule
  (`render/html.py`).
- **Vendored, pinned third-party files.** `static/vendor/` holds
  `d3-7.9.0.min.js`; `static/fonts/` holds `InterVariable-4.1.woff2` and
  JetBrains Mono 2.304 Regular and Medium, each with its licence.
  `static/THIRD_PARTY.sha256` pins them all, and each name carries its
  release, so a new release is a new address. They are sent with
  `Cache-Control: public, max-age=31536000, immutable`; every other
  response is `no-store`. `.gitattributes` keeps git from rewriting their
  bytes, and the wheel ships them. Nothing is fetched at runtime.
- **One door to d3.** Chart code reaches d3 only through `d3.js`
  (`import d3 from "./d3.js"`), a small shim over the vendored file.
  Nothing calls d3's CSV or TSV parsers: they build code with
  `new Function`, which `script-src 'self'` refuses.
- **No Apply button.** Every fix is a prompt to paste into Claude Code or
  an `apply ... --dry-run` command to run yourself, each with a Copy
  button. `button()` refuses a label that starts with "Apply". The
  dashboard writes only this tool's own things: profile files, session
  tags and ratings in its store, and the `[capture]` table in its
  `config.toml` (Setup › Capture).
- **Amounts follow the billing mode.** Dollars on the API. On Pro, Max or Ultra,
  a share of the weekly usage limit when the service can work one out,
  else the list-price equivalent. See "One number format" and
  [`docs/writing-help.md`](writing-help.md), "Amounts".
- **Commands in this install's form.** The short `claudeglass`
  runs only when pip's Scripts folder is on `PATH`. The service writes
  the form that runs its own install into `index.html`'s
  `<meta name="cg-command">` and into the commands in every API
  response (`invocation.py`, [`docs/api.md`](api.md#envelope)). A command
  the page writes itself goes through `core.js`'s `cli("capture off")`;
  fixed text that names one (the glossary) through `withCli`.
- **Privacy.** The service binds to localhost and has no login, so the
  page stores no token and sets no cookie. File text (CLAUDE.md sections,
  skill descriptions) is fetched when a drawer asks and never stored. No
  page shows a transcript path.

### Browser storage

`localStorage` holds per-viewer choices only, never data the server
owns. The helpers in `core.js` catch every error, so a private window or
blocked storage still works.

| Key | Holds |
|---|---|
| `tls:view` | the last view shown, opened when the address names none |
| `tls:window` | the chosen window |
| `tls:theme` | `light` or `dark`; missing means follow the system |
| `tls:sidebar` | `rail` or `full` |
| `tls:sort:<table>` | a table's sort |
| `tls:cols:<table>` | the columns chosen for a wide table |
| `tls:captureNotesHidden` | when the capture banner's notes were dismissed, and which |
| `tls:captureUnratedHidden` | when the banner's list of pieces to rate was dismissed, and which pieces it held |

Two older keys are read once: `tls:activeTab` (the old tab bar's last
tab, removed after) and `tls:overviewWindow` when `tls:window` is unset.
The picked project is never stored. It lives in the address only
(`?project=`), so a filter never quietly narrows the next visit.

## The design system

`app.css` opens with every colour, type size, space, radius, shadow,
layer and motion value as a custom property on `:root`. Nothing below
the token blocks uses a raw colour.

### Colour

Light values are on `:root`. Dark values are declared twice with the
same content: under `@media (prefers-color-scheme: dark)` guarded by
`:root:not([data-theme="light"])`, and under `:root[data-theme="dark"]`.
`color-scheme: light dark` lets form controls and scrollbars follow.

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--surface-canvas` | `#fbfbfc` | `#121316` | the page behind everything |
| `--surface-sidebar` | `#f3f4f6` | `#0e0f12` | the sidebar |
| `--surface-panel` | `#ffffff` | `#18191d` | panels, tiles, the grid |
| `--surface-raised` | `#ffffff` | `#1f2025` | menus, popovers, tooltips, toasts, the drawer, search |
| `--surface-sunken` | `#f3f4f6` | `#0c0d10` | code, command blocks and other wells |
| `--surface-hover` | `#f1f2f5` | `#202127` | a row or item under the pointer |
| `--border-subtle` / `--border` | `#e8e9ed` / `#dcdee3` | `#23252b` / `#2e3037` | hairlines and panel edges |
| `--border-control` | `#858b97` | `#6a707c` | inputs and checkboxes (3:1) |
| `--ink-1` / `-2` / `-3` | `#16181d` / `#4a4f5a` / `#626875` | `#ecedf0` / `#b3b7c1` / `#8d929e` | text, strongest to quietest |
| `--accent` / `--accent-ink` | `#5e6ad2` / `#4b53c4` | `#7c86ee` / `#9aa2f6` | the one accent, and links |
| `--accent-soft` / `--on-accent` | `#eef0fc` / `#ffffff` | `#23264a` / `#0e0f12` | the selected item; text on the accent |
| `--focus` | `#5e6ad2` | `#7c86ee` | the focus ring |
| `--good`, `--warn`, `--serious`, `--critical` | `#16734a`, `#8a5a00`, `#b4461c`, `#b42323` | `#4cc38a`, `#e6b04a`, `#f08a5d`, `#f07070` | status, always with an icon and a word |
| `--*-soft` | pale tints | dark tints | status backgrounds for callouts and chips |
| `--chart-1` to `--chart-8` | `#2a78d6` ... `#e34948` | `#3987e5` ... `#e66767` | chart series, fixed per entity |
| `--chart-other` | `#8d929e` | `#6a707c` | anything without its own slot |
| `--seq-100` to `--seq-700` | pale to deep blue | deep to pale blue | a heat grid's tint |
| `--div-neg`, `--div-mid`, `--div-pos` | red, grey, blue | the same, darker | the diverging chart |
| `--grid-line`, `--axis-line` | `#eceef1`, `#c9ccd3` | `#26282e`, `#3a3d45` | chart gridlines and axes |
| `--backdrop` | ink at 32% | black at 50% | behind the drawer and search |

Every text and surface pair reaches 4.5:1 in both themes, and every
focus ring and control outline 3:1 (`tests/test_ui_tokens.py`).

### Themes

`theme-boot.js`, a classic script in `<head>`, reads `tls:theme` before
the first paint and sets `data-theme` on `<html>` to `light`, `dark` or
`system`. So a chosen theme never flashes the other one first. The
header's toggle cycles system, light, dark; picking system removes the
key. Search has the same three as commands. The CLI's HTML report keeps
its own palette (`render/html.py`'s `_STYLE`).

### Type

Inter is the sans face and JetBrains Mono the mono face, both vendored.
Each has a local fallback with metric overrides ("Inter Fallback" is
Arial at 107.12%), so the swap on load doesn't move the layout. Body
text is 14px on 1.55, with Inter's `cv11` and `ss01` and optical sizing.
Table numbers use `tnum` and `zero`, so digits line up. Titles use
`text-wrap: balance` and prose `pretty`. Prose runs the width of its
panel (`--measure` is `none`): a 72-character cap left wide empty space
beside text on a desktop screen and broke sentences early. Weights are
400, 500 and 600 only.

| Token | Size | Where |
|---|---|---|
| `--text-xs` | 11px | chart axis text, the Actions count, search's group labels |
| `--text-sm` | 12px | chips, table headers, notes, legends, tooltips, the status line |
| `--text-md` | 13px | tables, menus, popovers, toasts, the sidebar's pages, `h4` |
| `--text-base` | 14px | body text, `h3` |
| `--text-lg` | 16px | `h2` |
| `--text-xl` | 18px | the Overview's summary sentence |
| `--text-2xl` | 20px | the page title (`h1`, -0.011em tracking) |
| `--text-3xl` | 28px | a tile's value |

### Space, radius, elevation and layers

- **Space:** `--space-1` to `--space-12` are 2, 4, 6, 8, 12, 16, 20, 24,
  32, 40, 48 and 64px. Sections sit 40px apart with a hairline between.
- **Radius:** `--radius-xs` 4px, `-sm` 6px, `-md` 8px, `-lg` 12px,
  `-full` 999px.
- **Elevation:** `--elev-1` (a 1px hint on panels), `--elev-2` (menus,
  popovers, toasts and tooltips) and `--elev-3` (the drawer and search).
  In dark mode the shadows are black at 20%, 28% and 40%, and the
  lighter surfaces carry the depth.
- **Layers,** lowest first: `--z-sticky` 10 (a tall grid's header),
  `--z-sidebar` 20, `--z-topbar` 30 (the page header), `--z-popover` 40
  (menus and popovers), `--z-backdrop` 50, `--z-drawer` 60, `--z-palette`
  70 (search), `--z-toast` 80, `--z-tooltip` 90.

### Focus

One global rule draws the ring:
`:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px }`.
Table cells and rows use a -2px offset, so the ring stays inside the
grid's box. Nothing removes it.

### Motion tokens

Durations: `--dur-instant` 80ms (a press), `--dur-fast` 140ms (menus,
popovers, tooltips), `--dur-base` 200ms (toasts), `--dur-drawer` 240ms,
`--dur-page` 220ms and `--dur-page-out` 120ms (a view in and out),
`--dur-chart` 600ms and `--dur-count` 700ms. Easings: `--ease-out`
`cubic-bezier(0.16, 1, 0.3, 1)` for arriving, `--ease-in`
`cubic-bezier(0.7, 0, 0.84, 0)` for leaving, `--ease-inout`
`cubic-bezier(0.65, 0, 0.35, 1)` for moves. See "Motion".

### Icons

`icons.js` draws every icon as inline SVG on a 16px grid in
`currentColor` (`icon(name, opts)`). The scans ban emoji, arrow and
check-mark characters, so those glyphs are icons too. Status is always
an icon and a word, and each icon keeps one meaning: the octagon
(`critical`) means act on this ("Do this", a check's "Worth a look"),
the triangle (`warning`) worth considering, the circled check
(`success`) nothing to do, and the circled i (`info`) for your
information. A recommendation's severity chip sits inside its heading,
so a screen reader moving by headings hears it before the title.

### One number format

`format.js` owns every rule, so a value reads the same on every page.

| Kind | Rule | Example |
|---|---|---|
| Money | 2 decimals under 10, 1 under 100, none above; "<$0.01" for a tiny positive amount | "$12.34", "$56.7", "$1,962" |
| Share | 1 decimal; of the weekly limit, from 200% up as weeks of it | "12.4%", "about 2.5 weeks' worth of your usage limit" |
| Whole number | no decimals, even in a float column that holds only whole numbers | "24", "3" |
| Tokens | 3 significant figures, compacted, full count in the tooltip | "1.24M" |
| Duration | hours and minutes | "2h 14m" |
| Time | one absolute form (`shortTs`), or relative where freshness matters (`relativeTime`, absolute on hover) | "2026-09-23 10:44 UTC", "5 min ago" |
| Signed change | `signedPercent`, with a true minus sign (U+2212) as wide as the plus | "+12%", "−3%" |

Every amount outside a grid goes through `money`, `moneyText`,
`moneyNode` or `moneyParts`, the mirror of `units.Units.money`. A tile
puts the unit on its own line under the number ("248.7%" over "of your
weekly usage limit"). A table cell that quotes an amount uses the short
form, `units.Units.money_cell` ("222.4% ($202.33)"), always a share so a
column's rows compare. A money chart steps its ticks in the unit its
axis is written in (`moneyTicks`): 5%, 10%, 15% of the weekly limit, not
the 5.5%, 11%, 16% that round dollars come to. A grid's
money column stays a plain, sortable number with its unit once in the
header (`moneyUnit`: "$", or "list-price $" on a plan). The service
writes amounts the CLI's way ("1,962.05 USD"); `fetchJson` runs every
response through `readableAmounts`, so it reads "$1,962.05", and a unit
in a label reads "($)". Another currency reads the same both ways
("12.34 EUR"). No page writes "USD" itself.

### Readable names

A project slug (`C--Dev-claudeglass`) reads as its folder
(`projectName`: "claudeglass"). It drops the drive, a Windows home
folder and the one parent your projects share, and a worktree reads
after its project ("claudeglass / ui-redesign"). The full slug
stays in the tooltip. A slug can't tell a hyphen from a path separator,
so the name is a best guess. Model ids read as names wherever they
show: `modelName` for one id, and `modelNames` for any text (a grid
cell, a table's value, a changes table), with the id in the tooltip.
`claude-sonnet-5[1m]` reads "Sonnet 5 (1M context)". A long name
ends in an ellipsis rather than wrapping in a grid cell.

## Navigation

### Pages and segments

The sidebar opens with the three pages that answer what people come
with (Overview, Your changes, Actions), then, under a **Details**
heading (a rule in the rail), the five pages with the evidence behind
them (`group: "details"`), then two at its foot. A page with more than
one part shows them as segments: a segmented control beside the page
title. Each page, or page and segment, is a *view* with its own
address. `PAGES` in `links.js` is the one list; the sidebar, the router,
search and the README's page table all follow it.

| Page | Segments | Window |
|---|---|---|
| Overview | none | follows |
| Your changes | none | follows |
| Actions | Recommendations, Checks | follows |
| Spend | Usage, Savings, Sessions | follows |
| Cache | Rebuilds, Lifetime (TTL) | follows |
| Agents & context | Subagents, Quality, Context, Hooks | follows |
| Work habits | none | follows |
| Setup | Settings, Profiles, Capture | follows, except Capture |
| Data quality (foot) | none | follows |
| Glossary (foot) | Terms, How costs work | follows, except Terms |

That makes twenty views. In text a place is written "Page › Segment"
with U+203A (`viewLabel`), such as "Spend › Sessions".

### The sidebar

216px wide, 232px from 1440px. It holds the brand, the main pages with
an icon each, and on Actions a count of "Do this" recommendations for
the window and project, counted as Actions lists them. The foot holds Data quality, the Glossary and
the status line. A toggle narrows it to a 56px rail of icons
(`tls:sidebar`), where each page's name is a tooltip on hover and on
focus. Below 1024px it is always the rail and the toggle hides. A "Skip
to the page" link before the sidebar moves focus to the page title
(`#page-title`, the one `h1`).

**The status line** gives the service's state in words beside a dot: Up
to date, Scanning your history, Checking for new sessions (a later scan
running while the figures are up to date), Last scan failed, Not
updating, Restart needed (its code changed on disk), or Can't reach the
service. While a scan runs, a line under it says how far it has got
(`scanProgressText`, from `/api/health`'s `scan`): "Found 1,204
transcript files so far", "Read 12 of 40 changed files" or "Stored 30
of 40 sessions". Under that: "Last scan", when the last scan finished;
"Figures updated", the time of the oldest figures drawn
(`X-Figures-As-Of`), both as "5 min ago" with the time on hover
(`timeNode`), moved on at each health poll; the capture level as a link
to Setup › Capture ("Capture: off" when off); and "claudeglass
<version>. Your data stays on this machine." It is a group named
"Service status", not a live region: the health banner says what
changes.

### The page header

The header stays pinned while the view scrolls, with a hairline once
content passes under it (`.is-stuck`, from an `IntersectionObserver` on
a sentinel). Left to right: the page title and its segments; **Search**
with its shortcut "Ctrl K" (added by `palette.js`); the project picker;
the window picker; the theme toggle.

Both pickers are one component, `menuControl` in `app.js`: a menu button
with radio rows. Up, Down, Home and End move through it, and a row's
first letter jumps to it. Esc closes it and gives focus back; Tab or a
click outside closes it.

### Addresses

```
#/<page>[/<segment>][?w=<window>&project=<slug>&id=&item=&t=&row=&term=&card=&day=&split=]
```

`formatHash` writes `w` first, then `project` (left out for all
projects), then the rest in alphabetical order. `parseHash` accepts ids
of lower-case words joined by hyphens.

| Parameter | Means |
|---|---|
| `w` | the window: `1h`, `today`, `24h`, `7`, `30`, `90`, `all` or `change` |
| `project` | the one project shown; absent for all projects |
| `id` | the inbox item picked: a recommendation's `key` (its id, plus the agent type for a per-agent rule) or a check id |
| `item` | on Work habits, the card to show: a habit of the playbook (`brief_clearly`), a prompting habit (`drip_feed`) or `rework`, the rework section. The page scrolls to it, opens the fold it sits in ("more habits") and pulses it. A key this window has no card for leaves the page as it is |
| `t`, `row` | a report table (`section.table`) and the row to open at |
| `term`, `card` | a glossary term or a How costs work card |
| `day` | a local day, as the service counts it: Spend › Sessions lists the sessions active that day, Your changes pulses the card of the change made that day |
| `split` | `model` on Spend › Usage's daily chart; absent means by agent |

**The router** (`app.js`) reads the address on load and on every
`hashchange`. Every in-app link goes through `goTo`, which adds one
history entry, so Back, Forward and bookmarks work. An address missing
the segment or window is rewritten in place to the full form. A page
named alone opens the segment last used there in this visit, else its
first. An address naming no view opens `tls:view`, else the Overview.
Picking an inbox item or a picker's choice rewrites the address in place
(`replaceParams`), so it always names what is on screen. A view hears a
new `id` through `onParams`, so a link to the view already open selects
without redrawing. Every address written carries the window and project
(`scopeParams()`), and a link's own parameters go over them, so a link
can name another window: "See older ones" opens Your changes under All
time. A window or project picked while a move to another view is under
way goes into that move's address, over any window the link named, so
the pick is still there when the view opens.

A view is drawn the first time it is opened and kept until the window or
project changes. Views have no background poll. `history.scrollRestoration`
is `manual`: each view keeps its scroll for Back and Forward, and a link
to another view opens at the top.

**From the old tab bar.** The first visit after the tab bar was replaced
opens the view its last tab maps to in `OLD_TAB_VIEWS` (`quick` to
Actions › Checks, `diagnostics` to Data quality, `config` to Setup ›
Settings, and so on). `tls:activeTab` is then removed.

### The window picker

Its choices (`WINDOW_OPTIONS`) are Last hour, Today, Last 24 hours, Last
7, 30 or 90 days (30 by default), All time, and Since my last change.

- **Days are local calendar days.** Last 7, 30 or 90 days are today and
  the N-1 days before it, from local midnight in the service's zone
  (`tz` in `config.toml`, else the machine's). So Last 7 days is exactly
  seven day columns on a chart, the last of them a part day. Today
  starts at local midnight too. Last hour and Last 24 hours roll back
  from now, and All time has no start. A day runs midnight to midnight,
  local time, and the charts say so.
- **Since my last change** starts at the newest change that applies to
  the project picked (any project's with none picked) and counts the
  sessions that *started* after it, so it holds only work done on the
  new settings. With no change to start from, the Overview says "No
  change recorded yet, so this window has nowhere to start." ("No change
  recorded for this project yet" with a project picked), and Your
  changes shows each panel's empty state, not an error.
- The service names the days, so the browser does no zone arithmetic.
  `/api/summary`'s `period` gives the window's first and last day and
  today (`windowSpan`), each `/api/sessions` row its `first_day` and
  `last_day`, and each change its `day` (`changeDay`). The daily chart,
  the Sessions day filter and the change rules all use the day the
  tiles do.
- It is sent to every report-backed route as `window=<name>` or
  `window_days=N` (`withWindow()`), carried as `?w=`, and kept in
  `tls:window`.
- A change drops every drawn view that follows the window and redraws
  the one on screen, so no view keeps old numbers. It keeps `id` and
  drops `t` and `row`.
- The menu's note: Last 7, 30 or 90 days are today and the days before
  it, from midnight. A window counts every session with a reply in it,
  in full, so a long session that started earlier counts whole; Since my
  last change counts the sessions started after it.

A view has one of three window modes (`windowMode`). It *follows* the
window by default. A segment marked `window: false` is *fixed*: the
pickers hide and the chip "Same for every window" takes their
place. Setup › Capture and Glossary › Terms are fixed. A page without
segments marked the same way would show neither; none ships.

Two panels on views that follow the window cover more than the pick says.
On Setup › Settings, the latest baseline covers all history and every
project: its chip reads "All time", or "All time, all projects" while a
project is picked. On Your changes, the estimates follow the window but
cover every project, since an estimate names none: while a project is
picked, its chip reads "All projects". The change cards follow both
pickers.

### The project picker

All projects (the default), then every project with a session in the
window, the most expensive first (`report.meta.projects` from the
all-projects report, `loadProjects()`).

- Each row reads as its folder, cut to 42 characters with both ends
  kept, with the full slug on hover. A project with no session in the
  window stays listed, marked "No sessions in this window".
- Picking one sends `project=<slug>` with every window-aware request
  (`withWindow()`, the Overview's previous period and the change cards
  included), and the button keeps the accent (`.is-filtered`). It lives
  in the address only and hides wherever the window picker does.
- An unknown project in the address (an old bookmark, a moved folder) is
  checked once (`checkProject`, asking `/api/sessions?limit=1&project=`).
  The dashboard then shows every project, and a toast says why.
- The menu's note says what follows the pick: your changes, settings,
  profiles and CLAUDE.md files, as well as the window's figures. The latest baseline,
  whether your estimates came true, and the hook and statusline checks
  always cover every project.
  In the page:
  - Your changes lists the changes that apply in the project (those for
    every project and its own), each judged on that project's sessions.
  - Setup › Settings shows only that project's settings and changes,
    even with no session in the window.
  - Agents & context › Context lists only the CLAUDE.md files in that
    project's folders, and your own, which every project reads.
- Panels that cover every project whatever the picker says say so while
  one is picked: the baseline reads "All time, all projects" and the
  estimates "All projects". In Data quality, the rows about your setup
  sit apart from the counters read in the window (see "Data quality").

### Banners

**The health banner** sits under the page header, from `/api/health`.
`pollHealth()` asks every 3 seconds while `status` is `"starting"` or a
later scan is running, and every minute otherwise. The banner hides
while the status is `"ok"`. Otherwise it shows the route's `message`:
the first scan's progress with a bar, or a warning with the restart
command when `"degraded"`, `"stale"` or `"outdated"` (the package's code
changed on disk; see
[docs/deploy.md](deploy.md#updating-under-a-running-serve)). When the
service answers `/api/health` with an error rather than not at all, the
banner says the service is running but can't report its state, with the
error's message, not "Can't reach". When `code.id` changes between polls
(the service restarted on new code), the banner says so and offers
**Reload page**, so the page's own scripts match. When a scan finishes
(the first one, or a later one that stored sessions), the banner and the
status line offer **Redraw figures**, which drops every drawn view and the report cache
and redraws the view on screen. Views never redraw under the reader.

**The capture banner** sits under it (`#capture-banner`,
`role="status"`). It gets `/api/health`'s `capture` block and fetches
`/api/capture` when that changes, or every five minutes. It shows only
when there is something to act on: the end time has passed, a hook
entry is missing, no notes have been seen, Claude tags too few messages,
enough has been collected to lower the level, or capture's weekly cost
can be weighed against what depends on it. It also carries the
`/cg-feedback` reminder while that item is on, and the `capture feedback
on` or `capture brief on` command while a skill's file needs installing.
It leads with a headline ("Metrics capture: Essentials · since <date> ·
N tokens · <amount> (x% of spend) · tagged on P% of messages") and links
to Setup › Capture and Work habits. **Dismiss for a week** hides the
notes until they change.

While the `/cg-feedback` reminder or the dashboard rating is on, the
banner also lists the pieces of work you haven't rated that used at least
the reminder's size (`info.unrated`, from `/api/capture`): a sentence, then
up to five lines, each with the project, when it last replied, its tokens
(tokens, never money), a short label (`piece 2 of 3, feature, 4 messages`)
and **Rate it**, which opens the session drawer (`openSessionDrawer`) where
the questions are; the rating there is of the whole session. A count says
how many more there are, with a link to Spend › Sessions. A rating, here or
in `/cg-feedback`, takes the work it covers off the list. Its own **Dismiss for a
week** hides the list until it changes. The banner asks for a rating and
changes nothing.

**The Setup card** tops the Overview while a part that matters isn't
working yet (`/api/setup/status`, `renderSetupCard`): how you pay, the
connection to Claude Code, the dashboard at logon, and capture when it's
on. It is one line naming those parts, so the Overview's own answer
still comes first; "Show the steps" opens each part's problem and the
command that fixes it to copy. The dashboard at logon says why it
matters: Claude Code deletes transcripts after `cleanupPeriodDays`. It
shows before any session is read too, and says "Setup is almost done"
when all that's left is waiting for the first Claude Code session. Data
quality has the whole checklist.

## Pages

Each view opens with its one-line intro from `PAGES` (`viewIntro`).

### Overview

**Answers:** "Is anything wrong, did my changes work, and where do my
tokens go?" The three questions people open the dashboard with, in
that order, each as a heading with a one-line answer beside it.

1. **The summary sentence** (18px): what the window cost, the change on
   the period of the same length before, and what the changes worth
   making come to, in the billing mode ("you spent $2,663", or "you used
   about 38% of your weekly usage limit"). The ways to save overlap, so
   `availableSaving` doesn't add them up: each is a share of the spend it
   comes from (an agent type's, from `model_swap_by_agent_type`, or all
   of it), taken from what the others leave (`combinedSaving`). A cheaper
   model prices the fewer tokens earlier summaries leave, so the two
   multiply. An action a Savings lever already counts (`LEVER_RULES`) is
   left out. A card you ignored takes out its model row or the lever it is
   the finding of (`LEVER_CARD`). An inherited agent-model action's saving joins only while
   its card is Worth considering, and only where the model lever has no
   saving for that agent type (`agentModelItems`). A lever row a card you
   ignored takes out does not count as that saving, so the inherited action
   still joins, but at most at the ignored row's saving: ignoring a card
   never raises the headline, and an agent type is never counted twice. A
   workflow agent's,
   which has no lever, is a share of all the spend. The other two
   agent-model cards add nothing. A card at For your information level
   adds nothing either: the headline counts only the changes worth
   making. The total is still "at most", and never above the spend.
   The previous period comes from `/api/summary?previous=1` for the same
   window and project, so a change compares a summary with a summary.
   The service works the period out in its own days, and `previousPhrase`
   names it: for a number of days, the same hours that many days back
   ("the 7 days before"), so a morning isn't set against whole days;
   "the same hours yesterday" for Today; "the hour before" and "the 24
   hours before" for the rolling windows. "All time" and "Since my last
   change" have none. With Since my last change, a line under the
   sentence says what the sessions started since would have cost without
   the newest change that applies in the picked project, when one is
   picked. Other forms cover no sessions in the window or project, no
   change recorded yet (for the project picked, when one is), and, before
   any session is read, **What ClaudeGlass does for you** (saying the
   first scan is running while `scan.scanning` is true).
2. **Anything wrong?** One checklist (`checklistRows`): a row for each
   of Actions' checks (`/api/quick-actions`), carrying the Actions items
   (`groupRecommendations`) its `rule_ids` raised, so a check and the
   recommendation it leads to are one row; an item no check draws on is
   a row of its own. Each row has its state in Actions' icon and word
   (Do this, Worth a look), its area and what's wrong, what fixing it
   saves ("Saving not worked out" when nothing priced it), a **Copy
   prompt** named for it when it has one prompt, and a link to the fix
   or the check. Rows to fix come first, then those worth a look, by
   saving. The checks with nothing to do, and those with too little
   data, fold into one line each. Beside the heading: "1 thing to fix ·
   3 worth a look · 5 checks fine · 3 without enough data". The Models
   check also draws on the three agent-model cards: one that is Worth
   considering rides on the Models row and makes it Worth a look. One
   that is For your information isn't a problem, so it stays off the
   checklist. Its prompt is among the check's fixes, and it is an item
   on Actions › Recommendations like any other card.

   Two rows are worked out from more than the recommendations. **Work
   habits** leads with the rework sentence ("4 of your 12 pieces of work
   needed changes after Claude delivered them.") when 20% or more of 5 or
   more pieces were reworked; below that it keeps its usual lead.
   Requests in sessions that couldn't be cut into pieces never lead. Its
   saving is the largest recommendation it carries plus what the habits
   of the playbook would save over the window (a habit a recommendation
   already covers isn't counted twice, and each habit adds what it would
   have saved over the window, never a weekly rate scaled up). Its link
   goes to the card:
   **See the rework**, or **See the habit** for the top habit
   (`#/habits?item=<key>`). **Failed and blocked tool calls** is a check
   of its own, with its own fix: the replies lost to tool errors and to
   calls a hook or a guard blocked, which used to be counted in Work
   habits. Its fix is a prompt to check a path or name first and to stop
   and ask when a call is blocked, and its link opens the check. **Replies to agent reports** is another:
what the replies to a background agent's or a workflow's report cost, how many only
acknowledged it and how many woke a session that had sat idle for an hour
or more. **Plans sent back** counts the plans you sent back before you
approved one, with what those rounds cost, and offers one line that asks
Claude to critique its plan first. **Builds after a plan** sets the builds
that carried on in the planning session beside those that started fresh,
and points at Spend › Savings.

   A row with a table behind it also links to the figures. While it is Worth
   a look or Do this, **See the figures** (`tableLink`, from `CHECK_TABLES`
   in page-overview.js) opens a table of the figures behind that row and highlights it,
   as an evidence link does: Models to the model-choice table, Conversation
   summaries to the summary table, Replies to agent reports to the replies
   table, and Plans sent back to the plans table.
3. **Did your changes work?** The changes made in the window, from
   `/api/impact` for the window and project picked, judged first
   (`renderChangeCards` with `compact` and `judgedFirst`): the newest 2
   that can be judged, as short cards with what changed and where, the
   lead measure before against after, how sure the difference is, and
   what it saved so far. A newer change still waiting for sessions takes
   no place of its own: those fold into one line above the cards, "3
   newer changes are too new to judge yet: each needs 3 sessions after
   it" ("1 newer change is too new to judge yet: it needs 3 sessions
   after it"). Its count links to the newest of them on Your changes. A
   newer change held up only by too few sessions *before* it isn't too
   new, so it isn't counted and stays on Your changes. With none judged,
   the newest 2 show as they are, each saying how many sessions it has.
   A window with no change says so and where to look ("No changes in the
   last 7 days. See older ones on Your changes under All time."; "No
   changes in claudeglass in the last 7 days." with a project picked).
   With All time picked it reads "No changes in claudeglass yet." or the
   plain "No changes recorded yet." Beside the heading, a link to all of
   them on Your changes.
4. **Where do your tokens go?** Three tiles, each linking to its page:
   Spend, every session with a reply in the window at its whole cost,
   with its change and a daily sparkline; Saved by cache reads
   (`cache_saved`, an estimate, before paying for the cache writes:
   Cache › Rebuilds leads with the saving after them, so its figure is
   smaller and its label says so); and Sessions, with the subagent runs.
   Then **Daily spend** (chart 1) at the page's width, with the changes
   made in the window (from `/api/impact`) as labelled rules. It counts
   replies by the local day they were sent, over every day of the window:
   `windowSpan` reads the first and last day and today from
   `/api/summary`'s `period`, so Last 7 days is exactly seven columns.
   When the window's whole sessions come to a different figure, its
   reading gives that too and says why. A day opens Spend › Sessions and
   a change Your changes. Under it, spend **by project** (the usage
   section's `by_project` table) and **by model** (the daily rows
   summed), side by side, each left out when it has one row. Then, across
   the page's width, **by cost centre** (the agents section's
   `cost_centres` table, left out when it has no rows): the main session,
   direct agents, workflow agents and session starts against base read,
   above-base read, growth write, rewrite, post-compaction and output. Under
   it, the controllable parts of the base read that cost the most (from
   `cost_centres_parts`), each with a link to the check that covers it
   (`checkLink`, to Actions › Checks), and **See every cost centre**
   (`costCentresLink`: Agents › Subagents, scrolled to the table as an
   evidence link's table is). In the table on that page, the `card` column
   of the parts table and the `hint` column of the advice table are links
   to a check too (`withCheckLinks` in grid.js); a harness-fixed part says
   "no setting known", a not-measured part says nothing, and a cell no check
   covers says "No advice". The
   Overview's checklist has the matching `cost-centres` row, which is
   information and never "worth a look".

   Last in that part, **More detail** (`detailPart`, links.js
   `DETAIL_TABLES`) has a link for each table that the checks and cards
   read, with what it shows: model choice (Agents › Subagents), cost per
   subagent run (Agents › Subagents), what agent runs did, single lookups,
   replies to agent reports and plans sent back (Work habits), how the
   build began after an approved plan (Spend › Savings) and conversation
   summaries (Spend › Usage). A link is drawn only when the report built
   that table with rows. Following it opens the page that shows the table,
   unfolds what hides it and highlights it (`tableLink`, the `t`
   parameter that `revealEvidence` reads); a table its page leaves to the
   full report opens in a panel, so the link always lands somewhere.
5. **Scores, totals, and how amounts are counted** (folded): the billing
   mode and why (`report.meta`), the scorecard's five areas as a table
   (`scorecard.dimensions`, which a recommendation's evidence can point
   at), and `overview.totals`.

Every load starts at once; the drawing waits for the report, which sets
the billing mode. A newer draw drops an older one's answers.

### Your changes

**Answers:** "Did each change I made work, by how much, and how sure is
that?"

The page lists the changes made in the window and project picked, each
judged on its whole before and after, so switching windows never changes
a card's figures. A change is an `apply` or its undo, a settings edit the
config hook saw, a metrics capture change, or a model, effort or
CLAUDE.md size change your sessions show. Your sessions show one only
once the new value has held for 3 sessions in a row in a project, and it
is dated at the first of them, so switching back and forth or one odd
session isn't a change. A project lists the changes that apply there,
those for every project and its own, judged on that project's sessions
alone.

1. **Is each reply cheaper since your changes?** (chart 9): cost per
   reply a day over the window, as dots, with each change from
   `/api/impact` as a labelled rule and a flat line at the average of
   each period between two changes. A change's label carries its step
   ("Model changed: −21% a reply") and opens its card. Across every
   project, a change made in one project names it; with a project picked,
   every change is its own or applies everywhere, so none does. The
   lines are the chart's own sums over the projects shown, and a change's
   own day counts after it. Days run midnight to midnight, local time. A
   day opens Spend › Sessions.
2. **Each change, before and after**: a card per change in the window
   (`changeCard`), newest first, with the cards past 10 folded behind
   **Show N older changes**. What changed, when and where
   (`modelNames` for the values); its lead measure's reading as a chip;
   each measure the change should move as two bars on one scale
   (`before_value` and `after_value`), the change as a signed percent,
   and the ratio test's reading coloured by the measure's `better`
   (Lower is good news for a cost; the share of messages tagged has no
   better side and reads neutral). Which measures a card shows depends
   on the change. The first is its lead (`item.lead`, drawn by
   `leadMeasure`): the measure the ratio test is surest of, not the first
   one listed. A clear difference leads before a possible one, and that
   before no clear change; a difference under 5% reads as no clear
   change, its badge included, however sure the test is of it. Its reading
   is the chip by the title, `/api/impact`'s one-line `verdict` is about it
   (a card shows that line only while it waits for sessions), and it is the
   only measure on the Overview's short card. The rest follow in the order below.
   - A **model** change is judged on the tokens it spends first: Tokens
     per session (everything read and written, subagents included),
     Output tokens per reply and Replies per session, then Cost per reply,
     Cost per request and Cost per session. A new model version can be
     priced differently per token, so cost alone can't say whether it does
     the same work with less; the tokens can. They stay ahead of Cost per
     reply in the list even when the same settings edit changes effort,
     thinking or fast mode. A model change whose tokens didn't move leads
     with whichever measure did, often the cost. A settings edit lists its
     keys alphabetically, so another setting changed with the model and
     listed before it, such as the compaction window, a plugin or an
     agent, can lead with its own measure.
   - **Cost per request** (a model change, or a habit you started) is a
     session's cost over the prompt cycles that asked for something, not
     over every message. A go-ahead, a status check, a thank-you or a
     reply to a plan asks for nothing, so a run of them can't pass for
     cheaper work. A scheduled run has none and leaves the figure alone.
     The habit rates below use the same count.
   - An **effort or thinking** change (the effort level, thinking on or
     off, the thinking budget) leads with Output tokens per reply, then
     Cost per reply and Cost per session.
   - **Fast mode** changes the price and the speed, not the tokens, so it
     stays on cost. A change to one agent's model keeps that agent's own
     measures: its cost per spawn and its context at the start of each
     spawn.
   - Turning coaching notes on is measured by the prompting habits it
     warns about, per 100 of your messages that asked for something, and
     the share of those that were small requests sent one at a time.
   - A change to **metrics capture, live coaching or the feedback
     prompts** isn't meant to move cost, so its Cost per session is read
     last, in a quieter colour, whatever it says. When the mix of
     sessions moved too, that row adds "Read last: the mix of sessions
     changed."
   - **Session mix changed.** When a kind of session (a scheduled run, or
     one of the modes) was 25 points more or less of the sessions after
     a change than before it, the card says so under its title with a
     warning chip and the server's sentence (`item.mix`, drawn by
     `mixNote`): the per-session figures then compare different kinds of
     work, however the sessions are weighted, so read the other measures
     first. It shows on every kind of change, not only capture ones.

   Then **Saved so far** from `without.saved_usd` ("Cost more so far"
   when it's negative) with how it was priced, a row per setting when
   several changed at once, the quality verdicts with every signal
   folded, and the command that undoes an `apply` or a capture change.
   Until each side has `min_sessions` (3), the card is the "not enough
   data yet" box with how many it has (`item.gate`). A `?day=` pulses
   that day's card, opening the folded ones first. A window with no
   change says so and where to look ("No changes in the last 7 days.
   Pick All time to see older ones."); with All time picked and a
   project, "No changes in claudeglass yet.", and with neither, "No
   changes recorded yet." Since my last change with no change to start
   from shows those two plain ones, and the chart and the estimates say
   there is nowhere to start, not an error.
3. **Did your estimates come true?** (`/api/backtest`, for the window):
   each estimate Profiles showed, against what happened, listed by the
   time of the change it matched once judged, or by when it was logged
   while it waits. They cover every project, since an estimate names
   none: with a project picked the panel carries an "All projects" chip,
   and Since my last change starts at the newest change in any project.
   A window with none says "No estimates logged in the last 7 days." and
   points to All time.

### Actions › Recommendations

**Answers:** "Which changes are worth making, and how do I make them?"

An inbox from `/api/recommendations`: the list (360px, in view while the
detail scrolls) and the one picked.

- **Filters** narrow the list by importance (Do this, Worth considering,
  For your information) and by area (Models, Cache, Context, Agents,
  Habits, Data and settings), each with its count. The area comes from
  `RULE_AREA` in `page-actions.js`. Once you've ignored something, a
  **Show: To do · Ignored** row comes first, and the other filters count
  what it leaves.
- **Groups.** A rule that fires per agent type (`ttl-switch`, `spawn-*`
  and the rest) is one item for all of them ("7 agent types are sent
  your CLAUDE.md files every time they start"). The three agent-model
  cards (`agent-model-inherited`, `agent-model-asked` and
  `agent-decide-apply`) sit under Models and group the same way, one
  member per agent type, with every workflow agent as one type ("3 kinds
  of agent wrote code with no model set"). Each has a prompt to copy,
  and none changes a setting.
- **The detail** has the severity chip inside the `h2`, then chips for
  who it's for, its area and where the change lands. **How this saves
  you money** gives what it costs now, what the change does to the price
  with your multiplier ("Reading from the cache costs a tenth of the
  input price"), and the saving with its basis chip. **What to do** gives
  the action, with a table when there is more than one change; in a
  group, picking a row shows that agent's change. Then the fixes as
  command blocks (a `scope: "managed"` card says your organisation's
  policy sets it), **The numbers behind this** as evidence links,
  **Was this useful?** with **Useful**, **Trying it**, **Knew it** and
  **Wrong here** (a rating only, `POST /api/tip-feedback`), **Not for
  you?** with **Ignore this recommendation**, and **The check this
  answers**.
- **Ignoring** (`ignores.py`, `POST /api/recommendations/ignore`) hides
  an item in the project on screen, or in every project from the
  all-projects view, while the profile `apply` last marked active stays
  active. It shows again when it starts suggesting something else, and
  its detail then says why ("It shows again because it now suggests
  120000 (you ignored 100000)"). An agent-model card carries the date
  of the latest agent it flags, so an ignored one shows again when an
  agent is flagged on a later day. An ignored item's detail says when,
  where and under which profile it was ignored, with **Stop ignoring**
  (**Stop ignoring in every project** when an every-project ignore is
  seen from one project). Ignored items leave every other list: the
  Overview's checklist, the Actions badge, search, "Feeds N
  actions" and the checks' links (`groupRecommendations` leaves them out
  unless asked), and **Start from my recommendations**. The models and habits checks
  no longer lead with an ignored card. The Overview's
  available saving leaves out what an ignored card is the finding of: its
  model row, or its lever (`ignoredSavings`).
- **Copy prompt** (with a project picked): one button above the inbox
  copies every to-do card's prompt for that project in one go, under a
  header line per file (`/api/recommendations/prompt`). It leaves out
  ignored cards, cards whose fix has landed (the "fixed" variant),
  information-only cards, unconfirmed changes, managed settings and the
  model changes a card says to try first. The
  prompt states the setting changes' closing (show me the diff, restart)
  once, a workflow fix keeps its own diff line, and the
  note beside the button gives the number of open fixes, then how many
  files they edit, plus the fixes that span several files or set a
  standing rule and the ones that touch no file. When a model change is
  left out, the note says so. If the browser refuses
  to copy (the Claude Desktop browser pane refuses the Clipboard API, and
  a page served over plain http has none), the copy is tried again
  through a selected text field;
  if that fails too, the prompt is shown under the button, selected, for
  you to copy. With no project picked there
  is no button.
- A notice above the inbox says the figures are provisional while a
  baseline capture window is open. An id the window doesn't have opens
  the first item with a note.

### Actions › Checks

**Answers:** "For each way of saving tokens, is there anything to do?"

`/api/quick-actions` in the same inbox. Each check is a question with a
status (Worth a look, Nothing to do, Not enough data), filtered by
status. The detail gives why it matters and the answer, then loads
`/api/quick-actions/<id>`: **The numbers**, the fixes, **Habits that
help**, and **The recommendation it leads to**. A check with not enough
data says why. The same checks run as `claudeglass check`. On the
Models check, every agent-model card's prompt is among the fixes. A
card isn't said twice: only one that is For your information and has
no prompt is one of **Habits that help**. Of those cards, only one that
is Worth considering makes the check Worth a look.

### Spend › Usage

**Answers:** "Is spend rising, and on what?"

Chart 1 with **Split by**: main session and subagents, or model tier
(`?split=model`, kept through a window change and a visit elsewhere). A
day leads to its sessions and a change marker to what it did. Then cost
by model (`overview.by_model`, placed by `TABLE_PAGE_MAP`), the
`usage`, `elasticity`, `compactions` and `phases` sections, and
`/api/compactions`, newest first. That list is every compaction of the
sessions the window counts, whole, so a session that began before the
window lists all its summaries, and the list is as long as the
`compactions` section's count. `elasticity` shows only under
subscription billing with usage-limit readings. `phases` ("Where the
work went") is always built for the dashboard (the CLI needs
`--phases`): Cost by phase up front, and the main session, subagent and
workflow-agent split and the per-agent-type split under More tables.

### Spend › Savings

**Answers:** "Which change saves the most, and how sure is it?"

Chart 2 heads the page: the four ways to save side by side, hatched
unless measured. A bar leads to the row its figure comes from. Then five
sections, each from its own route rather than the full report:

- `/api/carry`: what tool output kept in context costs, and what a cap
  would save;
- `/api/compaction-sim`: the conversation-summary sweep, the best size
  per agent type and the fidelity check, with chart 3;
- `/api/plan-handoff`: what building in a fresh session after each big
  approved plan could have saved (no bar in chart 2: it overlaps with
  the conversation-summary saving), and how each approved plan's build
  began: carried on in the planning session, started after a `/clear`
  within a minute of the approval, or started from the plan in a new
  session, with the context a build reply read in each;
- `/api/model-swap`: the most a one-tier-cheaper model could save,
  counting for each subagent only the runs its agent file's model
  decides, and the agents that ran on a larger model than their work
  needed;
- `/api/waste`: spend on replies whose output was never used.

Their recommendations show on Actions › Recommendations, not here.

### Spend › Sessions

**Answers:** "Which sessions were expensive, and why?"

Chart 4 plots every session in the window (the newest 2,000 at most,
with a note when there are more) by start time and cost on a log scale,
coloured by work mode. Its reading says how many cost nothing, or have no
start time, and so aren't plotted. Dragging across it, or Shift with the arrow keys,
lists only the sessions that started then. A `?day=` lists the sessions
active that local day, by each row's `first_day` and `last_day`, so it
is the day of the chart's column. A line above the list says what it is
narrowed to, with **Show all sessions**. A row and its dot light up
together. The report's `sessions` section follows.

`#/spend/sessions?session=<id>` opens that session's drawer once the list
has loaded (`openLinkedSession`). It is how the ClaudeGlass mod's **Open in
dashboard** reaches a session. An id the list does not hold, such as a
session outside the window, leaves the page as it is. `links.js` is the one
place that knows the parameter (`sessionParams`, `sessionId`,
`sessionLink`).

The list, the override menus and the chart name a mode, a purpose and an
app in words ("Overnight (unattended)", "One-shot", "Docs or light
edits", "Terminal") from one map, `SESSION_WORDS` in `charts-types.js`.
Its words are the report tables' own (`helptext.py`'s value labels for
`sessions_by_mode`, `sessions_by_purpose` and `by_entrypoint`), and a
test holds the two together. On the list a mode shows what it means on
hover (the Mode column) and the others show their key. Each of the three
columns sorts by the word it shows, not its key. The palette's mode keys
are the map's: a mode takes its colour from `ENTITY_COLOURS.mode`, and
mixed or not classified are grey. The chart's tooltip and table give a
session's own word ("Mixed"), where its legend groups the grey ones as
"Mixed or not known".

**Detail:** a row, Enter or a dot opens the session drawer
(`openSessionDrawer`, from `/api/session/<id>`): a summary; **Why was
this session expensive?** (`/explain`); "Mode override" and "Purpose
override" with **Save tags** (each menu lists the map's words by name,
saves the key, and leaves out "Not classified"; under the menus a line
says what the picked mode means); **Rate this session** while the dashboard
rating is on; chart 5; and **Transcripts**, with no path.

A session whose mode or purpose is the catch-all a rule fell back to
(`low_confidence`) shows a **Label unsure** chip beside its id in the
list. The drawer says so above the tag controls, so you can set the right
label.

**Rate this session** asks the `/cg-feedback` questions as ticks. The
service sends them (`feedback_questions`, from the same catalogue as the
skill, so the words are not copied into the page) and leaves out the
ones the session's own facts say don't apply: a question about where a
missed detail was said shows only while "Claude missed something (it was
in my request or the plan)" is ticked. A session with two or more
approved plans gets a row for each plan build under the plan and handoff
questions, saved as `builds`. Answers the page doesn't show for a
session stay as they were when you save. **Clear** removes the whole
rating. Chart 5 draws
context size over turns with a marker shape per event (cache rebuild,
conversation summary, subagent start, your message). Usage-limit events
sit in lanes above, placed by time because they fall between turns. It
says so when there is no stored transcript digest, or when the service
thinned a long session (`truncated`).

### Cache › Rebuilds

**Answers:** "Why did Claude Code rebuild the cache, and what did it
cost?"

**What the cache does for you**: three tiles, each with its price
multiplier from `report.meta.rates` and a link to its card in Glossary ›
How costs work. The multipliers are those of the model you spent most on
in the window (`pricingFacts(report).main`). A model's prices are found
whatever id its sessions recorded: the rate card's own id, an alias such
as `sonnet`, an id with `[1m]`, a dated or Bedrock or Vertex id, or a
newer version the rate card has no row of its own for yet, which is
priced as the older one (`modelIdFor` and `rateFor` in `costs.js`, from
`report.meta.model_ids`, then the same steps `pricing.py` takes). The
Overview's Saved by cache reads tile finds the read price of the model
that read the most from the cache the same way, adding up the ids that
resolve to one rate. What cache reads saved (an estimate); what avoidable
rebuilds cost and how many of the window's rebuilds that covers ("431
of the 457 ... were avoidable"), leaving out the usage-limit pause as
the cost does (`avoidableRebuilds`, shared with the Glossary); and how
many agent types a 1-hour lifetime would help. Then the `recache` and
`limits` sections for the window; `recache` draws chart 6. Every figure
follows the window: the rebuilds by cause are `recache`'s "Why the cache
was rebuilt", named as the server names them (Cache expired, Cache
broken by a change, Expired during a usage-limit pause), and All time
in the window picker gives the whole history.

### Cache › Lifetime (TTL)

**Answers:** "Would a 1-hour cache lifetime pay for itself?"

`/api/ttl`, with chart 7 over its tables: observed and simulated cost
per agent type, the 5-minute or 1-hour recommendation and its fidelity,
as the CLI's `ttl` command shows them.

### Agents & context › Subagents

**Answers:** "What do my subagents cost, what are they given, and should long runs be split?"

The `agent_startup`, `agents` and `run_split` sections. `agent_startup`
draws chart 8. Beside it, **What each agent type carries into a run**
(`agent_startup_stack`) stacks, per agent type, the system prompt and tools,
the files loaded for it, the files it reads by habit and the brief it is
given. Then cost per run, skills and MCP cost, effort, and what each agent
never used. `run_split` ([run splits](run-split.md)) gives each agent type's
best split interval and what splitting its long runs there would save.

Last comes **Project files your agents read** (`/api/project-files`): one
row per file, text files first, with how it arrives (loaded by Claude Code, imported by a
CLAUDE.md, or read by agents), its size now, its change over about 30 days
with a weekly sparkline, who reads it and in what share of their runs, and
what it costs a month. A row opens a drawer with the shares for every
reach, the mean size of one read by each, and, for a file the Overview
check flags, prompts to copy: trim what is stale, split the file by who
needs it, move rule-like parts into path-scoped `.claude/rules`, move
reference material into a skill, and, for a file agents read, put the
essential lines in the agent definition and drop the read. Names are
worked out from your project folders when the page opens and are never
stored; a file this machine cannot find shows as not found and has no
prompts. The Overview check covers text files only (`.md` and `.txt`: the
documents sessions and agents take in), and the section intro says so. A
code or data file is listed after the text files and is never flagged, so
its drawer offers no prompts. The section carries the table name
`project_files`, so the Overview check's link (`projectFilesLink`) scrolls
to it and highlights it.

### Agents & context › Quality

**Answers:** "Is the work going well?"

The `quality`, `workflows` and `workstyle` sections. `quality` comes
first: signals per agent type, then per model and effort against the
setup that agent used most ([concepts](concepts.md#7-quality-signals)),
then **Agent runs retried on a larger model** and **Why agents were run
again**. The per-agent grid is a heat grid (`TINT_TABLES`): each share
is shaded against its column's largest, with the value shown.

### Agents & context › Context

**Answers:** "What does Claude read at the start, and what can go?"

- **CLAUDE.md files** (`/api/claude-md`): one row per file with who reads
  it, its size, how often it was sent, the cost and its fixes. A row
  opens a drawer (`/api/claude-md/<id>`): sections by size, duplicates,
  stale references and fix prompts. With a project picked, the list is
  the files in that project's folders and your own, which every project
  reads, as the Skills list is.
- **Skills** (`/api/skills`): the listing's size and cost, one fix that
  hides every unused skill when there are two or more, and a grid with
  "Show only skills Claude never used". A row opens a drawer with the
  skill's description, facts and fixes.
- The `context_budget` section.
- The `tool_search` section ([tool search](tool-search.md)): what MCP
  tool search saved by keeping tool definitions out of each request,
  overall and by MCP server. The same question is a check on
  Actions › Checks.

The terminal equivalent is `claudeglass review claude-md|skills`.

### Agents & context › Hooks

**Answers:** "Do my hooks work, and what do they cost?"

The `hooks` section ([hooks](hooks.md)): one summary row, then each hook
by its script's file name (a hook Claude Code records without its command
is named by its event, as in `SubagentStop command hook`), costliest first.
For each: the events it runs
on, failed runs and why (a script not found by a relative path is
marked), runs seen working, calls it blocked and how many Claude sent
again unchanged, the context it added and what keeping it cost, and time
waited. The same question is a check on Actions › Checks.

### Work habits

**Answers:** "Which ways of working would save the most?"

The `habits` section: the **Weekly pace** digest, whose title names the
window ("Weekly pace (last 7 days)", "(all time)", or "(this window)" for
an hour, today, 24 hours or since your last change) and whose weeks, here
and in the by-week lines, start on your local Monday; **Habits worth
trying** as cards (saving a week, what your sessions show, an example to
copy, how often it was seen, its source, confidence, a weekly pace line
and how the saving is worked out; a habit you already picked up isn't
listed here, and a week that can't be measured is a gap in the pace line,
read out as an en dash); then **Rework after delivery** (the
`rework` section, `renderRework`), straight after the top habit cards
and before the brief templates; the brief templates with Copy
buttons; **Kinds of task**; **Plans sent back**, which groups the approved
plans by how many times a plan was sent back first; the other breakdowns
under More tables; and the notes (More tables includes **Big tool output**,
which counts big results per tool with what carrying them cost, **Explore
cost by model**, which splits what your Explore agents cost across the
models they ran on, **Single lookups, one call per reply**, which counts
the replies that made one read-only call and nothing else, **Replies to
agent reports**, which splits the main session's replies to a background
agent's or a workflow's report into only acknowledged, acted on and started
more agents, and **What agent runs did**, which sets the agent runs side by
side by how they were started). Then the `prompting` section, **How you prompt**
(`renderPromptingSection`): a card per prompting habit seen (small
requests sent one at a time, the same request again, asking how it's
going, stopping Claude again and again, big tasks without a plan, vague
corrections, huge pastes, context carried into new pieces) with what it cost over the
window ("over the last 30 days", or "Not priced" for a vague correction), what to try instead, how often it happened
per 100 messages and a by-week line; then, once there are coaching
notes, **Coaching tips shown**, with how often Claude passed each tip on
("relayed N of M" for a hint Claude is told to show every time, "judged
relevant N of M" for one it decides on) and how often it called the tip a
misfire. Once the ClaudeGlass mod has run in a session of the window, two
more tables follow: **Sessions with ClaudeGlass running** and **Sessions with
and without ClaudeGlass**, a compact comparison of the two groups on cost per
reply, the context when the session ended, cold-cache sends per 100 replies
to your messages, sessions with two or more conversation summaries and tips
per Desktop session. Agent SDK runs are left out of both groups. Each row
shows both groups' values and session counts. It says there are too few
sessions to compare until each group has 10, and then states the gap in words
("about 12% lower") with "Measurable" (a 99% interval clear of zero) or "No
measurable difference yet"; a note says the groups may differ in other ways,
and that most sessions without the mod are from before it was added, so the
table does not claim the mod caused the gap. Nothing here changes a
setting.

**Rework after delivery** answers "How often did Claude have to change
work it had already delivered, and why?" It opens with two tiles (the
pieces of work that needed changes out of all of them, and what that rework
cost, in the billing mode and with its period) and `rework.py`'s sentences:
"N of your M pieces of work needed changes after Claude delivered them. That
rework cost X. U% came from requests that left something out, C% from
Claude's mistakes, X% from changes of mind", then "O% came from failed
tools, plan gaps or a mix of causes." when some rework had one of those
causes (the shares are left out when no rework had a cause reported), then
"We couldn't tell why for K%: run /cg-feedback after a piece of
work to say" when some rework has no cause, and a sentence of its own for
sessions that couldn't be cut into pieces (counted by messages that asked
for something), and, when a delivered piece has any, "Not counted as rework:
N messages you sent while background work ran (X)." in a quieter
line. Below it:

- **Why work needed changes**: a card per cause and source, your feedback
  first, then Claude's tag, Haiku's tag and what the transcript shows. Each
  card has what the rework cost, the counts behind it, a **Try** line and
  something to copy (a line to say more up front for a request that left
  something out, `/cg-brief` while Work habits shows its brief card; a
  re-read, check and test line for Claude's mistakes, or the line for where
  you said it missed; "Plan this first" for a change of mind; the checks
  for tool calls that failed). A cause from several sources says its Try
  line once. **Fixes after a plan you approved** shows once 5 plans were
  approved and some needed 3 or more fixes. A follow-up with no cause
  reads "Cause not reported", never "Claude got it wrong". Five cards show;
  the rest fold under "N more causes".
- **Mistakes Claude admitted**: how many, who caught each, how many were an
  instruction it had been given and what the rework after yours cost, with
  the change to make and a line to copy. A reply that only reads like an
  admission is "possible", said apart and never in a total.
- **Rework by week**: a bar for the share of pieces that needed changes
  (only for a week with 5 or more that did; a dash is too few to say), a bar
  for mistakes you caught per piece (a week with 5 tagged pieces), and the
  figures under "Week by week".
- **Rework by how hard the work was**: the rework per message that asked
  for something, by the level Claude tagged the work.

Nothing in it writes a setting: each line is something to copy.

**Linking to a card.** Each habit card, each prompting card and the
rework section carries its key (`data-item`). `#/habits?item=<key>` scrolls
to that card once the page is drawn, opens the "more habits" fold when the
card sits under it, and pulses it (`showHabitItem`, the same pulse as a
change on Your changes). `links.js` is the one place that knows the
parameter (`habitLink`, `goToHabit`, `habitItem`, `REWORK_ITEM`): the
Overview's Work habits row, the habit tips on Actions › Checks
(**See the habit**) and search all use it.

Each habit card and each prompting card ends with **Your rating**:
**Useful**, **Trying it**, **Knew it** and **Wrong here** (`cardRating`
in `grid.js`, `POST /api/tip-feedback`). Pressing the answer you gave
takes it back. **Trying it** also marks the day you started, which
becomes a change point on Your changes ("Started trying: ..."), so the
habit's effect is measured from then. A recommendation's detail has the
same row under **Was this useful?**. These are ratings you give. No
button here writes a setting or a file in Claude Code's folders.

### Setup › Settings

**Answers:** "What is set, where, and how does this window compare with
my baseline?" What each change did is on Your changes, which a line at
the top links to.

1. `/api/config-diff?auto_keys=1`: which layer supplied each key, which
   projects share one effective config, and the per-key diffs. It
   follows the project picked. Each project's own snapshots are diffed in
   turn, never the interleaved snapshots of several, so a switch between
   two projects with steady settings isn't a change, and a setting counts
   once however many projects changed it. Which settings changed is read
   from every snapshot recorded, not only the window's. With a project
   picked, only that project's snapshots count, so the page shows its
   settings and changes even with no session in the window, and a
   project's two drive-letter spellings (`c--Dev-x` and `C--Dev-x`) are
   one project. The first 20 changed settings get a table, and a note
   under the first says so, or that nothing changed between two snapshots
   of the same project. With no snapshot the page says "No settings
   recorded for this project yet." ("No settings recorded yet." for every
   project). The scorecard's config stability counts the same changes.
2. **Latest baseline** (`/api/baseline`): the capture window's status,
   the latest baseline and the history, marked provisional while a
   capture window is open.

### Setup › Profiles

**Answers:** "Which group of settings fits a goal, and what would it
change?"

**Save my current settings as a profile** comes first. It keeps your
settings, each model's own effort level, and your own agents' model, effort,
most replies and cache lifetime; agents that belong to one project are left
out, and the line under the button names them ("Left out, because they belong
to one project: ..."). **Create a
profile** turns a goal (`/api/profile-goals`) into a table of changes
with the ones your data supports ticked; each tick asks
`POST /api/whatif` again. The table's "now" values and each tick's
estimate use the window and project picked. **Your profiles and the
built-in ones** marks
the one suggested for the window and project picked
(`/api/profile-suggestion`, which fills in once the report is ready).
**Show what it changes** opens a
drawer (`/api/profiles/<id>/diff`, against the settings of the project
picked, or your newest from any project with none picked, where with more than one project a
setting that project's own files set reads as your user settings set it) with a Setting / Now / After / Set in
table (a model's own setting has the model in its name, "Effort level for
one model (claude-opus-5-5)"; a value the settings snapshot does not keep
reads "not recorded" under Now (as does a user agent hidden behind a project agent of
the same name, which is never "Already set"); "Set in" names the file and, when something
wins over the change, says so in the same cell: a project file that sets it
too (only with a project picked), `CLAUDE_CODE_AUTO_COMPACT_WINDOW` or
`CLAUDE_CODE_EFFORT_LEVEL` being set, or a model with an effort level of its
own), **Estimated effect**, and "Ask Claude to do it", "Or run this
command" and "Or try it for one session", each with Copy. Then **Best
setup for each kind of task** (`habits.habits_setups`) and, folded,
**Edit settings directly**. The page never runs a command and never
fills in a project folder.

### Setup › Capture

**Answers:** "How much should Claude tell ClaudeGlass, and what does that
cost?" The same for every window.

`/api/capture`: the cost warning; where capture stands (setting, cost so
far, how often Claude tagged); its weekly cost against what depends on
it (`roi`); a warning with `capture connect` when a hook entry is
missing; the level cards (Off, Free, Essentials, Standard, Deep, Custom)
with weekly estimates; sampling, who writes the tags, and end time;
every metric grouped by where it is captured; the overhead line
(`overhead`); and the block "Take your figures to another machine"
(`tuning`).

"Tags written by" picks Claude (at the end of its replies) or Claude
Haiku (asked after each turn, `[capture] tagger`; see
[capture.md](capture.md#who-writes-the-tags)). Picking Haiku asks first,
saying what the hook sends and what it keeps. While Haiku writes them,
the tag line says "Claude Haiku tagged" and "Claude Haiku's calls" is a
row of its own in where the tokens went. With Claude picked, Haiku still
fills in a tag Claude left out, in the background. The tag line then says
"Claude Haiku filled in", and its calls count in the same row.

The end-time menu's first entry is the end already set ("In 12 days:
2026-10-07 09:00 UTC", or "Ended: ..."). A choice saves the moment it is
picked, and its days count from then, not from when capture started.
While capture is off the menu is hidden and a note says the first switch
on ends by itself after `timebox_days` (14).

A group folds ("Main session (3 of 12 on)") unless a metric in it needs
a hook entry or an install. A row that **Needs a hook entry** shows
`claudeglass capture connect`, except under a settings policy that stops hooks
running, where it isn't offered. The feedback and brief skill rows show
**Needs installing** with their `capture ... on` command: the dashboard
never writes Claude Code's folder. A change that asks Claude for more
repeats the cost warning in a dialog first. It is the warning of the
level or the metric chosen: each says only what that choice makes Claude
read and write. The Free level reads "uses none of your Claude tokens";
a level where Claude writes the tags names the note at the start of a
session (and after `/clear` or a compaction), the tag you will see at the
end of each reply, and, at Deep, the note after a large result. While
Claude Haiku writes the tags, none of those is asked of Claude: the
warning says Haiku writes them in the background. No level asks a
subagent, or an agent a workflow starts, for anything: the agent metrics
are one Claude Haiku call after each agent run. With capture off, the
page's own warning is the general one. Changes go to
`POST /api/capture`; when the file can't be written, the view shows the
CLI commands instead.

**Overhead line.** Under where capture stands, one line, shown whenever
any ClaudeGlass hook is in Claude Code's `settings.json`, capture on or
not: "Over your last 7 days: ClaudeGlass's hooks ran about 2,400 times,
about 40 ms each, about 1.6 min summed (calls overlap). Capture cost
about 0.12 USD and coaching notes cost about 0.03 USD in the same
stretch." It opens "Since capture was turned on" when that was within the
week. Only the runs from the start of that stretch count, as the costs do.
The runs and the median time come from your own sessions, so they
are measured, not a guess at how long Claude waits; the costs use your
billing mode (a share of your limit on a plan). `claudeglass capture
status` prints the same line.

**Status-line features.** The rows for the second status line and the
coaching line follow where your sessions ran, because Claude Code runs a
status line in a terminal only and the desktop app runs none. With no
session in a terminal, the row says "All 204 of your sessions ran outside
a terminal, and the desktop app doesn't run status lines"; with most
outside one, "Only 1 of your 205 sessions ran in a terminal ..."; and a
status line that isn't ClaudeGlass's is still named. `capture status`
says the same.

**Take your figures to another machine.** The last block: a sentence
saying the file holds counts and words from fixed lists only, never a
name, a path or any text of yours or Claude's, then two commands with
Copy, `claudeglass tuning export --out claudeglass-tuning.json` and
`claudeglass tuning summary claudeglass-tuning.json`. The page runs and
writes nothing; [exports.md](exports.md#claudeglass-tuning) says what the
file holds.

### Data quality

**Answers:** "What did ClaudeGlass install, and can I trust its figures?"

1. **Your setup** (`/api/setup/status`, `renderSetupList`): each part
   `Done`, `Waiting`, `Off` or `Needs attention`, with the command that
   fixes it, as `claudeglass status` prints it.
2. **What this tool installed, and what to expect** (`/api/setup`): each
   thing installed, what it does, its token cost and how to undo it, and
   "Remove everything".
3. **Service health** (`/api/health`, `renderHealth`): status, version,
   "Code on disk" (the same as running, or when it changed and to which
   version), last scan, the watcher's counts and recent errors.
4. **Claude Code's own cost record** (`cost_record`, mapped here): its
   cost for each session against ClaudeGlass's for the same replies, with
   the stopped replies and unlogged requests that explain part of any
   difference, as `claudeglass check cost-record` reports it. Then any
   report section no other view claims (`SECTION_PAGE_MAP`'s fallback).
5. `/api/diagnostics`: whether the hook and the status line work, then
   the parse-quality counters, matching the CLI report's Diagnostics.
   The hook and status line rows sit under "Your setup and every
   session, every project", since they cover everything whichever
   project is picked. The counters sit under "Read in this window".

### Glossary › Terms

**Answers:** "What does this word mean?" The same for every window.

`GLOSSARY` in `links.js`, word for word the README's glossary (44 terms,
among them Piece of work, Rework, Status check and Plan round). **Find a
term** above the list narrows it as you type: an entry stays when every
word typed is in its term or definition. A status line counts the
matches; with none, the page says so and offers **Show every term**.
Esc empties the field. A `?term=` link clears a filter that hides its
entry.
`?term=<slug>` scrolls to an entry and pulses it. A term a How costs
work card names also carries "Why it matters": the card's rule sentence
(`cardRuleText`), with a link to the card.

### Glossary › How costs work

**Answers:** "How is each kind of token priced, and what does each
change save?"

One card per `COST_CARDS` entry: cache reads, cache writes and lifetime
(TTL), cache rebuilds, model choice, startup context, tool output kept,
conversation summaries, and billing mode. Each states the rule with the
multiplier from your pricing (`priced()`, never a typed number), your
figures for the window, and a link to what acts on it. `?card=<slug>`
scrolls to and pulses a card.

## Components

`ui.js` holds the pieces every page is built from, and `grid.js` the
data grid. Each has a loading, an empty, an error and a stale state.
Every helper builds nodes with `textContent`; server text goes through
`prose()` (see "Linking").

| Component | Helper | What it does |
|---|---|---|
| Button | `button` | a label that says what happens ("Copy prompt"). Primary, quiet, icon-only (with a name) or link. Refuses "Apply ..." |
| Severity chip | `severityChip` | Do this, Worth considering, For your information: an icon and a word |
| Status badge | `statusBadge` | a check's status, the same way. "Worth a look" takes the amber of Worth considering, not the red of Do this |
| Basis chip | `basisChip` | Estimate, At most, Simulated, Calibrated; a measured figure has none |
| Delta chip | `deltaChip` | a change on the previous period, coloured by whether up is good, neutral within 1%. Three times or more reads "3.2 times"; an empty earlier period "None before" |
| Tile | `tile`, `tileRow` | a label, the value at 28px with its unit quieter, then an optional basis chip, delta, hint and sparkline |
| Panel | `panel` | a surface with a hairline border, a header and a body. Never nested |
| Callout | `callout`, `errorNotice` | info, success, warning or critical: a tint, an icon and a label. An error says what happened and offers "Try again" when a retry can help; a `restart_needed` error is titled "ClaudeGlass needs a restart." |
| Empty state | `emptyState` | what happened, why, and what would fill it. Never "No data" |
| Skeleton | `skeleton`, `loadingNode` | grey bars in the shape of what is loading, with a 1.4-second shimmer. `loadingNode` puts what is loading above them in words ("Loading the report…"), which stay when reduced motion stops the shimmer |
| Command block | `commandBlock`, `renderFix` | the ways to make a change as a tab list (a prompt, a dry-run command, a one-session trial), each with Copy, then `fixes.build_fix`'s explainer and `fixes.RESTART_NOTE` |
| Popover | `popoverButton`, `helpButton` | the (i) and (?) help. Closes on Esc, a click outside, or a link inside |
| Tooltip | `attachTooltip` | on hover and focus after 40ms, value first; a text tip is also the element's `aria-describedby` |
| Drawer | `drawer` | a modal `<dialog>` from the right, 560px or 720px, with a title, close and Esc, and optionally "Copy a link to this". Focus stays inside and returns to the opener |
| Toast | `toast` | one at a time, bottom right, `role="status"`. Goes after 3.5 seconds, waiting while hovered or focused |
| Confirm dialog | `confirmDialog` | a native `<dialog>` before a change with a warning |

### Data grid

Every table on every page is `dataGrid`.

- **Cells and sort.** Numbers right-aligned in even-width digits; short
  text stays on one line and sentences wrap. The sort is kept per table
  (`tls:sort:<table>`). Until one is picked, a table the server lists
  A to Z opens biggest first on its lead measure (a total row stays
  last); dated, bucketed and grouped tables keep their order.
- **Lead columns.** A table of more than 8 columns shows its first 7 (or
  its `lead_columns`), with a chooser for the rest (`tls:cols:<table>`)
  and a pinned first column while it scrolls sideways. Headings wrap to
  three lines, a long unit ("list-price $") on a line of its own, so a
  heading grows down rather than across. A table still too wide for its
  box first draws tighter (`.grid-snug`: less padding, a shorter bar),
  which fits every report table at 1280px; only then does it scroll,
  with a shadow at each edge with more to scroll to.
- **Inline bars.** The lead measure carries a thin bar, so a ranking
  needs no chart. A table in `TINT_TABLES` shades values instead.
- **Long tables.** A report table of more than 12 rows opens on its
  first 10, with "Show all N rows"; a grouped table stays whole. A dated
  table listed oldest first (`NEWEST_LAST`) opens on its latest 10 until
  sorted. The fold always takes in the rows an action cites, and an
  evidence link to a hidden row shows them all first.
- **Tall tables.** Past 20 rows a table scrolls in its own box with the
  header pinned. Past 200 only the visible rows are drawn.
- **Row pulse.** An evidence link's row scrolls into view and glows for
  1.2 seconds (`pulseRow`). Under reduced motion the glow holds still.
- **Summaries and notes.** A one-row table with `lead_columns` reads as
  up to four tiles, with **All figures (N)** under them. One or two short
  notes stay in view; more fold into **How these figures are worked out
  (N notes)**, or **How this table is worked out (N notes)** for one
  table's own, so the two don't read alike a few lines apart. A section
  intro the page already opens with isn't repeated, and an empty chart
  says why once, in its box (its summary stays for a screen reader).
- **Placement.** `Table.dashboard`: `keep` shows a table, `advanced` puts
  it in one folded **More tables (N)** per section, and `report` leaves
  it to the CLI report with a note whose buttons open it in the table
  drawer. A table empty for a known reason says it (five-hour blocks on
  API billing).
- **Nothing to show.** A table whose every figure is zero or blank (a
  summary is judged by its tiles) shows the grid's "Nothing to show"
  note, not tiles or rows of zeros (`tableIsEmpty`). A section whose
  tables are all like that is its heading, intro and that one note; one
  whose shown tables are, but whose **More tables** aren't, says it once
  above them.
- **Help and labels.** A column's (?) is a real `<button>` that never
  sorts; on a heading that sorts it leaves the Tab order and **?** opens
  it. The heading's name is its label and unit. Controls every grid has
  end their names with the table's title (an evidence mark, its row's).
  `Table.value_labels` turns raw values such as `top-level` into
  "Main session", with the raw value in `data-raw`.

A section whose table a catalogue chart reads draws that chart between
its intro and its tables. `grid.js` can't import the charts (they draw
their table view with it), so `app.js` hands it `sectionChart` through
`setSectionChart`.

### Search and keyboard shortcuts

**Search** (`palette.js`; Ctrl+K or the Search button) is a modal
`<dialog>` near the top of the window. Its groups:

| Group | Opens |
|---|---|
| Pages | every page and segment |
| Commands | Set window: …, Show all projects, the three themes, Show keyboard shortcuts, Copy prompt: … |
| Recommendations, Checks | the item, selected in its inbox (`?id=`) |
| Work habits | a playbook habit, a prompting habit or the rework section, at its card on Work habits (`?item=`) |
| Sections and tables | a section at its first table; a table where it is shown, or in the table drawer |
| Glossary | terms (`?term=`) and How costs work cards (`?card=`) |
| Recent sessions | the window's 20 newest, found by id, project, or their mode, purpose and app in words; each opens in its drawer |
| Projects | each project, shown on its own |

With nothing typed it lists the pages, then the commands. Each typed
word must match a name or its other words: at the start first, then the
start of a word, inside a word, and last as letters in order with at
most two gaps ("rbld" finds "rebuild"). Each group shows its 8 best, the
best group first, with the typed words in bold. If the clipboard is
refused, Copy prompt opens the recommendation. Search never changes
Claude Code.

The box is an ARIA combobox: focus stays in it while Up, Down, Page Up
and Page Down move `aria-activedescendant` through a `listbox` of
`group`s. Enter opens; Esc or a click outside closes, and focus returns.
The list is `aria-busy` until the window's actions, tables and sessions
arrive, fetched once per window and project. A polite status line gives
the count.

**Shortcuts** (`?` shows them in a sheet):

| Keys | What they do |
|---|---|
| Ctrl+K | Search |
| G, then O, Y, A, S, C, E, H or U | Overview, Your changes, Actions, Spend, Cache, Agents & context, Work habits, Setup (`GO_KEYS`, within 1.5 seconds) |
| `[` and `]` | The previous or next segment |
| J and K | The next or previous item: the Actions inbox, or the first grid whose rows open something. Enter opens it |
| `?` | The shortcut sheet |
| Esc | Closes a drawer, menu, popover, search or the sheet |

A key typed in a text box, pressed while a dialog, menu or popover is
open, or pressed with Ctrl, Alt or the Windows key is left alone (Ctrl+K
apart).

### Service unreachable

When the service stops answering, a callout under the header says so and
retries after 2, 4, 8 and 16 seconds, then every 30 (`RETRY_SECONDS` in
`shell.js`). The last figures stay, dimmed and marked stale. Once the
service answers, the failed loads run again (`retryOnReconnect`) and the
callout goes.

## Charts

`charts.js` is the frame every chart shares; `charts-types.js` draws the
marks. A page draws a chart with one call,
`renderChart(container, key, data, opts)`, and nothing else builds one.
Every chart is inline SVG drawn by d3 from JSON the API already returns.

### The catalogue and the rule for adding a chart

`CHART_SPECS` in `charts.js` is closed at these nine rows.
`tests/test_service_static.py` fails if a row is added or removed without
its own list changing too.

| # | Key | Question (the title) | Data | Form | Where |
|---|---|---|---|---|---|
| 1 | `daily-spend` | Is spend rising, and did my changes move it? | `/api/daily-usage` | stacked columns by agent or model tier, a rule per change | Overview, Spend › Usage |
| 2 | `savings-levers` | Which change saves the most, and how sure is it? | the `carry`, `compaction_sim`, `model_swap` and `waste` totals | horizontal bars, hatched when not measured | Spend › Savings |
| 3 | `summary-point` | Would summarising conversations at a different size cost less? | `compaction_sim.compaction_sim_by_window` | dashed line, "Now" and "Cheapest" marked | Spend › Savings |
| 4 | `session-outliers` | Which sessions are the expensive outliers? | `/api/sessions` | log-scale scatter by work mode, with a time brush | Spend › Sessions |
| 5 | `session-context` | Where in this session did context grow or reset? | `/api/session/<id>` | a line with a marker shape per event, limit events above | the session drawer |
| 6 | `idle-gaps` | Do idle gaps outlast the cache? | `recache.recache_gap_buckets` | histogram with 5-minute and 1-hour rules | Cache › Rebuilds |
| 7 | `lifetime-by-agent` | Which agent types are cheaper on a 1-hour cache lifetime? | `ttl.ttl_break_even_share` | diverging bars around zero | Cache › Lifetime (TTL) |
| 8 | `startup-context` | What fills each agent's context before it starts? | `agent_startup.agent_startup_breakdown` | stacked bars, at most 12 agent types | Agents & context › Subagents |
| 9 | `change-timeline` | Is each reply cheaper since your changes? | `/api/daily-usage` and `/api/impact` | cost per reply a day as dots, a flat line at each period's average between changes, a rule per change with its step | Your changes |

A new chart needs a new row, and a row must pass both tests:

- it shows at a glance what a sorted grid with inline bars can't: a trend
  over time, a distribution against a threshold, the sign across
  entities, a part-to-whole of 8 or fewer parts, or outliers in two
  dimensions;
- it leads somewhere: an action, a drawer or a filtered grid.

A ranking is a grid with an inline bar, never a chart. There are no
pies, donuts, treemaps, gauges, calendar heatmaps, 3D or dual-axis
charts. A chart with fewer than 3 points (`MIN_POINTS`) says so instead
of drawing, except daily spend, where one day is still a reading.

### The frame

Every chart has the same parts, top to bottom:

- the question as its title (`h3`) and a **Show as table** toggle
  (`aria-pressed`) that swaps the plot for a grid of the same rows;
- a summary sentence from the data (`fillSummary`), which is also the
  plot's accessible name;
- a legend when there are 2 or more series, each entry a swatch or the
  marker's shape, so no series relies on colour alone;
- the plot: bars at most 24px thick (`MAX_BAR`) with a 4px rounded end,
  2px lines, hairline gridlines, a 2px gap between stacked parts;
- a note for what the reader needs to trust it, such as "Days run
  midnight to midnight, local time." or why a bar is hatched.

On daily spend, today's column (the service's today, from `period`) is
marked "so far" in the margin above the plot, over the change labels. Its
total counts replies sent on the days drawn, where the Spend tile counts
whole sessions, so the two differ when a session began before the first
day (the tile reads more) or when a window that starts part way through a
day draws the quarter hour before it began (the tile reads less); the
chart's reading says which. Each change label sits right of its
rule, else left, else is cut to fit, so labels never overlap. A day
with several changes has one rule labelled "3 changes", and its tooltip
names each. A chart of one day reads without the busiest day or "the
first day".

Money axes use `moneyAxis`, the chart mirror of `Units.money`: "% of
your weekly usage limit", "list-price $", or plain "$" on the API. Token
axes compact ("1.2M").

### Colour follows the thing, not its place

`ENTITY_COLOURS` fixes a colour per entity, so a new window never
repaints what stays on screen:

| Entity | Colours |
|---|---|
| Agent | main session `--chart-1`, subagents `--chart-3` |
| Model tier | Opus (and Fable) `--chart-1`, Sonnet `--chart-2`, Haiku `--chart-3` |
| Work mode | interactive `--chart-1`, long autonomous run `--chart-2`, overnight `--chart-3`, one-shot `--chart-4`; mixed and not classified are Other |
| Startup part | system prompt, tool definitions, CLAUDE.md, skills listing, tool lists, task prompt and hook context take `--chart-1` to `--chart-7` |
| Context part | conversation `--chart-2`, tool output kept in context `--chart-4`, startup context `--chart-8`, room left and other `--chart-other`. Startup context takes the one slot no startup part uses, and none takes the agent colours |

Anything else is `--chart-other`. A chart never picks colours by rank.
Chart 7 shows a sign, not an entity: an agent type that saves with a
1-hour lifetime is `--div-pos`, one that costs more `--div-neg`.

### Reading a chart

- **Pointer.** A tooltip shows the value, then the label. Every mark has
  a hit area at least 24px across. Clicking a mark that leads somewhere
  (`opts.open`) opens it. On a section chart, `markLeads` sends a mark to
  the first action whose evidence is its row, else to the row below.
- **Keyboard.** The plot is one tab stop. Arrow keys move a cursor from
  mark to mark and read it in the tooltip; Home and End jump to the
  ends; Enter opens the mark; Esc lets go. On the session scatter, Shift
  with the arrows picks a range. A change label on a daily spend chart is
  its own link, the next Tab stop ("<change>, changed on <day>: see what
  it did"). Every other layer is `aria-hidden`.
- **Brush.** On the session scatter, dragging across a time range calls
  `opts.brushed`, so the grid below lists only those sessions.
- **Linked highlight.** A grid given `link: {scope, key(row)}` shares
  hover and focus with the chart's marks of the same scope (a day, a
  session, an agent type) through `highlight` and `listenHighlight` in
  `core.js`. `swatch(row)` puts the entity's colour in the first cell.

### Micro-forms

Not in the catalogue, because each sits inside another component:
`sparkline(values)`, a trend in a tile with no axes; `meter(level)`, a
level out of 5 as segments (`role="meter"`) with the level and status
written beside it; and `habitSparkline(weeks, label)`, the weekly pace
line on a habit card.

## Linking

Every number leads to its evidence, and every table says what it feeds.

- **Evidence links** (`evidence.js`). A recommendation's evidence names a
  report table and a row (`[label, value, "section.table", row_key]`).
  The link opens the view `TABLE_PAGE_MAP` names for the table, else the
  one `SECTION_PAGE_MAP` names for its section, with `?t=&row=`.
  `revealEvidence` waits for the table, opens the More tables or detail
  that hides it, scrolls to the row and pulses it. The scorecard is a
  table in the Overview's folded details, so its areas pulse the same
  way.
- **The table drawer.** A table no page shows (placed `report`, a section
  no page shows such as `savers`, or a table not drawn for this window)
  opens in a drawer (`tableDrawer`): the table, the row pulsed, and
  where else it appears. A test checks every evidence table a rule can
  name resolves one of these ways.
- **Feeds N actions.** `actionIndex()` (`api.js`) indexes the window's
  recommendations by the tables and rows they cite. It reads
  `loadRecommendations()`, one fetch per window and project, shared with
  the badge, the inbox and the Overview. A cited table shows **Feeds N
  actions** by its heading, and each cited row a mark in its first cell;
  both list those actions, each linking to its detail (`?id=<key>`). N
  counts inbox items, so a per-agent rule is one action.
- **Page links in text.** Server text may point at a page with
  `{{page:<page>}}` or `{{page:<page>/<segment>}}`
  ([`docs/writing-help.md`](writing-help.md), "Linking to another
  page"). `prose(text, seen)` renders each as a link named as the
  sidebar names the view, and every place server text shows uses it.
  Where a link can't go (a tooltip, a toast, a grid cell), `plainText`
  gives the page's name, as `pages.plain()` does for the CLI. A token
  naming no page is left as written.
- **Glossary terms.** With a `seen` set, `prose()` finds the words in
  `JARGON` (each a `GLOSSARY` term with its other forms). The first use
  in a card or section becomes a button with a dotted underline that
  opens the definition, with a link to its entry. Page intros, the
  Glossary and popovers show none.
- **How costs work cards.** A section whose figures rest on a price the
  Glossary explains (`SECTION_CARDS` in `grid.js`) ends its help popover
  with a link to that card. The Cache › Rebuilds tiles link there too.
- **Popovers and drawers close on a link** inside them.

## Help and labels

The page title is the one `h1`. Sections are `h2`, tables `h3`, and
nothing goes deeper than `h4`; a table moved to another view takes the
`h2`. The words come from `helptext.py`, applied by `helptext.annotate`:
`Section.intro` under the heading; `Section.help` and `Table.help` in
one (i) popover ("What it shows", "How to read it", "When to act");
`Column.help` behind a column's (?).

## Motion

Motion explains a change and never decorates. Only `transform` and
`opacity` move, and none of it runs under reduced motion or in a hidden
browser tab.

### A new view

`app.js`'s `changeView` runs the route change inside
`document.startViewTransition` only when the browser has it, the view
really changes, motion is welcome (`motionOK()`), the page is visible,
and no dialog is open.

- The old view fades out over 120ms (`--dur-page-out`, `--ease-in`); the
  new one fades in over 220ms (`--dur-page`, `--ease-out`), rising 6px.
- While it runs, `html` has `.view-changing`, which names the views, the
  sidebar, the page header and the toasts. Only the views fade; the rest
  changes at once.
- The old view keeps its place however far the page scrolls for the new
  one (`--view-shift`). Focus and scroll are still `showView`'s.
- While a transition runs, Chromium hit-tests only the page root. So a
  click in those 220ms ends the transition and goes to what is under
  the pointer (`passClickThrough`).
- `html { scroll-behavior: smooth }` applies only when motion is welcome.

### The Overview's entrance

- The headline figures count up over 700ms (`countUp`, expo out): from 0
  the first time, from the last figures shown after a window change.
  Each tile is drawn with its final text first. A timer 100ms after the
  end, or the browser tab being hidden, finishes the count, so the final
  text always stays.
- The daily spend chart draws in 80ms after the figures start.
- The checklist's rows arrive 24ms apart from 160ms (`enterInTurn`,
  `.is-entering` with `--enter-delay`). A seventh row or later arrives
  with the sixth.
- The count-up and the stagger do nothing on a view with no layout box.
  Figures that land after you have left the Overview show as they are.

### A new window: hold and morph

While a new window or project loads, `holdChart` keeps each chart's
last drawing at 0.55 opacity, so nothing jumps. Then `renderChart` keeps
the frame and moves the marks to their new places over 600ms
(`MORPH_MS`), unless there are more than 1,500 (`MAX_MORPH_MARKS`). A
first drawing draws in once over 600ms (`DRAW_IN_MS`). `opts.delay`
holds a draw-in or morph back. A chart resized mid-draw carries on to
the new size in the time it had left; a settled chart redraws at once.
A session timeline resized mid draw-in carries on from as much of its
line as was drawn.

### Reduced motion

Under `prefers-reduced-motion: reduce`:

- every animation and transition takes 0.01ms, and scrolling jumps;
- the skeleton's shimmer stops;
- a pulsed row or block holds at full opacity until the next click or
  key;
- the drawer, toasts and popovers appear without moving;
- view transitions and `.is-entering` are off;
- charts draw and morph with zero duration, and `countUp` leaves the
  final text as drawn.

## Forced colours

Under Windows High Contrast (`@media (forced-colors: active)`) the
system's colours replace the theme, and one block in app.css keeps the
dashboard readable.

Charts keep their own colours (`forced-color-adjust: none` on
`.chart-svg`, `.sparkline` and `.swatch`): a mark's colour and hatching
are what the legend names, and the system's few colours can't keep the
series apart. Around them, axis text and rules take CanvasText,
gridlines GrayText, a linked rule label LinkText, and the keyboard
cursor and brush Highlight. Focus rings are Highlight. Chips, tiles,
panels, menus, popovers, the drawer, tooltips and toasts keep a
CanvasText border. A meter's lit segments are filled and the rest
outlined.

## Copy

Every word the dashboard shows follows
[`docs/writing-help.md`](writing-help.md): short sentences, plain words,
"you", the Words to use table, and places written "Page › Segment".
Nothing says "tab". `tests/test_ui_copy.py` checks the dashboard's own
strings; `tests/test_help_coverage.py` checks the server's help text.

## Data flow

Every view's data comes from `fetch('/api/...')` and the envelope
`docs/api.md` describes. `fetchJson` unwraps `{"ok": true, "data": ...}`,
or the view shows `error.message` inline on `{"ok": false, ...}`; the
API never sends a stack trace. `loadInto` calls a view's render with the
data first and the container second. The first load shows a
`loadingNode`; a refetch (a new window, project or redraw) keeps the
last figures in place, dimmed under an "Updating…" label
(`.is-refreshing`, with `aria-busy`), until the new ones arrive. `postJson` sends ratings, profiles
and capture changes; session tags go through `fetchJson` with `POST`. No
view holds state the server doesn't have, so a reload is always safe.

`loadReport()`, `loadRecommendations()` and `loadQuickActions()` (the
checks) are cached per window and project, keyed by `scopeKey()`, and
kept for 5 minutes and until the browser's day turns over (`reportKept`
in `api.js`). So a tab left open picks up a new local midnight, and a new
change for Since my last change. Search's entries (`loadEntries` in `palette.js`) are cached per window
and project too, in `state.searchPromises`, but with no time limit; a
list that came back empty is fetched again next time. A new window or
project (`scopeChanged` in `app.js`) or **Redraw figures**
(`redrawEverything` in `shell.js`) clears them all.

## Performance

The budget, measured in Chrome at 1440px against a local service with
its report already built:

| Moment | Budget | Measured (median of 9 loads) |
|---|---|---|
| First contentful paint (the `first-contentful-paint` entry) | under 300ms | 44ms |
| Shell ready (`performance.mark("cg-shell-ready")` at the end of `init()`) | under 500ms | 66ms |
| A view already drawn, to its first frame | under 100ms | 19ms to 36ms, the fade included |
| Actions, from the idle prefetch | under 100ms | 23ms to 35ms |

These were taken when the motion work merged. A busy machine reads
slower, so measure on a quiet one: load the page nine times from
`about:blank` (a hash change alone doesn't reload), read the paint entry
and the mark, then time a switch between two views already drawn.

Once the Overview's chart is drawn, `prefetchActions` asks for the
recommendations and the checks while the browser is idle
(`requestIdleCallback` with a 2-second timeout, else half a second
later). Both land in the caches above, so Actions opens without a
fetch.

## Testing

The suite has no headless browser: `urllib.request` and string checks
are enough for a stdlib-only suite. Screenshots and timings are taken by
hand with Playwright against a dev service.

| Test file | Guards |
|---|---|
| `tests/test_service_static.py` | The first-party scans (forbidden substrings, emoji, control characters, inline scripts, "Apply"). A real service with canned JSON: content types, and that the modules fetch every `GET /api/...` route in `docs/api.md`. Imports and no cycles. `PAGES` against the renderers, the heading policy, the section map against `report._SECTION_ORDER`, and the README's page table and glossary against `PAGES` and `GLOSSARY`. The chart catalogue, sources, bar widths, colours and money axes. Evidence links, "Feeds N actions", `prose()`, no "tab" in dashboard text. The pickers, search, shortcuts and many page behaviours |
| `tests/test_ui_tokens.py` | contrast in both themes, the two dark blocks agree, reduced-motion alternatives, `url()` only for fonts, no side-stripe accents, one global focus ring |
| `tests/test_ui_motion.py` | "Motion", "Forced colours" and "Performance" above: the View Transition's guards and timing, the count-up's final text, the stagger's cap, the resize carry-on, the reduced-motion and forced-colours rules, the shell-ready mark and the idle prefetch |
| `tests/test_ui_copy.py` | the dashboard's own words: no banned words, no snake_case, sentences of 25 words at most |
| `tests/test_static_vendor.py` | the vendored d3 and fonts: hashes, nothing unlisted, `.gitattributes`, the wheel, and no call to d3's parsers |

## Modules

| File | Holds |
|---|---|
| `index.html` | the shell: skip link, sidebar, page header, banners and `#views` |
| `theme-boot.js` | a classic script, not a module: sets `data-theme` before the first paint |
| `app.css` | the tokens, the component and page styles, then motion, reduced motion and forced colours |
| `app.js` | the entry point: the router (`resolveRoute`, `changeView`, `showView`, `VIEW_RENDERERS`), the sidebar, the page header, `menuControl`, the theme toggle and `init()` |
| `core.js` | `el`, `clear`, the storage helpers, `state`, `WINDOW_OPTIONS`, `renderedViews`, the `goTo` and project hooks, `onParams`, `highlight` and `listenHighlight` |
| `links.js` | `PAGES`, `viewLabel`, `viewIntro`, `parseHash`, `formatHash`, `scopeParams`, `OLD_TAB_VIEWS`, `SECTION_PAGE_MAP`, `TABLE_PAGE_MAP`, `pageLink`, `tableLink`, `DETAIL_TABLES`, `GLOSSARY`, `JARGON`, `COST_CARDS`, `termLink`, `cardLink`, the `{{page:}}` pattern |
| `format.js` | `formatCell`, `money`, `moneyText`, `moneyNode`, `moneyParts`, `moneyUnit`, `moneyAxis`, `readableAmounts`, `compactNumber`, `signedPercent`, `fraction`, `shortTs`, `relativeTime`, `windowWhen`, `modelName`, `modelNames`, `projectName`, `setKnownProjects` |
| `api.js` | `fetchJson`, `loadInto`, `postJson`, `withWindow`, `scopeKey`, `loadReport`, `loadProjects`, `loadRecommendations`, `loadQuickActions`, `prefetchActions`, `actionIndex`, `findSection`, the figures-as-of stamp, the connection state |
| `ui.js` | the components in the table above, plus `prose`, `countUp`, `enterInTurn` and `motionOK` |
| `grid.js` | `dataGrid`, `pulseRow`, `pulseNode`, `renderTable`, `renderPlacedTables`, `renderMappedSections`, `renderReportBackedSection`, `simpleTable`, `setSectionChart`, `cardRating`, `NEWEST_LAST`, `formatEvidenceValue` |
| `evidence.js` | `openEvidence`, `evidenceList`, `revealEvidence`, `tableDrawer` |
| `charts.js` | `CHART_SPECS`, `fillSummary`, `ENTITY_COLOURS`, axes, tooltip, keyboard reading, the table view, resize, `drawChart`, `holdChart`, `chartError` |
| `charts-types.js` | the eight forms, `renderChart`, `sectionChart`, `sessionContextChart`, `savingsLevers`, `dailyChanges`, `windowSpan`, `changeDay`, `sparkline`, `meter`, `habitSparkline`, `modeColour`, and the map of session words (`SESSION_WORDS`, `sessionWord`, `sessionWordNote`, `sessionWordChoices`) |
| `costs.js` | pricing helpers for Actions, Cache, the Glossary and the Overview's cache tile: `modelIdFor`, `rateFor`, `pricingFacts`, `priced`, `modelSentence`, `avoidableRebuilds`, `cardRuleText` |
| `shell.js` | on every view: the health banner, the status line, the capture banner (with its list of sessions to rate), `RETRY_SECONDS`, `renderHealth`, the setup checklist (`renderSetupCard`, `renderSetupList`) |
| `icons.js` | `icon(name, opts)` and `ICON_NAMES` |
| `palette.js` | `openPalette`, `matchScore`, `GO_KEYS`, `showShortcuts`, `initPalette` |
| `d3.js` | the one door to the vendored d3 |
| `page-*.js` | one renderer per view: `page-overview.js`, `page-changes.js` (Your changes, and the change cards the Overview shares: `renderChangeCards`, `judgedFirst`), `page-actions.js` (with `RULE_AREA`), `page-spend.js` (with the session drawer), `page-cache.js`, `page-agents.js`, `page-habits.js`, `page-setup.js` (Settings and Profiles), `page-capture.js`, `page-data.js`, `page-glossary.js` |
