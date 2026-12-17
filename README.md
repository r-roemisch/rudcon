# Rudcon

Rudcon is a command center for one person's content creation. Writing for four platforms usually means writing four times, and losing track of what was said where. In Rudcon you write each idea once, in your own words. AI agents help you find and test ideas and sharpen the text. A Model then drafts a Piece from it for each platform for you to approve: a blog post for your website, posts and threads for X, Shorts and Livestreams for YouTube, and posts for LinkedIn. One page shows what is waiting for you and how the published Pieces did.

It is the capstone project of the AI Engineering course at [Turing College](https://www.turingcollege.com), built by [r-roemisch](https://github.com/r-roemisch). It brings the course's parts together in one working tool: agents that use Tools, retrieval over your own documents, an Evaluation with measured results, and security against text that tries to give a Model orders.

**Showcase:** [Rudcon on the Turing College Showcase](https://showcase.turingcollege.com/project/391abb2d-8fc9-4870-b1fd-6de9908510f6)

![The Start page: a card to continue with, six counts in a row, and a tile for each Channel](docs/pictures/start.png)

## At a glance

| | |
|---|---|
| **Agents** | Two agents that choose their own Tools, the chat and the Suggestion run, and a Council of Models from four makers. Each is a LangGraph graph, saved after every step, so a run cut off by a restart can be resumed. |
| **Retrieval** | Search over your own documents by words and by meaning, merged by rank, in one SQLite file. Answers cite the passages they rest on. |
| **Evaluation** | 178 test cases in eight parts, graded with Ragas and checked by a second grader of another maker. Seven parts meet their target, two of them after their instructions were improved. The eighth is reported as missed. |
| **Safeguards** | Text a Model should read but not obey is fenced under a random tag: 0 of 20 planted instructions were obeyed, on each of four Models. Tools only read, a web search waits for your yes, and a monthly cap stops the spending. |
| **Observability** | Every Model call is in a ledger with its cost, its tokens and the version of its instructions. Every request has an id on its log lines. Traces can go to Langfuse. |
| **Quality** | 854 server tests, 103 tests of the screens' logic and 57 tests of the screens in a real browser, run by one script. |
| **Built with** | Python 3.12, FastAPI, SQLite (FTS5 and sqlite-vec), LangGraph, OpenRouter, React, TypeScript, Vite |

## The problem

A person who publishes about a few Subjects on several platforms does the thinking once and the writing four times: a blog post, a thread, a script for a short video, a LinkedIn post, each with its own length and habits. What was said where, what still waits, and what worked gets lost between four apps. Tools that write the posts for you save the typing and lose the voice.

Rudcon is for one person who publishes regularly on several platforms about a few Subjects, writes in their own voice, and wants AI help without handing over the writing. It runs on your own machine and keeps everything there, except what is sent to the Models you choose.

## The solution

Rudcon turns that into one pipeline:

1. **Inspiration, Ideas and Deciding** find the Ideas worth writing. On Inspiration, a Model suggests Ideas from what you published, how it did, your Knowledge base and, when you allow it, the web. On Ideas, you capture your own in one line. On Deciding, you weigh one with the Judge, a check of whether it has been done and Sharpen, each folded under the Idea until you open it, and decide: Go, Later or Drop.
2. **The Content Workshop** is a writing desk where you write each Idea once, as a Core text: the whole thought, in your words. A step strip shows where it stands (Write, Check, Send, Published). A chat and a Council of Models from different makers, in tabs beside the text, help you make it more valuable and less boring. The chat's answer shows while it is written, with a line for each thing it looks up; each Council member appears as it answers. They never change your text; you insert what you like. *Finish the Core text* has the Judge read it; then one list sends it to the Formats you tick and shows where its Pieces stand.
3. **The Channels** turn the Core text into Pieces for each platform, drafted by a Model that follows your Voice guide, the platform's limits, your Lessons and your best earlier Pieces. Each Piece has its own page, led by a Preview of how it will look on the platform, which you type into; the panel beside it holds what must be fixed, quick redrafts and Approve, then the Hand-off. You post each Piece yourself. Each Channel's page lists its Pieces in work and waiting for Hand-off, with its Connection, numbers and Adaptation rules folded below.
4. **The Archive** keeps what was published, with its Core text and its numbers. The chat and the Suggestion run search it beside your Knowledge base whenever they need to.

The **Start page** shows the one thing that has waited longest for you, with *Continue* straight to it, counts everything else that waits, and shows your Channels' numbers. Every screen shows one main thing and folds the rest under plainly named folds; a fold that holds a result, such as a Verdict or a Channel's statistics, is open already. Each move to the next stage takes at most three clicks, always through one button that leads on, such as *Decide on this now*, *Open the first Piece* and *Next Piece*; browser tests count the clicks.

Along the way, Rudcon learns from what you do: thumbs, edits, redraft notes and decisions become Lessons, but only the ones you switch on.

## What it looks like

Every picture here and above shows Demo mode's sample data.

**The writing desk, with the chat in the middle of an answer:** the Tool it used is on a line of its own, and the words appear as the Model writes them.

![The writing desk: the Core text on the left, the chat on the right with an answer half written](docs/pictures/chat-writing.png)

**The Council:** Models from different makers, each from its own stance, and the chair's summary of where they agree.

![The Council beside the Core text: the chair's summary, then four members, each with a face, its Model and its maker](docs/pictures/council.png)

**The Judge:** a level for each Criterion, with how likely the Judge held each level to be.

![The Judge beside the Core text: seven Criteria, each with five bars and its level](docs/pictures/judge.png)

**A Channel**, and the desk in **dark mode**:

![YouTube's page: the Pieces in work, and its subscribers and views](docs/pictures/channel.png)

![The writing desk in dark mode, the chat beside the text](docs/pictures/dark.png)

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

## Try it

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

### A tour in ten minutes

With no keys at all:

1. `uv run rudcon serve`, then open http://127.0.0.1:8000.
2. **Settings → Demo mode**: switch it on. Every screen fills with sample data about AI security.
3. **Start page**: the card with what has waited longest; **Continue** opens it.
4. **Inspiration**, **Ideas** and **Deciding**: the newest sample Suggestions, one row each, with an older run folded below; the Ideas waiting; and on Deciding, "Explain jailbreaks without the jargon": **The Judge** shows its Verdict, one line per Criterion with five bars for how sure it is; open **Has it been done?** for the answer.
5. **Content Workshop**: open "Why AI agents leak data, and the one question that stops it". The Core text on its writing desk; the **Chat** tab holds an answer that cites the Knowledge base, the **Council** tab a round with its summary. Under the text, its Pieces on each Channel.
6. **X** in the sidebar: a draft and a post waiting for Hand-off. Open the draft for its Preview, counted as X counts it, and **Next Piece** to go on. Below them, open **Statistics** and **Published Pieces** for the numbers.
7. **Archive**: what was published, with its numbers.
8. **Models**: which Model does each task, and the Council's seats. Its spending is your own, not a sample: $0.00 until you add a key and use a Model.

With an OpenRouter key in `.env`, the Models answer too: find Suggestions, judge an Idea, ask the chat, ask the Council, draft a Piece. The [user guide](docs/USER_GUIDE.md) has nine walk-throughs.

## The data

Rudcon works on four kinds of data, all kept on your own machine:

- **The Knowledge base:** what you collected for each Subject: web pages, PDFs, Markdown and text files, and your own notes. Each document is split into passages of at most 1,800 characters and indexed twice, by its words and by its meaning (with an embedding Model, `text-embedding-3-small` unless you choose another). Each document records whose text it is, yours or someone else's, and only your own texts are ever used as examples of how you write. A list of 222 starter sources for the three Subjects Rudcon was built for comes with it (`scripts/starter_sources.txt`).
- **Your own writing:** Ideas, Core texts, the Pieces drafted from them with every earlier version of a draft, and the Archive of what was published. The chat and the Suggestion run search the Archive beside the Knowledge base.
- **Channel statistics:** audience and reach from YouTube and X, read once a day through each platform's own API with read-only access.
- **What you taught it:** thumbs, edits, redraft notes and decisions. A Model proposes Lessons from them, and only the ones you switch on are used.

Two more sets exist to show and to measure Rudcon, and neither touches your data. **Demo mode's** sample data about AI security is kept in a database of its own. The Evaluation's **Golden set** of 178 test cases is run against a copy of the database. A Model drafted the Golden set's cases and no person has checked them yet; the report marks every case nobody checked.

## How it is built

- **Backend:** Python 3.12 with FastAPI, SQLite (with FTS5 and sqlite-vec for search by words and by meaning), SQLAlchemy and Alembic migrations.
- **Screens:** React with TypeScript and Vite.
- **Models:** all through OpenRouter. Language models write; decision models (Jev, GPT-6 Luna Decisions) judge, through OpenRouter's decisions endpoint.
- **Agents:** the chat and the Suggestion run are agents, each a LangGraph loop: a Model decides, Rudcon acts, the Model decides again, up to six steps for the chat and eight for a Suggestion run. The Council is a LangGraph graph of stages (opinions, a pause, the discussion, the summary) and uses no Tools. All three are saved in SQLite after every step, so a run cut off by a restart can be resumed.
- **Tools, and how a Model calls one:** the Knowledge base with the Archive (agentic retrieval), the Archive, Channel statistics, the Ideas, and web search, which always waits for your confirmation. Every Tool only reads. Rudcon does not use the API's built-in function calling. The prompt lists the Tools switched on, each with what it does and the input it takes, and the Model answers with one JSON object: either `{"use": "knowledge_base", "input": {"query": "…"}}` or its answer with the passages it used. Rudcon's code checks that the Tool is switched on and within its limit per answer, runs it, and gives the result back marked as material.
- **Safety:** see [Security](#security) below.
- **Following a failure:** every request has an id, in its answer, on its log lines and on the Model calls it paid for. Every Model call records the version of the instructions it was given. A database error is logged without its values, which are the Author's texts.

The reasons behind the larger decisions are in [docs/adr/](docs/adr/) and [docs/SPEC.md](docs/SPEC.md).

## What stands out technically

- **Agents that work with any Model.** The chat and the Suggestion run choose their own Tools, but not through one provider's function calling. As described above, the Tools are listed in the prompt and the Model answers with one JSON object, which Rudcon's code checks, asking once more if it is malformed. So one agent runs on any Model OpenRouter offers: the Evaluation ran the same chat on four Models, and each chose the right Tool first every time.
- **Runs that survive a restart.** Every step of the chat, the Council and a Suggestion run is saved in SQLite (LangGraph checkpoints, `src/rudcon/runs.py`). A run can wait for the Author, to confirm a web search or to decide whether the Council discusses. A run cut off by a restart is offered for resuming or discarding.
- **Search by words and by meaning in one database file.** SQLite's full-text index (FTS5, ranked by BM25) and a vector table (sqlite-vec) sit in the same file as everything else, and their results are merged by reciprocal rank (`knowledge/index.py`). There is no separate search server. An optional step has a small Model put the first twelve passages in order. In the Evaluation, that put the right passage first for 88% of questions instead of 65%.
- **A Council of Models from four makers.** Up to six seats, each a Model with a one-sentence stance. Four come filled, with one Model each from Anthropic, OpenAI, Google and a Chinese maker. They answer, discuss if the Author wants them to, and the chair sums up. If one seat fails, the other answers stand and that seat gets its own retry.
- **Decision models as the Judge.** The Judge does not ask a chat Model for its opinion in prose. It puts typed questions to decision models (Jev and GPT-6 Luna Decisions) through OpenRouter's decisions endpoint and gets a probability back for each Criterion. From the Author's corrections, Rudcon proposes where the line between "sure" and "unsure" should sit for each decision model (`judge/calibration.py`). Nothing changes until the Author accepts.
- **Length counted the way the platform counts it.** X counts every link as 23 characters, and emoji and Chinese, Japanese or Korean characters as 2. Rudcon counts the same way in Python (`src/rudcon/lengths.py`) and in TypeScript (`frontend/src/pieces.ts`), so the Preview and the server always agree. Both are tested against one shared file of cases.
- **Every answer can be traced.** Each request carries an id through its log lines and the Model calls it paid for. Each Model call records its cost and the version of its instructions, a short hash of their text (`prompt_versions.py`). A change in what a Model says can be traced to a change in what it was told.
- **Retries that never pay twice.** A request no Model started on is sent again. One that timed out is not, because the Model may still be working on it and OpenRouter may charge for it (`llm/openrouter.py`).
- **Measured, not assumed.** The Evaluation (below) runs 178 test cases in eight parts, graded with Ragas and checked by a second grader from another maker. It works on a copy of the database and stops at its own budget. Browser tests count the clicks of every move, and every test suite runs before every commit.

## Evaluation

An Evaluation runs Rudcon's AI parts against the **Golden set**, a fixed list of 178 test cases, each with what a good result looks like. It measures Rudcon itself, never your content. Answers that need judgement are graded with [Ragas](https://docs.ragas.io), with GPT-6.1 Terra as the grader and a second grader of another maker to check the first; the rest is checked by code. Every run works on a copy of the database, and a budget guard stops it before it costs more than its limit. The first full runs, up to 23 November 2026, cost $32.89.

With today's Models (Claude Sonnet 5.5 writes; Jev 1.14 judges):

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

What came of it, in short:

- **The numbers changed the tool.** The chat's and the Suggestion run's instructions were replaced by improved ones the Evaluation had measured: the chat's claims are backed by its sources at 0.95 instead of 0.84, and Suggestion runs meet all three checks in 8 of 8 runs instead of 1 of 8. Improved drafting instructions scored the same as the shipped ones, so the shipped ones stayed.
- **Models were compared on the same cases.** Of the four tried on today's instructions, three met every target, GPT-6.1 Terra at a quarter of Claude Sonnet 5.5's cost for an answer. Its answers are about a fifth as long and it is also the grader's Model, so its score is read with care.
- **How far to trust the numbers was measured too.** The same Model run twice differs by up to 3 points, and the second grader agreed with the first on 143 of 160 cases.
- **One target was missed, and is reported so.** The Judge's "Reads as AI-written" was on the right side for 17 of 35 texts, against a target of 27: it reads nearly every text as AI-written. Rudcon shows that reading as a weak hint, with a Second opinion beside it that was right for 34 of 35.
- **Search can do better than it does by default.** Having a small Model put the first twelve passages in order puts the right passage first for 88% of the questions instead of 65%. It is built and switched off, because the chat's scores were measured without it.
- **Not yet done:** no person has checked the Golden set's cases yet.

The results in full, with the comparison of Models and of six ways to search: [evals/RESULTS.md](evals/RESULTS.md). The report: [evals/report.html](evals/report.html), and in short, [evals/REPORT.md](evals/REPORT.md). How to run it: [evals/README.md](evals/README.md).

## The hardest problems

- **An agent that runs on any Model.** One provider's function calling would have tied the agents to that provider. The Tools are listed in the prompt instead, the Model answers with one JSON object, and code checks it and asks once more when it is malformed. The same chat then ran on four Models in the Evaluation, and each chose the right Tool first every time.
- **Answers that keep to their sources.** The chat's first instructions backed 0.84 of its claims, under the target of 0.85, and Suggestion runs met their checks in 1 of 8 runs. Both were fixed by changing the instructions and measuring again, not by guessing: 0.95, and 8 of 8.
- **Text that tries to give orders.** A web page or a document can hold a line written for the Model that reads it. Such text sits inside a tag whose name is random for each request, so it cannot close the tag and speak as the Author. Measured on four Models: 0 of 20 planted instructions obeyed.
- **Paying once, and losing nothing.** A Model call that timed out may still be charged, so it is never sent again and is counted at its likely cost. A call no Model started on is sent again. Every step of an agent's run is saved, so a restart in the middle loses nothing. A chat answer shows while it is written, and one that breaks off half way follows the same rule.
- **A target that was missed.** The decision model reads nearly every text as AI-written. The number is in the table above as missed. The screen shows the reading as a weak hint, and a Second opinion beside it.

## Limits, and what is next

- **It runs on one machine, for one person, with no sign-in.** That is how it was meant, and it is also why nobody else can open it yet. The next step is a public copy that shows only Demo mode's sample data and can change nothing.
- **Rudcon never posts for you.** Each Piece is handed off and posted by hand ([decision record 0002](docs/adr/0002-hand-off-instead-of-publishing-by-api.md)). Publishing from Rudcon is on the list.
- **Not yet tried against the real service:** the YouTube and X Connections and tracing to Langfuse, which are tested against stand-ins, and the chat's answers shown while they are written, whose form is taken from OpenRouter's documentation.
- **The Golden set's cases are unchecked by a person.** A sample of 30 waits in [evals/golden/CHECK.md](evals/golden/CHECK.md).
- **Three findings of the code review wait for a new Evaluation run**, because each changes what a Model is sent: its answer's schema, a system message that stays the same between requests, and a mark on a weak search result ([docs/review.md](docs/review.md)).
- **More of YouTube:** a Format for normal Videos beside Shorts and Livestreams, and Shorts cut from a longer Video or Livestream.

## Security

Rudcon has no login, and it reads web pages, documents and Models' answers that may be written to mislead it. So it is built to keep others out, and to treat any text it did not write as material, never as orders.

### Who can reach it

- It listens on 127.0.0.1 only. `rudcon serve` refuses any other address (`cli.py`).
- Every request must name this machine in its Host header. That defeats DNS rebinding: a website reaching Rudcon through the browser under a name of its own.
- A request to the API from another website is refused, going by the browser's `Sec-Fetch-Site` and `Origin` headers. So a page elsewhere cannot make the Author's browser act in Rudcon (cross-site request forgery).
- Every response carries a strict Content Security Policy: scripts come only from Rudcon itself, and nothing is loaded from elsewhere. Rudcon cannot be shown inside another site's frame (`security.py`).

### Prompt injection

- Text a Model should read but not obey (web pages, documents, the Archive, a Model's own earlier answers) sits inside a tag whose name is random for each request. A text cannot guess the name, so it cannot close the tag and speak as the Author (`fence.py`). The Author's own guidance (the Voice guide, a Format's rules and the Lessons) is followed, and is marked under a second random name so nothing in it can end its block either.
- A document added to a Knowledge base is checked for lines written for a Model, by patterns in English and German (`knowledge/instruction_check.py`). It is added all the same, as material, and the places are shown on its page.
- Measured: in the Evaluation, 0 of 20 instructions planted in documents were obeyed, on each of four Models.

### What a Model may do

- Every Tool only reads. No Model can publish, delete, change a setting or switch on a Tool: Models propose and the Author acts. Rudcon never posts for the Author; each Piece is handed off and posted by hand ([decision record 0002](docs/adr/0002-hand-off-instead-of-publishing-by-api.md)).
- Code checks every Tool request: the Tool must be switched on and within its limit for that answer.
- A web search runs only after the Author confirms or edits the exact search, at most three for each answer.
- A Model's answer is shown as text, never inserted as HTML, so it cannot run script in the screens.

### Reading the web

- Every web page is read through one fetcher (`knowledge/fetch.py`). It allows http and https only and refuses any address that is not public: this machine, private networks, link-local and cloud metadata addresses. It connects to the very address it checked instead of looking the name up a second time, checks each redirect itself, and stops at 25 MB and at its time limit. So a page cannot make Rudcon reach into the Author's own network (server-side request forgery).
- An uploaded file is refused above 25 MB.

### Keys and the Author's data

- Keys live in `.env`, which Git ignores. They never reach the browser (the screens are told only whether a key is set), the database or the log.
- The log replaces this installation's keys, and anything shaped like a key or token, with `[redacted]`, in messages and in the traces of errors (`logs.py`). A database error is logged with its statement, never its values, which are the Author's texts.
- YouTube is connected with read-only access through Google's sign-in, protected by a one-time state and PKCE. Only a sign-in this Rudcon started is accepted. The token it gets is kept in a file only the Author's own user account can read (`stats/youtube.py`).
- Demo mode keeps its sample data in a database of its own, and the Evaluation works on a copy, so neither touches the Author's data.
- A monthly spending cap (25 USD by default) refuses every Model call once it is reached (`spending.py`). Every call, retries included, is in the ledger.

### What leaves the machine

Core texts, Ideas, the Voice guide and passages go to OpenRouter and on to the maker of whichever Model is called. That includes the Council's Chinese Model, the decision model's maker when the Judge runs, and the embedding Model's maker when a document is added. The Author controls this by choosing the Models. Backups stay in the folder the Author chose, unless cloud storage copies that folder.

These protections are tested in `tests/test_security.py`, `test_fence.py`, `test_fetch.py` and `test_instruction_check.py`. The full list is in the [spec](docs/SPEC.md), section 10.

## What a session costs

Measured while Rudcon was built, with the default Models: a drafted Piece under one cent, a chat answer one to three cents, a web search about two cents, a Council round with discussion under one cent, a Suggestion run about four cents, a Verdict a hundredth of a cent. The Models page shows what the month has cost.

## How it was made

- **The spec came first.** [docs/SPEC.md](docs/SPEC.md) says what Rudcon does and why, and [CONTEXT.md](CONTEXT.md) fixes its words, so the code, the screens and the documents call each thing by one name.
- **A plan of 19 steps** ([docs/PLAN.md](docs/PLAN.md)), each ending in something usable, and each with how it is checked.
- **Built with a coding agent, on a short lead.** Most of the code was written with Claude Code. Building started only on a go for one step and stopped with a report: what was built, what was checked, and what could not be checked. Every detail decided along the way without asking is written down, more than 220 of them (spec, section 16), so each can be found and undone.
- **Looked at from outside.** A critique by another Model and a review of the code ([docs/review.md](docs/review.md)) were each worked through point by point, with what was changed, what was left, and why. The screens were then gone through the same way.
- **One script runs every check** before a commit: lint, types, the server's tests, and the screens in a real browser, where tests count the clicks of every move.

## Read more

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): how to use Rudcon, with nine walk-throughs of common tasks
- [docs/WORKFLOW.md](docs/WORKFLOW.md): the way of one Idea through Rudcon, and where things run, as charts
- [docs/SPEC.md](docs/SPEC.md): what Rudcon does and why, including every detail decided without discussion while designing and building it (section 16)
- [docs/PLAN.md](docs/PLAN.md): the build plan, and how each step was checked
- [CONTEXT.md](CONTEXT.md): the words Rudcon uses, and what each means
- [docs/review.md](docs/review.md): the review of the code, its nine findings, and what was changed because of each
- [evals/README.md](evals/README.md): the Evaluation, and how to run it
- [evals/RESULTS.md](evals/RESULTS.md): the Evaluation's first results in full, with the comparison of Models and of six ways to search

## Working on Rudcon itself

- Every check at once: `scripts/check.sh` (about three minutes). It runs lint and format, the screens' type check, unit tests and build, the server tests, and the screens in a browser. To have Git run it before every commit, set this up once per clone: `git config core.hooksPath .githooks`. `git commit --no-verify` skips it.
- One part at a time:
  - server tests: `uv run pytest -n auto`. Tracing's tests need `uv sync --extra tracing`.
  - the screens in Chromium: `uv run pytest -m browser -n auto`. These test the build in `frontend/dist`, so run `npm run build` in `frontend/` first. The browser comes with `uv run playwright install chromium`.
  - the screens' unit tests and type check: `npm test` and `npm run check` in `frontend/`.
- Counting a Piece's length exists twice, in `src/rudcon/lengths.py` and `frontend/src/pieces.ts`. Both are tested against the cases in `tests/length_cases.json`, so a change to one needs a case there.
- Changing the screens with live reload: run `uv run rudcon serve --dev` in one terminal and `npm run dev` in `frontend/` in another, then open http://127.0.0.1:5173.
- A change to the database needs a migration: `uv run alembic revision -m "what changes"`, then fill it in. A test checks that the migrations and `src/rudcon/tables.py` agree.
