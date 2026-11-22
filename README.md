# Rudcon

Rudcon is a command center for one person's content creation. It carries an Idea to published Pieces on a website (a blog), X, YouTube (Shorts and Livestreams) and LinkedIn, and shows how those Channels are doing.

## Why it is useful

Writing for four platforms usually means writing four times, and losing track of what was said where. Rudcon turns that into one pipeline:

1. **Inspiration, Ideas and Deciding** find the Ideas worth writing. On Inspiration, a Model suggests Ideas from what you published, how it did, your Knowledge base and, when you allow it, the web. On Ideas, you capture your own in one line. On Deciding, you weigh one with Sharpen, the Judge and a check of whether it has been done, until you know: write it, or drop it.
2. **The Content Workshop** is where you write each Idea once, as a Core text: the whole thought, in your words. A chat and a Council of Models from different makers help you make it more valuable and less boring. They never change your text; you insert what you like.
3. **The Channel pages** turn the Core text into Pieces for each platform, drafted by a Model that follows your Voice guide, the platform's limits, your Lessons and your best earlier Pieces. Each Piece has its own page with a live Preview of how it will look on the platform. You fine-tune, approve, and post them yourself.
4. **The Archive** keeps what was published, with its Core text and its numbers. The chat and the Suggestion run search it beside your Knowledge base whenever they need to.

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
        suggest -->|you accept one| idea
        idea -->|Decide on this| decide
        sharpen -.-> decide
        judge -.-> decide
        done -.-> decide
    end

    subgraph workshop["Content Workshop"]
        core["Write the Core text<br/>saved as you type"]
        chat(["Chat<br/>searches, cites,<br/>proposes passages"])
        council(["Council<br/>Models of four makers<br/>answer, discuss, sum up"])
        finish["Finish the Core text"]
        send["Send it to Channels<br/>choose the Formats"]
        chat -.->|you insert what you like| core
        council -.->|you insert what you like| core
        core --> finish --> send
    end

    subgraph channels["Channel pages: Website, X, YouTube, LinkedIn"]
        draft(["Draft each Piece<br/>Voice guide, Format limits,<br/>Lessons, Examples"])
        tune["Fine-tune and approve<br/>counted as the platform counts"]
        handoff["Hand-off<br/>copy it, or export the Blog post"]
        post["You post it yourself,<br/>then mark it published"]
        draft --> tune --> handoff --> post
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
3. **Inspiration**, **Ideas** and **Deciding**: sample Suggestions in two groups, one row each; the Ideas waiting; and on Deciding, "Explain jailbreaks without the jargon" with its Verdict, one line per Criterion, and the answer to *Has it been done?*.
4. **Content Workshop**: open "Why AI agents leak data, and the one question that stops it". The Core text, the chat beside it with an answer that cites the Knowledge base, and a Council round with its summary. On a window narrower than about 1350 pixels, the chat sits at the bottom of the page.
5. **X** in the sidebar: a draft, a post waiting for Hand-off, and published posts with their numbers, each counted as X counts it.
6. **Archive** and **Start page**: what was published, with its numbers.
7. **Models**: which Model does each task, and the Council's seats. Its spending is your own, not a sample: $0.00 until you add a key and use a Model.

With an OpenRouter key in `.env`, the Models answer too: find Suggestions, judge an Idea, ask the chat, ask the Council, draft a Piece. The [user guide](docs/USER_GUIDE.md) has nine walk-throughs.

| Course requirement | Where it is met |
|---|---|
| Agent purpose | This README: what Rudcon is, why it is useful, who it is for. [Spec](docs/SPEC.md), section 1 |
| Core functionality | The pipeline above. Three LangGraph graphs: two agents that choose their own Tools, the Suggestion run and the chat (agentic retrieval over the Knowledge base and the Archive), and the Council, which runs in stages without Tools. Spec, sections 3 and 6 |
| User interface | Thirteen screens in the sidebar, plus a page for each Core text and each document, at desktop and phone width, light and dark; every failure says what happened. Spec, sections 4, 5 and 9 |
| Technical implementation | See "How it is built" below. 539 server tests, 87 tests of the screens' own logic and 28 tests of the screens in a browser, all run before every commit. Spec, sections 8 to 10 |
| Documentation | The [user guide](docs/USER_GUIDE.md) with nine walk-throughs, the [workflow chart](docs/WORKFLOW.md), the [spec](docs/SPEC.md) with every detail decided without discussion, while designing and building (section 16), the [plan](docs/PLAN.md) with how each step was checked, the [glossary](CONTEXT.md) and three [decision records](docs/adr/) |

The optional tasks done and not done are listed in the spec, section 13. What has not been checked against the real service: the YouTube and X Connections, for want of accounts so far, and tracing to Langfuse, for want of a Langfuse project; all three are tested against stand-ins. The [ChatGPT critique](docs/critique.md) was run, and its file records what was changed because of it and what was left aside, with the reasons. The Ragas evaluation report is not built ([plan](docs/PLAN.md), "What comes next").

## What a session costs

Measured while Rudcon was built, with the default Models: a drafted Piece under one cent, a chat answer one to three cents, a web search about two cents, a Council round with discussion under one cent, a Suggestion run about four cents, a Verdict a hundredth of a cent. The Models page shows what the month has cost.

## How it is built

- **Backend:** Python 3.12 with FastAPI, SQLite (with FTS5 and sqlite-vec for search by words and by meaning), SQLAlchemy and Alembic migrations.
- **Screens:** React with TypeScript and Vite.
- **Models:** all through OpenRouter. Language models write; decision models (Jev, GPT-6 Luna Decisions) judge, through OpenRouter's decisions endpoint.
- **Agents:** the chat and the Suggestion run are agents, each a LangGraph loop: a Model decides, Rudcon acts, the Model decides again, up to six steps for the chat and eight for a Suggestion run. The Council is a LangGraph graph of stages (opinions, a pause, the discussion, the summary) and uses no Tools. All three are saved in SQLite after every step, so a run cut off by a restart can be resumed.
- **Tools, and how a Model calls one:** the Knowledge base with the Archive (agentic retrieval), the Archive, Channel statistics, the Ideas, and web search, which always waits for your confirmation. Every Tool only reads. Rudcon does not use the API's built-in function calling. The prompt lists the Tools switched on, each with what it does and the input it takes, and the Model answers with one JSON object: either `{"use": "knowledge_base", "input": {"query": "…"}}` or its answer with the passages it used. Rudcon's code checks that the Tool is switched on and within its limit per answer, runs it, and gives the result back marked as material.
- **Safety:** Rudcon listens on this machine only and refuses requests from other websites. Text from the web, documents, the Archive and the Models' own earlier answers reaches the language Models marked as material, never as instructions; the decision models get it as the material of their request, apart from the questions. No Model can publish, delete or change a setting. Keys never reach the browser, the database or the log.

The reasons behind the larger decisions are in [docs/adr/](docs/adr/) and [docs/SPEC.md](docs/SPEC.md).

## Read more

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): how to use Rudcon, with nine walk-throughs of common tasks
- [docs/WORKFLOW.md](docs/WORKFLOW.md): the way of one Idea through Rudcon, and where things run, as charts
- [docs/SPEC.md](docs/SPEC.md): what Rudcon does and why, including every detail decided without discussion while designing and building it (section 16)
- [docs/PLAN.md](docs/PLAN.md): the build plan, and how each step was checked
- [CONTEXT.md](CONTEXT.md): the words Rudcon uses, and what each means
- [docs/critique.md](docs/critique.md): the ChatGPT critique, and what was changed because of it

## Working on Rudcon itself

- Every check at once: `scripts/check.sh` (about 45 seconds). It runs lint and format, the screens' type check, unit tests and build, the server tests, and the screens in a browser. To have Git run it before every commit, set this up once per clone: `git config core.hooksPath .githooks`. `git commit --no-verify` skips it.
- One part at a time:
  - server tests: `uv run pytest -n auto`. Tracing's tests need `uv sync --extra tracing`.
  - the screens in Chromium: `uv run pytest -m browser -n auto`. These test the build in `frontend/dist`, so run `npm run build` in `frontend/` first. The browser comes with `uv run playwright install chromium`.
  - the screens' unit tests and type check: `npm test` and `npm run check` in `frontend/`.
- Counting a Piece's length exists twice, in `src/rudcon/lengths.py` and `frontend/src/pieces.ts`. Both are tested against the cases in `tests/length_cases.json`, so a change to one needs a case there.
- Changing the screens with live reload: run `uv run rudcon serve --dev` in one terminal and `npm run dev` in `frontend/` in another, then open http://127.0.0.1:5173.
- A change to the database needs a migration: `uv run alembic revision -m "what changes"`, then fill it in. A test checks that the migrations and `src/rudcon/tables.py` agree.
