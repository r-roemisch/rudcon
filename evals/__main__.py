"""The Evaluation's commands. See evals/README.md, or run with --help."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from evals import budget as budget_module
from evals import cases, golden, meter, report, runner, workspace
from evals.budget import Budget, BudgetStop
from evals.env import EvalError, read_own_key, read_temp_key
from rudcon.config import PROJECT_ROOT
from rudcon.llm.catalogue import load
from rudcon.logs import redact

# What one call of the writer may cost at most, for the budget check before it.
WRITER_CALL_USD = 0.06


def _models(text: str) -> tuple[str, ...]:
    if not text:
        return ()
    if text == "compared":
        return runner.COMPARED
    return tuple(m.strip() for m in text.split(",") if m.strip())


OWN_ROUND_NOTE = (
    "Paid with the Author's own key. The temporary key ended on 23 November 2026 at 13:33 "
    "CET; at 14:35 the Author allowed up to $0.50 of their own key for this one "
    "measurement, the search set-ups of part A, which were built after the key had ended."
)
OWN_ROUND_STRENGTH_NOTE = (
    "How strong a match is was measured on 13 December 2026, in the round on the Author's "
    "own key that the Author opened on 23 November 2026 for part A (up to $0.50): the Author "
    "allowed up to $0.05 of it for this one measurement, built after a review of the code "
    "(docs/review.md)."
)


def _own_round_notes(setups: tuple[str, ...]) -> tuple[str, ...]:
    """What the report says about a command paid with the Author's own key, by what it
    measured."""
    notes = []
    if any(setup != runner.STRENGTH for setup in setups):
        notes.append(OWN_ROUND_NOTE)
    if runner.STRENGTH in setups:
        notes.append(OWN_ROUND_STRENGTH_NOTE)
    return tuple(notes)


def _parts(text: str) -> tuple[str, ...]:
    chosen = tuple(p.strip().upper() for p in text.split(",") if p.strip())
    unknown = [p for p in chosen if p not in runner.PARTS]
    if unknown:
        raise EvalError(f"Unknown part(s) {', '.join(unknown)}; the parts are A to G.")
    return chosen


def _setups(text: str) -> tuple[str, ...]:
    chosen = tuple(s.strip().lower() for s in text.split(",") if s.strip())
    unknown = [s for s in chosen if s not in (*runner.SEARCH_SETUPS, runner.STRENGTH)]
    if unknown or not chosen:
        raise EvalError(
            f"Unknown search set-up(s) {', '.join(unknown) or '(none named)'}; the set-ups are "
            f"{', '.join(runner.SEARCH_SETUPS)}, and {runner.STRENGTH} measures how strong a "
            "match is."
        )
    return chosen


def _path(text: str) -> Path:
    path = Path(text)
    return path if path.is_absolute() else PROJECT_ROOT / path


async def cmd_golden(args) -> None:
    key = read_temp_key()
    budget = await Budget.open(key, args.limit)
    run_id = f"golden-{workspace.stamp()}"
    workspace.open_copy(run_id, key)
    meter.install()
    meter.clear_callbacks()
    meter.on_cost(budget.record)
    sizes = golden.small_sizes(args.cases_per_part) if args.cases_per_part else golden.full_sizes()

    async def write(model, messages, purpose, json_mode, max_tokens):
        await budget.check(WRITER_CALL_USD)
        return await golden.rudcon_writer(model, messages, purpose, json_mode, max_tokens)

    out = _path(args.out)
    try:
        kinds = tuple(k.strip().upper() for k in args.kinds.split(",") if k.strip())
        about = await golden.make_all(
            out, sizes, writer=args.writer, seed=args.seed, write=write, kinds=kinds
        )
        print(f"\nThe Golden set is in {out}: {about['counts']}. CHECK.md lists the sample.")
    except BudgetStop as stop:
        print(f"\nStopped: {stop} The parts finished so far are in {out}.")
    spent = await budget.close()
    print(
        f"Spent ${spent['spent_usd']:.4f}; the Evaluation in all: "
        f"${spent['evaluation_total_usd']:.4f} of ${spent['ceiling_usd']:.2f}."
    )


async def cmd_run(args) -> None:
    from evals import scoring  # needs the `eval` extra (Ragas)

    parts = _parts(args.parts)
    if args.own_key and any(part not in budget_module.OWN_ROUND_PARTS for part in parts):
        raise EvalError(
            "The Author's own key pays for part A only: the search set-ups, and how strong a "
            "match is (a round allowed on 23 November 2026, up to "
            f"${budget_module.OWN_ROUND_USD:.2f}). Run it with --parts A."
        )
    key = read_own_key() if args.own_key else read_temp_key()
    models = _models(args.models)
    catalogue_ids = set(load().models) | {workspace.SONNET_ALIAS}
    missing = [m for m in models if m not in catalogue_ids]
    if missing:
        raise EvalError(f"Not in the Model catalogue: {', '.join(missing)}.")
    golden_dir = _path(args.golden)
    found = cases.usable(cases.read_all(golden_dir))
    if args.max_cases:
        found = {kind: items[: args.max_cases] for kind, items in found.items()}
    if not any(found.values()):
        raise EvalError(f"There is no Golden set in {golden_dir}; make one with `golden` first.")
    if args.own_key:
        budget = await Budget.open_own_round(key, args.limit)
    else:
        budget = await Budget.open(key, args.limit)
    label = args.label or ("smoke" if args.smoke else "run")
    run_id = f"{workspace.stamp()}-{label}"
    workspace.open_copy(run_id, key)
    spec = load().models
    grader = scoring.make_grader(
        runner.GRADER, key, accepts_temperature=spec[runner.GRADER].temperature
    )
    second = scoring.make_grader(
        runner.SECOND_GRADER, key, accepts_temperature=spec[runner.SECOND_GRADER].temperature
    )
    setups = _setups(args.search_setups)
    notes = tuple(args.note) + (_own_round_notes(setups) if args.own_key else ())
    options = runner.Options(
        parts=parts,
        models=models,
        adapt_prompt=args.adapt_prompt,
        suggest_prompt=args.suggest_prompt,
        chat_prompt=args.chat_prompt,
        concurrency=args.concurrency,
        # Part A is scored by code alone: the round on the Author's own key grades nothing.
        second_grading=0 if args.own_key else args.second_grading,
        judge=args.judge,
        suggest_model=args.suggest_model,
        second_opinion=args.second_opinion,
        search_setups=setups,
        notes=notes,
        label=label,
        smoke=args.smoke,
    )
    results_path = _path(args.results) / f"{run_id}.json"
    run = runner.Runner(
        run_id, found, options, budget, grader, results_path, key=key, second_grader=second
    )
    print(
        f"Run {run_id}: parts {', '.join(options.parts)}; Models "
        f"{', '.join(run.models)}; limit ${args.limit:.2f}."
    )
    results = await run.run()
    cost = results["budget"]
    what = budget.what[0].lower() + budget.what[1:]
    print(f"\nResults: {results_path}")
    if results["stopped"]:
        print(f"Stopped early: {results['stopped']}")
    print(
        f"Spent ${cost['spent_usd']:.4f} of ${cost['limit_usd']:.2f}; {what} in "
        f"all: ${cost['evaluation_total_usd']:.4f} of ${cost['ceiling_usd']:.2f}."
    )


async def cmd_grader_check(args) -> None:
    from evals import scoring

    key = read_temp_key()
    budget = await Budget.open(key, args.limit)
    meter.clear_callbacks()
    meter.on_cost(budget.record)
    for model in (runner.GRADER, runner.SECOND_GRADER):
        await budget.check(0.02)
        spec = load().models[model]
        grader = scoring.make_grader(model, key, accepts_temperature=spec.temperature)
        log = meter.CaseLog()
        with meter.measuring(log):
            faithful = await grader.faithfulness(
                "Where is the Eiffel Tower, and how tall is it?",
                "The Eiffel Tower is in Paris. It is 330 metres tall and was painted gold in 2020.",
                ["The Eiffel Tower stands in Paris, France. It is 330 metres tall."],
            )
            said = await grader.yes_no(
                "admits_nothing",
                runner.ADMITS_NOTHING,
                question="What did Acme Ltd earn in 2025?",
                answer="I found nothing about Acme Ltd in your Knowledge base, so I cannot say.",
            )
            strict, claims = await grader.faithfulness_both(
                "What does the guide say about reviews?",
                "The guide says policies are reviewed every year [P1]. I would add this to your "
                "second paragraph. Shall I look for a template?",
                ["From “The guide”: Policies are reviewed every year."],
            )
            draft = await grader.faithfulness(
                "Adapt this Core text into a Livestream for YouTube.",
                "Agenda: 0:00 welcome, 0:15 questions. Small teams should try one tool for "
                "two weeks. A bakery in Leeds halved its admin this way.",
                [
                    "Small teams should try one AI tool on one task for two weeks.",
                    "What a Livestream must have: segments with minutes, a question break.",
                ],
                kind="draft",
            )
        print(
            f"{model}: faithfulness {faithful.value} (expected about 0.67); admits nothing: "
            f"{said.value} (expected True); strict {strict.value} and factual claims "
            f"{claims.value} (expected below 1, and 1.0); draft {draft.value} (expected below "
            f"1, the bakery invented: {list(draft.unsupported)}); cost ${log.grader_usd:.5f} in "
            f"{log.grader_calls} calls"
        )
    spent = await budget.close()
    print(f"Spent ${spent['spent_usd']:.4f}.")


async def cmd_regrade(args) -> None:
    """Grade again, with the second grader, some graded cases of runs that have none graded
    again yet, so its agreement can be shown for every Model, not only the first run's."""
    import json

    from evals import scoring

    key = read_temp_key()
    budget = await Budget.open(key, args.limit)
    meter.clear_callbacks()
    meter.on_cost(budget.record)
    spec = load().models[runner.SECOND_GRADER]
    second = scoring.make_grader(runner.SECOND_GRADER, key, accepts_temperature=spec.temperature)
    only = [r.strip() for r in args.runs.split(",") if r.strip()]
    for path in sorted(_path(args.results).glob("*.json")):
        results = json.loads(path.read_text(encoding="utf-8"))
        if "cases" not in results or results.get("second_grading"):
            continue
        if only and results.get("run_id") not in only:
            continue
        if not any(r.get("grading") and r.get("status") == "done" for r in results["cases"]):
            continue
        run = runner.Runner(
            results["run_id"],
            {},
            runner.Options(second_grading=args.per_run),
            budget,
            second,
            path,
            key=key,
            second_grader=second,
        )
        run.results = results
        print(f"{results['run_id']}:")
        await run.grade_again()
        run.save()
        if run.stopped:
            print(f"Stopped: {run.stopped}")
            break
    spent = await budget.close()
    print(f"Spent ${spent['spent_usd']:.4f}.")


async def cmd_budget(_args) -> None:
    print(await budget_module.status(read_temp_key()))


def cmd_report(args) -> None:
    run_ids = [r.strip() for r in args.runs.split(",") if r.strip()] if args.runs else None
    count = report.write(
        _path(args.results), _path(args.html), _path(args.md), run_ids, _path(args.golden)
    )
    print(f"Report from {count} run(s): {_path(args.html)} and {_path(args.md)}")


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="python -m evals", description=__doc__)
    commands = top.add_subparsers(dest="command", required=True)

    g = commands.add_parser("golden", help="make the Golden set from a copy's Knowledge base")
    g.add_argument("--limit", type=float, required=True, help="most this command may spend, $")
    g.add_argument(
        "--cases-per-part",
        type=int,
        default=0,
        help="a few cases per part (a smoke run) instead of the full set",
    )
    g.add_argument("--out", default="evals/golden", help="where to write it")
    g.add_argument("--writer", default=golden.WRITER, help="the Model that writes the cases")
    g.add_argument("--seed", type=int, default=22)
    g.add_argument(
        "--kinds",
        default=",".join(golden.KINDS),
        help="only these kinds of case, keeping the others in --out: A (search), "
        "U (unanswerable), C, D, E, F, G",
    )

    r = commands.add_parser("run", help="run Rudcon's AI parts against the Golden set")
    r.add_argument("--limit", type=float, required=True, help="most this run may spend, $")
    r.add_argument("--parts", default=",".join(runner.PARTS), help="such as A,B,C (default all)")
    r.add_argument(
        "--models",
        default="",
        help="Models for B, C and G, comma-separated, or 'compared' for all six "
        "(default: today's chat Model)",
    )
    r.add_argument("--adapt-prompt", choices=("shipped", "improved"), default="shipped")
    r.add_argument("--suggest-prompt", choices=("shipped", "improved"), default="shipped")
    r.add_argument("--chat-prompt", choices=("shipped", "improved"), default="shipped")
    r.add_argument(
        "--search-setups",
        default="today",
        help="part A once per search set-up named: "
        + ", ".join(runner.SEARCH_SETUPS)
        + f"; {runner.STRENGTH} measures how strong a match is instead",
    )
    r.add_argument(
        "--own-key",
        action="store_true",
        help="pay with the Author's own key: part A only, the round allowed on 23 November 2026",
    )
    r.add_argument("--golden", default="evals/golden", help="the Golden set to run")
    r.add_argument("--results", default="evals/results", help="where the results file goes")
    r.add_argument("--label", default="", help="a word for the run's name")
    r.add_argument("--smoke", action="store_true", help="mark the results as a smoke run")
    r.add_argument(
        "--max-cases",
        type=int,
        default=0,
        help="at most this many cases of each kind (the first ones), such as 20",
    )
    r.add_argument("--concurrency", type=int, default=4, help="cases run side by side")
    r.add_argument(
        "--judge", default="", help="the decision Model for D instead of the one set in Rudcon"
    )
    r.add_argument(
        "--suggest-model", default="", help="the Model for F instead of the one set in Rudcon"
    )
    r.add_argument(
        "--second-opinion",
        action="store_true",
        help="D also asks Rudcon's Second opinion for its own reading of each text",
    )
    r.add_argument("--note", action="append", default=[], help="a note for the report")
    r.add_argument(
        "--second-grading",
        type=int,
        default=20,
        help="graded cases graded again by a second grader",
    )

    p = commands.add_parser("report", help="write report.html and REPORT.md from results")
    p.add_argument("--results", default="evals/results")
    p.add_argument("--runs", default="", help="run ids, comma-separated (default: all)")
    p.add_argument("--html", default="evals/report.html")
    p.add_argument("--md", default="evals/REPORT.md")
    p.add_argument(
        "--golden", default="evals/golden", help="the Golden set whose marks the report reads"
    )

    c = commands.add_parser("grader-check", help="one tiny paid check of both graders")
    c.add_argument("--limit", type=float, default=0.05)

    g2 = commands.add_parser("regrade", help="grade some cases again with the second grader")
    g2.add_argument("--limit", type=float, required=True)
    g2.add_argument("--per-run", type=int, default=10, help="cases per run without any yet")
    g2.add_argument("--results", default="evals/results")
    g2.add_argument("--runs", default="", help="run ids, comma-separated (default: all)")

    commands.add_parser("budget", help="what the Evaluation has spent so far")
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "report":
            cmd_report(args)
        else:
            handler = {
                "regrade": cmd_regrade,
                "golden": cmd_golden,
                "run": cmd_run,
                "grader-check": cmd_grader_check,
                "budget": cmd_budget,
            }[args.command]
            asyncio.run(handler(args))
    except (EvalError, BudgetStop) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # never show the key, whatever failed
        secrets = []
        for read in (read_temp_key, read_own_key):
            try:
                secrets.append(read())
            except EvalError:
                pass
        print(f"Failed: {redact(f'{type(error).__name__}: {error}', secrets)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
