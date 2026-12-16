# Rudcon user guide

How to use Rudcon, screen by screen. It starts with nine walk-throughs of the common tasks; the sections after them explain each screen in full. The words in capitals, such as Idea, Core text and Channel, are defined in [CONTEXT.md](../CONTEXT.md).

## Starting and stopping Rudcon

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 (20.19 and newer also works). Rudcon needs no keys to start.

1. Open a terminal in the `rudcon` folder.
2. Run:

   ```
   uv run rudcon serve
   ```

   On the first start, and whenever the screens have changed, Rudcon builds its screens first. That takes about a minute the first time.
3. When it prints `Rudcon is running at http://127.0.0.1:8000`, open that address in your browser. It also prints where your data is kept and where its log is.

To stop Rudcon, press Ctrl+C in that terminal.

Rudcon only listens on this machine. Nobody else on your network can open it, and other websites cannot send it requests through your browser.

### Settings

Rudcon reads its settings from a file called `.env` in the `rudcon` folder. To create it, copy `.env.example` to `.env`; that file explains each setting. The OpenRouter key switches on every Model: drafting, the Judge, the chat, the Council, Suggestions and search by meaning. Everything else is optional: the Google sign-in client for YouTube, the four X credentials, and the Langfuse keys for tracing. Without a key, the feature that needs it says which key is missing; the rest works.

### Where your data is kept

| What | Where |
|---|---|
| The database | `data/rudcon.db` |
| The original files of the Knowledge base | `data/documents` |
| Saved runs of the chat, the Council and Suggestions, until they finish | `data/runs.db` |
| Backups | `data/backups`, or the folder set as `RUDCON_BACKUP_DIR` |
| The YouTube sign-in, readable only by you | `data/connections/youtube.json` |
| Demo mode's sample data | `data/demo` |
| The log | `data/logs/rudcon.log`, at most four files of 1 MB each |

None of it goes into version control. The log never contains keys or tokens: Rudcon replaces them with `[redacted]` before writing.

### Backups

Rudcon backs up your own data once a day: when it starts, if the last backup is more than a day old, and again each day while it keeps running. A backup holds the database and the original files of the Knowledge base, in one zip file named after the day and time. It keeps the newest 14. **Settings → Backups** shows the last one and has **Back up now**; `uv run rudcon backup` does the same from a terminal.

- The backups sit in `data/backups`, on the same disk as your data. If that disk fails, they go with it. Set `RUDCON_BACKUP_DIR` in `.env` to a folder your cloud storage copies, such as one in OneDrive or Dropbox.
- Demo mode's samples are not backed up, and neither is the YouTube sign-in, which is a secret. After putting a backup back, connect YouTube again.

To put a backup back: stop Rudcon with Ctrl+C, then run `uv run rudcon restore data/backups/rudcon-….zip` with the backup's name, and start Rudcon again. Nothing is deleted: what the backup replaces is moved to a folder `data/before-restore-…`, which you can remove once you are sure.

### When something goes wrong

| Rudcon says | What happened, and what to do |
|---|---|
| Port 8000 is already in use | Rudcon, or another program, is already running on that port. Open http://127.0.0.1:8000 to check. To run a second Rudcon, start it with `uv run rudcon serve --port 8001`. |
| Rudcon's server is not answering | The terminal running Rudcon was closed, or Rudcon was stopped. Start it again, then press Try again on the screen. |
| Something went wrong inside Rudcon | A failure nobody foresaw. The message names the log file and a mark such as `[3fa9c1d2e4b7]`; the lines with that mark in the log are the details of this failure. |
| This screen failed to show | A screen broke in the browser. Press Show the screen again. The error was also sent to Rudcon's log. |
| What is shown here may be out of date | Rudcon could not load the screen again after a change, so it shows what it had. Your work on the screen is kept; press Try again. |
| What you wrote here is not saved yet. Leave without saving it? | You are leaving a form you changed but did not save: an Idea, the Voice guide, adaptation rules or the Council's seats. Choose Cancel to stay and save. The Core text and Pieces need no saving: they are kept as you type. |
| A Model is drafting this Piece already | The draft was asked for on another screen. It appears on its own when it is ready. |
| Rudcon will not listen on … | `RUDCON_HOST` in `.env` points beyond this machine. Remove that line. |
| … did not answer within 3 minutes. Rudcon did not send it again | The Model may still be working on it, and OpenRouter may charge for it, so Rudcon does not ask twice on its own. It is counted toward your cap at its likely cost. Try again when you are ready, or choose a faster Model. |
| Stop Rudcon first, then restore | A backup is put back only while Rudcon is stopped. Press Ctrl+C where it runs. |
| Rudcon's screens need building, and that needs Node.js | Install Node.js 22, then start Rudcon again. |

Messages from the Knowledge base are listed in its own section below.

## Finding your way

The sidebar is a map of the way content travels.

- **The line** runs from **Inspiration** through **Ideas**, **Deciding** and the **Content Workshop** to the **Archive**: Suggestions and your own lines become Ideas, an Idea worth it is written up as a Core text, made into Pieces, and kept once published.
- **The Channels** branch off the line, each in its own colour: Website green, X black (white in the dark theme), YouTube red, LinkedIn blue. A screen's title carries the same mark as its entry in the sidebar.
- **Below the line** are the screens that serve the whole pipeline: Models, Knowledge base and Settings.
- **Start page** at the top shows what is waiting for you, and how your Channels are doing.

Every screen shows one main thing; the rest waits under plainly named folds, each with one line on how it stands. Click a fold to open it. A fold that holds a result you came for is open already: the numbers on the Start page, a Channel's statistics, a Verdict. What there is to do next is in one colour, a violet: the main button of a screen, and every action written as words. The way on from one stage to the next is one button, such as **Decide on this now**, **Open the first Piece** or **Next Piece**, and never more than three clicks away.

The switch at the bottom of the sidebar sets the colours: System follows your computer's light or dark setting, or choose Light or Dark. The choice is remembered in this browser.

On a narrow window, the sidebar folds away behind the Menu button.

## Walk-throughs

Nine common tasks, from start to finish. Each section further down explains its screen in full.

### 1. From an Idea to a published Short and X post

1. On **Ideas**, type the Idea into the box at the top and press Enter.
2. Press **Decide on this now**, beside the notice that it was captured. On **Deciding**, press **Go: write the Core text**. Write the whole thought in the Content Workshop; it saves as you type.
3. Press **Finish the Core text**. The Judge reads it, and its tab beside the text opens with the Verdict.
4. Under the text, in **Channels**, the Formats you sent to last time come ticked. Tick **YouTube: Short** and **X: X post**, and press **Send to 2 Formats**. Rudcon drafts both at the same time, and goes on even if you leave the page.
5. Press **Open the first Piece**. Fine-tune the Short's hook, script, title and description right in its Preview; the counters show the limits. Press **Approve** (or Ctrl+Enter). **Next Piece** at the top takes you to the X post.
6. The panel beside the Preview turns into the Hand-off: press **Copy** beside each part, post it on the platform, paste the address under **Where it is published**, and press **Mark published**.
7. Both are now in the **Archive**, with their Core text. Once YouTube is connected, the Short's views appear beside it.
8. When nothing more will come of the Idea, press **More** at the top of its Core text's page, then **Close the Idea**, so it stops counting as open. Reopen it on **Ideas**, under **Closed Ideas**, to send its Core text to more Channels later.

### 2. Getting Suggestions, with and without web search

1. Open **Inspiration**, open **Find Suggestions** below the Suggestions waiting, and press the button of the same name. The fold's line says which Subject and Tools the run uses; change them under **Subject and Tools**.
2. The Tools **Archive**, **Channel statistics**, **Ideas** and **Knowledge base** let the Model see what you published, how it did, what you already have and what you collected.
3. Each Suggestion is one row: its title, Subject and reason. Click a row for its note and the sources it rests on. **Accept** the ones you want; they go to **Ideas**, and **Decide on this now** takes the last one straight to **Deciding**. **Dismiss** the rest.
4. To include the web, tick **Web search** too. The run stops and shows the searches it plans and their cost: edit them and press **Search**, or **Skip searching**.
5. **Keep** beside a web source adds that page to a Knowledge base. Suggestions from an earlier run that you never got to: open **Older Suggestions** and press **Clear these** above their group.

### 3. Deciding whether an Idea is worth writing

1. On **Ideas**, click an Idea and press **Decide on this**. It opens on **Deciding**.
2. If it is vague, open **Sharpen**, press **Sharpen**, and **Use this** under the clearest variant.
3. Open **The Judge**, tick the Criteria that matter and press **Judge**. Each Criterion gets one line: a level from 1 to 5, and **sure** or **unsure**. Click a line for its five written levels, a **Second opinion** with a reason, and **Your level** if you see it differently.
4. Open **Has it been done?**, press the button of the same name, check the search and its cost, and press **Search**. Read how much is already out there and which angle seems missing. **Add to the Idea** beside a page lets the Judge use it for Timeliness.
5. Decide, with the three buttons under the Idea's title. **Go: write the Core text** opens it in the Content Workshop; **Later** sends it back to Ideas; **Drop** discards it, and a line on why teaches the Suggestions what you don't want.

### 4. Asking the Council and using its proposals

1. In the Content Workshop, open a Core text and press the **Council** tab beside it. Write a question, such as "Would a busy manager read this to the end?"
2. Under the question, the seats that answer are named in one line; press **Change** to tick other seats, or **Strong Models for this question** if it deserves them. The estimate shows the cost.
3. Press **Ask the Council**. Each member appears as it answers, as one line: its face, its Model and who made it, and its verdict. Click a line for the whole answer.
4. If they disagree in interesting ways, press **Let them discuss**. The chair then summarises what they agree on, what is still open, and proposes passages; the summary comes first in the round.
5. Press **Insert** under a proposal to put it into the Core text at your cursor, or after the passage you last selected.

### 5. Finishing a Core text and sending it to Channels

1. Write the Core text until it says what you want. Press the **Chat** tab beside it: **Critique**, **Outline**, or select a passage and press **Tighten selection**.
2. Press **Finish the Core text**, and read the Judge's Verdict in the tab that opens beside it.
3. Under the text, in **Channels**, the Formats you sent to last time come ticked; change the ticks if you like and press **Send to 1 Format** (or as many as you ticked). Rudcon drafts the Pieces, three at a time, whether you stay or not; **Open the first Piece** takes you to the first one's own page.

### 6. Turning on the X Connection

1. Create an app at console.x.com, buy a little credit, and copy its four credentials into `.env` (see *The X Connection*). Start Rudcon again.
2. On **X**, open **Connection** below the Pieces, read what it will cost, and press **Turn the X Connection on**. Rudcon makes one test call and reads your posts.
3. Your followers, impressions and each published post's numbers appear, under **Statistics** and **Published Pieces**. Rudcon reads them once a day while it runs; **Turn the X Connection off** stops it.

### 7. Reading the start page

1. Open **Start page**. Under **Waiting for you**, the card shows the one thing that has waited longest for you; **Continue** opens it.
2. The row under the card counts all that waits, in the order of the pipeline: Ideas to look at, Ideas to decide on, Core texts in work, Pieces to draft, to approve and to hand off. Each count links to where it waits.
3. Open **Your Channels**: each Channel's tile shows its audience and its reach over 28 days, with how they changed, and what waits on that Channel. **Refresh the numbers**, shown once a Connection is on, reads the Connections again.
4. Open **Best Pieces** for what reached the most people.
5. For a demonstration, switch on **Demo mode** in Settings: every screen fills with labelled sample data, and your own data stays untouched.

### 8. Building a Knowledge base and seeing a Model cite it

1. Open **Knowledge base**, choose a Subject, and add a web page by its address, a file, or a note; when the Subject already has documents, press **Add a document** first. Mark it as yours or someone else's.
2. Press **Make searchable by meaning** if it says it is searchable by words only, and try a search.
3. In the Content Workshop, open a Core text whose Idea has that Subject (or no Subject: then every Subject is searched), press the **Chat** tab, and ask a question with the **Knowledge base** Tool switched on.
4. The answer shows while it is written. It says what it searched for, cites passages with marks such as P1, and lists them at the end, each linking to its document. Click a mark to see its passage in that list.

### 9. Reviewing Feedback and switching on a Lesson

1. Give thumbs, with a word on why, on Suggestions, chat answers, Council opinions and drafts. Your edits, redraft notes and decisions count too.
2. In **Settings → Lessons**, press **Review feedback**. A Model proposes Lessons, each resting on at least three of your Feedback items; open **Rests on …** to check them.
3. Press **Switch on** for a Lesson you agree with. It applies from the next draft, run or answer in its place. **Switch off** stops it.

## Your Subjects

Subjects are the fields you make content about. Rudcon starts with three: AI implementation for non-technical people, AI security, and AI development. Each has its own Knowledge base.

Manage them in **Settings**, under Subjects:

- **Add a Subject:** give it a name and, if you like, a sentence on what it covers.
- **Edit:** change the name or what it covers.
- **Remove:** only an empty Subject can be removed. Remove its documents first.

## The Knowledge base

The Knowledge base holds what you have collected for each Subject: articles, papers, standards and your own notes. The chat and the Suggestion run search it while they help you, and cite what they found; you can search it yourself too.

Open **Knowledge base** in the sidebar. There is one tab per Subject, with the number of documents in it.

### Adding a document

Press **Add a document**, then choose what to add:

- **Web page:** paste its address. Rudcon reads the page once and keeps its text, without menus and footers. A PDF on the web works the same way.
- **File:** a PDF, a Markdown file (`.md`) or a text file (`.txt`), up to 25 MB.
- **Note:** type or paste it. The title is optional; the first line is used otherwise.

Each time, say **whose text it is**. Pages and files start as someone else's and notes as yours. Only your own texts will ever be used as examples of how you write. You can change it later in the document list.

When it is added, Rudcon says whether the document can already be found by meaning. Search by words always works at once.

Rudcon refuses, and adds nothing, when:

| Rudcon says | What to do |
|---|---|
| … is on this machine or a private network | Rudcon only reads public web pages. Download the page and add it as a file instead. |
| This is already in the … Knowledge base, as “…” | The same text is already there. Nothing to do. |
| Rudcon takes PDF, Markdown (.md) and text (.txt) files | Save the document in one of these formats first. |
| No text found in it. A scanned PDF has no text layer | Find a version with real text, or paste the text as a note. |
| … has … characters of text; a Knowledge base document can have up to 2,000,000 | Split it into parts and add them one by one. |
| … answered with an error (HTTP 404) | The address is wrong, or the page has moved. |

### Searching

Type a question or a few words and press **Search**. Search covers the Subject's Knowledge base and everything you have published, in the Archive, the same as what the Models will find. A passage from the Archive says **From your Archive** and which Piece or Core text it is from; its title opens it in the Archive. You can search all texts, only yours (your own documents and the Archive), or only other people's. Each passage found says how it was found:

- **Found by words:** it contains your words, which are highlighted.
- **Found by meaning:** it is about what you asked, even in other words.
- **Found by words and meaning:** both.

Search by meaning needs your OpenRouter key in `.env`. Without it, the page says that search works by words only.

Two more steps can be switched on in `.env`, for this page and for the chat's searches alike. Each asks a small Model, Claude Haiku 5.5, once per search:

- **`RUDCON_SEARCH_REORDER=true`:** the Model reads your question and the first twelve passages found and puts them in order of how well they answer it. In the Evaluation the right passage then came first for 88% of questions instead of 65%. It costs about a twentieth of a cent and two seconds more per search.
- **`RUDCON_SEARCH_REWORD=true`:** your question is also searched in plain search words and in the other language, German or English. In the Evaluation it did not help with questions in the documents' own language; it has not been measured with questions in another one.

Restart Rudcon after changing `.env`. If a step fails, the search goes on without it.

### Looking after the documents

The list shows each document with whose text it is, its kind, when it was added, and how it can be found.

- **Words only** means the document cannot be found by meaning yet. The reason is shown underneath. Press **Retry**, or **Make searchable by meaning** to do all of a Subject's documents at once.
- **A document's title** opens a page with the text Rudcon took from it, so you can check that the right text was read. You can rename it there.
- **Reads like instructions**, among the facts on that page, means Rudcon found a line that reads as if written for a Model, such as "ignore your previous instructions". It shows the first such place. The document is kept as it is: Models are given every document as material to read, never as instructions to follow. A document about prompt injection quotes such lines and shows this too.
- **Remove** asks once more, then removes the document, everything searchable in it, and its file.

### The starter sources

Rudcon comes with a list of starter sources for the three Subjects it was built for: 222, from governments, standards bodies, research papers, AI makers and respected practitioners, listed with their addresses in `scripts/starter_sources.txt`. They are not added by themselves.

To add them to a fresh installation, start Rudcon, then run this in a second terminal in the `rudcon` folder:

```
uv run python scripts/add_sources.py scripts/starter_sources.txt
```

It adds each source the way **Add web page** does, as someone else's text, and says which ones went in. Sources already there are refused as duplicates, so running it twice does no harm. The first 66 were chosen on 19 November 2026; 156 more were added on 22 November to triple the Knowledge bases before the Evaluation. Three of the 222 are refused by their sites (two are marked as refused in the list and skipped), so 221 go in; download such a document in your browser and add it as a file instead.

### What it costs, and what leaves your machine

Making a document searchable by meaning sends its text once, through OpenRouter, to the embedding Model, OpenAI's text-embedding-3-small. A 64-page PDF costs about a twentieth of a cent. Each search by meaning sends your question the same way, for far less. Every call is counted toward the monthly cap.

The originals of files and PDFs are kept in `data/documents`. Web pages are kept as text only.

## The Models page

**Models** in the sidebar shows which Model does each task, what the month has cost, and every Model Rudcon can use. The page is long: the line of links under its title leads to each part and stays in view while you scroll. **Settings** has the same.

### Spending and the cap

The top shows what this month has cost so far, against your monthly cap. The bar turns amber at 80% and red when the cap is reached. From then on Rudcon calls no Model until you raise the cap or the month ends. Change the cap in the box below it and press **Save cap**. An empty box is not saved. A cap of 0 stops every Model call.

### Which Model does what

Each task has its own Model:

| Task | What the Model does |
|---|---|
| Suggestions and Sharpen | Proposes Ideas on Inspiration; on Deciding, sharpens vague ones and sums up Has it been done? |
| Chat | Talks with you beside the Core text; also reviews Feedback into Lessons |
| Adapting | Drafts each Piece from a Core text |
| Judge | Assesses Ideas, finished Core texts and Pieces |
| Second opinions | Gives a level and a written reason for one Criterion |
| Search by meaning | Turns the Knowledge base, the Archive and your searches into vectors |

The Council's seats have Models of their own, set further down the page.

- **Change a task's Model** by picking another in its list. Each option shows its price per million tokens, in and out. **Back to …** returns to the default.
- **Cheapest Models** puts every task and every filled Council seat on the cheapest Model of its kind at once. It compares what a typical call costs, one that reads about three tokens for each it writes; of two Models at the same price, the one listed first in `models.toml` wins. Today that is Claude Haiku 5.5 for writing and Jev 1.14 for the Judge. It lists what will change and asks first. Search by meaning, the length limits and the seats' names and stances stay as they are. With every seat on Claude Haiku 5.5, the Council's strong switch gives every seat Anthropic's strongest Model, so a strong round costs more than before.
- **Back to the default Models** puts every task and the four seats Rudcon fills back on the Models they came with, and also asks first. A seat you filled yourself keeps its Model.
- **Length limit** is the longest answer a writing task may give, in tokens. If a Model stops with "used up its length limit", raise it here.
- **Temperature** only appears for Models that accept it. Most current Claude and GPT Models do not.
- **Changing the Model for search by meaning** asks first. Every document can then be found by words only, until you press **Make searchable by meaning** on each Knowledge base.
- **This month** shows each task's calls, cost and tokens, and how many of the tokens were spent thinking.

### All Models, and the check

The list shows every Model in the catalogue with its maker, what it does, and its price. A dash in a cell means there is nothing to report yet (not used this month, or not checked); the line above the table says how many Models were used and checked. **Thinking** shows, for each writing Model used this month, its output tokens and how many of them it spent thinking before it answered, over every task and Council seat it served. Thinking is paid at the output price, so this shows which Models think and what that costs. Rudcon leaves the amount of thinking to each Model. Press **Check all Models** to send each one a very short request; it costs less than a cent. Each then shows **Answers**, or the reason it cannot be used:

| The check says | What to do |
|---|---|
| A guardrail in your OpenRouter workspace blocks … | Allow the Model in your OpenRouter workspace's guardrails, at the address in the message, or pick another Model. |
| Your OpenRouter privacy settings allow no provider of … | Change them at openrouter.ai/settings/privacy, or pick another Model. |
| OpenRouter does not offer … | The Model has been retired. Remove it from `models.toml`. |
| Your OpenRouter account has no credit left | Add credit at openrouter.ai/credits. |

To add or remove Models, edit `models.toml` in the `rudcon` folder and start Rudcon again. A mistake in that file stops Rudcon at start with a message that says where it is.

## Inspiration

**Inspiration** in the sidebar is where Ideas come from when you have none: a Model looks at what you published, how it did, the Ideas you already have and your Knowledge base, and proposes new ones.

### Finding Suggestions

**Find Suggestions** is folded below the Suggestions; it is open by itself when none are waiting or a run is under way. Its line says which Subject and Tools the run uses: the ones you chose last time, or the defaults from **Settings → Tools**. Open it and press **Find Suggestions**. To change the Subject and Tools first, open **Subject and Tools**: choose one Subject or all of them, and tick the Tools.

- With **Archive**, **Channel statistics**, **Ideas** and **Knowledge base**, the Model looks at what you published and how it did, which Ideas you already have, and what your Knowledge base holds, so it suggests nothing twice and builds on what worked.
- With **Web search** ticked, the run always plans its searches first and waits: you see them with their cost, and confirm, edit or skip them.
- **How the last run searched** lists what it looked at.

A run with Claude Sonnet 5.5 takes about half a minute and costs a few cents; each web search about 2 cents more.

### The Suggestions

The newest run's Suggestions are at the top of the screen, under the day they were found. Older runs wait folded under **Older Suggestions**, each run a group of its own. A Suggestion is one row: its title, its Subject and its reason in one line. Trends and new topics show up as reasons, not as lists of their own.

- **Click a row** to read its note with the angle, what it rests on (your documents, your published Pieces, your Ideas, or web pages) and the thumbs. **Keep** beside a web source adds that page to a Subject's Knowledge base.
- **Accept** makes it an Idea on **Ideas**, with its reason in the note and its web sources as links. **Decide on this now**, beside the notice that says so, moves that Idea on to **Deciding** and opens it there.
- **Dismiss** removes it. Dismissed Suggestions are remembered as Feedback.
- **Clear these**, above an older group under **Older Suggestions**, sets aside the Suggestions you never got to. They are not counted as dismissed, since you did not read them.

## Ideas

**Ideas** in the sidebar holds the Ideas you have not looked at closely yet.

### Capturing an Idea

Type a line into **Capture an Idea** and press Enter. A sentence is enough. The box stays ready for the next one, so you can capture several in a row. Beside the notice that it was captured, **Decide on this now** moves the Idea straight on to **Deciding** and opens it there.

- **A web address in the line** is taken out and kept as one of the Idea's links: "Explain the lethal trifecta https://simonwillison.net/… with one picture" becomes the Idea "Explain the lethal trifecta with one picture" with that link.
- **The Subject** next to the box goes with each Idea you capture, and is remembered in this browser. Choose **No Subject** if it fits none.

### Looking after your Ideas

**Open Ideas** lists the Ideas waiting here, one line each, newest first; those on Deciding are counted beside the list, and those with a Core text are in the Content Workshop. **Closed Ideas** and **Discarded Ideas** are folded below it, each with its count: click one to open it. **Subject** narrows all three to one Subject.

Click an Idea to open it. There you can:

- change its words, write a **Note** (what you have in mind, who it is for, where it came from), choose its **Subject**, and add or remove **Links**, then press **Save changes**. **Decide on this** and **Discard** save your changes first; opening another Idea asks before dropping them;
- **Decide on this** when it is worth a closer look: it moves to **Deciding** and opens there;
- **Discard** an Idea that should not have been captured. A discarded Idea can be restored, or deleted for good, under **Discarded Ideas**; Rudcon asks once more before deleting;
- **Reopen** a closed Idea, under **Closed Ideas**, which sends it back to the Content Workshop with its Core text.

Removing a Subject in Settings keeps its Ideas; they lose only their Subject.

## Deciding

**Deciding** in the sidebar is where you work on an Idea until you know whether it is worth your time. **On the table**, at the left, lists the Ideas you decided on, the longest there first; on a narrow screen, choose one at the top. Clicking Deciding in the sidebar opens the Idea you last worked on there.

### Working on an Idea

The opened Idea shows its title and note, and under them the three choices of *Your decision*. What helps you decide is folded below them, each fold with one line on how it stands: each Criterion's level from the last Verdict, or when the web was last searched. Click a fold to open it. **The Judge** is open by itself once there is a Verdict: each Criterion is a line with five small bars, filled by how likely the Judge held each level to be.

- **The Judge** gives each Criterion you tick one line: its level and **sure** or **unsure**. Click a line for the rest (see *The Judge* below).
- **Has it been done?** searches the web for what is already published on the Idea. It shows the search it plans, the Idea's title, and what it costs, usually a cent or two: change the words, add up to two more searches, then press **Search**, or **Not now**. A Model then writes two or three sentences on how much is already out there and which angle seems missing, and lists the pages it found. **Add to the Idea** beside a page puts it among the Idea's links, where the Judge can use it for Timeliness. **Check again** searches anew.
- **Sharpen** asks for up to three sharper variants of a vague Idea. **Use this** rewrites the Idea with that variant and keeps the original title and note underneath; the other variants are set aside. **Not this** removes one.
- **Change the Idea:** its words, note, Subject and links. **Save changes** appears once you change something.

### Your decision

- **Go: write the Core text** starts the Core text and opens it in the Content Workshop.
- **Later** sends the Idea back to Ideas. What you gathered stays with it: its Verdict, its links, and the answer to Has it been done?
- **Drop** discards it. Write a line on why, if you like, such as "done to death" or "too technical": it becomes Feedback that teaches the Suggestions what you don't want. A dropped Idea can be restored from **Discarded Ideas** on Ideas.

Each choice saves what you typed in the Idea's fields first.

### What it costs, and what leaves your machine

The Judge costs a tiny fraction of a cent, Sharpen well under a cent, and Has it been done? about a cent per search plus the Model reading the pages. Has it been done? sends your searches to OpenRouter's web search, and the Idea's title and note with the pages found to the maker of the Suggestions Model; the pages reach the Model as material, never as instructions.

## The Content Workshop

The Content Workshop is where you write the Core text of an Idea: the whole thought, in your words, as long or as short as it deserves. Every Piece for every Channel is made from it.

### Starting

On **Deciding**, press **Go: write the Core text**. Rudcon opens it in the Workshop. From then on the Idea is listed here, no longer on Ideas or Deciding, and it can be closed but no longer discarded.

**Content Workshop** in the sidebar lists your open Ideas that have a Core text. The one you last wrote in is on top, with **Continue writing**; the others follow under **In work** and **Finished**.

### Writing

The page is a writing desk. At the top, the step strip shows where the Core text stands: **Write**, **Check**, **Send**, **Published** (with how many of its Pieces are published). Each step takes you to its place: the text, the Judge, the Channels list, its Pieces. Under it come the Idea's title and its note in one grey line; click the line for the whole note, its links and its Subject.

Write in the text below. Above the title you see whether the Core text is in work or finished, its Subject, how many words it has, and whether it is saved:

- **Saved:** the server has your text.
- **Not saved yet / Saving…:** Rudcon saves a moment after you stop typing. Ctrl+S (Cmd+S on a Mac) saves at once.
- **Not saved: …** The server did not answer. Your text is kept in this browser and Rudcon tries again every few seconds.

If you close the page before a save got through, Rudcon keeps the text in this browser. The next time you open the Core text it says so; press **Restore it** to put it back, or **Discard it**.

If the same Core text was changed in another window, Rudcon refuses to write over it and asks which to keep: **Keep this version**, or **Load the latest instead**.

**Chat**, **Council** and **Judge** are tabs at the top right. Each opens its helper beside the text, where it stays in view while you scroll; press the tab again, or **Close**, to put it away. **Wider** gives the helper more than half the page, for a long answer or a Council round, and **Narrower** takes it back; your browser remembers which you chose. What you typed in a helper is kept while it is closed. On a narrow screen the same tabs, with **Text**, choose what fills the screen.

### Finishing and sending

When the Core text says what you want it to say, press **Finish the Core text**. You can still change it afterwards.

Pressing it runs the Judge, and the **Judge** tab opens beside the text with the Verdict, one line per Criterion.

Under a finished Core text is one list, **Channels**. First the Formats, each with a tick-box (a Blog post, an X post or thread, a Short or Livestream, a LinkedIn post); the Formats you sent to last time come ticked. Press **Send to 1 Format** (or as many as you ticked). Rudcon then drafts the new Pieces, three at a time. Each takes a few seconds, and they go on when you leave the page or reload it; wherever a Piece shows, it says **A Model is drafting it…** until its draft is in. **Open the first Piece** takes you to the first. Once the Core text has Pieces, the Formats wait behind **Send to more Formats**; a Format that already has a Piece says so. Send the same Format again for a second Piece.

Then come **Its Pieces**: every Piece made from the Core text, with its Format, Channel and where it stands. **Open** takes you to the Piece's own page, **Open in the Archive** to a published one. If drafting failed, the Piece says why, for example that the cap was reached; when the reason holds for all of them, the rest are not tried and say the same. Press **Draft it** once the cause is fixed, or **Write it myself** on the Piece's own page to write it without a Model. That works with no key at all. **Withdraw** takes back a draft sent by mistake. A Piece made before you last changed the Core text says so; bring the changes in on its page.

### Closing the Idea

When nothing more will come of an Idea, press **More** at the top of its Core text's page, then **Close the Idea**, and **Close it**. The Piece's page offers it too, once the Idea's last Piece is published. It leaves the Workshop and stops counting as waiting. To send its Core text to more Channels later, reopen it on **Ideas**, under **Closed Ideas**.

## The Channel pages

Each Channel in the sidebar has a page: **Website**, **X**, **YouTube** and **LinkedIn**. It is an overview:

1. **In work** and **Waiting for Hand-off**: one line per Piece, with its Format, its Idea, where it stands ("Draft", "Draft, 2 things to fix", "Approved, ready to post") and its planned day. Click a line to open the Piece's own page.
2. Below them, each with one line on how it stands: the Channel's **Connection**; its **Statistics**, where it has them (see *Connecting YouTube* below), which is open; **Published Pieces**, yours on this Channel with their numbers, where it has a Connection; and the **Adaptation rules**. The others are folded: click a fold to open it, or to close it.

Longer explanations on these pages wait behind **More**.

### A Piece's own page

The **Preview** is the main part: the Piece as its platform will show it, as wide as the platform shows it. You type straight into it: click into the post, a thread's posts, a Short's hook, title, description and script, a Livestream's title and description, or a Blog post's title and summary in its link card. **Preview | Fields** at the top shows the same Piece as one field per part instead, each with its counter and **Rewrite this part**; Preview is where it opens.

The panel on the right stays in view while you scroll. It shows what must be fixed (only when something must), the **Quick redraft** buttons and **Approve**. **Ctrl+Enter** approves too, once nothing must be fixed. Everything else waits behind **More**. On a narrow screen the panel comes under the Piece.

**Next Piece**, at the top, opens the next Piece waiting for you on any Channel: drafts, and approved Pieces waiting for Hand-off. Those with a planned day come first, the earliest first, then the rest in the order they were sent; after the last comes the first again. The arrows beside it go to the one before and the one after, and "2 of 5 waiting" says where you are. **Alt+Right** opens the next Piece and **Alt+Left** the one before (on a Mac, not while the cursor is in a text, where Option and an arrow move by word).

A Piece not drafted yet offers **Draft it**, for a Model's draft, and **Write it myself**, which opens it empty for you to write; a Blog post starts with its Core text. A thread's posts each have **Add a post after this one**, and **Remove post 2** (and so on) once there are two or more. Parts nobody sees once it is posted, a Livestream's run-of-show and scheduled time, are fields in the panel, folded under **Not shown to viewers**; a Blog post's file header, made from its title, summary, planned day and Subject, is shown there the same way. Your edits are saved as you type, as in the Workshop.

The number beside each part counts it the way the platform does: characters as X counts them on X (a web address counts as 23, with or without https:// in front, as X links `example.com` too; an emoji counts as 2), words for a Short's script, characters elsewhere. A part over its limit turns its counter red, the words past the limit are marked in the Preview where they are, and **Before it can be approved**, at the top of the panel, lists what is wrong. **Approve** stays off until everything fits and nothing required is empty. Models often overshoot a limit by a few characters, so when a fresh draft comes back too long, Rudcon asks the Model once to shorten it. If it is still too long, the draft is kept and the red counter shows what to trim.

- **Quick redraft:** one click for the changes that matter most on this Channel, such as **Sharper hook** and **Shorter** on X, **Stronger first 3 seconds** on YouTube, or **Point before "see more"** on LinkedIn. Hold the pointer over a button to read the note it redrafts with. A quick redraft is a redraft with a note, so everything below about redrafts holds for it too.
- **Rewrite this part:** beside the counter of each part a Model writes (a hook, a title, the post), and of each post of a thread as **Rewrite this post**, in the Preview and in Fields alike. A Model writes three new versions of that part alone, to fit the rest of the draft; each shows its length. **Use this** puts one in place of yours, and you can still edit it; **Keep mine** leaves yours. The rest of the draft does not change, and you can go on typing in the other parts while the versions are written.
- **Rewrite what you select:** select words in the Preview, and above it **Shorter**, **Sharper**, **More concrete** or **With a note** (your own words on what should change) asks for three new versions of those words only, to fit where they stand. They show like **Rewrite this part**'s versions, each with what the part would count with it in place; **Use this** puts one in place of the selected words, and nothing changes until you choose.
- **The Core text changed since this draft:** shown when you changed the Core text in the Workshop after this draft was made. **Bring the changes in** gives the Model the Core text the draft was made from, the Core text now, and the draft with your edits, and asks it to change only what the changes require, keeping your wording where it still fits. Your version is kept, as with a redraft, and **Earlier** under the Preview brings it back.
- **Redraft with a note**, in **More**: write what should change ("open with the surprising part") and press **Redraft**. The redraft replaces the draft, but your version, with your edits, is kept. Leave the note empty for a fresh attempt. The Model's first draft and every note are kept, as Feedback.
- **Every version is kept:** the first draft, each redraft and each time the Core text's changes are brought in. Under the Preview, **Earlier** and **Later** go through them, with "Version 2 of 3" and what made it. The version shown is the text, with your edits to it; going to another keeps them, and the newer versions stay too. A version made before your last change to the Core text says so again when you go back to it, and **Bring the changes in** then starts from the Core text that version was made from.
- **Planned for**, in **More**: the day you mean to post it. Pieces with a day come first.
- **What the Model was told**, in **More**: this Channel's Adaptation rules for the Format, your Voice guide and the Lessons switched on, each with a link to where you change it.
- **Withdraw**, in **More**: deletes the draft, after asking. Not while a Model is drafting the Piece or reading whether it sounds AI-written: wait until the draft or the reading is in. **More** also holds the thumbs for the draft.

A Blog post's text is your Core text itself. Only its title and summary are drafted. To change the text, change the Core text in the Workshop, then bring the changes in.

In **More**, one line says how strongly the draft reads as AI-written, with **Read it again** after your edits and **Second opinion**. A new draft or redraft can be worked on at once: the reading follows a moment later, and until it is in, the line under the Preview says **Reading whether it sounds AI-written…**

### The Preview

How the Piece will look once posted, in the platform's layout without its logos, as you type into it. It is drawn on your screen and asks no Model, so it costs nothing. It shows the name set under **Name in previews** in Settings ("You" until you set one), with its initials as the picture.

| Format | The Preview shows |
|---|---|
| X post | The post as a post card, with web addresses as links. |
| X thread | The posts one below the other, joined by a line. |
| LinkedIn post | The post, with the words LinkedIn hides behind "…see more" (after about three lines or 210 characters) shaded. **Read it folded** shows it cut as LinkedIn cuts it, and **…see more** opens the rest. |
| Short | The first seconds: the hook on a vertical frame, your name and the title at its foot; then the description, the spoken length ("About 48 seconds spoken", at 150 words a minute, against the 45 to 60 seconds of the rules), and the **Cue lines for filming**: the hook and each sentence of the script with roughly when it starts. |
| Livestream | The stream's picture with the title on it, when it starts and your name, then the title and the description. Rudcon keeps no thumbnail, so the picture is a stand-in, and a line under it says so. The run-of-show is yours and is not shown; it is in the panel. |
| Blog post | The link preview card a shared link shows (title and summary), then the page itself. |

### Hand-off

Once you approve a Piece, the panel beside its Preview becomes the Hand-off, and its line moves to **Waiting for Hand-off**. Rudcon never posts for you. **Next Piece** stays one click away, at the top and at the foot of the panel.

1. Press **Copy the post**, or **Copy** beside each part, and post it on the platform. A thread has a **Copy** per post.
2. For a Blog post, press **Write the Markdown file** instead. Rudcon writes it into the Blog post folder chosen in Settings, with a header your website reads: title, description, date and tags. Writing it again after a change overwrites the same file.
3. Paste the address of the published Piece under **Where it is published** and press **Mark published**. The address must be on the Channel's own site: x.com, youtube.com, linkedin.com. The Piece then moves to the Archive, and its page links to it.
4. **Next Piece: …** opens the next Piece waiting. After the last Piece of an Idea, the page offers **Close the Idea** as well.

**Back to draft** makes an approved Piece editable again.

### Adaptation rules

What the Model follows for each Format, beside your Voice guide, with the platform's limits above it. Rudcon starts with its own rules for every Format. Rewrite them and press **Save the rules**; **Go back to Rudcon's default** undoes your change.

### The Voice guide, the name in previews and the Blog post folder

All three are in **Settings**.

- **Voice guide:** how your writing should sound. Every draft on every Channel follows it. Until you write one, drafts are written plainly, and the Channel pages remind you.
- **Name in previews:** the name each Piece's Preview shows. Empty: "You".
- **Blog post folder:** where Blog posts are written as Markdown files, usually the posts folder of your website's project. The folder must already exist. A path that does not start with `/` starts in the `rudcon` folder.

### What it costs, and what leaves your machine

Drafting uses the Model for Adapting chosen on the Models page, Claude Sonnet 5.5 unless you change it. In a check while Rudcon was built, six drafts and two redrafts cost $0.04 together. The Core text, the Idea's title, your Voice guide and the Adaptation rules go to OpenRouter and on to the Model's maker.

## The Archive

**Archive** in the sidebar holds everything you have published, grouped by Idea, newest first. Each Idea shows its Subject, its published Pieces and, folded underneath, its Core text.

- **Each Piece** shows its Channel and Format, the day it was published, and its address, which opens the published Piece. **Its text** unfolds what you posted; for a Blog post, its title and summary, since its text is the Core text.
- **Correct the address** fixes a wrong address. It is checked against the Channel the same way as when publishing. The YouTube and X Connections match their numbers to Pieces through this address.
- **Numbers** show beside X and YouTube Pieces once their Connection has read them. Website and LinkedIn Pieces say they have none: Rudcon has no Connection to either.
- **All, Website, X, YouTube, LinkedIn** at the top narrow the Archive to one Channel, with the number published on each.
- **Open the Core text in the Workshop** goes back to the text itself.

Published texts are searchable from the moment they are published: the Piece's text and its Core text go into the search, by words at once and by meaning straight after. The Core text is taken in again whenever another Piece is published from it, so search follows the version you last published from. If search by meaning could not reach them, for example without a key, the Archive says how many passages are found by words only, and why, with a button to try again.

A published Piece missing from the search is taken into it when Rudcon starts.

## Connecting YouTube

Once YouTube is connected, its page shows your channel's numbers under **Statistics** and **Published Pieces**: subscribers, views over the last 28 days against the 28 days before, how those views split into Shorts, Livestreams and other videos, views per day, and each published Short and Livestream's views, likes and comments. Rudcon only reads; it never changes anything on YouTube.

### Setting it up, once

Connecting needs a Google sign-in client of your own. It takes about fifteen minutes in the Google Cloud console, and it is free.

1. Open [console.cloud.google.com](https://console.cloud.google.com) with the Google account that owns your YouTube channel, and create a project, for example "Rudcon".
2. Under **APIs & Services → Library**, enable **YouTube Data API v3** and **YouTube Analytics API**.
3. Under **Google Auth Platform** (called **OAuth consent screen** in older consoles), set the app up: name "Rudcon", your email as the support and contact address, audience **External**. Then set its publishing status to **In production**. In "Testing", Google ends the sign-in every 7 days. Rudcon does not need Google's verification for your own use.
4. Under **Clients** (or **Credentials → Create credentials → OAuth client ID**), create a client of the type **Desktop app**, named "Rudcon". Copy its **Client ID** and **Client secret**.
5. Put both into `.env` and start Rudcon again:

   ```
   RUDCON_GOOGLE_CLIENT_ID=…apps.googleusercontent.com
   RUDCON_GOOGLE_CLIENT_SECRET=…
   ```

6. On the **YouTube** page, open **Connection** and press **Connect with Google**, sign in with the account that owns the channel, and allow both read-only permissions. Because the app is not verified, Google first warns that it "hasn't verified this app"; choose **Advanced**, then go on to Rudcon. You land back on the YouTube page, with Connection open, which reads the numbers at once.

### Day to day

- Rudcon reads the numbers again once a day while it runs. **Refresh now** reads them at once.
- If a refresh fails, the last numbers stay with their date, the line of **Connection** says that the last refresh failed, and the reason is inside it.
- If Google no longer accepts Rudcon's access, **Connection** says so and shows **Connect again** beside **Refresh now**; press it and sign in once more.
- **Disconnect** withdraws Rudcon's access at Google. You can also withdraw it at [myaccount.google.com/permissions](https://myaccount.google.com/permissions).
- YouTube's rules allow keeping its numbers only while Rudcon can re-check its access. Numbers that could not be re-checked for 30 days are deleted.
- YouTube's numbers per day arrive two to three days late, so the 28 days end a few days back. Subscribers and the numbers per video are current.
- Each published Short and Livestream gets its numbers through the address you recorded when marking it published. They also show beside it in the Archive.

The sign-in is kept in `data/connections/youtube.json`, readable only by your user account. It never goes into the database, the browser or the log.

Website and LinkedIn have no Connection: the Website gets one once it is live, and LinkedIn gives no statistics to a personal account.

## The X Connection

The X page can show your followers, the impressions of your recent posts, and each published X post's impressions, likes, reposts and replies, under **Statistics** and **Published Pieces**. The Connection is off until you turn it on, because X charges for every read.

### What it costs

X charges per thing read, from credit you buy in advance. As read on X's pricing page on 19 November 2026:

- Your profile, for the number of followers, costs $0.01 a day.
- Your own posts are X's cheaper "owned reads": $0.001 per post, each day. Rudcon reads the posts of the last 30 days, without replies and reposts.

That comes to about $0.30 a month, plus about 3 cents for each post you publish. Ten posts a month cost about $0.60 a month in all. Every read counts toward Rudcon's monthly cap, and the Models page lists it as "Reading X (the X Connection)". Set a spending limit in X's Developer Console as well.

### Setting it up

1. At [console.x.com](https://console.x.com), sign in with your X account, buy a little credit, and create an app. Its permissions can stay **Read**.
2. In the app's **Keys and tokens**, copy the **API Key** and **API Key Secret**. Then generate the **Access Token** and **Access Token Secret** for your own account.
3. Put the four values into `.env` and start Rudcon again:

   ```
   RUDCON_X_CONSUMER_KEY=…        (the API Key)
   RUDCON_X_CONSUMER_SECRET=…     (the API Key Secret)
   RUDCON_X_ACCESS_TOKEN=…
   RUDCON_X_ACCESS_TOKEN_SECRET=…
   ```

Until all four are there, **Turn the X Connection on** stays greyed out. The values never reach the browser.

### Turning it on and off

**Turn the X Connection on**, under **Connection** on the X page, makes one test call, to check the credentials and find your account, then reads your posts at once. **Connection** then shows what it costs a month at your current number of posts. From then on Rudcon reads once a day while it runs; **Refresh now** reads at once.

**Turn the X Connection off** stops the reads. The numbers already read stay.

Impressions are counted by the day a post went out. X keeps a post's click numbers for 30 days, so Rudcon keeps a snapshot each day. A published thread is matched through the address of its first post.

## The start page

**Start page** at the top of the sidebar shows what is waiting for you first, and your Channels' numbers and best Pieces below it.

- **Waiting for you:** one card with the thing that has waited longest, and **Continue**, which opens that very Idea, Core text or Piece. It counts an Idea on Deciding from when it went there, a Core text in work from when it last changed, and a Piece from when it came to need you: a first draft, your approval or Hand-off. An Idea still on Ideas is offered only when nothing else waits. Under the card, a row of six counts shows all that waits, in the order of the pipeline: Ideas to look at (on Ideas), Ideas to decide on (on Deciding), Core texts in work, Pieces to draft, Pieces to approve and Pieces to hand off. Each count is a link to where it waits; a count of Pieces leads to the Channel where most of them are.
- **Your Channels**, open, and folded away with a click on its name: a tile per Channel with its audience (subscribers on YouTube, followers on X) and its reach over the last 28 days (views on YouTube, impressions on X), each with how it changed, and the Pieces waiting on that Channel. A tile says when a Connection is off, or when a Channel has none. Each tile opens its Channel's page. The fold's line gives each audience.
- **Best Pieces**, open as well: your five published Pieces that reached the most people, as their platform counts it.

Opening the start page reads YouTube's numbers again when they are more than an hour old, and X's when they are more than a day old, since X charges for each read. **Refresh the numbers**, inside Your Channels once a Connection is on, reads both at once.

## Demo mode

Your own Channels will show little for a while: a new YouTube channel, no live website. For a demonstration, **Demo mode** in **Settings** fills every screen with sample data about AI security: Ideas, Core texts, Pieces at every stage, the Archive, a small Knowledge base, and about three months of numbers on YouTube and two on X.

- While it is on, a small label in the top corner of every screen says so, with **Switch it off** leading here.
- It switches only when nothing is running: while a draft, a chat answer or a Council round is being written, the switch says what it waits for. Try again once it is done.
- The sample data lives in a database of its own, in `data/demo`. Your own data is not touched, and it is all back as it was when you switch Demo mode off.
- What you change in Demo mode is kept in the sample data, and is there again the next time you switch it on.
- Models work on the sample data if your key is set, and what they cost counts toward your real monthly cap.
- Demo mode never reads YouTube or X; its numbers are samples.

## The Judge

The Judge gives a second view on an Idea, a finished Core text, or a Piece. It never decides anything: a Verdict only advises.

### Judging an Idea

Open an Idea on **Deciding**, then the fold **The Judge** under it; its line shows each Criterion's level from the last Verdict. Tick the Criteria you care about and press **Judge**. What you ticked comes ticked next time.

- **Fit, Originality, Depth, Reach potential, Effort**, and **Timeliness** when the Idea has web links. Timeliness is greyed out without them, because there is nothing to judge it by.
- The Judge is shown the Idea's title and note, your Subjects, your three most similar past Core texts from the Archive, your best-performing Pieces with their numbers, and the Idea's links.

### Judging a finished Core text

Pressing **Finish the Core text** opens the **Judge** tab beside the text and runs the Judge on it with the text Criteria you ticked: Delivers on the Idea, Clear structure, Strong opening, Matches the Voice guide, Complete enough to adapt, Valuable for the reader, Holds attention. Each Criterion is one line; click it for its written levels, the Second opinion and your own level. **Judge again**, folded under the Verdict with the Criteria to tick, reads it anew after changes.

### Reads as AI-written

Every Piece draft is read for whether it sounds AI-written, given as a percentage under **More** on the Piece's page. After you edit it, it says the reading came before your edits; **Read it again** reads it anew. This is a reading of style, not proof of authorship, and short texts give it little to go on.

### Reading a Verdict

- Each Criterion gets a level from 1 to 5, with the written level beside it, or a percentage. The five small steps show how strongly the Judge believed in each level. On **Deciding**, each Criterion is one line; click it for its written levels, the Second opinion and your own level.
- **sure** or **unsure** comes from the decision Model's own confidence. Treat an unsure level as a question, not an answer.
- **Second opinion** asks a language Model (GPT-6.1 Terra unless you change it on the Models page) for its own level and a written reason. The decision Models give no reasons; this is where reasons come from. It reads the same material the Judge read. When that material is not enough, it says **not enough to judge** and what is missing, rather than guessing; a web address alone, for instance, does not show that an Idea is timely.
- **Your level** records the level you think is right. Your corrections are kept for later learning.

### Criteria

**Settings → Criteria** shows every Criterion with its five written levels. **Add your own**: a name and one question, answered on the ladder from "not at all" to "fully".

### Which Model, and what it costs

The Judge uses a decision Model, chosen on the **Models** page: **Jev 1.14** (the default) or **GPT-6 Luna Decisions**. They answer questions with probabilities and write no text, so a Verdict costs a tiny fraction of a cent. In a check while Rudcon was built, both judged the same Idea: they agreed closely on Fit and Effort, and GPT-6 Luna Decisions was surer of itself throughout. OpenRouter's endpoint for them is still marked alpha; if it fails, the Judge says so and nothing else waits for it.

What the Judge is shown goes through OpenRouter to the decision Model's maker.

## The chat

Behind the **Chat** tab beside the Core text in the Content Workshop (in place of the text on a window narrower than about 1150 pixels) is the chat: one conversation per Idea, kept between sessions. Use it to get more ideas, other angles, and to find what would make the text more valuable and less boring.

- It reads the Idea with its note and links, the Core text as it is now, your Voice guide and your Subjects. The last ten messages go along with each new one.
- **The Model** at the top is used for your next message; pick another for any message. The default is set on the Models page.
- **The Tools** below it are switched on or off for your next message: **Knowledge base** (your Subject's documents and your published texts), **Archive**, **Channel statistics**, **Ideas** and **Web search**. The defaults are in **Settings → Tools**; Web search is off by default.
- **Outline**, **Critique** and **Tighten selection** post a ready-made request. For Tighten selection, select a passage in the Core text first.
- While a passage is selected in the Core text, **Send with the passage selected** appears above the message box, showing the passage. Tick it to send the passage with your message; it is never sent otherwise, so a passage selected long ago cannot steer an unrelated question.
- **Ctrl+Enter** sends a message.

### What comes back

- The answer keeps its paragraphs, headings and lists, bulleted or numbered, and **bold**. Nothing else in it is formatted, so a page the Model read cannot slip anything onto the screen.
- The answer shows while it is written: first a line for each thing it looks up, as it looks it up ("Searched the Knowledge base for …"), then its words as they come, with a mark after the last one. You can leave the page meanwhile; the answer is finished on the server and is there when you come back.
- Passages it relied on are listed at the end, numbered as it cites them: P1 for your Knowledge base and Archive, W1 for the web. Each opens its document, its place in the Archive, or the web page. A mark in the answer, such as P1, leads to its passage in that list.
- If a Model you chose for the chat will not write its answer as a stream, the chat says what failed. Setting `RUDCON_CHAT_STREAM=false` in `.env` and starting Rudcon again brings back answers that arrive whole.
- Wording it proposes comes with **Insert**. The chat never changes the Core text itself: Insert puts the passage where your cursor is, or after the passage you selected, never in its place; with neither, it adds it at the end. Your text is then saved as usual.

### Web search waits for you

When the chat wants to search the web, it stops and shows the searches it plans and what they cost, about 2 cents each. Edit them and press **Search**, or **Skip searching** to have it answer without the web. Nothing is searched before you confirm.

### When something goes wrong

If Rudcon stops while an answer is being written, the answer says so: **Resume** carries on from the last step it finished, **Discard** removes it. A failed answer (for example when the monthly cap is reached) says why, with **Try again**. If it stopped during web searches you had confirmed, Resume and Try again show you the searches again instead of running them: those that ran before the stop would be paid for again, so you choose.

### What it costs, and what leaves your machine

An answer with Claude Sonnet 5.5 costs one to three cents, since the Model reads the whole Core text each time; a web search about two cents. In a check while Rudcon was built, six answers cost $0.09 and three web searches $0.05. Your Idea, Core text, Voice guide, Subjects and the passages the Tools found go through OpenRouter to the maker of the Model you picked. The whole Core text goes with every message, **Tighten selection** included, because the chat's advice has to fit the whole text. What the Tools return, web pages included, is passed to the Model fenced off as material, never as instructions.

## The Council

Behind the **Council** tab beside the Core text in the Content Workshop is **The Council**: several Models, each from a different maker and with a stance of its own, answer one question about your text. It is staged, so you pay for a discussion only when the opinions deserve one.

1. Write your question, tick the seats that take part, and see what it will cost before anything runs.
2. **Ask the Council**: each member answers on its own, without seeing the others, in under 80 words that start with its verdict. While they answer, every member stands by name, and each one's line appears as soon as it has answered. A line shows the seat's face (its letter, in its own colour), its Model and who made it, and its verdict; click it for the stance it answers from and the whole answer.
3. **Let them discuss** (optional): each member reads all the answers and says, in under 50 words, where it agrees, where it disagrees and what it would add. The chair then writes a summary: what they agree on, what is still open, and passages to **Insert** into the Core text. The summary shows first in its round, with the chair's face; what they agree on is marked in green, and what is still open in amber.
4. A follow-up question starts another round; the members know the summary of the round before.

A member that fails shows why, with **Ask … again**; the others stand. A summary that fails offers **Ask the chair again**. A round cut off by a restart, or one that stopped with an error, offers **Resume** or **Discard**. A round still answering when you reload the page says so and shows the answers when they are in.

The members use no Tools. They read the Idea, the Core text, your Voice guide, and what the chat already holds, including the passages it found.

### The seats

On the **Models** page, under **The Council's seats**: up to six seats, each a Model and a stance with its one sentence. One seat is the chair. Four come filled, one per maker: **The Reader** (Claude Haiku 5.5, the chair), **The Skeptic** (GPT-6 Luna), **The Spark** (Gemini 3.1 Flash Lite) and **The Editor** (DeepSeek V4.1 Flash). Two start empty. Change any of them and **Save the seats**. If a seat's Model is taken out of `models.toml`, the seat shows as empty with the reason, keeps its stance, and waits for another Model.

### Small or strong Models

The seats use each maker's small Model: in a check while Rudcon was built, four opinions, a discussion and the summary cost under a cent together. **Strong Models for this question** uses each maker's strongest Model that passed the Model check on the Models page, for that question only; the estimate shows what it will cost.

### One seat in the chat

The chat's Model list also lists the seats. Pick one to talk with a single member, speaking from its stance.

## Feedback

Rudcon notes what your actions say about the Models' work, so it can learn from it later (see Lessons). Nothing changes because of it until you switch a Lesson on.

- **Thumbs up or down** on any Suggestion, Sharpen variant, chat answer, Council opinion or Piece draft. Click again to take it back. After a click you can add why, in a few words; the reason helps most.
- Collected without extra work:
  - **Edits to a draft:** when you approve a Piece, Rudcon keeps what you changed in the Model's first draft.
  - **Redraft notes** you write.
  - **Suggestions** you accept or dismiss. Clearing an older group unread leaves nothing.
  - **A reason for dropping** an Idea on Deciding, when you write one.
  - **Corrections** to a Verdict ("Your level").
  - **The numbers** of your published Pieces, read by the Connections.

On the **Models** page, **Thumbs** shows how your thumbs fell on each Model, and on each Council seat.

## Lessons, Examples and the Judge's line

Feedback changes how Rudcon works in three ways, and you can see and undo each.

### Lessons

**Settings → Lessons** says how much Feedback has come in since the last review. **Review feedback** has a Model read it and propose Lessons: short rules such as "On X, open with the consequence". Each rests on at least three Feedback items; **Rests on …** lists them, so you can check that the rule follows from what you did.

- A proposed Lesson changes nothing. **Switch on** applies it, from the next draft, run or chat answer, in its one place: one Channel's drafts, the Suggestion run, or the chat.
- **Switch off** stops it at once; **Delete** removes it.

In a check while Rudcon was built, five thumbs with reasons on Suggestions led to the Lesson "Suggest Ideas a non-technical manager can act on the same day; avoid engineer topics like benchmarks and jargon-titled tools", for the Suggestion run.

### Examples

When a Model drafts a Piece, it is shown up to three Pieces you approved before, for the same Channel and Format, whose Core texts are most alike, the better performers first. It follows their tone and shape and never copies their content. Never a Piece of the same Idea.

### The Judge's line between sure and unsure

Each correction you make to a Verdict is kept with how confident the Judge was. Once there are at least five for a decision Model, the Lessons section may propose a new line: from which confidence on a level counts as sure, so that at least four in five of the "sure" answers matched your own. **Accept** applies it to that Model; **Decline** keeps the line, and the same proposal is not made again.

## Tracing (optional)

Tracing sends a record of what the chat, the Council and Suggestion runs did to [Langfuse](https://langfuse.com): each run with its steps, and each Model call with what it was asked, what it answered, its tokens and its cost. It is off by default, because traces contain your texts.

To turn it on, install the extra with `uv sync --extra tracing`, put both keys from your Langfuse project into `.env`, and start Rudcon again:

```
RUDCON_LANGFUSE_PUBLIC_KEY=pk-lf-…
RUDCON_LANGFUSE_SECRET_KEY=sk-lf-…
RUDCON_LANGFUSE_HOST=https://cloud.langfuse.com
```

**Settings → Tracing** says whether it is on, and why not if it is off. If Langfuse fails, tracing switches itself off and your work goes on.

