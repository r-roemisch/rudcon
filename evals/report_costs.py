"""What the Evaluation cost, for the report: each run, and the cases of each part per Model."""

from __future__ import annotations

from collections import defaultdict
from html import escape
from statistics import mean

from evals.report_models import name
from evals.report_scores import done


def ran_beside(run: dict, runs: list[dict]) -> bool:
    """Whether another run was going at the same time."""
    start, end = run.get("started_at") or "", run.get("finished_at") or "9"
    return any(
        other is not run
        and (other.get("started_at") or "") < end
        and start < (other.get("finished_at") or "9")
        for other in runs
    )


def run_cost(run: dict, runs: list[dict]) -> float:
    """What one run cost. `spent_usd` is what the key used while the run went, so for a run
    beside others it holds their spending too: such a run counts what it measured itself. A
    run that never closed its budget counts its cases."""
    budget = run.get("budget") or {}
    if not budget:
        return sum((r.get("cost") or {}).get("total_usd", 0) for r in run.get("cases", []))
    if ran_beside(run, runs) and budget.get("measured_usd") is not None:
        return budget["measured_usd"]
    return budget.get("spent_usd", 0)


def costs_html(runs: list[dict], rows: list[dict]) -> str:
    lines = []
    for run in runs:
        budget = run.get("budget") or {}
        stopped = f" It stopped early: {run['stopped']}" if run.get("stopped") else ""
        beside = (
            " It ran beside other runs, so this is what it measured itself."
            if budget and ran_beside(run, runs)
            else ""
        )
        whole = (
            "paid with the Author's own key, whose round had then spent"
            if budget.get("own_key")
            else "the whole Evaluation had then spent"
        )
        then = (
            f"; {whole} ${budget['evaluation_total_usd']:.4f} of "
            f"${budget.get('ceiling_usd', 35):.2f}"
            if budget.get("evaluation_total_usd") is not None
            else ""
        )
        limit = f" of its ${budget['limit_usd']:.2f} limit" if budget.get("limit_usd") else ""
        lines.append(
            f"<li><b>{escape(run['run_id'])}</b>: ${run_cost(run, runs):.4f}{limit}{then}."
            f"{beside}{escape(stopped)}</li>"
        )
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in done(rows):
        grouped[(row["part"], row.get("model"))].append(row)
    table = [
        "<tr><th>Part</th><th>Model</th><th>Cases</th><th>Rudcon $ per case</th>"
        "<th>Grader $ per case</th><th>Model calls per case</th></tr>"
    ]
    for (part, model), mine in sorted(grouped.items(), key=lambda x: (x[0][0], x[0][1] or "")):
        table.append(
            f"<tr><td>{part}</td><td>{escape(name(model))}</td><td class='n'>{len(mine)}</td>"
            f"<td class='n'>${mean(r['cost']['rudcon_usd'] for r in mine):.4f}</td>"
            f"<td class='n'>${mean(r['cost']['grader_usd'] for r in mine):.4f}</td>"
            f"<td class='n'>{mean(r['cost']['calls'] for r in mine):.1f}</td></tr>"
        )
    return (
        f'<ul class="plain">{"".join(lines)}</ul><div class="scroll"><table>'
        f"{''.join(table)}</table></div>"
    )
