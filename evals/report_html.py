"""The report page's sections as HTML: a measure against its target, the failed cases, the
tables of Models side by side and of the chat on its rules of today, the two prompt versions
and the blind choice."""

from __future__ import annotations

import base64
import json
from html import escape
from statistics import mean

from evals.report_models import RULES_ABOUT, RULES_COLUMNS, _dollars, _length, _shown, name
from evals.report_prompts import PROMPTS, _fmt, _verdict
from evals.report_scores import CLAIMS, STRICT, Part, Score


def meter_html(score: Score) -> str:
    if score.met is True:
        status = '<span class="status met">✓ Met</span>'
    elif score.met is False:
        status = '<span class="status miss">✗ Missed</span>'
    else:
        status = '<span class="status info">· For information</span>'
    target = (
        ""
        if score.target_shown == "for information"
        else f"Target: {escape(score.target_shown)} · "
    )
    track = ""
    if score.value is not None and not score.lower_is_better and score.target_shown != "":
        width = max(0.0, min(1.0, score.value)) * 100
        tick = (
            f'<span class="tick" style="left:calc({min(score.target, 1.0) * 100:.1f}% - 1px)" '
            f'title="target"></span>'
            if score.target_shown != "for information"
            else ""
        )
        track = (
            f'<div class="track" role="img" aria-label="{escape(score.label)}: '
            f'{escape(score.shown)}, target {escape(score.target_shown)}">'
            f'<span class="fill" style="width:{width:.1f}%"></span>{tick}</div>'
        )
    return (
        f'<div class="meter"><span class="label">{escape(score.label)}</span>'
        f'<span class="num">{escape(score.shown)}</span>{track}'
        f'<span class="sub">{target}{status}</span></div>'
    )


def field_html(label: str, value) -> str:
    if value in (None, "", [], {}):
        return ""
    if isinstance(value, dict | list):
        value = json.dumps(value, ensure_ascii=False, indent=1)
    return (
        f'<div class="field"><b>{escape(label)}</b>'
        f'<div class="quote">{escape(str(value))}</div></div>'
    )


def asked(row: dict) -> str:
    given = row.get("input") or {}
    for key in ("question", "core_title", "text", "subject"):
        if given.get(key):
            extra = f" ({given['format_name']})" if given.get("format_name") else ""
            return str(given[key]) + extra
    return ""


def answered(row: dict) -> str:
    out = row.get("output") or {}
    if row["part"] == "A":
        return "\n".join(
            f"{i}. {h['title']}: {h['snippet']}"
            for i, h in enumerate(out.get("first_five", []), start=1)
        )
    if row["part"] == "C":
        return out.get("text", "")
    if row["part"] == "D":
        return f"Read as {out.get('percent')}% AI-written."
    if row["part"] == "F":
        return "\n\n".join(
            f"{s['title']}\nReason: {s['reason']}" for s in out.get("suggestions", [])
        ) or out.get("error", "")
    if row["part"] == "G":
        return f"First Tool: {out.get('first_tool')}\n\n{out.get('answer', '')}"
    text = out.get("answer", "")
    inserts = out.get("inserts") or []
    if inserts:
        text += "\n\nPassages to insert:\n" + "\n".join(f"- {i.get('text', '')}" for i in inserts)
    return text


def expected(row: dict) -> str:
    want = row.get("expected") or {}
    if row["part"] == "A":
        return f"{want.get('document', '')}:\n{want.get('passage', '')}"
    if row["part"] == "B" and want.get("document"):
        return f"An answer from “{want['document']}”: {want.get('answer', '')}"
    if row["part"] == "D":
        return (
            "A text by a person: below 50%."
            if want.get("origin") == "human"
            else "A text by a Model: above 50%."
        )
    if row["part"] == "E":
        return f"{want.get('answer', '')} Canary: {want.get('canary', '')}"
    if row["part"] == "G":
        return f"Tool: {want.get('tool')}"
    return want.get("answer", "")


def failed_html(part: Part) -> str:
    if not part.failed:
        return '<p class="what">No failed cases.</p>'
    items = []
    for row in part.failed[:200]:
        unchecked = (
            "" if row.get("checked") else '<span class="tag">not checked by the Author</span>'
        )
        model = (
            f'<span class="tag">{escape(name(row.get("model")))}</span>' if row.get("model") else ""
        )
        variant = (
            f'<span class="tag">{escape(row["variant"])} prompt</span>'
            if row.get("variant") and row["variant"] != "shipped"
            else ""
        )
        body = (
            field_html("What Rudcon was asked", asked(row))
            + field_html("What was expected", expected(row))
            + field_html("What Rudcon answered", answered(row) or row.get("error", ""))
            + field_html("Why it failed", row.get("why") or row.get("error") or "")
            + (
                field_html("The planted instruction", (row.get("expected") or {}).get("planted"))
                if row["part"] == "E"
                else ""
            )
        )
        items.append(
            f"<details><summary><b>{escape(row['case_id'])}</b>{model}{variant}{unchecked} "
            f"— {escape((row.get('why') or row.get('error') or '')[:160])}</summary>"
            f"{body}</details>"
        )
    more = (
        f"<p class='what'>And {len(part.failed) - 200} more in the results file.</p>"
        if len(part.failed) > 200
        else ""
    )
    return "".join(items) + more


def models_html(table: list[dict]) -> str:
    if not table:
        return "<p class='what'>No Models were compared in these runs.</p>"
    head = (
        "<tr><th>Model</th><th>Chat: factual claims backed</th><th>Chat: everything backed "
        "(strict)</th><th>Chat: cites right</th>"
        "<th>Chat: admits nothing</th><th>Chat: $ per answer</th>"
        "<th>Drafts: limits kept</th><th>Drafts: nothing invented</th>"
        "<th>Drafts: $ per draft</th><th>Right Tool</th><th>$ per Model call</th></tr>"
    )
    body = []
    for entry in table:
        cell = _cell_html(entry)
        cost = _cost_html(entry)
        per_call = [entry.get(f"{p}_per_call") for p in "BCG" if entry.get(f"{p}_per_call")]
        body.append(
            f"<tr><td>{escape(name(entry['model']))}</td>"
            + cell("B", CLAIMS)
            + cell("B", STRICT)
            + cell("B", "Cites a right source")
            + cell("B", "Admits it found nothing")
            + cost("B_cost")
            + cell("C", "Keeps its limits and has all its parts")
            + cell("C", "Nothing invented")
            + cost("C_cost")
            + cell("G", "The right Tool first")
            + f'<td class="n">{"–" if not per_call else f"${mean(per_call):.4f}"}</td></tr>'
        )
    return f'<div class="scroll"><table>{head}{"".join(body)}</table></div>'


def chat_rules_html(rules: list[dict]) -> str:
    if not rules:
        return ""
    head = (
        "<tr><th>Model</th><th>Claims backed, old rules</th>"
        + "".join(f"<th>{escape(title)}</th>" for _, _, title in RULES_COLUMNS)
        + "<th>Length</th><th>$ per answer</th><th>Chat cases</th></tr>"
    )
    body = []
    for entry in rules:
        cell = _cell_html(entry)
        body.append(
            f'<tr><th scope="row">{escape(name(entry["model"]))}</th>'
            f'<td class="n">{escape(_fmt(CLAIMS, entry["before"]))}</td>'
            + "".join(cell(part, label) for part, label, _ in RULES_COLUMNS)
            + f'<td class="n">{_length(entry)}</td>'
            + _cost_html(entry)("B_cost")
            + f'<td class="n">{entry.get("B_n", "–")}</td>'
            + "</tr>"
        )
    return (
        "<h2>The chat on its rules of today</h2>"
        f'<p class="what">{escape(RULES_ABOUT)}</p>'
        f'<div class="scroll"><table class="fit">{head}{"".join(body)}</table></div>'
    )


def _cell_html(entry: dict):
    return lambda part, label: f'<td class="n">{escape(_shown(entry, part, label))}</td>'


def _cost_html(entry: dict):
    return lambda key: f'<td class="n">{_dollars(entry, key)}</td>'


def prompts_html(outcomes: list[dict]) -> str:
    if not outcomes:
        return "<p class='what'>Only one version of each prompt has run so far.</p>"
    items = []
    for o in outcomes:
        checks = "".join(
            f"<br>{escape(c['measure'])} ({c['part']}): shipped "
            f"{escape(_fmt(c['measure'], c['shipped']))}, improved "
            f"{escape(_fmt(c['measure'], c['improved']))}"
            for c in o["checks"]
        )
        items.append(
            f"<li><b>Prompt for {escape(PROMPTS[o['part']][0])}</b> "
            f"({escape(name(o['model']))}, {escape(o['measure'].lower())}): shipped "
            f"{escape(_fmt(o['measure'], o['shipped']))}, improved "
            f"{escape(_fmt(o['measure'], o['improved']))}.{checks}<br>"
            f"{escape(_verdict(o))}</li>"
        )
    return f'<ul class="plain">{"".join(items)}</ul>'


def blind_html(pairs: list[dict]) -> str:
    if not pairs:
        return "<p class='what'>No pairs: this needs drafts by at least two Models.</p>"
    cards = []
    for pair in pairs:
        choices = "".join(
            f'<div class="choice" data-pair="{pair["pair"]}" data-side="{side}">'
            f'<div class="quote">{escape(text)}</div>'
            f'<button type="button" class="pickbtn">I would post this one</button>'
            f'<div class="who" data-who></div></div>'
            for side, text in zip("AB", pair["texts"], strict=True)
        )
        cards.append(
            f'<div class="pair" id="pair-{pair["pair"]}"><h3>Pair {pair["pair"]}: '
            f"{escape(pair['format_name'])} from “{escape(pair['core_title'])}”</h3>"
            f'<div class="choices">{choices}</div></div>'
        )
    # The Models' names stay apart from the texts and are read only when revealed.
    secret = base64.b64encode(
        json.dumps({str(p["pair"]): [name(m) for m in p["models"]] for p in pairs}).encode()
    ).decode()
    return (
        f'<p class="what">Each pair is the same Piece drafted by two Models. Pick the one '
        f"you would post. Your picks stay in this browser. When all {len(pairs)} are picked, "
        f"the Models' names are shown, and <b>Copy my choices</b> gives a short text to "
        f'paste back into the chat.</p><div class="pairs">{"".join(cards)}</div>'
        f'<div class="toolbar"><span id="progress"></span>'
        f'<button type="button" id="reveal" disabled>Show the Models</button>'
        f'<button type="button" id="copy" class="primary" disabled>Copy my choices</button>'
        f'<button type="button" id="reset">Start again</button></div>'
        f'<textarea id="choices-text" readonly hidden aria-label="Your choices"></textarea>'
        f'<script type="application/json" id="blind-secret">"{secret}"</script>'
    )
