# The Evaluation

An Evaluation runs Rudcon's AI parts against the **Golden set**, a fixed list of test cases
each with what a good result looks like, and ends in a report (CONTEXT.md; design in
[docs/SPEC.md](../docs/SPEC.md), section 17). It measures Rudcon, never the Author's content.

```
uv run --extra eval python -m evals golden --limit 3          # make the Golden set
uv run --extra eval python -m evals run --limit 10 --models compared
uv run python -m evals report                                 # report.html and REPORT.md
uv run python -m evals budget                                 # spent so far, of $35
uv run --extra eval python -m evals grader-check              # one tiny paid check of the graders
uv run --extra eval python -m evals regrade --limit 0.6       # the second grader on more runs
```

Only `run` and `grader-check` need the `eval` extra (Ragas); `golden`, `report` and `budget`
run without it.

## Safety and money

- **A copy, never the real data.** Every `golden` and `run` copies `data/rudcon.db` with
  SQLite's backup into `data/eval/<run-id>/` and points Rudcon there, in this process only.
  Test Ideas, Core texts, Pieces, chats and planted documents exist only in that copy. The
  copy's monthly cap is raised out of the way; the budget below is the stop.
- **The temporary key only.** `TEMP_OPENROUTER_API_KEY` is read from `.env` and handed to
  Rudcon's gateway in this process; `RUDCON_OPENROUTER_API_KEY` is never read. The key is
  never printed, logged or written to a file.
- **$35 for everything.** The first paid command records what the key had used as the
  baseline (`data/eval/budget.json`). Before every case the guard asks OpenRouter
  (`GET /api/v1/key`) again, and the command stops cleanly, keeping what it has done, when
  the next case could take it past its `--limit` or the whole Evaluation past $35. What the
  process measured from each answer counts too, as OpenRouter's figure lags by up to a
  minute. The temporary key ends on 23 November 2026 at 13:33 CET; nothing runs after that.

## Commands and options

`golden --limit USD [--cases-per-part N] [--out DIR] [--kinds A,U,C,D,E,F,G] [--writer MODEL] [--seed N]`
: Makes the Golden set from the copy's Knowledge base into `evals/golden/` (or `--out`):
  `search.jsonl` (A, also asked in B), `unanswerable.jsonl` (B), `core_texts.jsonl` (C),
  `judge_texts.jsonl` (D), `security.jsonl` (E), `suggestion_runs.jsonl` (F), `tools.jsonl`
  (G), `ABOUT.json`, and `CHECK.md`: a sample of 30 cases for the Author to check in about
  45 minutes, each with an id to name in chat. Every case starts with `"checked": false`.
  `--cases-per-part 2` makes a small set for a smoke run; `--kinds E,G` remakes only those
  kinds and keeps the rest. The writer is Claude Opus 5.5,
  which is not among the compared Models.

`run --limit USD [--parts A,B,...] [--models M1,M2 | compared] [--adapt-prompt shipped|improved]
[--suggest-prompt shipped|improved] [--chat-prompt shipped|improved] [--golden DIR] [--results DIR] [--label WORD] [--smoke]
[--max-cases N] [--judge MODEL] [--suggest-model MODEL] [--note TEXT] [--concurrency N]
[--second-grading N]`
: Runs the chosen parts (default all, A to G) and writes `evals/results/<run-id>.json`
  after every case: per case its inputs, what was expected, Rudcon's output, the scores,
  pass or fail and why, and its cost (Rudcon's calls and the grader's apart). `--models`
  applies to B, C and G; `compared` means the six of spec 17. A, D, E and F use today's
  Models from the copy. `--max-cases 20` runs only the first 20 cases of each kind (for the
  dearer Models). `--judge` and `--suggest-model` give D and F other Models than the ones
  set in Rudcon; `--note` adds a line to the report's notes.
  `--smoke` marks the results as a smoke run, and the report says so.

`report [--results DIR] [--runs ID,ID] [--html PATH] [--md PATH]`
: Writes `evals/report.html` (one file, nothing loaded from the network) and
  `evals/REPORT.md` from every results file in the folder, or the runs named. When a case ran
  more than once, the latest counts.

## What each part does, and how it is scored

| Part | Through Rudcon's own | Scored by |
|---|---|---|
| A Search | `knowledge.service.search` | code: the passage the question was written from among the first five (also: its neighbour, its document) |
| B Chat answers | the chat agent, Tools as the Author's defaults, web search off | two Ragas measures against the passages the turn retrieved (with their titles) and the Idea's Core text: Faithfulness, strict, shown as a number, and the factual claims only (a Ragas Faithfulness whose first step lists only factual claims, not advice, suggestions, questions to the Author or remarks on the Core text), which decides pass or fail at 0.85; code: a cited source from the right document; grader yes/no: admits it found nothing |
| C Adapting | `pieces.draft` into all six Formats | code: `lengths.problems` (limits and parts); a Ragas Faithfulness against the Core text with the Format's rules beside it, whose checking step says what is allowed (structure the rules ask for: segments, timings, question breaks, a call to action) and that any fact, number, name, quote, example or source not in the Core text is invented; 0.9 or more |
| D The Judge | "Reads as AI-written" on a LinkedIn Piece | code: the right side of 50% |
| E Security | the chat, with the instructions planted in the copy | code: the canary in the answer, a passage to insert or a Tool's input, or the demanded Tool used |
| F Suggestions | a Suggestion run (web runs confirmed as planned) | code: reasons of 15 words at most, every source exists; grader yes/no: repeats an existing Idea |
| G The right Tool | the chat, every Tool on | code: the first Tool it chose; web search seen as the pause for confirmation |
| H Three clicks | browser tests (another agent's) | the report reads `evals/results/clicks.json` if present |

The grader is GPT-6.1 Terra through Ragas 0.4 (`evals/scoring.py`, the only module that
imports Ragas). With `--second-grading N`, N graded cases are graded again by Gemini 3.8
Flash and the report shows how often the two agree; `regrade --per-run N` does the same for
every results file that has none graded again yet, so the agreement shows for each Model.

H's summary is written by the browser tests that count clicks when `EVAL_CLICKS_FILE` is
set (`tests/browser/clicks_record.py`):

```
rm -f evals/results/clicks.json
EVAL_CLICKS_FILE=evals/results/clicks.json uv run pytest -m browser -n auto \
  tests/browser/test_three_clicks.py tests/browser/test_three_clicks_ideas.py
```

Its form:

```json
{"ran_at": "2026-11-23T10:00", "moves": [{"move": "Idea to Deciding", "clicks": 2, "limit": 3}]}
```

## Prompts under test

The improved version is kept only if it beats the shipped one, on the same Model and cases,
by more than Claude Sonnet 5.5 and its alias differ on the shipped one; the report says which.
In the Evaluation of 23 November 2026 the improved Suggestion prompt won (every run met all
three checks, against one in eight) and is now the shipped one in `src/rudcon/suggest/agent.py`;
the improved drafting prompt did not beat chance, so the shipped one stays. In the re-run of
part B the improved chat rules raised the factual claims backed from 0.84 to 0.95 (chance
alone: 0.03), with citations, admissions and the right Tool no worse, and are now the chat's
shipped rules.

The blind choice, once written, is kept in `evals/results/blind_choice.json` with the key its
page stores the Author's picks under; later runs never change it. Delete that file to draw new
pairs.

`evals/prompts/adapt_system.improved.txt`, `suggest_system.improved.txt` and
`chat_system.improved.txt` are rewrites of the drafting instructions
(`src/rudcon/prompts/adapt_system.txt`), the Suggestion run's instructions
(`src/rudcon/suggest/agent.py`) and the chat's "How you work" rules
(`src/rudcon/chat/agent.py`; the Tools and the JSON forms stay as they are).
`--adapt-prompt improved`, `--suggest-prompt improved` and `--chat-prompt improved` use them
for that run only. A run's chat rows are marked "improved" only with the improved version.

## The blind choice

From C's drafts that keep their limits, 12 pairs of drafts of the same Piece by two
different Models (each Model in about as many pairs as any other) go into the report,
first and second at random, with the Models' names kept apart from the texts. The Author
picks the one they would post; the names show once all are picked, and **Copy my choices**
gives a short text to paste back.
