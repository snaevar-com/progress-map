#!/usr/bin/env python3
"""Render the progress-map board.

Reads a JSON plan from stdin (or from a file path given as the first argument)
and prints one fixed-layout board. The layout is deliberately not configurable:
the point of the board is that it looks the same every time.

    python3 render.py plan.json            in a terminal: ANSI colour and bold
    python3 render.py < plan.json          piped: "chat" style, which is Markdown
    python3 render.py --style plain ...    no colour, no Markdown

Colour: green is done, orange is in progress, red is to do or blocked.

A chat reply cannot carry ANSI colour, so the "chat" style is Markdown: real
headings and bold labels for structure, and small fenced `diff` blocks for the
status rows. Each row starts with a marker (+ done, ! in progress, - to do or
blocked) that a diff highlighter paints green, orange and red. Every row also
carries a symbol and words, so nothing depends on colour alone.
"""
import argparse
import json
import os
import sys
import unicodedata

ROW = 72            # widest a status row may be, so it never wraps in a chat column
BAR = 40            # width of the overall progress bar
NAME_MAX = 44       # phase names are padded to the longest one, up to this

SYMBOL = {"done": "✓", "active": "►", "todo": "○", "blocked": "✗", "skipped": "·"}
# Column-0 marker per row status in the "chat" style (a diff highlighter's cue).
MARK = {"done": "+", "active": "!", "todo": "-", "blocked": "-", "skipped": " "}
# ANSI SGR codes per status. Only the symbol and the bar are coloured in a
# terminal; the text keeps the terminal's own foreground so contrast is never lost.
SGR = {"done": "32", "active": "38;5;208", "todo": "31", "blocked": "1;31", "skipped": "2"}
ALIASES = {
    "done": "done", "complete": "done", "completed": "done", "finished": "done",
    "x": "done", "true": "done",
    "active": "active", "in_progress": "active", "inprogress": "active",
    "doing": "active", "wip": "active", "started": "active", "current": "active",
    "todo": "todo", "pending": "todo", "not_started": "todo", "open": "todo",
    "planned": "todo", "false": "todo",
    "blocked": "blocked", "stuck": "blocked", "waiting": "blocked",
    "skipped": "skipped", "cancelled": "skipped", "canceled": "skipped",
    "dropped": "skipped", "wontdo": "skipped", "n/a": "skipped",
}


def fail(message):
    sys.stderr.write("progress-map: " + message + "\n")
    sys.exit(2)


def dwidth(text):
    """Display width of text in a monospace font."""
    width = 0
    for ch in text:
        if unicodedata.combining(ch):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def clip(text, width):
    """Cut text to at most `width` columns, ending in an ellipsis if cut."""
    if dwidth(text) <= width:
        return text
    out = ""
    for ch in text:
        if dwidth(out + ch) > width - 1:
            break
        out += ch
    return out.rstrip() + "…"


def fit(text, width):
    """Clip, then pad on the right to exactly `width` columns."""
    text = clip(text, width)
    return text + " " * (width - dwidth(text))


def plural(count, word):
    return "%d %s%s" % (count, word, "" if count == 1 else "s")


def one_line(value):
    return " ".join(str(value or "").split())


def norm_status(raw, where):
    if raw is None or raw == "":
        return None
    key = str(raw).strip().lower().replace("-", "_").replace(" ", "_")
    if key not in ALIASES:
        fail("%s: unknown status %r (use done, active, todo, blocked or skipped)"
             % (where, raw))
    return ALIASES[key]


def load(data):
    if not isinstance(data, dict):
        fail("the plan must be a JSON object with a \"phases\" list")
    raw_phases = data.get("phases")
    if not isinstance(raw_phases, list) or not raw_phases:
        fail("\"phases\" must be a non-empty list")

    phases = []
    for i, raw in enumerate(raw_phases, 1):
        if isinstance(raw, str):
            raw = {"name": raw}
        if not isinstance(raw, dict):
            fail("phase %d must be an object or a string" % i)
        name = one_line(raw.get("name"))
        if not name:
            fail("phase %d has no name" % i)

        steps = []
        for j, step in enumerate(raw.get("steps") or [], 1):
            if isinstance(step, str):
                step = {"name": step}
            if not isinstance(step, dict):
                fail("phase %d step %d must be an object or a string" % (i, j))
            step_name = one_line(step.get("name"))
            if not step_name:
                fail("phase %d step %d has no name" % (i, j))
            where = "phase %d step %d" % (i, j)
            steps.append({
                "name": step_name,
                "status": norm_status(step.get("status"), where) or "todo",
                "note": one_line(step.get("note")),
                "next": step.get("next") is True,
            })

        explicit = norm_status(raw.get("status"), "phase %d" % i)
        if steps:
            counted = [s for s in steps if s["status"] != "skipped"]
            total = len(counted)
            done = sum(1 for s in counted if s["status"] == "done")
            open_steps = [s for s in counted if s["status"] != "done"]
            if explicit == "skipped" or not counted:
                status, total, done = "skipped", 0, 0
            elif done == total:
                status = "done"
            elif explicit == "blocked" or all(s["status"] == "blocked" for s in open_steps):
                status = "blocked"
            elif done > 0 or explicit == "active" or any(s["status"] == "active" for s in counted):
                status = "active"
            else:
                status = "todo"
        else:
            status = explicit or "todo"
            total = 0 if status == "skipped" else 1
            done = 1 if status == "done" else 0

        phases.append({
            "n": i, "name": name, "status": status, "steps": steps,
            "total": total, "done": done, "note": one_line(raw.get("note")),
            "next": raw.get("next") is True,
        })

    return one_line(data.get("title")) or "Progress", one_line(data.get("subtitle")), phases


def summarize(phases, expand_all=False, compact=False):
    """Everything both renderers need to know, worked out once."""
    # Progress is counted in steps; a plan with no steps at all counts phases.
    unit = "step" if any(p["steps"] for p in phases) else "phase"
    total = sum(p["total"] for p in phases)
    done = sum(p["done"] for p in phases)
    for p in phases:
        if p["steps"]:
            p["active"] = sum(1 for s in p["steps"] if s["status"] == "active")
        else:
            p["active"] = 1 if p["status"] == "active" else 0
    active = sum(p["active"] for p in phases)

    # Which phases show their steps: where the work is now (or is stuck).
    with_steps = [p for p in phases if p["steps"]]
    if compact:
        expanded = set()
    elif expand_all:
        expanded = set(p["n"] for p in with_steps)
    else:
        expanded = set(
            p["n"] for p in with_steps
            if p["status"] in ("active", "blocked")
            or (p["status"] != "skipped" and any(s["status"] == "blocked" for s in p["steps"])))
        if not expanded:
            upcoming = [p for p in with_steps if p["status"] == "todo"]
            if upcoming:
                expanded.add(upcoming[0]["n"])

    def wants(item, status, wanted):
        if status in ("done", "skipped"):
            return False
        return item["next"] if wanted == "next" else status == wanted

    # An item marked "next": true wins; else the first in-progress, else first todo.
    nxt = None
    for wanted in ("next", "active", "todo"):
        for p in phases:
            if p["steps"]:
                for s in p["steps"]:
                    if wants(s, s["status"], wanted):
                        nxt = {"name": s["name"], "n": p["n"], "phase": p["name"]}
                        break
            elif wants(p, p["status"], wanted):
                nxt = {"name": p["name"], "n": p["n"], "phase": None}
            if nxt:
                break
        if nxt:
            break

    blocked = []
    for p in phases:
        if p["status"] == "skipped":
            continue
        if p["steps"]:
            for s in p["steps"]:
                if s["status"] == "blocked":
                    blocked.append({"name": s["name"], "note": s["note"], "n": p["n"]})
        elif p["status"] == "blocked":
            blocked.append({"name": p["name"], "note": p["note"], "n": p["n"]})

    return {
        "unit": unit, "total": total, "done": done, "active": active,
        "expanded": expanded, "next": nxt, "blocked": blocked,
        "complete": bool(total) and done == total,
    }


def cells(done, active, total, width):
    """Split a bar of `width` cells into (done, in progress, left)."""
    if total <= 0:
        return 0, 0, width
    d = done * width // total
    if done and d == 0:
        d = 1                    # some progress never looks like none
    a = (done + active) * width // total - done * width // total
    if active and a == 0:
        a = 1
    room = width - (1 if total - done - active > 0 else 0)   # unfinished never looks finished
    while d + a > room:
        if a > 1 and a >= d:
            a -= 1
        elif d > 1:
            d -= 1
        else:
            a -= 1
    return d, a, width - d - a


def with_note(name, note, room):
    """Fit "name — note" into `room` columns, cutting the name before the note."""
    if not note:
        return clip(name, room)
    tail = " — " + note
    if dwidth(name) + dwidth(tail) <= room:
        return name + tail
    if room - dwidth(tail) >= 12:
        return clip(name, room - dwidth(tail)) + tail
    name = clip(name, max(room // 2, 12))
    return name + clip(tail, max(room - dwidth(name), 1))


def build(title, subtitle, phases, v, show_all=False):
    """The board as a list of blocks, each said once and in the same order every time:

    ("title", text) ("meta", text) ("section", text) ("label", bold, tail)
    ("rows", [(status or None, symbol, text), ...]) ("next", label, text)
    """
    unit, total, done, active = v["unit"], v["total"], v["done"], v["active"]
    stuck = len(v["blocked"])
    doc = [("title", title)]
    if subtitle:
        doc.append(("meta", subtitle))

    # Totals. The count lines double as the legend for the symbols and colours.
    d, a, left = cells(done, active, total, BAR)
    counts = [("done", done, "done"), ("active", active, "in progress"),
              ("todo", total - done - active - stuck, "to do")]
    if stuck:
        counts.append(("blocked", stuck, "blocked"))
    digits = max(len(str(n)) for _, n, _ in counts)
    rows = [(None, "", [("█" * d, "done"), ("▓" * a, "active"), ("░" * left, "todo")])]
    rows += [(st, SYMBOL[st], "%*d %s" % (digits, n, word)) for st, n, word in counts]
    doc.append(("rows", rows))

    # Every phase on one line: number, name, steps done out of steps in it.
    shown = [p for p in phases if show_all or p["status"] != "skipped"]
    if shown:
        doc.append(("section", "Phases"))
        width = min(max(dwidth(p["name"]) for p in shown), NAME_MAX)
        rows = []
        for p in shown:
            count = "%d/%d" % (p["done"], p["total"]) if p["steps"] and p["total"] else ""
            text = "%2d  %s  %s" % (p["n"], fit(p["name"], width), count)
            if p["note"]:
                text = with_note(text.rstrip(), p["note"], ROW - 3)
            rows.append((p["status"], SYMBOL[p["status"]], text.rstrip()))
        doc.append(("rows", rows))

    # Open phases: what is still ahead in each, finished steps folded into the label.
    opened = [p for p in shown if p["n"] in v["expanded"]]
    if opened:
        doc.append(("section", "Open phases"))
    for p in opened:
        doc.append(("label", "%d · %s" % (p["n"], p["name"]),
                    " · %d of %d done" % (p["done"], p["total"])))
        rows = []
        for s in p["steps"]:
            if s["status"] in ("done", "skipped") and not show_all:
                continue
            rows.append((s["status"], SYMBOL[s["status"]],
                         with_note(s["name"], s["note"], ROW - 3)))
        if rows:
            doc.append(("rows", rows))

    # The one thing to pick up next.
    nxt = v["next"]
    if v["complete"]:
        doc.append(("next", "Done", "all %s complete" % plural(total, unit)))
    elif nxt:
        where = "phase %d" % nxt["n"] + (", " + nxt["phase"] if nxt["phase"] else "")
        doc.append(("next", "Next", "%s · %s" % (nxt["name"], where)))
    return doc


def md(text):
    """Escape the characters Markdown would read as formatting."""
    return "".join("\\" + ch if ch in "\\`*_[]<>" else ch for ch in text)


def emit(doc, style):
    """Chat style is Markdown; ansi and plain are the same board for a terminal."""
    def sgr(code, text):
        return "\033[%sm%s\033[0m" % (code, text) if style == "ansi" and text else text

    out = []
    for block in doc:
        kind = block[0]
        if kind == "title":
            out += ["## " + md(block[1])] if style == "chat" else [sgr("1", block[1].upper())]
        elif kind == "meta":
            out.append(md(block[1]) if style == "chat" else block[1])
        elif kind == "section":
            out += ["", "### " + md(block[1])] if style == "chat" \
                else ["", sgr("1;4", block[1].upper())]
        elif kind == "label":
            out += ["", "**%s**%s" % (md(block[1]), md(block[2]))] if style == "chat" \
                else ["", sgr("1", block[1]) + block[2]]
        elif kind == "next":
            out += ["", "**%s:** %s" % (block[1], md(block[2]))] if style == "chat" \
                else ["", sgr("1", block[1] + ":") + " " + block[2]]
        elif kind == "rows":
            if style == "chat":
                out += ["", "```diff"]
            elif out and out[-1] != "":
                out.append("")
            for status, symbol, body in block[1]:
                if isinstance(body, list):          # the bar: coloured cell by cell
                    text = "".join(sgr(SGR[look], cells_) for cells_, look in body)
                    symbol_text = ""
                else:
                    text = body
                    symbol_text = sgr(SGR[status], symbol) + "  " if symbol else ""
                gutter = (MARK.get(status, " ") + " ") if style == "chat" else "  "
                out.append((gutter + symbol_text + text).rstrip())
            if style == "chat":
                out.append("```")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description="Render the progress-map board.")
    parser.add_argument("plan", nargs="?", help="JSON plan file (default: stdin)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true",
                       help="open every phase and list every step, finished and skipped included")
    group.add_argument("--compact", action="store_true",
                       help="phases only, no steps")
    parser.add_argument("--style", choices=("chat", "ansi", "plain"),
                        help="chat: Markdown with diff blocks (default when piped); "
                             "ansi: terminal colour (default on a terminal); plain: neither")
    args = parser.parse_args()

    try:
        if args.plan:
            with open(args.plan, encoding="utf-8") as handle:
                data = json.load(handle)
        else:
            data = json.load(sys.stdin)
    except (OSError, ValueError) as error:
        fail("could not read the plan: %s" % error)

    style = args.style
    if not style:
        on_terminal = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        style = "ansi" if on_terminal else "chat"

    title, subtitle, phases = load(data)
    view = summarize(phases, args.all, args.compact)
    sys.stdout.write(emit(build(title, subtitle, phases, view, args.all), style) + "\n")
    if style == "chat":
        # Chat style is read by an assistant, which tends to assume the person saw this
        # output. They did not: say so where it will be read, on stderr so stdout stays
        # a clean board.
        sys.stdout.flush()
        sys.stderr.write(
            "\n[progress-map] The user cannot see this output. Paste the board above into "
            "your reply exactly as printed, starting at its heading, before anything else. "
            "Then at most three lines of notes.\n")


if __name__ == "__main__":
    main()
