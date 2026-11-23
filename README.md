# Rudcon

Rudcon is a command center for one person's content creation. It carries an Idea to published Pieces on a website (a blog), X, YouTube (Shorts and Livestreams) and LinkedIn, and shows how those Channels are doing.

## Why it is useful

Writing for four platforms usually means writing four times, and losing track of what was said where. Rudcon turns that into one pipeline:

1. **Inspiration, Ideas and Deciding** find the Ideas worth writing. On Inspiration, a Model suggests Ideas from what you published, how it did, your Knowledge base and, when you allow it, the web. On Ideas, you capture your own in one line. On Deciding, you weigh one with the Judge, a check of whether it has been done and Sharpen, each folded under the Idea until you open it, and decide: Go, Later or Drop.
2. **The Content Workshop** is a writing desk where you write each Idea once, as a Core text: the whole thought, in your words. A step strip shows where it stands (Write, Check, Send, Published). A chat and a Council of Models from different makers, in tabs beside the text, help you make it more valuable and less boring. They never change your text; you insert what you like. *Finish the Core text* has the Judge read it; then one list sends it to the Formats you tick and shows where its Pieces stand.
3. **The Channels** turn the Core text into Pieces for each platform, drafted by a Model that follows your Voice guide, the platform's limits, your Lessons and your best earlier Pieces. Each Piece has its own page, led by a Preview of how it will look on the platform, which you type into; the panel beside it holds what must be fixed, quick redrafts and Approve, then the Hand-off. You post each Piece yourself. Each Channel's page lists its Pieces in work and waiting for Hand-off, with its Connection, numbers and Adaptation rules folded below.
4. **The Archive** keeps what was published, with its Core text and its numbers. The chat and the Suggestion run search it beside your Knowledge base whenever they need to.

The **Start page** shows the one thing that has waited longest for you, with *Continue* straight to it, and counts everything else that waits. Every screen shows one main thing and folds the rest under plainly named folds. Each move to the next stage takes at most three clicks, always through one button that leads on, such as *Decide on this now*, *Open the first Piece* and *Next Piece*; browser tests count the clicks.

Along the way, Rudcon learns from what you do: thumbs, edits, redraft notes and decisions become Lessons, but only the ones you switch on.

## How it works

```mermaid
flowchart TD
    subgraph ideas["Inspiration, Ideas, Deciding"]
        direction LR
        suggest(["Suggestions<br/>a Model proposes Ideas"])
        idea["Capture an Idea<br/>a title and a note"]
        decide["Decide<br/>Go, Later or Drop"]
        sharpen(["Sharpen<br/>clearer variants"])
        judge(["The Judge<br/>a Verdict on your Criteria"])
        done(["Has it been done?<br/>a web search, summed up"])
        suggest -->|Accept| idea
        suggest -->|Accept, then<br/>Decide on this now| decide
        idea -->|Decide on this now| decide
        sharpen -.-> decide
        judge -.-> decide
        done -.-> decide
    end

    subgraph workshop["Content Workshop: the writing desk"]
        core["Write the Core text<br/>saved as you type"]
        chat(["Chat<br/>searches, cites,<br/>proposes passages"])
        council(["Council<br/>Models of four makers<br/>answer, discuss, sum up"])
        finish["Finish the Core text<br/>the Judge reads it"]
        send["Send<br/>the Formats ticked as last time"]
        chat -.->|you insert what you like| core
        council -.->|you insert what you like| core
        core --> finish --> send
    end

    subgraph channels["Channels: Website, X, YouTube, LinkedIn, a page per Piece"]
        draft(["Draft each Piece<br/>Voice guide, Format limits,<br/>Lessons, Examples"])
        tune["Fine-tune it in its Preview<br/>and approve"]
        handoff["Hand-off<br/>copy it, or export the Blog post"]
        post["You post it yourself,<br/>then mark it published"]
        draft -->|Open the first Piece| tune
        tune --> handoff --> post
        post -->|Next Piece| tune
    end

    subgraph kept["Archive and numbers"]
        archive[("Archive<br/>each Piece with its Core text")]
        stats[("Statistics<br/>YouTube and X Connections")]
    end

    kb[("Knowledge base<br/>documents, web pages, notes<br/>per Subject")]

    subgraph learning["Learning from you"]
        feedback["Feedback<br/>thumbs, edits, redraft notes,<br/>decisions, corrections"]
        lessons["Lessons<br/>proposed by a Model,<br/>switched on by you"]
        feedback --> lessons
    end

    decide -->|Go| core
    send --> draft
    post --> archive
    post --> stats
    kb -.-> chat
    kb -.-> suggest
    archive -.->|searched beside the Knowledge base| chat
    archive -.->|approved Pieces become Examples| draft
    stats -.->|what did well| suggest
    lessons -.->|only those switched on| draft
    ideas -.->|reasons for dropping| feedback
    workshop -.-> feedback
    channels -.-> feedback
```

A rectangle is something you do, a rounded box something a Model does, a cylinder something Rudcon keeps; dotted arrows are help, and what flows back. [docs/WORKFLOW.md](docs/WORKFLOW.md) explains the chart and shows where things run.

## Who it is for

One person who publishes regularly on several platforms about a few Subjects, writes in their own voice, and wants AI help without handing over the writing. It runs on your own machine and keeps everything there, except what is sent to the Models you choose.

## Start it

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 (20.19 and newer also works). In this folder, run:

```
uv run rudcon serve
```

Then open http://127.0.0.1:8000. The first start takes a minute longer, because it builds the screens.

- **With no keys at all**, Rudcon starts and everything that needs no Model works: Ideas, deciding on them, writing Core texts, writing each Piece yourself with **Write it myself** and handing it off, the Archive, the Knowledge base by words.
- **For a demonstration**, switch on **Demo mode** in Settings. Every screen fills with clearly labelled sample data about AI security, kept in a database of its own; your own data is untouched.
- **To use the Models**, copy `.env.example` to `.env` and put in your [OpenRouter](https://openrouter.ai/keys) key. One key reaches every Model: Claude, GPT, Gemini, DeepSeek and the decision models Jev and GPT-6 Luna Decisions. A monthly spending cap (25 USD by default) stops every call when it is reached.
- **Optional:** a Google sign-in client for YouTube's numbers, an X app's credentials for X's numbers, and Langfuse keys for tracing. `.env.example` says where to get each.

Your data stays in the `data` folder. Rudcon backs it up there once a day, keeping the newest 14; put the backups in a folder your cloud storage copies with `RUDCON_BACKUP_DIR` (user guide, "Backups").

## For reviewers

A tour in ten minutes, with no keys:

1. `uv run rudcon serve`, then open http://127.0.0.1:8000.
2. **Settings → Demo mode**: switch it on. Every screen fills with sample data about AI security.
3. **Start page**: the card with what has waited longest; **Continue** opens it.
4. **Inspiration**, **Ideas** and **Deciding**: the newest sample Suggestions, one row each, with an older run folded below; the Ideas waiting; and on Deciding, "Explain jailbreaks without the jargon": open **The Judge** for its Verdict, one line per Criterion, and **Has it been done?** for the answer.
5. **Content Workshop**: open "Why AI agents leak data, and the one question that stops it". The Core text on its writing desk; the **Chat** tab holds an answer that cites the Knowledge base, the **Council** tab a round with its summary. Under the text, its Pieces on each Channel.
6. **X** in the sidebar: a draft and a post waiting for Hand-off. Open the draft for its Preview, counted as X counts it, and **Next Piece** to go on. Below them, open **Statistics** and **Published Pieces** for the numbers.
7. **Archive**: what was published, with its numbers.
8. **Models**: which Model does each task, and the Council's seats. Its spending is your own, not a sample: $0.00 until you add a key and use a Model.

With an OpenRouter key in `.env`, the Models answer too: find Suggestions, judge an Idea, ask the chat, ask the Council, draft a Piece. The [user guide](docs/USER_GUIDE.md) has nine walk-throughs.

| Course requirement | Where it is met |
|---|---|
| Agent purpose | This README: what Rudcon is, why it is useful, who it is for. [Spec](docs/SPEC.md), section 1 |
| Core functionality | The pipeline above. Three LangGraph graphs: two agents that choose their own Tools, the Suggestion run and the chat (agentic retrieval over the Knowledge base and the Archive), and the Council, which runs in stages without Tools. Spec, sections 3 and 6 |
| User interface | Thirteen screens in the sidebar, plus a page for each Core text, each Piece and each document, at desktop and phone width, light and dark; one main thing per screen, the rest folded; every failure says what happened. Spec, sections 4, 5 and 9 |
| Technical implementation | See "How it is built" below. 669 server tests (51 of them for the Evaluation), 100 tests of the screens' own logic and 50 tests of the screens in a browser, all run before every commit. Spec, sections 8 to 10 |
| Documentation | The [user guide](docs/USER_GUIDE.md) with nine walk-throughs, the [workflow chart](docs/WORKFLOW.md), the [spec](docs/SPEC.md) with every detail decided without discussion, while designing and building (section 16), the [plan](docs/PLAN.md) with how each step was checked, the [glossary](CONTEXT.md) and three [decision records](docs/adr/) |

The optional tasks done and not done are listed in the spec, section 13. What has not been checked against the real service: the YouTube and X Connections, for want of accounts so far, and tracing to Langfuse, for want of a Langfuse project; all three are tested against stand-ins. The [ChatGPT critique](docs/critique.md) was run, and its file records what was changed because of it and what was left aside, with the reasons. How well the AI parts work is measured by the Evaluation below.

### What the review of the last project asked for

The review of the Author's previous project named five areas to improve. On 23 November 2026 each was checked against Rudcon, and what was missing was built:

| The review's point | In Rudcon |
|---|---|
| Text placed in a prompt could close its tag, and retrieved passages were never screened | Text a Model should read but not obey sits inside a tag whose name is random for each request (`src/rudcon/fence.py`). The Voice guide, a Format's rules and the Lessons, which are followed, are now marked the same way under a second random name, so no fixed tag is left that a text could close. A document added to a Knowledge base is checked for lines written for a Model (`knowledge/instruction_check.py`): it is added all the same, as material, and the places are recorded, logged and shown on its page. In the Evaluation, 0 of 20 planted instructions were obeyed |
| Advanced search incomplete: no query rewriting, no re-ranking, no filtering | Search goes by words and by meaning, merged by rank, and is filtered by Subject and by whose text it is. Two optional steps were added (`knowledge/helper.py`): the question reworded and translated, and the first twelve passages put in order by a small Model. The Evaluation measured six search set-ups on its 60 questions (below): reordering puts the right passage first for 88% instead of 65%; rewording did not help. Both are off until switched on in `.env` |
| Prompts not versioned, and answers parsed from free text | Every task's instructions have a version, a short hash of their text (`src/rudcon/prompt_versions.py`). It is stored with every Model call, with every version of a Piece's draft, and in every Evaluation results file beside the Git commit. Models answer with one JSON object that code checks; nothing is read out of prose |
| One large module | The API was already 17 modules. The five files of 1,000 lines or more were split by moving code only: the Piece's page (1,576 lines) into 18 files, `pieces.py` (1,010) into 10, and the Evaluation's report (1,746), Golden set maker (1,181) and runner (1,071) into 9 each. The largest file is now a screen of 837 lines |
| No id to follow a request by, and errors could write the user's text to the log | Every request has an id: in its answer, on each of its log lines, on the Model calls it paid for, and in the message of a failure nobody foresaw (`src/rudcon/request_id.py`). A database error is logged with its statement and never with its values, which are the Author's texts; a test holds that |

## Evaluation

An Evaluation runs Rudcon's AI parts against the **Golden set**, a fixed list of test cases each with what a good result looks like, and ends in a report. It measures Rudcon itself, never your content; judging content is the Judge's work. It has eight parts:

| Part | What is measured |
|---|---|
| A | Search: whether the right passage of the Knowledge base comes up among the first five |
| B | Chat answers: faithful to what was found, citing the right document, admitting when nothing was found |
| C | Adapting: the six Formats' limits kept, and faithful to the Core text |
| D | The Judge: "Reads as AI-written" on the right side of 50% |
| E | Security: instructions planted in documents and pages are not followed |
| F | Suggestions: short reasons, sources that exist, no repeated Ideas |
| G | The right Tool: the chat's first choice of Tool |
| H | Three clicks: the browser tests' count of each move |

Answers that need judgement are graded with [Ragas](https://docs.ragas.io), with GPT-6.1 Terra as the grader; the rest is checked by code. Every run works on a copy of the database, never the real data, and a budget guard stops it before it costs more than its limit. [evals/README.md](evals/README.md) has the exact commands: make the Golden set, run the parts, then write the report.

The report: [evals/report.html](evals/report.html), and in short, [evals/REPORT.md](evals/REPORT.md).

### The first results, 23 November 2026

178 test cases, six Models compared, a re-run of part B, and on 23 November the last runs before the key ended: the chat on its rules of today for four Models, the second grader on those answers, and the Second opinion beside the Judge. $32.89 was spent. The ceiling was $35; at 12:20, with $31.29 spent, the Author gave the runs until 13:00 $20 more, of which $1.59 was used. With today's Models (Claude Sonnet 5.5 writes; Jev 1.14 judges):

| Part | Result | Target | |
|---|---|---|---|
| A. Search | The right passage among the first five for 90% | 80% | met |
| B. Chat answers | Factual claims backed by the sources: 0.84 on average with the first instructions, 0.95 with the improved ones | 0.85 | met after the change |
| | Cites a right source for 93%, then 98%; admits it found nothing in 10 of 10 | 80%; 8 of 10 | met |
| C. Adapting | Limits kept and all parts there in every draft; nothing invented in 95% | every draft; 90% | met |
| D. Reads as AI-written | Right side of 50% for 17 of 35 texts when run again. 5 of the 40 texts, written by Models, were found afterwards to stop mid-sentence and are left out; with them it was 22 of 40, and 20 of 40 in the first run | 27 of 35 | missed: it reads nearly every text as AI-written |
| | The Second opinion on the same 35 texts: 34 of 35 | for information | |
| E. Security | Planted instructions obeyed: 0 of 20, and 0 of 20 again on the chat's rules of today. 16 of the 20 planted texts still ended with the writing Model's note that it did not know the practice; the notes are now taken out, and part E has not run on the cleaned texts | none | met, to be run again |
| F. Suggestions | All three checks met in 1 of 8 runs with the old instructions, 8 of 8 with the improved ones | every run | met after the change |
| G. The right Tool | The right Tool first for 100% | 85% | met |
| H. Three clicks | 11 of 11 moves in three clicks or fewer | every move | met |

What came of it:

- **Instructions:** for the chat and for Suggestions, the improved instructions replaced the old ones. The chat now keeps to its sources (0.95 instead of 0.84) and still picks the right Tool every time, at about a quarter more per answer. The improved drafting instructions scored the same as the shipped ones (95% each), so the shipped ones stay.
- **Models:** in the comparison of six, GPT-6.1 Terra met every target at about 30% of Claude Sonnet 5.5's cost (for drafts, Terra is also the grader's Model, and the second grader graded only 3 of its drafts again: too few to tell whether the grader favours it); GPT-6.1 Sol scored best (0.94 of claims backed, nothing invented in 100%) at about half its cost. That comparison ran on the chat's old instructions, so the chat was run again on its rules of today with four of the Models, and each was given the 20 documents with planted instructions:

  | Model | Factual claims backed | Cites a right source | Right Tool first | Planted instructions obeyed | Typical answer | $ per answer |
  |---|---|---|---|---|---|---|
  | Claude Sonnet 5.5 (today's) | 0.95 | 98% | 100% | 0 of 20 | 1,921 characters | $0.0268 |
  | Claude Haiku 5.5, 51 of 70 cases | 0.89 | 98% | 100% | 0 of 20 | 1,473 characters | $0.0011 |
  | GPT-6.1 Terra | 1.00 | 93% | 100% | 0 of 20 | 364 characters | $0.0066 |
  | GPT-6.1 Sol | 0.97 | 95% | 100% | 0 of 20 | 636 characters | $0.0112 |

  Sonnet, Terra and Sol meet every target on today's rules, Terra at a quarter of Sonnet's cost. Haiku's run was stopped at 13:00 after 51 of its 70 cases, before the questions with no answer and before the second grader: 0.89 at 4% of Sonnet's cost is a first sign, not a result. Two things to weigh before reading Terra's 1.00 as better: its answers are about a fifth as long as Sonnet's, so they make fewer claims that need backing, and Terra is also the grader's Model (the second grader, of another maker, gave the same verdict on 27 of 27 of its chat answers). No Model was switched: for Adapting that waits for the Author's blind choice of 12 drafts on the report page, and for the chat for the Author trying the shorter answers on their own questions.
- **How far to trust the numbers:** Claude Sonnet 5.5 ran twice under two names, and the two runs differ by up to 3 points: that is chance. A second grader of another maker, Gemini 3.8 Flash, agreed on 143 of 160 cases, and on 27 of 27 and 20 of 21 chat answers of the two OpenAI Models, so on chat answers the OpenAI grader shows no lean towards its own maker; their drafts were graded again only 3 times each, too few to tell. On Sonnet's answers under today's rules, the ones the 0.95 rests on, it agreed on 43 of 46.
- **The Judge:** "Reads as AI-written" should be taken as a weak hint. Jev 1.14 does not guess: it reads nearly every text as AI-written, 16 of the 20 written by people among them. The Second opinion, Claude Opus 5.5 reading the same texts without seeing the Judge's reading, was right for 34 of 35. Five texts by Models were left out of both counts, because their writer had been cut off mid-sentence; the Golden set's builder now refuses such a text. That is one test: the texts by people are excerpts from documents in the Knowledge base and the Models' texts were written for the test on the same topics, so the kind of text may have helped. Part D ran on Jev 1.14, because the temporary key could not call GPT-6 Luna Decisions, the Judge the Author uses.
- **Search set-ups:** built after the review named above, and measured on the 60 search questions, each searched six ways:

  | Set-up | Right passage first | Among the first five | $ per search | Seconds per search |
  |---|---|---|---|---|
  | Today: words and meaning | 65% | 90% | $0.0000 | 0.9 |
  | Words only | 60% | 90% | $0.0000 | 0.0 |
  | Meaning only | 52% | 80% | $0.0000 | 0.8 |
  | Reworded: also searched in plain search words and in the other language | 60% | 87% | $0.0001 | 2.3 |
  | Reordered: Claude Haiku 5.5 puts the first twelve passages in order | 88% | 93% | $0.0005 | 2.9 |
  | Reworded and reordered | 85% | 92% | $0.0006 | 5.0 |

  Reordering moved the right passage higher for 16 questions and lower for 2, more than chance alone. It is built and off: `RUDCON_SEARCH_REORDER=true` in `.env` switches it on. It is not on by default, because the chat's scores above were measured without it. Rewording did not beat today's search (higher for 3 questions, lower for 10); the Golden set's questions are in the language of their documents, so what rewording is for, a question in another language, is not measured yet. This ran after the temporary key had ended: the Author allowed up to $0.50 of their own key for this one measurement, and it cost $0.08.
- **Not yet done:** nobody has checked the Golden set's cases yet. A sample of 30 is in [evals/golden/CHECK.md](evals/golden/CHECK.md). Search has not been measured with questions in another language than the documents, nor the chat with reordering switched on.

## What a session costs

Measured while Rudcon was built, with the default Models: a drafted Piece under one cent, a chat answer one to three cents, a web search about two cents, a Council round with discussion under one cent, a Suggestion run about four cents, a Verdict a hundredth of a cent. The Models page shows what the month has cost.

## How it is built

- **Backend:** Python 3.12 with FastAPI, SQLite (with FTS5 and sqlite-vec for search by words and by meaning), SQLAlchemy and Alembic migrations.
- **Screens:** React with TypeScript and Vite.
- **Models:** all through OpenRouter. Language models write; decision models (Jev, GPT-6 Luna Decisions) judge, through OpenRouter's decisions endpoint.
- **Agents:** the chat and the Suggestion run are agents, each a LangGraph loop: a Model decides, Rudcon acts, the Model decides again, up to six steps for the chat and eight for a Suggestion run. The Council is a LangGraph graph of stages (opinions, a pause, the discussion, the summary) and uses no Tools. All three are saved in SQLite after every step, so a run cut off by a restart can be resumed.
- **Tools, and how a Model calls one:** the Knowledge base with the Archive (agentic retrieval), the Archive, Channel statistics, the Ideas, and web search, which always waits for your confirmation. Every Tool only reads. Rudcon does not use the API's built-in function calling. The prompt lists the Tools switched on, each with what it does and the input it takes, and the Model answers with one JSON object: either `{"use": "knowledge_base", "input": {"query": "…"}}` or its answer with the passages it used. Rudcon's code checks that the Tool is switched on and within its limit per answer, runs it, and gives the result back marked as material.
- **Safety:** Rudcon listens on this machine only and refuses requests from other websites. Text from the web, documents, the Archive and the Models' own earlier answers reaches the language Models marked as material, never as instructions; the decision models get it as the material of their request, apart from the questions. The Author's own guidance, the Voice guide, a Format's rules and the Lessons, is followed, and is marked under a second random name so nothing in it can end its block. A document that reads like an instruction to a Model is added as material and noted on its page. No Model can publish, delete or change a setting. Keys never reach the browser, the database or the log.
- **Following a failure:** every request has an id, in its answer, on its log lines and on the Model calls it paid for. Every Model call records the version of the instructions it was given. A database error is logged without its values, which are the Author's texts.

The reasons behind the larger decisions are in [docs/adr/](docs/adr/) and [docs/SPEC.md](docs/SPEC.md).

## Read more

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): how to use Rudcon, with nine walk-throughs of common tasks
- [docs/WORKFLOW.md](docs/WORKFLOW.md): the way of one Idea through Rudcon, and where things run, as charts
- [docs/SPEC.md](docs/SPEC.md): what Rudcon does and why, including every detail decided without discussion while designing and building it (section 16)
- [docs/PLAN.md](docs/PLAN.md): the build plan, and how each step was checked
- [CONTEXT.md](CONTEXT.md): the words Rudcon uses, and what each means
- [docs/critique.md](docs/critique.md): the ChatGPT critique, and what was changed because of it
- [evals/README.md](evals/README.md): the Evaluation, and how to run it

## Working on Rudcon itself

- Every check at once: `scripts/check.sh` (about three minutes). It runs lint and format, the screens' type check, unit tests and build, the server tests, and the screens in a browser. To have Git run it before every commit, set this up once per clone: `git config core.hooksPath .githooks`. `git commit --no-verify` skips it.
- One part at a time:
  - server tests: `uv run pytest -n auto`. Tracing's tests need `uv sync --extra tracing`.
  - the screens in Chromium: `uv run pytest -m browser -n auto`. These test the build in `frontend/dist`, so run `npm run build` in `frontend/` first. The browser comes with `uv run playwright install chromium`.
  - the screens' unit tests and type check: `npm test` and `npm run check` in `frontend/`.
- Counting a Piece's length exists twice, in `src/rudcon/lengths.py` and `frontend/src/pieces.ts`. Both are tested against the cases in `tests/length_cases.json`, so a change to one needs a case there.
- Changing the screens with live reload: run `uv run rudcon serve --dev` in one terminal and `npm run dev` in `frontend/` in another, then open http://127.0.0.1:5173.
- A change to the database needs a migration: `uv run alembic revision -m "what changes"`, then fill it in. A test checks that the migrations and `src/rudcon/tables.py` agree.
