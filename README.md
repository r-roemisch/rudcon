# Rudcon

Rudcon is a command center for one person's content creation. It carries an Idea to published Pieces on a website (a blog), X, YouTube (Shorts and Livestreams) and LinkedIn, and shows how those Channels are doing.

## Why it is useful

Writing for four platforms usually means writing four times, and losing track of what was said where. Rudcon turns that into one pipeline:

1. **Ideas** are captured in one line, sharpened, judged, or suggested by a Model that looks at what you published, how it did, your Knowledge base and, when you allow it, the web.
2. **The Content Workshop** is where you write each Idea once, as a Core text: the whole thought, in your words. A chat and a Council of Models from different makers help you make it more valuable and less boring. They never change your text; you insert what you like.
3. **The Channel pages** turn the Core text into Pieces for each platform, drafted by a Model that follows your Voice guide, the platform's limits, your Lessons and your best earlier Pieces. You fine-tune, approve, and post them yourself.
4. **The Archive** keeps what was published, with its Core text and its numbers, and your Knowledge base and Archive are searched by every Model that helps you.

Along the way, Rudcon learns from what you do: thumbs, edits, redraft notes and decisions become Lessons, but only the ones you switch on.

## Who it is for

One person who publishes regularly on several platforms about a few Subjects, writes in their own voice, and wants AI help without handing over the writing. It runs on your own machine and keeps everything there, except what is sent to the Models you choose.

## Start it

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 (20.19 and newer also works). In this folder, run:

```
uv run rudcon serve
```

Then open http://127.0.0.1:8000. The first start takes a minute longer, because it builds the screens.

- **With no keys at all**, Rudcon starts and everything that needs no Model works: Ideas, writing Core texts, the Channel pages' Hand-off, the Archive, the Knowledge base by words.
- **For a demonstration**, switch on **Demo mode** in Settings. Every screen fills with clearly labelled sample data about AI security, kept in a database of its own; your own data is untouched.
- **To use the Models**, copy `.env.example` to `.env` and put in your [OpenRouter](https://openrouter.ai/keys) key. One key reaches every Model: Claude, GPT, Gemini, DeepSeek and the decision models Jev and GPT-6 Luna Decisions. A monthly spending cap (25 USD by default) stops every call when it is reached.
- **Optional:** a Google sign-in client for YouTube's numbers, an X app's credentials for X's numbers, and Langfuse keys for tracing. `.env.example` says where to get each.

## What a session costs

Measured while Rudcon was built, with the default Models: a drafted Piece under one cent, a chat answer one to three cents, a web search about two cents, a Council round with discussion under one cent, a Suggestion run about four cents, a Verdict a hundredth of a cent. The Models page shows what the month has cost.

## How it is built

- **Backend:** Python 3.12 with FastAPI, SQLite (with FTS5 and sqlite-vec for search by words and by meaning), SQLAlchemy and Alembic migrations.
- **Screens:** React with TypeScript and Vite.
- **Models:** all through OpenRouter. Language models write; decision models (Jev, GPT-6 Luna Decisions) judge, through OpenRouter's decisions endpoint.
- **Agents:** the chat, the Council and the Suggestion run are LangGraph graphs, saved in SQLite after every step, so a run cut off by a restart can be resumed. Their Tools only read: the Knowledge base with the Archive (agentic retrieval), the Archive, Channel statistics, the Ideas, and web search, which always waits for your confirmation.
- **Safety:** Rudcon listens on this machine only and refuses requests from other websites; text from the web, documents, the Archive and the Models' own earlier answers reaches the Models fenced off as material, never as instructions; no Model can publish, delete or change a setting; keys never reach the browser, the database or the log.

The reasons behind the larger decisions are in [docs/adr/](docs/adr/) and [docs/SPEC.md](docs/SPEC.md).

## Read more

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): how to use Rudcon, with nine walk-throughs of common tasks
- [docs/SPEC.md](docs/SPEC.md): what Rudcon does and why, including every decision taken while building it (section 16)
- [docs/PLAN.md](docs/PLAN.md): the build plan, and how each step was checked
- [CONTEXT.md](CONTEXT.md): the words Rudcon uses, and what each means
- [docs/critique.md](docs/critique.md): the ChatGPT critique

## Working on Rudcon itself

- Every check at once: `scripts/check.sh` (about 45 seconds). It runs lint and format, the screens' type check, unit tests and build, the server tests, and the screens in a browser. To have Git run it before every commit, set this up once per clone: `git config core.hooksPath .githooks`. `git commit --no-verify` skips it.
- One part at a time:
  - server tests: `uv run pytest -n auto`. Tracing's tests need `uv sync --extra tracing`.
  - the screens in Chromium: `uv run pytest -m browser -n auto`. These test the build in `frontend/dist`, so run `npm run build` in `frontend/` first. The browser comes with `uv run playwright install chromium`.
  - the screens' unit tests and type check: `npm test` and `npm run check` in `frontend/`.
- Counting a Piece's length exists twice, in `src/rudcon/lengths.py` and `frontend/src/pieces.ts`. Both are tested against the cases in `tests/length_cases.json`, so a change to one needs a case there.
- Changing the screens with live reload: run `uv run rudcon serve --dev` in one terminal and `npm run dev` in `frontend/` in another, then open http://127.0.0.1:5173.
- A change to the database needs a migration: `uv run alembic revision -m "what changes"`, then fill it in. A test checks that the migrations and `src/rudcon/tables.py` agree.
