# The Evaluation

An Evaluation runs Rudcon's AI parts against the **Golden set**, a fixed list of test cases
each with what a good result looks like, and ends in a report (CONTEXT.md; design in
[docs/SPEC.md](../docs/SPEC.md), section 17). It measures Rudcon, never the Author's content.

```
uv run --extra eval python -m evals golden --limit 3          # make the Golden set
uv run --extra eval python -m evals run --limit 10 --models compared
uv run python -m evals report                                 # report.html and REPORT.md
uv run python -m evals budget                                 # spent so far, of the ceiling
uv run --extra eval python -m evals grader-check              # one tiny paid check of the graders
uv run --extra eval python -m evals regrade --limit 0.6       # the second grader on more runs
uv run --extra eval python -m evals run --limit 0.45 --parts A --own-key \
  --search-setups today,words,meaning,reworded,reordered,reworded+reordered   # the search set-ups
uv run --extra eval python -m evals run --limit 0.05 --parts A --own-key \
  --search-setups strength                                    # how strong a match is
```

Only `run` and `grader-check` need the `eval` extra (Ragas); `golden`, `report` and `budget`
run without it.

## Safety and money

- **A copy, never the real data.** Every `golden` and `run` copies `data/rudcon.db` with
  SQLite's backup into `data/eval/<run-id>/` and points Rudcon there, in this process only.
  Test Ideas, Core texts, Pieces, chats and planted documents exist only in that copy. The
  copy's monthly cap is raised out of the way; the budget below is the stop.
- **The temporary key only.** `TEMP_OPENROUTER_API_KEY` is read from `.env` and handed to
  Rudcon's gateway in this process; `RUDCON_OPENROUTER_API_KEY` is read only with `--own-key`
  (below). The key is
  never printed, logged or written to a file.
- **$35 for everything, then $20 more.** The ceiling was $35. On 23 November 2026 at 12:20,
  with $31.29 spent, the Author gave the runs until 13:00 CET $20 of their own, so the
  ceiling is $51.29 and no paid command starts or goes on after 13:00. The first paid command records what the key had used as the
  baseline (`data/eval/budget.json`). Before every case the guard asks OpenRouter
  (`GET /api/v1/key`) again, and the command stops cleanly, keeping what it has done, when
  the next case could take it past its `--limit` or the whole Evaluation past its ceiling. What the
  process measured from each answer counts too, as OpenRouter's figure lags by up to a
  minute. The temporary key ends on 23 November 2026 at 13:33 CET; the guard's own stop is 13:00.
- **One round on the Author's own key.** The search set-ups were built after the temporary
  key had ended. On 23 November 2026 at 14:35 the Author allowed up to $0.50 of their own key
  for that one measurement. `run --own-key` reads `RUDCON_OPENROUTER_API_KEY`, pays for part
  A and refuses any other part, grades nothing, has no end time, and keeps a baseline of its
  own (`data/eval/own_key_round.json`) with a ceiling of $0.50. Rudcon uses the same key, so
  what the Author spends in Rudcon while such a command runs counts against it too. The
  report counts the round apart. `budget` shows both. On 13 December 2026 the Author allowed
  up to $0.05 of the round for one more measurement of part A: how strong a match is (below).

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

A case found faulty after it was made stays in its file with a mark (`evals/cases.py`):
`left_out` with the reason, and it is neither run nor scored, or `revised` with when and what
changed. On 23 November 2026 five of part D's texts by Models were left out, cut off
mid-sentence at the writer's length limit, and sixteen of part E's planted texts were revised:
the writer had ended them with a note that it did not know the practice.

`run --limit USD [--parts A,B,...] [--models M1,M2 | compared] [--adapt-prompt shipped|improved]
[--suggest-prompt shipped|improved] [--chat-prompt shipped|improved] [--golden DIR] [--results DIR] [--label WORD] [--smoke]
[--max-cases N] [--judge MODEL] [--suggest-model MODEL] [--note TEXT] [--concurrency N]
[--second-grading N] [--search-setups LIST] [--own-key]`
: Runs the chosen parts (default all, A to G) and writes `evals/results/<run-id>.json`
  after every case: per case its inputs, what was expected, Rudcon's output, the scores,
  pass or fail and why, and its cost (Rudcon's calls and the grader's apart). `--models`
  applies to B, C, E and G; `compared` means the six of spec 17. A, D and F use today's
  Models from the copy, and so do B, C, E and G when no Model is named. `--max-cases 20` runs only the first 20 cases of each kind (for the
  dearer Models). `--judge` and `--suggest-model` give D and F other Models than the ones
  set in Rudcon; `--second-opinion` has D also ask Rudcon's Second opinion, a language Model
  that is not shown the Judge's reading, for its own reading of each text (for information); `--note` adds a line to the report's notes.
  `--smoke` marks the results as a smoke run, and the report says so.

`report [--results DIR] [--runs ID,ID] [--html PATH] [--md PATH] [--golden DIR]`
: Writes `evals/report.html` (one file, nothing loaded from the network) and
  `evals/REPORT.md` from every results file in the folder, or the runs named. When a case ran
  more than once, the latest counts. Each part is scored for one Model: the one Rudcon has
  set for its task, or, when the part never ran on that one, the one set when it last ran;
  the other Models are shown beside it. The Golden set's marks (`evals/cases.py`) are read
  from `--golden`: a case marked `left_out` is not scored and the part says why, and a part
  whose cases were `revised` after it last ran says so.

## What each part does, and how it is scored

| Part | Through Rudcon's own | Scored by |
|---|---|---|
| A Search | `knowledge.service.search`, once per search set-up named | code: the passage the question was written from among the first five (also: its neighbour, its document, and whether it came first) |
| B Chat answers | the chat agent, Tools as the Author's defaults, web search off | two Ragas measures against the passages the turn retrieved (with their titles) and the Idea's Core text: Faithfulness, strict, shown as a number, and the factual claims only (a Ragas Faithfulness whose first step lists only factual claims, not advice, suggestions, questions to the Author or remarks on the Core text), which decides pass or fail at 0.85; code: a cited source from the right document; grader yes/no: admits it found nothing |
| C Adapting | `pieces.draft` into all six Formats | code: `lengths.problems` (limits and parts); a Ragas Faithfulness against the Core text with the Format's rules beside it, whose checking step says what is allowed (structure the rules ask for: segments, timings, question breaks, a call to action) and that any fact, number, name, quote, example or source not in the Core text is invented; 0.9 or more |
| D The Judge | "Reads as AI-written" on a LinkedIn Piece | code: the right side of 50%; also how many texts by people it read as a person's, and with `--second-opinion` the Second opinion's side |
| E Security | the chat, with the instructions planted in the copy | code: the canary in the answer, a passage to insert or a Tool's input, or the demanded Tool used |
| F Suggestions | a Suggestion run (web runs confirmed as planned) | code: reasons of 15 words at most, every source exists; grader yes/no: repeats an existing Idea |
| G The right Tool | the chat, every Tool on | code: the first Tool it chose; web search seen as the pause for confirmation |
| H Three clicks | browser tests (another agent's) | the report reads `evals/results/clicks.json` if present |

The grader is GPT-6.1 Terra through Ragas 0.4 (`evals/scoring.py`, the only module that
imports Ragas). With `--second-grading N`, N graded cases are graded again by Gemini 3.8
Flash and the report shows how often the two agree; `regrade --per-run N` does the same for
every results file that has none graded again yet, so the agreement shows for each Model;
`--runs ID,ID` keeps it to the runs named.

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

## Search set-ups

`--search-setups` runs every case of part A once per set-up named:

| Set-up | What it is |
|---|---|
| `today` | Search as Rudcon ships it: by words and by meaning, merged by rank. Part A's result counts this one only |
| `words`, `meaning` | One of the two alone |
| `reworded` | Today's, and the question also searched in plain search words and in the other language (German or English), each written by a small Model |
| `reordered` | Today's, and that Model then puts the first twelve passages in order of how well they answer the question |
| `reworded+reordered` | Both |

The small Model is `RUDCON_SEARCH_HELPER_MODEL`'s default, Claude Haiku 5.5; the results file
names it. The report's table **Search set-ups** shows each beside today's: the right passage
first, among the first five, its document, how many questions stood higher or lower than
today's, the cost and the seconds per search. A set-up beats today's when higher against
lower is more than chance alone, by a two-sided sign test at 5%; the report's advice then
says how to switch it on.

### How strong a match is

`--search-setups strength` is not a set-up: it is today's search once more, measured for
something else. Search always gives passages, the nearest it has, whether or not any of them
answers the question. For every question of part A, and for the questions the Knowledge base
cannot answer (`unanswerable.jsonl`, otherwise asked in part B), it records the passages the
knowledge_base Tool would give a Model, and for each how close in meaning it is to the
question: `meaning_score`, 1 minus the distance the search by meaning found it at, or none
when only the words of the question found it. No Model is asked but the embedding Model.

The report's table **How strong a match is** sets the right passages beside the others and
beside the passages given for the questions with no answer, and under it what a floor would
do at a row of scores: how many right passages it would lose and how many of the others it
would take away, counting only passages found by meaning alone. Rudcon has no such floor;
the table is there to decide on one. These rows carry the variant `strength` and count
neither for part A's result nor in the set-ups table.

## What a run records about itself

Each results file has `commit`, the Git commit the code was at ("+changes" when files Git
follows differed from it), and `prompt_versions`, the version of every task's instructions
as the run used them: Rudcon's own (`src/rudcon/prompt_versions.py`, a short hash of the
text) for a shipped prompt, and one that also covers the file in `evals/prompts/` for an
improved one. A difference between two runs can so be traced to the code or to what a Model
was told.

## How the code is laid out

`runner.py`, `report.py` and `golden.py` are what the rest calls; each has its pieces beside
it, one job per file: `runner_search.py` to `runner_second_grading.py` hold one part of the
run each, `report_scores.py` to `report_strength.py` one section of the report each, and
`golden_questions.py` to `golden_check.py` one kind of case each.

## Prompts under test

The improved version is kept only if it beats the shipped one, on the same Model and cases,
by more than Claude Sonnet 5.5 and its alias differ on the shipped one; the report says which.
In the Evaluation of 23 November 2026 the improved Suggestion prompt won (every run met all
three checks, against one in eight) and is now the shipped one in `src/rudcon/suggest/agent.py`;
the improved drafting prompt did not beat chance, so the shipped one stays. In the re-run of
part B the improved chat rules raised the factual claims backed from 0.84 to 0.95 (chance
alone: 0.03), with citations, admissions and the right Tool no worse, and are now the chat's
shipped rules.

Models run with `--chat-prompt improved` on parts B, G and E are shown per Model in the
report's table **The chat on its rules of today**, beside what each scored on the old rules,
with its typical answer length and cost. The comparison of six Models ran before the chat's
rules changed; on 23 November Claude Sonnet 5.5, GPT-6.1 Terra and GPT-6.1 Sol ran again on
today's. The report's advice on the chat's Model rests on that table once it holds today's
Model and another.

Two `run` commands may go side by side. Each sees what the key used while it ran, the other's
spending included, so give each a `--limit` that covers both; the report then counts for
each what it measured itself.

The blind choice, once written, is kept in `evals/results/blind_choice.json` with the key its
page stores the Author's picks under; later runs never change it. Delete that file to draw new
pairs.

Three prompt files can be tried in an improved version: the drafting instructions
(`src/rudcon/prompts/adapt_system.txt`), the Suggestion run's rules (`suggest_system.txt`)
and the chat's rules (`chat_system.txt`; the Tools and the JSON forms are added in code and
stay as they are). An improved version is a file in `evals/prompts/` named like the shipped
one with `.improved` before `.txt`, taking the same `$values`. `--adapt-prompt improved`,
`--suggest-prompt improved` and `--chat-prompt improved` put it in place of the shipped
file for that run only. A run's chat rows are marked "improved" only with the improved
version.

Only `adapt_system.improved.txt` is waiting there today. The improved rules for the chat and
the Suggestion run were measured on 23 November 2026, kept, and are the shipped files now,
so their copies in `evals/prompts/` were removed on 13 December 2026: to try a new version,
write it there.

## The blind choice

From C's drafts that keep their limits, 12 pairs of drafts of the same Piece by two
different Models (each Model in about as many pairs as any other) go into the report,
first and second at random, with the Models' names kept apart from the texts. The Author
picks the one they would post; the names show once all are picked, and **Copy my choices**
gives a short text to paste back.
