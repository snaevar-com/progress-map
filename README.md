# progress-map

A [Claude Code](https://claude.com/claude-code) skill for projects built in phases. Ask
"what's left?" and get one board showing what is done, what is in progress, what is to
do, and what to pick up next.

The board has the same layout every time, so after the first look you can read it in a
couple of seconds.

> ## Invoice sync
> source: PLAN.md
>
> ```diff
>   █████████████████▓▓▓░░░░░░░░░░░░░░░░░░░░
> + ✓  7 done
> ! ►  1 in progress
> - ○  7 to do
> - ✗  1 blocked
> ```
>
> ### Phases
>
> ```diff
> + ✓   1  Foundation  3/3
> + ✓   2  Data model  2/2
> ! ►   3  API layer   2/5
> - ○   4  Frontend    0/4
> - ○   5  Deploy      0/2
> ```
>
> ### Open phases
>
> **3 · API layer** · 2 of 5 done
>
> ```diff
> ! ►  Rate limiting
> - ○  Webhooks
> - ✗  Billing hooks — waiting on sandbox keys
> ```
>
> **Next:** Rate limiting · phase 3, API layer

Green is done, orange is in progress, red is to do or blocked. Every phase gets one line;
only the phases being worked on, or holding something blocked, are opened up below.

## Install

In Claude Code:

```
/plugin install progress-map --marketplace snaevar-com/progress-map
```

That one-step form needs Claude Code 2.1.275 or later. On older versions, use two steps:

```
/plugin marketplace add snaevar-com/progress-map
/plugin install progress-map@progress-map
```

Or install it as a plain personal skill, without the plugin system:

```bash
git clone https://github.com/snaevar-com/progress-map.git ~/.claude/skills/progress-map
```

The only requirement is `python3` (3.9 or newer). There is nothing else to set up.

The first time it runs, Claude Code asks permission for two things: running the bundled
`render.py` with `python3`, and writing the plan it read to `~/.progress-map/`. Allow
both once and later boards appear without prompts.

## Use

In any project, ask in your own words:

- "what's left?"
- "where are we in the plan?"
- "show me the phases"

Or call it by name from the `/` menu. Ask for "the full breakdown" to open every phase
and list every step, or "just the phases" for the shortest view.

## How it works

1. **It finds the plan.** A file you point at, a plan agreed in the conversation,
   `PLAN.md`, `ROADMAP.md`, `TODO.md` and similar, or your tracker.
2. **It checks what is really done.** A ticked checkbox is not trusted on its own; it
   takes a quick look at the code. A step whose file is missing or is only a stub is
   shown as not done, with a line under the board saying so.
3. **It draws the board** with a bundled script, never by hand, which is why the layout
   never drifts.

### When there is no written plan

A lot of real work has no plan file, only a ticket, a few sessions and some pull
requests. The skill then builds the phases from what exists, marks the board
`source: inferred`, and saves them to `~/.progress-map/<name>.json`. Later boards
reuse that saved map and only update the statuses, so the phases stay the same from one
session to the next.

## Reading the board

| Mark | Meaning |
|------|---------|
| `✓` | done |
| `►` | in progress |
| `○` | to do |
| `✗` | blocked, with the reason beside it |

- The first block is the totals; its count lines double as the legend. The bar is all
  steps: `█` done, `▓` in progress, `░` the rest.
- **Phases** has one row per phase, ending in steps done out of steps in that phase.
- **Open phases** lists what is still ahead in each phase being worked on.
- **Next** is the one step to pick up now.
- There is no percentage on purpose. Steps are not equal in size, so a percentage would
  claim a precision that a step count cannot back up.

The colors come from `diff` code blocks: the `+`, `!` and `-` at the start of a row are
what the highlighter paints. Every row also has a symbol and words, so nothing depends on
color alone. If your client does not color the rows, ask for the plain version.

## The renderer on its own

`scripts/render.py` takes a JSON plan and prints the board. In a terminal it uses real
colors and bold; piped, it prints the Markdown shown above.

```bash
python3 scripts/render.py plan.json
python3 scripts/render.py plan.json --all        # every phase open, every step listed
python3 scripts/render.py plan.json --compact    # phases only
python3 scripts/render.py plan.json --style plain
```

A minimal plan:

```json
{
  "title": "Invoice sync",
  "subtitle": "source: PLAN.md",
  "phases": [
    {"name": "API layer", "steps": [
      {"name": "Auth endpoints", "status": "done"},
      {"name": "Rate limiting", "status": "active"},
      {"name": "Billing hooks", "status": "blocked", "note": "waiting on sandbox keys"},
      "Webhooks"
    ]},
    {"name": "Deploy", "status": "todo"}
  ]
}
```

The full format is in [SKILL.md](SKILL.md) and the terms are defined in
[GLOSSARY.md](GLOSSARY.md).

## Update and remove

Installed as a plugin: open `/plugin`, go to Installed, and choose Update now or
Uninstall.

Installed with `git clone`:

```bash
git -C ~/.claude/skills/progress-map pull
```

To remove it, delete `~/.claude/skills/progress-map`. Saved maps live in
`~/.progress-map/` and can be deleted at any time.

## License

[MIT](LICENSE)
