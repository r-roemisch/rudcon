# How Rudcon works

One Idea goes the whole way: from a Suggestion on Inspiration or a line on Ideas, weighed on Deciding until you decide it is worth your time, through one Core text written in the Content Workshop, to a Piece on each Channel, published by you and kept in the Archive with its numbers. Models help at every stage, and what you do with their help teaches them.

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

**Reading the chart:** a rectangle is something you do; a rounded box is something a Model does; a cylinder is something Rudcon keeps. Solid arrows are the way one Idea goes, and a label on one names the button that leads on; dotted arrows are help, and what flows back.

- **The way on is always one button.** After Accept or Capture, *Decide on this now* opens the new Idea on Deciding; after Send, *Open the first Piece*; between Pieces, on any Channel, *Next Piece*. Each move to the next stage takes at most three clicks, and browser tests count them.

- **Nothing is published by a Model.** Every Model only proposes: Insert, Approve and Mark published are yours, and the chat and the Council never change your Core text.
- **Nothing is written without your decision.** On Deciding, the Judge, Sharpen and *Has it been done?* only advise: Go, Later and Drop are yours. A reason for dropping teaches the Suggestions what you don't want.
- **The chat and Suggestions are agents.** Each is a LangGraph loop in which the Model decides which of its Tools to use: the Knowledge base with the Archive, the Archive, Channel statistics, the Ideas, and web search, which always waits for you to confirm what it will search. Every Tool only reads. **The Council** is a LangGraph graph too, run in stages without Tools: its members read what the chat already found.
- **Every Model call goes through OpenRouter,** one key for all makers, and counts toward the monthly spending cap, which stops every call once reached.

## Where things run

```mermaid
flowchart LR
    browser["Your browser<br/>the screens, React"]
    subgraph machine["Your machine"]
        server["Rudcon<br/>FastAPI on 127.0.0.1 only"]
        db[("rudcon.db<br/>SQLite: your data,<br/>search by words and meaning")]
        runs[("runs.db<br/>the agents' saved steps")]
        files[("documents, backups,<br/>the log")]
        server --- db
        server --- runs
        server --- files
    end
    openrouter["OpenRouter<br/>Claude, GPT, Gemini, DeepSeek and more;<br/>decision Models; web search"]
    platforms["YouTube and X APIs<br/>your numbers, read only"]
    web["Web pages<br/>you add to a Knowledge base"]
    browser <-->|same machine only| server
    server -->|your texts, for the Models you choose| openrouter
    server -->|with your sign-in| platforms
    server -->|through a guarded fetcher| web
```

Your data stays on your machine. What leaves it: what a Model needs for the task you asked for, sent to OpenRouter and the maker of the Model you picked; the addresses of your published Pieces, to read their numbers from YouTube and X; and the web pages you ask Rudcon to read. Tracing to Langfuse is off unless you set its keys. Backups stay in the data folder unless you put them in a folder your cloud storage copies.
