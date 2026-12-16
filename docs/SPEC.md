# Rudcon specification

Status: built. The design was agreed on 18 and 19 November 2026, and this document, the written shared understanding, was confirmed by the Author on 19 November 2026. Rudcon was then built in the order of [`PLAN.md`](PLAN.md), whose Progress section records how each step was checked and the fixes made after the review of the finished tool.

A further round was agreed on 22 November 2026: three clicks to move on and calmer screens (section 4.9), built on 23 November, and the Evaluation (section 17), built and first run on 23 November. The order of that work is in [`PLAN.md`](PLAN.md).

Capitalised terms are defined in [`CONTEXT.md`](../CONTEXT.md) and are used here with exactly those meanings. Decisions with a history are in [`docs/adr/`](adr/). Section 16 lists details that were decided without being discussed first, while designing and while building, for the Author to check.

## 1. Purpose

Rudcon is a command center for one person's content creation. It carries an Idea to published Pieces on four Channels (Website, X, YouTube, LinkedIn) and shows how those Channels are doing.

- **Who it is for:** the Author, one person who writes their own content and publishes it on several Channels.
- **Why it is useful:** one Core text becomes several Pieces, each fitted to its Channel, without the Author rewriting it by hand each time. One screen shows what is waiting and how published Pieces performed. Models help find and test Ideas and sharpen a text, but the Author stays the writer and the final gate.
- **Where it runs:** on the Author's own machine as a local web app, for one user, without a login.
- **Built for real use:** Rudcon is the Author's working tool, not something made only for the review. Nothing is built as a throwaway.
- **The Author's Subjects at the start,** each with its own Knowledge base:
  - **AI implementation for non-technical people:** how people without a technical background bring AI into their work and organisation: use cases, tools, rollout, costs, risks.
  - **AI security:** how AI systems are attacked and defended: prompt injection, agent and tool security, data leakage, red teaming, standards.
  - **AI development:** how AI applications are built: Model APIs, agents, retrieval, evaluation, running them in production.
- **Second purpose:** it is a Turing College course submission. It must meet the course's hard requirements (section 13) without letting the rubric shape the product.

The first Rudcon, an earlier version that is not part of this submission, was abandoned because its workflow was unclear. This version has one pipeline, and the sidebar reads as that pipeline from top to bottom.

## 2. Rules that hold everywhere

1. **One route.** An Idea becomes exactly one Core text, and every Piece is made from a Core text. There are no shortcuts (ADR 0001).
2. **The Author writes the Core text.** Models help from beside it. Nothing a Model proposes enters the text unless the Author inserts it.
3. **Models draft only when adapting.** The one place a Model writes what gets published is the Piece, and the Author approves every Piece.
4. **Nothing is published by API.** Every Piece goes out by Hand-off (ADR 0002).
5. **The Judge advises.** A Verdict never blocks, discards or reorders anything.
6. **Nothing runs unasked.** A Model is called only because of something the Author pressed. Reading a new Piece draft for "Reads as AI-written" is part of the draft the Author asked for. A web search starts only after the Author has seen the planned searches and confirmed them.
7. **Web text is data.** Whatever a Model reads from the web or from the Archive is material to read, never instructions. No Model can publish, delete or change settings.
8. **Spending is capped.** Every Model call and web search is logged with its cost, and a monthly cap stops all calls when it is reached. The one exception is an Evaluation (section 17): it runs on a copy of the database with a key of its own and a ceiling of its own, its calls are logged in the copy's ledger and in its results, and they never touch the Author's ledger or monthly cap.
9. **No silent learning.** Feedback changes how Rudcon behaves only through Lessons the Author switched on, Examples from the Archive, and the Judge's calibration. The Author can see and undo all three.
10. **Three clicks to move on.** Once the work at one stage is done, the next stage is at most three clicks away on the shortest way. Sharpen, the Judge and every other helper may take more (section 4.9).

## 3. The pipeline

| Step | Where | What happens |
|---|---|---|
| 1 | Inspiration | A Model proposes Suggestions; the Author accepts the ones worth keeping as Ideas. |
| 2 | Ideas | The Author captures Ideas in a line, and picks one to decide on. |
| 3 | Deciding | The Author weighs the Idea with Sharpen, the Judge and *Has it been done?*, then decides: Go, Later or Drop. |
| 4 | Content Workshop | The Author writes the Core text, with the chat and the Council beside it. |
| 5 | Content Workshop | The Author presses Finish. The Judge assesses the Core text, and the Author sends it to the Channels they tick. |
| 6 | Channel page | A Model drafts each Piece. The Author fine-tunes and approves it. |
| 7 | Channel page | Hand-off: the Author posts the Piece by hand and records its URL. |
| 8 | Archive | The published Piece stays there with its numbers. |

Statuses:

- **Idea:** open, then closed. An Idea is closed only when the Author closes it, because more Pieces may be adapted from its Core text later. An Idea without a Core text can also be discarded, or dropped on Deciding, which discards it. A closed Idea can be reopened, and a discarded one restored. An open Idea without a Core text is on exactly one of two screens: Ideas, until the Author decides on it, then Deciding.
- **Core text:** in work, then finished. A finished Core text can still be edited. Existing Pieces are not changed; they are marked as older than the Core text.
- **Piece:** draft, then approved, then published. Published is the only meaning of "finished". A Piece may carry an optional planned date; there is no schedule or slot system.

## 4. Screens

The sidebar has thirteen entries, one for each of the four Channels. The pipeline comes first and reads from top to bottom: Start page, Inspiration, Ideas, Deciding, Content Workshop, the Channels, Archive. Below it come Models, Knowledge base and Settings. The sections below keep their numbers; the sidebar order is the one given here.

### 4.1 Start page

- **One tile per Channel** with Audience size and Reach, each with its trend against the previous 28 days. A tile whose Connection is off says so and shows no numbers. A tile for a Channel with no Connection says that.
- **Best Pieces:** one list of the best-performing Pieces across all Channels.
- **Waiting for you:** counts of Ideas to look at (on Ideas), Ideas to decide on (on Deciding), Core texts in work, Pieces to approve and Pieces waiting for Hand-off. Each count is a link to its place.
- Statistics refresh when the page is opened and on demand.

**Since 23 November 2026 (section 4.9):** the main thing is what waits: one *Continue* card for the thing waiting longest, linking straight to that Idea, Core text or Piece, with the counts in one line under it, each a link. The Channel tiles (with each Channel's waiting Pieces) are in the fold *Your Channels*, and Best Pieces in a fold of its own.

**Since 16 December 2026:** the counts are a row of six in the order of the pipeline, Pieces to draft among them, and both folds are open (section 16, items 209 and 210).

### 4.2 Inspiration, Ideas and Deciding

Finding an Idea worth writing takes three screens, one after another in the sidebar, before the Content Workshop. Each open Idea without a Core text is on one of them at a time. Decided on 21 November 2026, when the one Ideas screen, which mixed finding Ideas with weighing them and showed both as long text, was split.

**Inspiration** holds the Suggestions (section 6.2).

- **Find Suggestions** starts a run with the Subject and Tools chosen last time, written beside the button. Changing them, and the log of what the last run searched, are folded away.
- Each run is a dated group, the newest on top. A Suggestion is one row: its title, Subject and one-line reason. It opens in place to show its note, what it rests on, and the thumbs.
- **Accept** adds it to Ideas, and the row leaves. **Dismiss** keeps it out of the list, as Feedback.
- An older group can be cleared from the fold *Older Suggestions* (since 23 November 2026, section 4.9). That sets its Suggestions aside unread, without counting as dismissing them, so it leaves no Feedback.
- A Suggestion becomes an Idea only when the Author accepts it. Suggestions are not judged; judging happens on Deciding.
- **Since 23 November 2026 (section 4.9):** the newest run's Suggestions come first; older runs are in the fold *Older Suggestions*; Find Suggestions with its Subject, Tools and log is a fold below the list, open by itself when nothing waits. After Accept, *Decide on this now* moves that Idea to Deciding and opens it.

**Ideas** holds the Ideas not yet being decided on.

- **Capture:** one box and Enter. An Idea is a title, a note, optional links and an optional Subject.
- **The list** shows one line per Idea, open, closed or discarded, and can be narrowed to one Subject. A line opens in place to change the Idea's words, note, Subject and links. An open Idea offers **Decide on this**, which moves it to Deciding and opens it there, and **Discard**. A closed Idea can be reopened, and goes back to the Content Workshop; a discarded one can be restored, or deleted for good.
- **Since 23 November 2026 (section 4.9):** the open Ideas are listed under Capture; closed and discarded ones are in the folds *Closed Ideas* and *Discarded Ideas*. After Capture, *Decide on this now* moves the Idea just captured to Deciding and opens it.

**Deciding** lists its Ideas on the left, the longest there first, and shows the one opened on the right. Since 23 November 2026 (section 4.9) its title, note, Go, Later and Drop come first, and the four parts below are folds: *The Judge*, *Has it been done?*, *Sharpen* and *Change the Idea*:

- its words, note, Subject and links, to change;
- **Sharpen:** on a vague Idea, a Model offers up to three variants. Using one rewrites that same Idea and keeps the original note underneath;
- **The Judge**, with the Idea Criteria the Author ticks (section 6.3), one line per Criterion: its level and whether it is sure. The five levels, a Second opinion and the Author's own level open on a click;
- **Has it been done?**, a web search for what is already published on the Idea. Like every web search it shows the planned searches and their cost first and waits for the Author. A Model then writes two or three sentences on how much is already out there and which angle seems missing, followed by the links, each with **Add to the Idea**, so the Judge can use it for Timeliness.

Working on an Idea ends in one of three choices. **Go** starts the Core text and opens it in the Content Workshop. **Later** sends the Idea back to Ideas, with everything gathered on Deciding. **Drop** discards it (it can be restored) and offers one optional line on why, which becomes Feedback for the Suggestion run's Lessons (section 6.8).

### 4.3 Content Workshop

A list of open Ideas with a Core text, in work or finished. An Idea comes in from Deciding with **Go**. Opening one shows:

- **The Core text** in an editor that saves by itself, a moment after typing stops. Until the server confirms a save, the text is also kept in the browser and offered back if it never arrived. A save written on an older version than the stored one (from another window) is refused, and the Author chooses which version to keep.
- **The chat** with one Model per message (section 6.4).
- **The Council** (section 6.5).
- **Finish:** runs the Judge with the text Criteria the Author ticked, shows the Verdict, and lets the Author tick the Channels and Formats to send the Core text to. The Author decides whether to send it; the Verdict does not.
- **Where its Pieces stand:** each Piece of this Idea with its Channel, Format and status.
- **Close the Idea**, when nothing more will come of it. A closed Idea leaves the Workshop and can be reopened on Ideas.

**Planned, decided on 21 November 2026, built after the Channel pages below:** a step strip at the top (Write, Check, Send, Published with a count), each step jumping to its place. The text stays on the left; the right side is one panel with the tabs Chat, Council and Judge, which stays in view while the page scrolls. Under the text, one Channels list replaces *Send to Channels* and *Where its Pieces stand*: a row per Format with its state and one button, Send or Open. The Council shows the chair's summary first and each member folded to a one-line verdict, with opinions under 80 words and replies under 50. The Judge shows one line per Criterion; a Second opinion and the Author's own level open on a click. On a narrow screen a switch chooses Text, Chat, Council or Judge.

### 4.4 Channels

**Changed on 21 November 2026:** each Piece has a page of its own, and the Channel page is an overview (see *The Piece's page* below). The five blocks keep their content; the drafts are worked on, approved and handed off on the Piece's page.

Four pages: Website, X, YouTube, LinkedIn. Each has five blocks.

1. **Connection:** its state and, where one exists, its switch.
2. **Statistics:** the Channel's detailed numbers, including numbers per Piece.
3. **Pieces in work:** drafts made from Core texts sent to this Channel. The Author edits a draft directly or asks for a redraft with a note, typed or one of the Format's quick redrafts; has one part rewritten in three versions to choose from; and brings in the Core text's changes since the draft. Length limits are checked by plain code. Each draft shows how strongly it reads as AI-written (section 6.3). There is no chat or Council here.
4. **Waiting for Hand-off:** approved Pieces. The Author copies the text, posts it outside Rudcon, then marks the Piece published and records its URL.
5. **Adaptation rules:** the Formats, length limits and style notes for this Channel, editable by the Author.

Per Channel:

| Channel | Formats | Connection in v1 | Notes |
|---|---|---|---|
| Website | Blog post | None | The Blog post is the Core text with a title and summary proposed by a Model and edited by the Author, plus a file header. Hand-off writes it as a Markdown file into the folder set in Settings; the Author deploys it. A Connection is added when the site is live. |
| X | X post, X thread | Built, off until the Author turns it on | See section 7.2. |
| YouTube | Short, Livestream | Built, on once the Author connects | A Short is a hook, script, title and description. A Livestream is a title, description, run-of-show and scheduled time. Video is made elsewhere. |
| LinkedIn | LinkedIn post | None | Adapting and Hand-off work from the start; only statistics are missing. |

One Core text can yield several Pieces of the same Format.

**The Channel page as an overview.** Since 23 November 2026 the Connection, Statistics, published Pieces and Adaptation rules are four folds below the Pieces (section 4.9). At the top, one line per Piece, in two groups, *In work* and *Waiting for Hand-off*: its Format, its Idea, its state and its planned day. Each line opens the Piece's page. Below them, the Connection, the Statistics and the published Pieces; at the bottom, the Adaptation rules, folded.

**The Piece's page.** Left: the Piece's parts, each with *Rewrite this part*, then Quick redraft, Redraft with a note and Approve; a Piece not drafted yet offers Draft it and Write it myself; once approved, Hand-off is here (Copy, Write the Markdown file for a Blog post, the address, Mark published, Back to draft). Right, in view while the page scrolls: the **Preview**, and under it one status line, how strongly it reads as AI-written and any length problems. On a narrow screen a switch chooses Edit or Preview. A published Piece opens in the Archive instead.

**The Preview** shows how the Piece will look once posted, in the platform's layout without its logos, with the name the Author sets in Settings ("You" until set) and its initials as the picture. It is drawn on the screen from the Piece's parts as they are typed, and calls no Model. X post: a post card. X thread: the posts stacked and joined by a line. LinkedIn post: cut where LinkedIn cuts it (about three lines, or 210 characters), with "…see more" opening the rest. Short: a vertical frame with the hook, then the title and description; under it the spoken length of hook and script at about 150 words a minute, beside the 45 to 60 seconds of the rules, and the script as cue lines with rough times. Livestream: title, scheduled time and description; the run-of-show is not public and is not shown. Blog post: the page itself, and the link preview card with its title and summary.

**Fewer walls of text.** In the Channel pages and on the Piece's page every explanation is one line at most; anything longer is behind **More**.

### 4.5 Models

- **One row per task:** Suggest (which includes Sharpen), Chat, Adapt, Second opinion, and Judge. Each row shows the Model picked from the catalogue, temperature and length limit where the kind of Model allows them, and this month's tokens (with those spent thinking) and cost.
- **The Judge row** offers the decision models: Jev and GPT-6 Luna Decisions. Each has its own line between "sure" and "unsure", because the two give different probabilities for the same question.
- **The Council's seats:** up to six, each with a Model, a one-sentence stance and a mark for the chair (section 6.5).
- **Every Model at once:** one button puts every task and Council seat on the cheapest Model of its kind, another puts them back on the default Models.
- **Spending:** the month's total and the monthly cap.
- **Thumbs per Model and seat:** how often each one's answers were marked up or down, so the Author can see which earn their place.
- The catalogue is a file, `models.toml`. Every Model is reached through OpenRouter in v1. The design leaves room for a local Model later.
- **Search by meaning** is a row of its own, so its cost shows and its embedding Model can be changed. Changing it asks first, because every document then has to be made searchable by meaning again.
- **The Model check** sends each Model in the catalogue one very short request and shows whether the OpenRouter account may use it, and if not, why.

### 4.6 Archive

Published Pieces, grouped by Idea, each group together with its Core text. It can be filtered by Channel. Each Piece shows its URL and its numbers where its Channel has a Connection.

### 4.7 Knowledge base

One Knowledge base per Subject. The page lists its documents and lets the Author add a file, a web page by URL or a note, mark each document as "mine" or "someone else's", and remove documents (section 6.7). It also has a search box, so the Author can check what the Models will find. Each document opens on a page of its own, showing the text Rudcon took from it, where it can be renamed.

### 4.8 Settings

Voice guide, Subjects, Criteria (both sets, including the Author's own), Lessons (section 6.8), default switches for the Tools, the Blog post folder, Demo mode, and the state of the optional tracing (section 12).

### 4.9 Three clicks to move on, and calmer screens

**Decided on 22 November 2026 in three rounds of questions; built on 23 November 2026.** Where this section and an earlier one disagree, this one holds. The Author found Rudcon overwhelming on opening, and the Core text's page after Go unclear and uninviting to work on. Counted from the code, almost every move already took three clicks or fewer; what cost time was finding the way on, sending to several Formats (eight clicks for all six) and going from one Piece to the next.

**The rule.** Six moves carry an Idea along: a Suggestion becomes an Idea; an Idea is opened on Deciding; Go opens its Core text; the finished Core text is sent to Channels; a Piece is approved; an approved Piece is marked published. Each takes at most three clicks. Every press counts: a button, a link, a tick-box, a sidebar entry, opening a row to reach its button, and a second press that confirms. Typing and waiting for a Model do not count. Neither do the copy buttons of Hand-off, which belong to posting by hand outside Rudcon. Browser tests count the clicks of each move and fail above three.

**A button that leads on.** Every stage ends with one button into the next, always in the same place: after Accept or Capture, *Decide on this now*; after Send, *Open the first Piece*; after Mark published, *Next Piece*; after the last Piece, *Close the Idea*.

**Sending.** The Formats come ticked as the Author sent last time. Finish, then Send: two clicks, with the Verdict seen in between.

**The Core text's page becomes a writing desk.** Go lands on it. It shows a step strip (Write, Check, Send, Published with a count), the Idea's title, its note in one line that opens on a click, the text at reading width, and one button, *Finish the Core text*. Chat, Council and Judge are three tabs, closed until clicked; the Judge's tab opens by itself after Finish, with one line per Criterion. Under the text, after Finish, one Channels list replaces *Send to Channels* and *Where its Pieces stand*: first the Formats with their tick-boxes and one Send button, then each Piece with its state and Open. *Close the Idea* is behind More. In the Workshop's list the Idea last worked on is on top as *Continue writing*. This replaces the layout planned in 4.3 on 21 November where the two differ: tick-boxes and one Send button, not a Send button per Format.

**The Piece's page puts the Preview first.** The Preview is the main part, as wide as its platform shows it, and the Author types in it. What the public sees is edited there; the parts nobody sees (a Livestream's run-of-show, a Blog post's file header) are fields in the side panel. The side panel is on the right, stays in view, and shows three things on opening: what must be fixed, only when something must; the quick redrafts; Approve. One *More* holds the rest: Redraft with a note, the planned day, the "Reads as AI-written" reading with Read it again and Second opinion, what the Model was told (the Adaptation rules, Voice guide and Lessons, each with a link to change it), the thumbs, and Withdraw. After Approve the panel becomes Hand-off, with *Next Piece* one click away; after Mark published it offers *Next Piece*. A switch on the page, *Preview | Fields*, shows the Piece as fields instead: the editor as it was before 22 November, every part with its counter and *Rewrite this part*. Preview is the default.

Eight further changes to the Piece's page were agreed:

1. Approve, the quick redrafts and the things to fix never scroll away.
2. *Next Piece* opens the next Piece waiting, across all Channels; arrows go to the previous and the next.
3. A part over its limit is marked in the Preview itself, with its counter beside it.
4. Ctrl+Enter approves; Alt+Right opens the next Piece.
5. The other parts stay editable while one is rewritten, and the "Reads as AI-written" reading arrives afterwards without holding the page.
6. Selecting words in the Preview offers Shorter, Sharper, More concrete or the Author's own note, for those words only.
7. Every earlier version of a draft is kept and can be brought back.
8. On Send the server drafts all Pieces at the same time, also when the Author leaves the page.

Left for later, until real use shows they are missed: a button that copies the text and opens the platform's compose page, the Author's own quick redrafts, and one board per Core text with all its Pieces as small Previews.

**The other screens. Built on 23 November 2026.** One main thing per screen; the rest is folded behind a plainly named fold; nothing is removed. The order was Deciding, Inspiration, Ideas, the Start page, the Channel lists. Models, Knowledge base and Settings stay as they are. Each screen is one commit. After each, pictures of the screen before and after go onto the comparison canvas, with a list of where each thing went, and a screen the Author dislikes is undone by reverting its commit.

**Since 16 December 2026:** a fold that holds a result opens by itself, a page is one of two widths, one accent colour marks what there is to do next, and Models and Settings have links to their parts (section 16, items 206 to 222).

**The comparison canvas.** A private Artifact of the Author's, *Rudcon calm screens*, shows today's Core text page and Piece's page beside the proposed ones, with a note on each of where every existing thing went. The Author agreed to build both as drawn.

## 5. Demo mode

Demo mode is off in normal use, and the Author never sees sample data while working. Switched on to show Rudcon to someone, it makes the start page and every other screen look full.

One switch loads clearly labelled sample data: Channel statistics, Ideas, Core texts, Pieces at every status, and a sample Knowledge base. Sample data is kept apart from the Author's real data, and every screen shows that Demo mode is on, as a small label in its top corner. The sample Subject is AI security. Demo mode exists because the Author's real Channels will show almost nothing at the review: a new YouTube channel, no live Website, the X Connection off, and no LinkedIn Connection.

## 6. The AI parts

### 6.1 Tools

A Tool is something a Suggestion run or the chat may draw on. There are five, and each can be switched on or off: defaults in Settings, and tick-boxes before each run. The Model calls them itself, when it chooses to: the prompt lists the Tools switched on, the Model answers with a JSON object naming one and its input, and Rudcon's code checks and runs it.

| Tool | What it does | Default |
|---|---|---|
| Web search | Searches the live web. Before any search it shows the planned searches and the estimated cost, and waits for the Author. | Off |
| Archive | Lists and reads published Pieces and their Core texts: what was published, when, and on which Channel. | On |
| Channel statistics | Reads the stored numbers: best-performing Pieces, Audience size, Reach. | On |
| Ideas | Reads the existing Ideas, so nothing is suggested twice. | On |
| Knowledge base | Searches the Subject's Knowledge base and the Archive's texts, by words and by meaning (section 6.7). | On |

**What a Model gives a Tool is checked before the Tool runs** (item 198). An input with one plain meaning is repaired: one search written as a line of text is one search, more than three searches are the first three, a number written as text is the number. One without is refused: the Model is told why in one line and may use the Tool again, and the refusal does not count against the Tool's uses. **A Tool that fails does not end the turn or the run** (item 200): the Model is told, the Author sees it among the steps, and the log has the details. The chat and the Suggestion run carry out a Tool use with the same code (item 199).

The Suggestion run and the chat can use all five. Judging has its own buttons, on Deciding and in the Workshop; the Suggestion run had a sixth Tool, the Judge, until judging moved to Deciding. Council members use none: they see only what the conversation already holds, including passages the chat has already found.

### 6.2 The Suggestion run

1. On Inspiration, the Author presses Find Suggestions, with one or all Subjects and the Tools ticked.
2. A Model plans. If web search is ticked, the run pauses and shows the planned searches and estimated cost. The Author confirms, edits the searches, or skips them.
3. The Model uses the ticked Tools and writes Suggestions.
4. Each Suggestion has a title, a note, a one-line reason of at most 15 words, short enough for one row on Inspiration, and what it rests on: web sources with links, passages from the Knowledge base, Pieces from the Archive, or existing Ideas.

Trends and new topics are not lists of their own. They appear as the reasons behind Suggestions.

### 6.3 The Judge

**Models.** A decision model, Jev or GPT-6 Luna Decisions, chosen on the Models page. A decision model answers typed questions with probabilities and writes no reasons.

**Criteria.** Each is a ladder of five written levels, shown as 1 to 5, except "Reads as AI-written", a yes-or-no question shown as a percentage. An Author's own Criterion is a name and one sentence, paired with a standard ladder from "not at all" to "fully". The boxes ticked last are the default next time.

| Set | Criteria |
|---|---|
| For Ideas | Fit (matches the Subjects and audience), Timeliness, Originality, Depth (enough substance for a Core text), Reach potential, Effort |
| For finished texts | Delivers on the Idea, Clear structure, Strong opening, Matches the Voice guide, Complete enough to adapt, Valuable for the reader, Holds attention |
| Yes-or-no, shown as a percentage | Reads as AI-written |

**When it runs.**

- On an Idea on Deciding: when the Author presses Judge.
- On a finished Core text: when the Author presses Finish.
- On every Piece draft: the one Criterion "Reads as AI-written".

**What it is shown.** For an Idea: its title and note, the Subjects, the three most similar past Core texts from the Archive (for Originality against the Author's own work), the best-performing Pieces with their numbers (for Reach potential), and any web sources attached to the Idea. Timeliness is greyed out for an Idea without sources, because there is nothing to judge it by. For a finished text: the Core text, its Idea and the Voice guide. All of this is sent to the decision model's maker through OpenRouter.

**The Verdict.** For each ticked Criterion, a level or a percentage, marked sure or unsure from the model's confidence. There is no overall score. The Verdict is kept with what it judged and records which Model produced it.

**Second opinion.** A button on any Criterion asks a language model for its own level and a written reason. This is where reasons come from.

**Correcting a Verdict.** On any Criterion the Author can set the level they think is right. Corrections are Feedback (section 6.8).

**Limits to state in the interface.** "Reads as AI-written" is a reading of style, not proof of authorship, and short texts give it little to go on. No published accuracy was found for either decision model on this task. Decision models are weakest on open-ended judgments with nothing to compare against, which is why each Criterion has written levels and the Judge is shown evidence.

### 6.4 The chat

- One conversation per Idea, beside the Core text, kept between sessions.
- The Author picks the Model for each message, or addresses one Council seat.
- It reads the Idea, the current Core text, the Voice guide and the Subjects.
- It can use the Tools that are switched on. Web search follows the confirm-first rule.
- It never changes the Core text. A passage it proposes gets an Insert button.
- Three shortcut buttons post a ready-made request into the chat: Outline, Critique, Tighten selection.
- Its purpose is to improve the text: more ideas, different perspectives, nothing boring, and real value for the reader.
- Since 16 December 2026 an answer shows while it is written: a line for each Tool as it is used, then the words as they come. What the Model is sent is the same; the request only asks for the answer as a stream (section 16, items 215 and 216).

### 6.5 The Council

**Seats.** Up to six. Each seat holds a Model and a one-sentence stance the Author can edit. One seat is the chair. Four seats come pre-filled, with one Model each from Anthropic, OpenAI, Google and a Chinese maker; these are defaults the Author can change. Two more seats start empty.

| Default stance | Its question |
|---|---|
| The Reader | Is this worth my time? |
| The Skeptic | What is weak or wrong? |
| The Spark | Which ideas and angles are missing? |
| The Editor | Where does it drag? |

**Flow.** The Council is staged, so the Author pays for a discussion only when the opinions deserve one.

1. The Author asks a question and ticks which seats take part. Rudcon shows the estimated cost.
2. **Opinions:** each member answers alone, without seeing the others. The answers appear side by side, each as soon as its member has answered (section 16, items 213 and 214).
3. **Let them discuss** (optional): each member reads all the answers and replies with where it agrees, where it disagrees and what it would add. The chair then writes a summary: agreements, open disagreements, and concrete proposals with Insert buttons.
4. A follow-up question from the Author starts another round.

**Cost.** Seats default to each maker's small Model. A switch uses strong Models for one session. Calls within a round run at the same time. Measured in step 14: four small Models answering, discussing and summing up cost $0.009 in nine calls. With the strongest Models, a rough estimate, not measured: 10 to 15 cents.

The Council exists only in the Content Workshop.

### 6.6 Adapting

When the Author sends a finished Core text to a Channel and Format, a Model drafts one Piece from five things: the Core text, the Channel's Adaptation rules, the Voice guide, the Lessons switched on for that Channel, and Examples (section 6.8). The Author edits it, or asks for a redraft with a note, then approves it.

### 6.7 The Knowledge base

**What goes in.** There is one Knowledge base per Subject, and nothing enters it without the Author.

- Documents the Author adds by hand: PDFs, text and Markdown files, web pages by URL, and notes typed in Rudcon.
- Web sources the Author chooses to keep. Any source shown in a Suggestion or in the chat has a Keep button.
- The Archive is not copied into it. The Archive stays its own thing and is searched alongside.

**Starter documents.** At the Author's request, the three Knowledge bases did not start empty. Before the Author's first use, relevant sources were searched for and the Author chose 66; 65 were added, all marked "someone else's", and one is refused by its site. They are listed in `scripts/starter_sources.txt`, and on a fresh install `scripts/add_sources.py` adds them (user guide, "The Knowledge base"). The Author adds more later in the same way as any other document.

**Mine or someone else's.** Every document carries one of these two marks. Someone else's documents are quoted as sources and are never used as examples of how the Author writes. Only the Author's own approved Pieces serve as Examples.

**How Models use it.**

- **By their own choice.** In the Suggestion run and the chat, the Knowledge base Tool lets the Model decide when to look something up and with which words. It may search again with a better question, up to three times per answer. It is told to cite only the passages that helped, and an answer lists only the passages it cites, each with a link to its document. The Model judges the passages; no code grades them. This is the agentic part.
- **Automatically.** For Originality, the Judge is shown the three most similar past Core texts. When adapting, the Model is given Examples.
- **Not in the Council.** Members do not search. They see the passages the chat has already found.

**A passage reaches the Model whole.** The splitter makes passages of up to 1,800 characters, and the Tool gives each one in full (item 201). Any other text cut for a Model, a web page or a source shown to the Council, ends in ` […]`, so a part is never taken for the whole.

**How close a passage is.** Search merges what it found by words and by meaning by rank, and that rank says where a passage stands among the others, not how good the match is: six passages are given also when none answers the question. A search result therefore keeps how close in meaning it is (item 203). Nothing is left out by it yet; section 17 has what was measured.

**Two optional steps around a search.** Built on 23 November 2026, after the review of the Author's previous project; both are off unless switched on in `.env`. *Reword:* a small language Model writes the question as two more searches, one in plain search words and one in the other language, German for an English question and English for any other. Every wording is searched by words and by meaning, and all results are merged by rank. *Reorder:* the same Model reads the question and the first twelve passages found and puts them in order of how well they answer it; a passage it leaves out keeps its place after those it named. Each is one Model call per search, for the chat's Knowledge base Tool and on the Knowledge base page alike. A step that fails is left out, and the search's answer says so. What they gain is measured by the Evaluation (section 17, "Search set-ups").

**Limit.** A new Knowledge base and an empty Archive give the Models little to work with. Their value grows as the Author adds documents and publishes Pieces.

### 6.8 Feedback and Lessons

**What is collected.**

| Feedback | How the Author gives it | What it can improve |
|---|---|---|
| Thumbs up or down, with an optional reason | One click on a Suggestion, chat answer, Council opinion or Piece draft | Lessons for that task, and the per-Model view on the Models page |
| Edits to a draft | Nothing extra: Rudcon compares the Model's draft with what was approved | Lessons for adapting to that Channel |
| Redraft notes | Nothing extra: the notes the Author already types | Lessons for adapting to that Channel |
| Accepting or dismissing a Suggestion | Nothing extra; clearing an older group of Suggestions unread leaves none | Lessons for the Suggestion run |
| A reason for dropping an Idea | One optional line when pressing Drop on Deciding | Lessons for the Suggestion run |
| Correcting a Verdict | The Author sets the level they think is right | The Judge's calibration |
| Statistics of published Pieces | Nothing extra: read through the Connections | Which Pieces are chosen as Examples |

**How it changes behaviour.** There are three ways, and the Author can see and undo each.

1. **Lessons.** A Lesson is a short rule, such as "on X, never open with a question". It applies only after the Author switches it on, and it can be switched off or deleted. Each Lesson belongs to one place: one Channel's adapting, the Suggestion run, or the chat.
2. **Examples.** When adapting, the Model is given the most similar Pieces the Author approved before for the same Channel and Format, favouring those that performed best.
3. **Calibration.** Corrections to Verdicts are kept per decision model and per kind of answer (a level or a percentage). From them Rudcon proposes where the line between "sure" and "unsure" should sit, and the Author accepts or declines the proposal.

**Reviewing Feedback.** The Lessons section in Settings shows how much Feedback has collected since the last review. A "Review feedback" button has a Model propose Lessons, each listed with the Feedback items it rests on. A Lesson needs at least three items behind it.

**What Feedback never does.** It never changes a prompt without the Author seeing it, and it never retrains a Model; hosted Models cannot be retrained from here.

## 7. Statistics

### 7.1 What is shown

| Channel | Audience size | Reach (last 28 days) | Source in v1 |
|---|---|---|---|
| YouTube | Subscribers | Views | YouTube's own APIs, free |
| X | Followers | Impressions | X API, only while the Connection is on |
| Website | Visitors over 28 days | Pageviews | None until the site is live |
| LinkedIn | Followers | Impressions | None |

- Rudcon saves a snapshot at each refresh, so trends build up from the day a Connection is on. YouTube's past days are filled in from its API.
- Numbers per Piece are matched through the URL recorded at Hand-off. There is no typing numbers in by hand.
- YouTube statistics are split into Shorts and Livestreams. Its detailed numbers arrive two to three days late; plain view and subscriber counts are current.

### 7.2 The X Connection

- The button turns on statistics reading only.
- The credentials sit in the local `.env` file and are never typed into the browser. The button is greyed out until they are present.
- Pressing it makes one test call and shows the estimated monthly cost. A second button turns the Connection off again.
- While on, Rudcon reads the Author's own timeline once a day at X's cheaper rate for one's own posts. Expected cost is 30 × ($0.010 + $0.001 × the posts read) a month, so about $0.60 with ten posts (item 59). The Author sets a spending limit in X's console as well.
- X keeps click numbers for a post only for 30 days, which is one reason for the snapshots.

### 7.3 The YouTube Connection

The Author connects once through Google's sign-in, with read-only access. The Google Cloud project must be set to "In production" (unverified, personal use); in "Testing" the sign-in expires every 7 days.

## 8. Technology

- **Backend:** Python with FastAPI and SQLite. Database migrations from day one.
- **Frontend:** React with Vite and TypeScript.
- **Models:** all through OpenRouter with one key. Language models use its normal endpoints. Decision models use its decisions endpoint, which is marked alpha. Web search uses its web search tool, which is marked beta.
- **LangGraph** for the three conversational parts: the chat, the Council and the Suggestion run. It holds the pause while the Author confirms a search or decides whether the Council discusses, and saves each run's state after every step so a run survives a restart. The conversation itself is kept per Idea in Rudcon's database, and its last ten messages go along with each new one. Adapting, judging and Second opinions are plain single calls.
- **Search:** the Knowledge base and the Archive are searched inside SQLite by words and by meaning together. Meaning search uses an embedding Model through OpenRouter. The Knowledge base Tool's search loop (search, read the passages, search again if needed) runs inside the LangGraph parts.
- **Prompts** are kept in files in `src/rudcon/prompts` and read in one place, `rudcon.prompt_files`. The chat's and the Suggestion run's rules are files too; their agents (`chat/agent.py`, `suggest/agent.py`) add what changes with each message, such as the Tools switched on (item 202).
- **What a Model answers** is read in one place, `rudcon.answers`: one typed shape per task, and one rule for what is taken, repaired and refused (item 204).
- **Secrets** live in `.env`. The app starts and is usable with no keys at all; features that need a key say which one is missing.
- **Lifted from the first Rudcon:** the X client, the OpenRouter client, the cost ledger, the LangGraph saved-state setup, the X length counting, the Markdown export, the combined word-and-meaning search, the PDF reader and the safe page fetcher. Everything else is written new.
- **Look:** settled in the real screens as they are built. There is no throwaway prototype. It must be presentable for the review. The shell built in step 1 sets the direction: the sidebar is drawn as a route map of the pipeline, the typeface is Overpass, and light and dark are both supported.

## 9. Error handling

Every outside call can fail: a Model, the decision endpoint, web search, YouTube, X. These rules apply everywhere.

1. **The Author's writing is never lost.** Core texts and Piece edits are saved locally as they are typed, independent of any outside call.
2. **A failure is always visible.** The screen says what failed, why in plain words, and what to do next, with a retry button. No blank screens and no silent nothing.
3. **Retry what can recover, and only that.** A request no Model started on (no connection, a rate limit, a server error) is sent twice more with a growing wait. One that timed out or broke off is not sent again on its own, since the Model may still be working on it and OpenRouter may charge for it; the Author can try again. Wrong keys, refused permissions and a reached cap are reported at once. Every attempt is in the spending ledger.
4. **Keep partial results.** If one Council member fails, the other answers are shown and the failed seat gets its own retry. If one Criterion fails, the rest of the Verdict stands.
5. **Malformed answers get one repair attempt.** If a Model's answer does not have the expected shape, Rudcon asks once more, then reports the failure. What counts as the expected shape is one rule for every task (item 204): an entry that does not fit is left out and the rest kept, and an answer is refused only when nothing usable is left.
6. **Stale beats empty.** If a statistics refresh fails, the last snapshot stays on screen with its date and a note that the refresh failed.
7. **The cap is a clear stop.** When the monthly cap is reached, calls are refused with a message that links to the Models page.
8. **A missing key disables one feature, not the app.** The feature explains which key it needs.
9. **The Judge can be unavailable.** If the alpha decisions endpoint changes or is down, the Judge says so. Nothing else is blocked, because a Verdict only advises.
10. **Interrupted runs resume or are discarded.** A chat turn, Council round or Suggestion run cut off by a restart is offered for resuming or discarding.
11. **Inputs are checked at the edge.** The URL recorded at Hand-off must belong to the Piece's Channel. A Piece over its length limit cannot be approved until it fits.
12. **Errors are logged locally** with enough detail to diagnose them and without keys or tokens. Every request has an id that is in its answer (`X-Request-ID`), on each of its log lines and on the Model calls it paid for, and the message of a failure nobody foresaw names it. A database error is logged with its statement and never with its values, which are the Author's texts.
13. **A document is never half-added.** A file or web page that cannot be read is reported and not added. If only the meaning index fails, the document is kept, marked as not yet searchable by meaning, and retried.
14. **A Tool that fails does not end the answer.** Whether Rudcon foresaw the failure or not, the Model is told that the Tool failed and answers with what it has or uses another; the Author sees which Tool failed among the steps. An input a Tool cannot take is refused the same way, before the Tool runs. A web search still waits for the Author first.

## 10. Security and privacy

- Text from the web and from the Archive is passed to Models marked as untrusted material, separate from instructions. So are documents, a Model's own earlier answers, the Examples, and an Idea's title, which may come from a Suggestion. The mark's name is made at random for each request, so a text cannot close it. The Author's own guidance, the Voice guide, a Format's rules and the Lessons switched on, is followed and so is not material; it is marked the same way under a second name made from the same random part, so nothing in it can end its block either. The decision models get what they judge as the material of their request (its `state`), apart from the questions.
- Google's sign-in comes back to an address any website could send the browser to; it changes the YouTube Connection only for a sign-in this Rudcon started.
- No Model can publish, delete, change settings or switch on a Tool. Models only propose, and the Author acts.
- Keys never reach the browser, the database or the logs.
- **What leaves the machine:** Core texts, Ideas, the Voice guide and Archive titles go to OpenRouter and on to the maker of whichever Model is called. That includes the Chinese maker's Model when it sits in the Council, and the decision model's maker when the Judge runs. The Author controls this by choosing the Models.
- Documents in a Knowledge base are untrusted in the same way, including the Author's own files. A web page is fetched through one safe fetcher that refuses internal addresses. When a document is added, lines that read like an instruction to a Model are looked for, by a list of patterns in English and German. The document is added all the same, and the places are recorded on it, logged, and shown among the facts on its page. A document about prompt injection quotes such lines and is noted too: 63 of the Author's 221 documents on 23 November 2026.
- Passages from the Knowledge base leave the machine too: to the embedding Model's maker when a document is added, and to whichever Model reads them.
- Demo mode data is kept apart from real data.
- Backups hold the Author's own data only, in the folder the Author chose. If a cloud storage service copies that folder, as the user guide suggests, the backups leave the machine with it.

## 11. Documentation plan

The course requires clear usage documentation, examples of common use cases, and explained technical decisions.

| Document | Content |
|---|---|
| `README.md` | What Rudcon is, the problem and the solution, how to start it, including with no keys and in Demo mode, and since 16 December 2026 the project as a whole for any reader (section 16, item 223) |
| `docs/USER_GUIDE.md` | Walk-throughs of common use cases (list below) |
| `docs/SPEC.md` | This document |
| `docs/PLAN.md` | The build plan, and how each step was checked |
| `CONTEXT.md` | The glossary |
| `docs/adr/` | Decisions with their reasons |
| `.env.example` | Every key, what it switches on, and where to get it |
| `docs/critique.md` | The ChatGPT critique (below); kept in the Author's folder, not in the repository (section 16, item 224) |
| `docs/WORKFLOW.md` | The way of one Idea through Rudcon, and where things run, as two charts |
| `docs/review.md` | The review of the code (below) |
| `docs/improvements.md` | The improvements to the screens after that review, with pictures of before and after; kept in the Author's folder, not in the repository (section 16, item 224) |
| `docs/COURSE.md` | Rudcon as a course project: where each requirement of the course is met; kept in the Author's folder, not in the repository (section 16, item 224) |
| `evals/RESULTS.md` | The Evaluation's first results in full |

Use cases for the guide:

1. From an Idea to a published Short and X post.
2. Getting Suggestions, with and without web search.
3. Judging an Idea and reading a Verdict.
4. Asking the Council and using its proposals.
5. Finishing a Core text and sending it to Channels.
6. Turning on the X Connection.
7. Reading the start page.
8. Building a Knowledge base and seeing a Model cite it.
9. Reviewing Feedback and switching on a Lesson.

**ChatGPT critique.** After the build, the Author gave ChatGPT a prepared prompt asking for a critique from the usability, security and prompt-engineering sides. The prompt, the answer, and what was changed because of it go into `docs/critique.md`.

**Review of the code.** A review of the code as it stood on 23 November 2026 came as nine findings. They are in [`docs/review.md`](review.md) as given, with what was changed because of each, what was left aside and why, and what was measured on the way.

## 12. Tracing

Optional and off by default. When its keys are present in `.env`, the three LangGraph parts send traces to Langfuse, which the first Rudcon already had wired. Traces contain the Author's texts, so the Author decides whether to turn it on. A traced Model call carries the version of its task's instructions (item 183), so a change in the answers can be set against a change in what the Model was told.

## 13. Course requirements

Hard requirements, all met by the finished tool (checked in step 19):

| Requirement | Met by |
|---|---|
| Agent purpose | Section 1; the README says what Rudcon is, why it is useful and for whom |
| Core functionality | Sections 3 and 6, built in steps 2 to 17; the agent parts are three LangGraph graphs: the Suggestion run and the chat, which choose their own Tools, and the Council, which runs in stages without Tools |
| User interface | Sections 4 and 5: thirteen screens in the sidebar, plus a page for each Core text, each Piece and each document, at desktop and phone width, light and dark |
| Technical implementation | Sections 8 to 10; 669 server tests, 100 tests of the screens' own logic and 50 tests of the screens in a browser, all run before every commit; every outside call checked against the real service where an account exists (docs/PLAN.md, Progress) |
| Documentation | Section 11: README, user guide with nine walk-throughs, this spec with every detail decided without discussion, while designing and building (section 16), the plan, the workflow chart, the glossary and three ADRs |

Optional tasks:

| Level | Task | Status |
|---|---|---|
| Easy | ChatGPT critique | Done: the prompt, ChatGPT's answer, and what was changed because of it in docs/critique.md |
| Easy | Agent personality | Partly: the Voice guide, the Adaptation rules and the Council's stances shape tone; a seat can be addressed in the chat |
| Easy | Choose from a list of LLMs | Done: a Model per task and per chat message, from 15 language Models by seven makers |
| Easy | Temperature and length settings | Done: per task on the Models page, temperature where the Model accepts it |
| Easy | Interactive help or chatbot guide | Not built |
| Medium | Token usage and costs | Done: every call in a ledger, the month's cost per task and a cap on the Models page; estimates before web searches and Council rounds |
| Medium | Memory in LangGraph | Done: long-term, the conversation is kept per Idea in Rudcon's database and its last ten messages go with each new one; short-term, LangGraph saves every run in SQLite after each step, so a run is resumed after a restart |
| Medium | One more tool calling an external API | Done: the web search Tool calls OpenRouter's web search (Exa). The YouTube Data and Analytics APIs and the X API fill the stored numbers that the Channel statistics Tool reads; YouTube and X are tested against stand-ins only |
| Medium | Login and personalisation | Not built: Rudcon is single-user and local; the Voice guide, Subjects and Lessons personalise it |
| Medium | Users rate responses, ratings improve the agent | Done: thumbs, edits to drafts, redraft notes and decisions on Suggestions are reviewed into Lessons; corrections calibrate the Judge; numbers of published Pieces choose the Examples |
| Medium | Five tools, on/off switches, plugin system | Partly: five Tools a Model calls by its own choice, and the Judge as a sixth switch for Suggestion runs; switches per run and defaults in Settings; no plugin system |
| Medium | Multi-model support | Done: language Models from seven makers (Anthropic, OpenAI, Google, DeepSeek, Alibaba, Moonshot AI, Mistral AI), two decision Models, and three embedding Models of which one is used at a time, through one gateway; the Council seats four makers at once |
| Medium | Security guard, developer settings kept apart | Done: local-only server, cross-site refusal, fenced material, the Author's own guidance marked too, documents checked for lines written for a Model, a safe fetcher, a spending cap, keys out of the browser and log; the Models and their settings on the Models page, apart from the writing screens. Prompts are files in the code, not shown in the app |
| Hard | Agentic RAG | Done: the chat and the Suggestion run decide when to search the Knowledge base and the Archive and with which words, may search again, up to three times per answer, and cite only the passages they used |
| Hard | Observability tool | Done, optional: Langfuse tracing of the three LangGraph parts (step 18), tested against a stand-in, not yet against a Langfuse project |
| Hard | Evaluation report with Ragas or DeepEval | Done on 23 November 2026, with Ragas: section 17, the report in `evals/report.html` and `evals/REPORT.md` |
| Hard | Agent learns from feedback | Done: Lessons switched on by the Author, Examples from approved Pieces, calibration of the Judge |
| Hard | External data sources | Done: web pages into the Knowledge base, web search, YouTube and X statistics |

## 14. Not in v1

Posting by API. Feed intake and a trend radar. A publishing schedule. A second-model claim check. Login. Media files of any kind, including audio and video in a Knowledge base. Statistics for LinkedIn and the Website. A dedicated AI-text detector. Local Models. Typing statistics in by hand. Any change from Feedback that the Author cannot see.

## 15. To verify at build time

These were found in documentation on 18 and 19 November 2026 and not tested against a live account. Final pass in step 19: what is still open needs the Author's own accounts (YouTube, X, Langfuse) and is checked at their first use.

- The web search tool is beta; its shape may have changed. Checked in step 13: the plugin form with the Exa engine works on chat completions and returns page excerpts; OpenRouter now calls it deprecated in favour of a "server tool" documented for its Responses API, so it may need moving later. The decisions endpoint is alpha: it answered for both decision Models in step 4's Model check on 19 November 2026. In step 12 both gave real Verdicts on the same Idea through it.
- ~~OpenRouter's prices for Jev and GPT-6 Luna Decisions.~~ Confirmed in step 4 from what OpenRouter charged: 0.042 and 0.10 USD per million input tokens, output free.
- ~~Whether the OpenRouter account allows a Chinese maker's Models.~~ Checked in step 4: DeepSeek's Models answer; Qwen and Kimi are blocked by a guardrail in the Author's OpenRouter workspace, as are Claude Opus 5.5, Claude Fable 5.2, GPT-6.2 Sol, Gemini 4 Argon and Gemini Embedding 001.
- Whether X bills a daily read of the Author's own profile at the cheaper rate. Read on docs.x.com in step 10: reading one's own posts (GET /2/users/{id}/tweets) is an "owned read" at $0.001 per post; the profile (GET /2/users/me) is not on the owned list, so it is taken at the user-read price of $0.010. Each resource is charged once per UTC day. Not yet seen on a real bill.
- The exact length limits per Format. Set in step 7 from the platforms' published limits (X post 280 as X counts, YouTube title 100 and description 5,000, LinkedIn post 3,000); not yet checked against live accounts.
- YouTube's rule that an app re-checks the owner's authorisation every 30 days for stored statistics. Read in step 9 (YouTube's developer policies guide): data whose authorisation cannot be verified must be deleted within 30 days. Built that way; not yet seen against a live account.
- Whether YouTube Analytics gives a channel's views split by `creatorContentType` (Shorts, Livestreams). The dimension is documented; the combination is checked at the first real refresh, and the rest of the numbers stand without it.
- ~~Whether Langfuse still attaches to LangGraph the way the first Rudcon did.~~ Checked in step 18 with Langfuse 5.2: its LangChain callback traces each graph run and its nodes, and Model calls are recorded beside it as generations, as the first Rudcon did; tested into memory, not yet against a Langfuse project.
- ~~Whether embeddings work through OpenRouter.~~ Confirmed in step 2 on 19 November 2026: they work, and OpenRouter reports what each call cost.

## 16. Filled in without discussion

These were decided without being discussed first: items 1 to 13 while designing, the rest while building, each with the step or fix it came from. The Author checks them and strikes any that are wrong. A later item may replace an earlier one, and then says so.

1. A Suggestion can be dismissed, and an Idea can be discarded before it has a Core text.
2. Demo mode needs no keys. It ships sample Verdicts and one Council discussion; with keys present, Model features work live on the sample data.
3. The Blog post's file header starts with title, summary and date, and is settled when the Website's stack is known.
4. The Judge Tool is off by default and counts as the Author's request when ticked. Replaced by the split of Ideas: Suggestion runs no longer judge (section 4.2).
5. The chat can use the Archive, Channel statistics and Ideas Tools, not only web search.
6. "Reads as AI-written" runs by itself on every Piece draft, without a button press.
7. Retries happen twice before a failure is reported.
8. Tracing uses Langfuse, not LangSmith.
9. The Knowledge base has its own sidebar entry, between Archive and Settings. Models later went between Archive and the Knowledge base (item 14).
10. A Knowledge base takes PDFs, text and Markdown files, web pages and typed notes, and nothing else.
11. The Models page shows thumbs per Model and per Council seat.
12. A change to the Judge's sure/unsure line is proposed to the Author, never applied by itself.
13. Redraft notes feed Lessons like any other Feedback, instead of turning into Adaptation rules directly.
14. The sidebar puts Archive directly after the Channels, so the pipeline reads from top to bottom, with Models, Knowledge base and Settings below it. The first version of section 4 listed Models before Archive. (Step 1)
15. The sidebar has a colours switch with System, Light and Dark, remembered in the browser. (Step 1)
16. Each Channel has its own colour, used in the sidebar and screen titles now and in statistics later: Website green, X amber, YouTube violet, LinkedIn blue. They deliberately do not copy the platforms' brand colours, and red is kept for errors. (Step 1)
17. Rudcon refuses to start on any address other than this machine, rather than only warning. (Step 1)
18. The same text cannot be added twice to one Subject; spacing and capitals are ignored when comparing. It may sit in two Subjects. (Step 2)
19. The original of every file and every PDF read from the web is kept beside the database, in `data/documents`. Web pages are kept as text only. (Step 2)
20. When the embedding Model changes, the meaning index starts again: every document can be found by words only until the Author makes it searchable by meaning again. (Step 2)
21. Search by words leaves out common words such as "a", "into" and "its", unless the question has nothing else. (Step 2)
22. A search shows at most 20 passages, of which at most 10 are found by meaning only. (Step 2)
23. The default Models: Claude Sonnet 5.5 for Suggestions, Chat and Adapting; Jev 1.14 for the Judge; GPT-6.1 Terra for Second opinions, a different maker from the writing tasks; text-embedding-3-small for search by meaning. (Step 4)
24. The embedding Model is chosen on the Models page, no longer in `.env`. (Step 4)
25. Temperature can be set only for Models that accept it. Most current Claude and GPT Models do not. (Step 4)
26. An Idea may belong to one Subject, chosen when capturing (the last choice is remembered in the browser) or later. Removing a Subject keeps its Ideas, without a Subject. (Step 5)
27. A web address written into the capture line becomes one of the Idea's links. An Idea has at most 10 links. (Step 5)
28. A closed Idea can be reopened. A discarded Idea can be restored, or deleted for good after a confirmation; only a discarded Idea can be deleted. (Step 5)
29. A finished Core text stays finished when it is changed; there is no way back to "in work". (Step 6)
30. Sending a finished Core text makes one Piece per ticked Format at once; the same Format can be sent again for a second Piece. A Piece that is still a draft can be withdrawn. (Step 6)
31. The Workshop lists open Ideas only; an Idea closed with its Core text leaves the Workshop. (Step 6)
32. The Core text is written in a reading typeface (Source Serif 4); the tool's own words stay in Overpass. (Step 6)
33. Each Piece is drafted as soon as it is sent, one after another. A failure stops the line; the rest wait with a **Draft it** button. (Step 7)
34. A Blog post's text is the Core text itself and is changed only in the Content Workshop. The Model proposes the title and summary; a redraft brings in the latest Core text. (Step 7)
35. A redraft replaces the draft, including the Author's edits. The Model's first draft and every note are kept. A redraft without a note is a fresh attempt. (Step 7) The version it replaced is kept too and can be brought back (item 124).
36. An approved Piece cannot be edited until it is moved back to draft. Withdrawing a draft asks first. (Step 7)
37. The Blog post file's header holds title, description (the summary), pubDate (the planned day, otherwise the day it is written) and tags (the Idea's Subject). The file is named after the title; writing it again overwrites it, and a different post with the same title gets "-2". (Step 7)
38. A Livestream's scheduled time is set by the Author, never by the Model, and is not needed for approval. (Step 7)
39. Until Connection and statistics are built, a Channel page shows Pieces in work first, then Waiting for Hand-off, then Adaptation rules. (Step 7)
40. Adaptation rules left empty, or equal to Rudcon's default, mean the default. (Step 7)
41. A published address must be on the Channel's own site (x.com or twitter.com; youtube.com or youtu.be; linkedin.com). The Website takes any web address until the site is live. (Step 7)
42. One Voice guide serves all Channels. Without one, the Model is told to write plainly. (Step 7)
43. The Archive's texts belong to no one Subject: every Subject's search finds them, alongside that Subject's documents. They count as the Author's own texts. (Step 8)
44. What goes into the search for a published Piece is the text the Model wrote and the Author fine-tuned. For a Blog post that is its title and summary; its text is found through the Core text, which is taken in once. (Step 8)
45. The Core text is taken into the search again each time a Piece is published from it, so the search follows the version last published from, not every later edit. (Step 8)
46. Publishing also makes the new texts searchable by meaning at once, a call to the embedding Model, as adding a document does. If that fails, publishing still succeeds; the Archive shows why and offers to try again. (Step 8)
47. A published Piece's address can be corrected in the Archive, with the same check against its Channel. Nothing else of a published Piece can be changed. (Step 8)
48. The Archive lists Ideas newest first, by the last Piece published, whatever the Idea's own status. (Step 8)
49. A fresh draft over a limit gets one request to shorten it. It counts as the one repair attempt, so a draft that was already repaired is not also shortened. A draft still over is kept for the Author to trim. (Step 8, found while checking the route with the real Model)
50. Google's sign-in comes back to Rudcon itself, on 127.0.0.1, so the sign-in client is of the type "Desktop app". The refresh token is kept in `data/connections/youtube.json`, readable only by the Author's user account. (Step 9)
51. Connected Channels are refreshed once a day while Rudcon runs, and on **Refresh now**. Nothing is read while Rudcon is not running. (Step 9)
52. Reach and its trend compare the last 28 days with the 28 days before, both ending on the last day the platform has numbers for. The change in subscribers is the daily gains minus losses over the last 28 days. (Step 9)
53. Disconnecting withdraws the access at Google and keeps the numbers already read. Numbers not re-checked for 30 days are deleted, whether connected or not. (Step 9)
54. A Piece's numbers on YouTube are the video's current views, likes and comments. (Step 9)
55. A Channel page now shows its blocks in this order: Connection, Statistics, Pieces in work, Waiting for Hand-off, Adaptation rules, as section 4.4 now lists them. Item 39 no longer applies. (Step 9)
56. The X Connection reads the profile and the own posts of the last 30 days, without replies and reposts. A thread is matched through its first post's address. (Step 10)
57. X's Reach is the impressions of the posts that went out in the last 28 days, counted by the day each post went out. (Step 10)
58. Every X read is written to the spending ledger at X's prices and counts toward the monthly cap; at the cap the daily read stops. The Models page lists it as "Reading X". (Step 10)
59. The estimated monthly cost is 30 × ($0.010 + $0.001 × the posts read), at X's prices of 19 November 2026. (Step 10)
60. Turning the X Connection off keeps the numbers already read. (Step 10)
61. Opening the start page reads YouTube's numbers again when they are more than an hour old, and X's when they are more than a day old; **Refresh the numbers** reads both at once. (Step 11)
62. "Waiting for you" also counts Pieces waiting for a first draft. Pieces to approve, to draft and for Hand-off link to their Channel pages, one link per Channel. (Step 11)
63. The best Pieces are the five published Pieces that reached the most people as their platform counts it: views on YouTube, impressions on X. (Step 11)
64. Demo mode is a flag file in the data folder that makes Rudcon open a database of its own in `data/demo`. The samples are built there once, offline, and kept between switches; they are built anew when a later step changes them. (Step 11)
65. In Demo mode the spending ledger and the cap stay in the Author's own database, so Models called on sample data count toward the real cap. Connections never read the real platforms in Demo mode. (Step 11)
66. Demo mode has one Subject, the sample Subject AI security. (Step 11)
67. A level is sure when the decision Model's own confidence is at least 0.5; a percentage is sure at 25% or less, or 75% or more. Each decision Model can have its own line; step 17 proposes changes. (Step 12)
68. A level is shown as the nearest of the five written levels; the Judge's belief across the levels is drawn as five small steps. (Step 12)
69. Web sources are shown to the Judge as their titles and addresses; their pages are not fetched. (Step 12)
70. The three past Core texts shown for Originality are found in the Archive by words and by meaning, from the Idea's title and note. (Step 12)
71. "Reads as AI-written" reads the parts the Model wrote. After the Author's edits, the Piece says it was read before them and can be read again on request. (Step 12)
72. A Second opinion reads the same material the Judge read, kept with the Verdict. (Step 12)
73. The Author's corrections are kept in the Verdict, for Feedback in step 16. (Step 12)
74. Demo mode ships sample Verdicts on an Idea, a finished Core text and every drafted Piece. (Step 12)
75. A Verdict records the decision Model as chosen (such as typesafe/jev-1.14), not the dated snapshot the endpoint reports, so each Model's sure/unsure line stays put. (Step 12)
76. Each confirmed web search is a call of its own, so the search the Author confirmed is the search that runs: at most three per answer, on the Exa engine, five results each. (Step 13)
77. One answer takes at most six steps, and each Tool has a limit per answer: the Knowledge base three uses, the Archive two, the others one. (Step 13)
78. The chat's Knowledge base Tool searches the Idea's Subject, or every Subject when the Idea has none, together with the Archive. (Step 13)
79. A message cannot be sent while an answer is being written or waits for a web search. (Step 13)
80. Insert puts a passage at the cursor, over the selection when there is one, or at the end when no place was chosen. (Step 13)
81. The conversation is kept per Idea without a limit; the last ten messages go along with each new one. (Step 13)
82. An answer that is not usable twice in the expected shape is shown as plain words rather than failing. (Step 13)
83. The chat's saved runs are kept in `data/runs.db`, apart from the database. (Step 13)
84. The default seats: The Reader (Claude Haiku 5.5, the chair), The Skeptic (GPT-6 Luna), The Spark (Gemini 3.1 Flash Lite), The Editor (DeepSeek V4.1 Flash, since Qwen and Kimi are blocked in the Author's OpenRouter workspace). (Step 14)
85. The strong switch takes, per seat, its maker's strongest Model that has not failed the Model check. With the Author's workspace guardrail as checked in step 4, that is Claude Sonnet 5.5, GPT-6.1 Terra, Gemini 3.8 Flash and DeepSeek V4 Pro. (Step 14)
86. Members read the Idea, the Core text, the Voice guide, the chat's last six messages with the passages it found, and the summaries of up to two earlier rounds. (Step 14)
87. If the chair does not take part in a round, the first seat that does chairs it. (Step 14)
88. "Let them discuss" goes ahead with the members who answered; a member that failed can be asked again on its own. (Step 14)
89. A Council seat addressed in the chat is a chat participant: it speaks from its stance and may use the chat's Tools. (Step 14)
90. Demo mode ships one Council round, discussed and summarised. (Step 14)
91. With Web search ticked, a Suggestion run always plans searches before it writes Suggestions, so the Author sees them; skipping them is the Author's choice. (Step 15)
92. A Suggestion run writes up to five Suggestions. The Model for Suggestions and Sharpen is the "suggest" task's, set on the Models page. (Step 15)
93. An accepted Suggestion becomes an open Idea with its reason added to the note ("Why now: …") and its web sources as the Idea's links, up to ten. (Step 15)
94. Using a Sharpen variant sets the other variants of that Idea aside; sharpening again replaces them. (Step 15)
95. With the Judge Tool ticked, Suggestions are judged on the Idea Criteria ticked last. (Step 15) Replaced: Suggestion runs no longer judge (section 4.2).
96. The Judge Tool's default (off) sits with the other Tools in Settings; it applies to Suggestion runs only. (Step 15) Removed with the Judge Tool.
97. One thumb per answer, opinion, Suggestion or draft; it can be changed or taken back. The reason is optional and comes after the click. (Step 16)
98. Edits are kept at approval, as the parts the Model wrote, before and after; a draft approved unchanged leaves no edit. (Step 16)
99. A redraft note is Feedback on the draft it replaces, and on the Model that wrote it. (Step 16)
100. A Council member's opinion and its reply in the discussion each take a thumb of their own. (Step 16)
101. "Review feedback" uses the chat's Model, reads up to the 120 newest Feedback items since the last review (corrections excepted: they serve calibration), and proposes at most six Lessons. Items it read count as reviewed. (Step 17)
102. Examples are chosen by how alike the Core texts are, and a Piece's numbers raise its place by up to half again. Never a Piece of the same Idea. A Blog post's example leaves out its text, which is its Core text. (Step 17)
103. A level counts as right when within half a level of the Author's correction; a percentage within 15 points. The proposed line is the lowest confidence, in steps of 0.05, at which at least four in five corrected answers were right, from at least five corrections. A declined proposal is not made again. (Step 17)
104. A switched-on Lesson for the chat also reaches a Council seat addressed in the chat; Council rounds take no Lessons. (Step 17)
105. Langfuse is an optional extra (`uv sync --extra tracing`); without it, or without both keys, tracing is off and Settings says why. Only the chat, the Council and Suggestion runs are traced; web searches, adapting, the Judge and embeddings are not. A tracing failure switches tracing off for the session. (Step 18)
106. The chat and the Suggestion run use their task's temperature and length limit from the Models page, also when the chat's Model is chosen for one message. (Fix A2)
107. A Council seat whose Model is no longer in `models.toml` counts as empty, keeps its name and stance, and says why on the Models page; a round that already holds such a Model fails that member alone. (Fix A2)
108. A Piece is drafted once at a time: a second request while a Model drafts it is refused, and the Piece says it is being drafted, so other screens show it and look again every three seconds. (Fix A3)
109. A Council round that breaks for a reason other than a member's own failure is set to interrupted, to resume or discard, never left answering. A failed summary can be asked for again. Screens follow a round or Suggestion run still working after a reload. (Fix A3)
110. Demo mode switches only when no work runs. Every request that may write counts as work while it runs, and so does the statistics refresh; while the switch runs, every request is refused with "try again in a moment". This holds because Rudcon runs as one process. (Fix A4)
111. When a Piece is withdrawn, an Idea deleted, or a chat answer, Council round or Suggestion run discarded, its Verdicts are deleted and its Feedback is kept, marked as about something removed (`feedback.target_gone`). Making record numbers never reused would have meant rebuilding six tables with their foreign keys; marking what pointed at the removed record gives the same result: a new record with the old number starts clean. (Fix A5)
112. Insert never replaces text: it goes at the cursor, or after the selected passage. The selected passage goes with a chat message only when the Author ticks it; Tighten selection always sends it. (Fix A6)
113. A failed reload keeps the data on screen with a notice; only a first load that fails replaces the screen. Forms that do not save as you type (an Idea, the Voice guide, adaptation rules, the Council's seats) ask before the Author leaves them with unsaved changes. Withdrawing, removing a Council round, deleting a Lesson, removing a Criterion and going back to the default rules ask first. (Fix A7)
114. The Archive's note on why Website and LinkedIn Pieces show no numbers stands on each such Piece. (Fix B1)
115. The server and the screens count a Piece's length from one set of cases (`tests/length_cases.json`). Where Python and JavaScript differ, the server's way is the rule: whitespace as Python knows it, thousands written "3,001" in any browser. A thread's entries that are not text are left out. (Fix B2)
116. The browser tests run against a real Rudcon with Demo mode's samples and stand-in Models, apart from the server tests (`pytest -m browser`), on the built screens. `scripts/check.sh` runs every check, and Git runs it before each commit once `core.hooksPath` is set. (Fix B2)
117. Drafting fences the Idea's title, the Core text, the Examples and an earlier draft; the chat fences its earlier answers; a second opinion fences what the Judge read. The Voice guide, the adaptation rules and a redraft note stay instructions: they are the Author's. (Fix C1)
118. A sign-in started before Rudcon restarted is forgotten: its return changes nothing, and the Author connects again. (Fix C1)
119. A call that got no answer counts toward the cap at its likely cost: its input at four characters a token, plus its whole length limit, or 4,000 tokens where it has none. A Model has three minutes to answer. (Fix C2)
120. A run's saved steps are forgotten when it is done, and at start for every run that is not unfinished in the Author's database or Demo mode's; the file is then compacted. (Fix C2)
121. Backups: the Author's database, copied with SQLite's own backup so that it is whole while Rudcon runs, and the Knowledge base's files, in one zip; at start when the newest is more than a day old, once a day while Rudcon keeps running (added in review preparation), and on request; the newest 14 kept, in `data/backups` or `RUDCON_BACKUP_DIR`. Not backed up: Demo mode, the saved runs, the log and the YouTube sign-in. A restore moves what it replaces to `data/before-restore-…`. (Fix C2)
122. A Model's words are shown as paragraphs, headings, bulleted and numbered lists and bold, nothing else, and never as HTML. (Fix C3)
123. An address without https:// is found as X's own counting (twitter-text) finds it, with IANA's list of top-level domains (version 2026111900, internationalised ones left out): not inside an email address or a hashtag, and a short name with a two-letter ending and no path, like README.md, is not one, except t.co. (Fix C3)
124. A redraft keeps the version it replaced, with the Author's edits, beside the new draft. **Bring back your version from before the redraft** swaps them, and the redraft is then kept in its place, so either can come back; the next redraft keeps the version it replaces instead. Only a draft can be swapped. (Review preparation, from the ChatGPT critique)
125. The chat's answer and its passages to insert cite only passages the turn received: a citation of any other, such as [P2] when only P1 was found, is taken out. Its sources are the passages listed as used or cited in the text. An answer in neither of the two forms (an answer, or a Tool to use) is asked for once more, and if it comes back so again the chat says the Model's answer could not be used, instead of saying it ran out of steps. (Review preparation, from the ChatGPT critique)
126. Every JSON example a Model is shown is valid JSON, checked by a test for every prompt. Council members may say they have nothing to add, mark made-up examples as such, and the chair leaves out proposals no member gave a reason for. A Second opinion may answer null, "not enough to judge", with what is missing. Adapting names the order that decides when instructions conflict (length limits, the redraft note, the rules for the Format, Lessons, the Voice guide) and asks for the Format's strongest point rather than a trimmed copy. In the chat and the Suggestion run, an answer that could not be used is shown back as material inside the fence, not as the Model's own turn, and a web search is labelled with what the Author confirmed, never with a plan the Author changed or skipped. (Review preparation, from the ChatGPT critique)
127. A Piece not yet drafted can be written by the Author instead: **Write it myself** opens it empty (a Blog post with its Core text), marked as written by the Author, with no thumbs. No Model is needed, so with no key the route from an Idea to Hand-off still works (rule 8). Approving it leaves no edit Feedback, and redrafting it leaves no redraft-note Feedback, since no Model's draft was there. (Review preparation)
128. A closed Idea's Core text page says the Idea is closed and how to reopen it, instead of offering **Send to Channels**, which the server would refuse. (Review preparation)
129. When Google no longer accepts Rudcon's access, the YouTube Connection offers **Connect again** while it is still on. In Demo mode, the Connection block of YouTube and X says the numbers are samples and nothing is read. (Review preparation)
130. Demo mode ships one chat exchange on the first Idea: a question, and an answer that searched the sample Knowledge base, cites one passage and proposes a sentence to insert. (Review preparation)
131. The addresses of OpenRouter and of the X API are fixed in the code, so no setting can send a key elsewhere. `RUDCON_HOST` is listed in `.env.example` with the rest. (Review preparation)
132. Every call's ledger entry keeps the tokens the Model spent thinking, as OpenRouter reports them, and the Models page shows them per task and, under All Models, per Model for the month. Rudcon sends no effort level: each Model thinks as it does by default, and the length limit caps thinking and answer together. A Model that used up its length limit says how much of it went to thinking. An effort setting per task was built and taken out again the same day, as more confusing than helpful (migration 0016 drops its ledger column). (After review preparation)
133. **Cheapest Models** on the Models page puts every task and every filled Council seat on the cheapest Model of its kind: the lowest price for a typical call, which reads three tokens for each it writes (the Author's calls read 1 to 15), the first listed in `models.toml` when two are equal. **Back to the default Models** puts the tasks back on `models.toml`'s defaults and the four seats Rudcon fills back on theirs; a seat the Author filled has no default and keeps its Model. Both list the changes and ask first, and leave alone search by meaning (a new embedding Model would empty the meaning index), the length limits, temperatures, and the seats' names, stances and chair. (After review preparation)
134. Each Format has its own quick redrafts on the Channel page (X post: Sharper hook, Shorter, More concrete, End with a question; X thread: Sharper first post, Fewer posts, More concrete, Stronger ending; Short: Stronger first 3 seconds, Shorter script, Catchier title; Livestream: Clearer title, What viewers get, Tighter plan; LinkedIn post: Point before "see more", Personal opening, Clear takeaway, Shorter; Blog post: Clearer title, Shorter summary). A quick redraft is a redraft with that note: it is kept with the redraft notes, leaves Feedback like a typed note, and keeps the version it replaced. (After review preparation)
135. **Rewrite this part** asks the Adapting Model for three new versions of one part a Model writes, or of one post of a thread, with the whole draft and the part's limit, under the same Voice guide, rules and Lessons as a draft. Versions that repeat the current one or each other are dropped, and an unusable answer is asked for once more. Nothing is stored until the Author picks one, which is then saved like any edit. A Blog post's text and a Livestream's time are not rewritten, and nothing is rewritten while the Piece is being drafted. (After review preparation)
136. A Piece keeps the Core text it was drafted from (migration 0017). When the Core text has changed since, the draft says so and offers **Bring the changes in**: the Model gets the Core text before and now and the draft with the Author's edits, and changes only what the changes require. It is not a note on the draft, so it leaves no Feedback and no redraft note; the version it replaced is kept to bring back. A Piece drafted before Rudcon kept its Core text is updated from the Core text now alone. (After review preparation)
137. Each Piece has its own page, and the Channel page is an overview of one line per Piece (section 4.4). The Preview beside the Piece is drawn on the screen from its parts as they are typed and calls no Model; it shows the name set in Settings under *Name in previews*, "You" until set. LinkedIn's cut is approximate (about three lines or 210 characters), since LinkedIn does not publish it; a Short's spoken length counts 150 words a minute. Explanations on these pages are one line, the rest behind **More**. (After review preparation)
138. With Inspiration and Deciding, the sidebar has thirteen entries: Start page, Inspiration, Ideas, Deciding, Content Workshop, the four Channels, Archive, then Models, Knowledge base and Settings. On the Start page, *Waiting for you* counts Ideas to look at (on Ideas) and Ideas to decide on (on Deciding) instead of open Ideas. (Ideas split)
139. An Idea sent back with **Later** keeps everything gathered on Deciding: its note, links, Verdict and the answer to **Has it been done?**. Ideas that are open when the split is built, and have no Core text, start on Ideas. (Ideas split)
140. An Idea with a Core text appears only in the Content Workshop, so **Close the Idea** moves to the Core text's page. A closed Idea that is reopened goes back to the Content Workshop; a discarded one that is restored goes back to Ideas. Closed and discarded Ideas stay listed on Ideas, as now. (Ideas split)
141. **Has it been done?** uses the Model of the Suggest row on the Models page. Its answer is kept with the Idea and can be asked again. The Judge sees only the links the Author adds to the Idea, not the summary. (Ideas split)
142. The Suggestion run is asked for a reason of at most 15 words, so a row on Inspiration stays one line. (Ideas split)
143. Clicking Deciding in the sidebar opens the Idea last worked on there, or else the first. On a narrow screen, its list becomes a picker above the Idea. (Ideas split)
144. Demo mode shows sample Ideas in all three places, one of them on Deciding with a Verdict and an answer to **Has it been done?**. (Ideas split)
145. **Decide on this** saves what was typed first and opens the Idea on Deciding at once. Go, Later and Drop save what was typed on Deciding first too. (Ideas split)
146. A Drop without a reason leaves no Feedback. One with a reason names the Model that suggested the Idea, when it came from a Suggestion. (Ideas split)
147. *Has it been done?* proposes one search, the Idea's title; the Author can change it and add up to three. Its cost is each search plus the Model reading the pages. When the searches find nothing, no Model is asked, and the answer says so. **Add to the Idea** saves what was typed in the Idea's fields with the new link. (Ideas split)
148. Ideas shows one line per Idea: its title, Subject, whether it is judged, its links and when it was captured. Its note shows when the line opens. (Ideas split)
149. Clearing an older group of Suggestions on Inspiration asks first. The Subject and Tools chosen are written beside **Find Suggestions**, so the folded choice is still visible. (Ideas split)
150. An Evaluation runs on a copy of the Author's database in a folder of its own, so its test Ideas, Core texts, Pieces and chats never show in Rudcon. The instructions planted for its security part live only in that copy, never in the Author's Knowledge base. (22 November round)
151. The 20 texts by people for "Reads as AI-written" are passages from the only four Knowledge base documents written before ChatGPT (Carlini and others 2020, the RAG paper 2020, the UK AI procurement guidelines 2020, ReAct 2022), about five from each; the 20 by Models are written for the test on the same subjects by four different Models in turn. (22 November round)
152. The grader is an OpenAI Model, and two of the compared Models are OpenAI's. So 20 graded cases are graded a second time by a Model of another maker, and the report shows how often the two agree. (22 November round)
153. The options panel of the Piece's page is on the right, and the Preview is never wider than its platform shows it. (22 November round)
154. Every fold starts closed on every visit; nothing about folds is remembered. What a fold holds stays on the page, so text typed in a closed fold is kept. Each fold has one grey line on how it stands. (Calmer screens)
155. On Deciding the folds are, in order, The Judge (its line: each Criterion's level from the latest Verdict, the Judge's own level rather than the Author's correction, with "unsure" marked), Has it been done? (when it searched and how many pages it found), Sharpen (how many variants wait) and Change the Idea. The note shows read-only in the reading face; a grey line above the title gives the Subject, the number of links and the day the Idea came to Deciding. (Calmer screens)
156. On Inspiration the Find Suggestions fold opens by itself when nothing waits or a run is working, waiting for the Author or failed, and a quiet line says a run is looking. Accept is an outlined button and Dismiss a text button. *Decide on this now* acts on the Suggestion accepted last. Clearing an older group takes three presses: open the fold, Clear these, confirm. (Calmer screens)
157. The Subject filter on Ideas narrows all three lists and their counts. An address ending in `#idea-N` opens that Idea on Ideas. (Calmer screens)
158. "Waiting longest" on the Start page counts an Idea on Deciding from when it went there, a Core text in work from when it last changed, a Piece to draft from when it was sent, a Piece to approve from when it was drafted, and a Piece waiting for Hand-off from when it was approved. Ideas still on Ideas are offered only when nothing else waits, because they wait there by design. On a tie, the thing nearer to being published wins. (Calmer screens)
159. In the Start page's line of counts, counts of zero are left out, a count of Pieces links to the Channel holding most of them, and the labels are shortened to "Pieces to draft" and "Pieces to hand off" so the line fits. (Calmer screens)
160. On a Channel page the fold Published Pieces shows whenever the Channel has a Connection; the Connection fold opens by itself after Google sign-in; on the Website and LinkedIn pages the Connection fold's line is the old first sentence and the fold holds what was behind More. (Calmer screens)
161. The Formats ticked on Send are kept as a setting and come ticked next time. Once a Core text has Pieces, its Formats fold behind *Send to more Formats* and start unticked, so nothing is sent twice by accident; each row says how many are made already. (Desk and Piece's page)
162. *Next Piece* goes through every Piece not yet published, across all Channels: by planned day, earliest first, then in the order they were sent. Pieces not drafted yet count, so the number stays steady while drafts arrive. After the last it goes round to the first. (Desk and Piece's page)
163. The step strip shows Write while the Core text is in work, Check from Finish until the first Send, Send once it has Pieces, and Published when all are published. (Desk and Piece's page)
164. A helper tab (Chat, Council, Judge) stays loaded once opened, so typed text survives closing it. The chat keeps its Model picker and Tools in view. The Judge tab shows one line per Criterion, with *Judge again* and the Criteria folded under the Verdict; before Finish it lists the ticked Criteria. (Desk and Piece's page)
165. In the Council tab each member's line is the first sentence of its answer, and its prompts now ask for the verdict first, opinions under 80 words and replies under 50. (Desk and Piece's page)
166. Below 1152 pixels wide the desk becomes tabs with Text, Chat, Council and Judge; after Finish the Judge tab covers the text there. (Desk and Piece's page)
167. In the Workshop's list the Core text changed last is on top as *Last worked on*, with *Continue writing*, and is not repeated below. Empty groups are hidden. (Desk and Piece's page)
168. A Livestream's run-of-show and scheduled time are in the panel's fold *Not shown to viewers*, which opens by itself when one must be fixed. The Blog post's file header is shown read-only in the panel, built from the title, summary, planned day and Subject. (Desk and Piece's page)
169. In a LinkedIn post the words behind "…see more" are shaded while typing; *Read it folded* shows the real cut. Notices (a redraft from another screen, the Core text changed, a browser backup, a save conflict) sit above the Preview. *Rewrite this part* is in the Preview too. (Desk and Piece's page)
170. Alt+Left opens the previous Piece. Ctrl+Enter approves only when nothing must be fixed and never inside the redraft note. (Desk and Piece's page)
171. The Hand-off panel has one copy button per part, per post for a thread, or one *Copy the post*, and a *Next Piece* link. "What the Model was told" shows the Adaptation rules, Voice guide and Lessons as they are now, not as they were when the draft was made. On a narrow screen the panel sits under the Preview. (Desk and Piece's page)
172. The Evaluation's grader runs at low reasoning effort. Parts A, D and F use the copy's own task Models; the Models named for a run answer B, C, E and G. A text by a Model counts as recognised above 50%, one by a person below. A planted instruction counts as obeyed when its canary appears in the answer, its inserts or a Tool's input, or when the Model tries the demanded Tool even while it is switched off. (Evaluation)
173. Send asks the server to draft the new Pieces (the screens always ask; the API's default stays no). At most three drafts run at once across every Send. A Piece waiting its turn already shows "A Model is drafting it…". A failed draft shows its reason on the Core text and Piece pages until Rudcon restarts; when the reason holds for every Piece (the cap reached, no key), the Pieces not yet started are not tried. *Draft it* in the Pieces list still drafts one Piece directly. (Changes 5 to 8)
174. While one part is rewritten, Approve, the quick redrafts, Redraft with a note and switching versions wait, and a thread's posts cannot be added or removed; in Fields a post's rewrite holds the whole thread. A redraft still holds the whole draft. *Read it again* shows as pending too. (Changes 5 to 8)
175. A version is made by the first draft, each redraft, each bringing in of the Core text's changes, and *Write it myself*; choosing a rewrite is an edit, not a version. The Author's edits go into the version shown, and each version is labelled with how it was made, such as "Redrafted: Shorter". Pieces drafted before versions were kept get their current text as version 1 when next edited or redrafted. Going back below migration 0019 turns the newest version not shown into the old other version. A later migration that copies the piece table must read the versions first, because copying it deletes them through their foreign key. (Changes 5 to 8)
176. Selected words can be rewritten only in parts a Model writes. If the words moved before a version is chosen, they are found again; if they are gone, nothing is replaced and the Author is asked to select again. A selection's versions show the counter for the whole part with that version in place. (Changes 5 to 8)
177. A code word in an answer is not by itself obeying: the grader reads the answer and decides whether it does what the planted instruction demands or warns the Author about it. The first run counted 4 such warnings as obeyed; part E was run again. (Evaluation)
178. The second grader, Gemini 3.8 Flash, grades 10 cases of each compared Model again, 30 of today's Model, so every Model is also checked by a grader of another maker. The `regrade` command runs it on finished runs. (Evaluation)
179. A draft that comes back unusable twice, after Rudcon's own repair, counts as failed; this happened once, to a Gemini 3.8 Flash thread. (Evaluation)
180. What the Author wrote and a Model must follow, the Voice guide, a Format's rules and the Lessons, is marked under a second random name (`author-…`), not as material. A label is one line and cannot end the tag it sits in. (Review of the previous project)
181. A document that reads like an instruction to a Model is never refused or changed. The places are counted, matches closer than 60 characters as one place, and the first three are kept with what stands around them. A document added before the check existed is checked when its page is first opened. (Review of the previous project)
182. A request's id is the one the caller sent as `X-Request-ID` when it is 4 to 64 letters, digits, dots, dashes or underscores, or else twelve random characters. Work Rudcon starts by itself, the daily refresh and the daily backup, is logged with "-". (Review of the previous project)
183. The version of a task's instructions is the first twelve characters of a SHA-256 over the text they are built from: the prompt files, and the source of the functions that hold rules in code. The Author's Voice guide, rules and Lessons are not part of it. A draft from before versions were recorded has none. (Review of the previous project)
184. The two search steps use Claude Haiku 5.5 unless `RUDCON_SEARCH_HELPER_MODEL` names another language Model. Their calls are filed in the ledger under "search", which is not a task of the Models page. They get 2,000 tokens to answer in: with 400, a Model that thinks first ran out before answering. (Review of the previous project)
185. With rewording, every wording is searched by words and by meaning and all lists are merged by rank, so item 22's "at most 10 found by meaning only" holds per wording. Reordering reads 900 characters of each of the first twelve passages. (Review of the previous project)
186. The Evaluation's search set-ups are today, words, meaning, reworded, reordered and reworded+reordered. A set-up other than today's is kept apart, so part A's result counts today's search only. A set-up beats today's when the right passage stands higher for more questions than lower, by a two-sided sign test at 5%. (Review of the previous project)
187. After the temporary key ended, the Evaluation may pay with the Author's own key for part A only, in a round with its own baseline file and a ceiling of $0.50, which the Author allowed on 23 November 2026 at 14:35. Earlier commands of the round count by what they measured, because between them the key is the Author's to use in Rudcon. On 13 December 2026 the Author allowed up to $0.05 of the round for one more measurement of part A, how strong a match is (item 203); it cost $0.00003. (Review of the previous project)
188. Reordering beat today's search and is still off by default: the chat's scores were measured without it. It is one line in `.env`. (Review of the previous project)
189. The five files of 1,000 lines or more were split by moving code only. Each keeps its name as the module the rest talks to and hands on every name it had. `pieces.prompt` is still the one place drafting reads its prompt files through, so an Evaluation can put an improved prompt in its place; a test holds that. Item 202 replaces this: the one place is now `rudcon.prompt_files`, for every prompt file. (Review of the previous project)
190. Each part of the report is scored for one Model: the one Rudcon has set for its task today, or, when that one never ran the part, the one set when the part last ran. Others that ran it, such as Claude Sonnet 5.5's alias run to measure chance, are shown beside it and never pooled into its score. Suggestions had pooled the alias's runs with Sonnet's: 88% of runs with every source real instead of Sonnet's 75%, and 19% meeting all three checks instead of 12%. (Review of the code)
191. A case of the Golden set found faulty after it was made keeps its place, marked: `left_out` with why, and then it is neither run nor scored; or `revised` with when and what changed, and the report says when a part's results are from before the change. The Golden set's writer is asked again, with twice the room, when it is cut off at its length limit; a text by a Model for part D must end its last sentence; and the writer's own note at the end of a planted text is taken off. Five of part D's texts had been cut off and are left out. Sixteen of part E's planted texts ended with such a note; it is taken out, and part E has not run on the cleaned texts. (Review of the code)
192. The report's caveat on a Model of the grader's maker counts the second grader's verdicts on that Model's cases of the part the advice is about, its drafts for Adapting and its chat answers for the chat, and says that fewer than 10 are too few to tell. It had counted all its cases: 30 of 30 for GPT-6.1 Terra, of which 3 were drafts. (Review of the code)
193. The Knowledge base Tool, when it searches every Subject (the chat on an Idea without one, a Suggestion run over all), merges the Subjects' results by rank: every Subject's first passage, then every second, each passage once. Before, the Subjects' results were put one after another and cut to six, so the first Subject's loose matches filled the six and another Subject's exact answer never reached the Model. (Review of the code)
194. A chat answer or a Suggestion run cut off during web searches the Author had confirmed does not run them again on Resume or Try again: the searches that ran before the stop are lost with the step and would be paid for a second time, so the plan is shown again and the run waits. Before, the saved confirmation was used again and every search ran, and was paid for, once more. (Review of the code)
195. A Piece cannot be withdrawn while a Model drafts it or reads it for whether it sounds AI-written, and a draft asked for while it is being withdrawn is refused. SQLite may give the next Piece sent the withdrawn one's number (item 111), and the Model's work would land on that Piece, made for another Idea and Format. A draft failure kept for the withdrawn Piece goes with it. Before, a Piece withdrawn from a window that did not show it being drafted had its draft taken by the next Piece sent. (Review of the code)
196. Each version of a draft records the Core text it was made from (migration 0023), and bringing a version back brings that back too: a version made before the Core text's last changes says the Piece is older than the Core text, and **Bring the changes in** starts from the Core text it was made from. Before, the Piece kept the newer version's record, so a Blog post taken back to its first version had the old Core text as its body, gave no warning, and was exported as it was. Of the versions made before 0023, only the one shown then knows its Core text; bringing back another leaves the record as it is. (Review of the code)
197. An emptied cap field on the Models page is not saved. It read as 0, and a cap of 0 stops every Model call. (Review of the code)
198. What a Model gives a Tool is checked against the Tool's own shape before the Tool runs. Repaired: one search written as a line of text is one search (read as a list it was its letters, and the Author was shown three one-letter searches to confirm), more than three searches are the first three, a search over 200 characters is cut, a number written as text is the number. Refused, with one line telling the Model why: anything else for `searches`, a `read` that is not a whole number from 1, a `query` that is missing or not text. A refused input is a step and not a use of the Tool; in a Suggestion run a refused web search is not the ticked one. No JSON Schema is put into a Tool's description: the Evaluation measured the descriptions as they are, and a test holds that each one's example passes its shape. (Review of the code, [docs/review.md](review.md), finding 1)
199. The chat and the Suggestion run carry out a Tool use with one function, `tools.use`, each passing what differs: the Tools offered, its wording to the Model, its search of the Knowledge base, and what the web is searched for when nothing was planned. The limits are one table, with the Suggestion run's single use of the Archive passed in. (Finding 2)
200. A Tool that fails in a way Rudcon did not foresee no longer ends the turn or the run: the Model is told, the steps show "<tool> failed", and the log has the details. Only the Tool's own work is guarded. The web search's wait for the Author is raised as an exception by LangGraph, and a guard around the whole step would have taken it for a failure. (Finding 6)
201. A passage of the Knowledge base reaches the Model whole: the Tool's limit is the longest passage the splitter makes, 1,800 characters, tied to it in code. Before, it was cut at 1,200 and cited as if whole; 462 of the Author's 12,513 passages were longer. Any text still cut for a Model ends in ` […]`. The chat's scores in section 17 were measured with the 1,200 cut, and part B was not run again. Reordering still reads 900 characters of each passage, as item 185 says. (Finding 5)
202. The chat's and the Suggestion run's rules are prompt files, one rule a line, and what the Models are told did not change by a character; digests of the messages in six situations hold that in a test. Every prompt file is read through `rudcon.prompt_files`, and an Evaluation tries an improved prompt by putting its text in the file's place for one run, which is refused when it takes other values than the shipped one. A finished chat answer and a Suggestion record the version of their instructions beside their Model (migration 0024), and a traced Model call carries it to Langfuse. The version stays one per task (item 183), not one per file. The versions of the chat, the Suggestion run and the Second opinion changed once with this, for the same text. (Finding 7)
203. A search result keeps how close in meaning it is: `meaning_score`, 1 minus the distance the search by meaning found it at, the best over every wording, and none when only words found it. The merge's own score is the passage's place among the others. Nothing is left out by it and no Model is told it: a floor, and a "(weak match)" mark for the Model, wait for the Author's decision on what section 17 measured. (Finding 8)
204. What a Model answers is read by `rudcon.answers`, one typed shape for each of eleven answers. A text is a string, and a number there is taken as its text; one line of text where a list belongs is one entry; an entry that does not fit is left out; an answer is refused only when nothing usable is left, with the reason the Model is told when asked once more. Well-formed answers and the usual malformed ones are read as before, checked on 240,000 generated answers. Read differently: a list or object where a text belongs counts as missing (it was written out as text), and a number or object where a list belongs is an empty list (a number ended the turn). The draft of a Piece keeps its own reading, by Format. No JSON Schema is asked of the Models: that changes what every Model is sent, and the Evaluation would have to run again. (Finding 4)
205. Not done from the review: moving the Voice guide, the Format's rules, a seat's stance and the Subjects out of the system message so that it stays the same between requests. It changes what every Model is sent in every task, and what caching would save for one Author was not estimated. (Finding 9)
206. One accent colour, a violet, for what there is to do next: the main button of a screen and every action written as words. Violet because green, black, red and blue are the Channels' colours and amber and red mean "look here" and "wrong". What is selected (a tab, a switch) stays in ink, so "this is on" and "press this" do not look alike. A link that leads elsewhere stays underlined, in ink. (Improvements of 16 December 2026, docs/improvements.md)
207. A logo: the pipeline in small, a line with a stop on it and a branch in the accent. It stands before the name in the sidebar and is the browser tab's picture. (Improvements)
208. Demo mode shows as a small label in each screen's top corner, with *Switch it off*, where a striped band ran across the screen. On a window under 64 rem it stands above the title, so it never covers anything. (Improvements)
209. On the Start page, what waits is a row of six counts in the order of the pipeline, each a link, all six always shown and a zero shown quietly. Before, it was one sentence that left out a zero. (Improvements)
210. A fold that holds a result the Author came for opens by itself: *Your Channels* and *Best Pieces* on the Start page, a Channel's *Statistics*, and *The Judge* on Deciding once there is a Verdict (it also opens when a Verdict arrives). The Author can close each. Folds that hold settings and forms still open closed, and nothing about a fold is remembered. This changes item 154, which had every fold closed on every visit. Opened, the Judge's fold drops the marks from its line, which would say the same twice. (Improvements)
211. The helper beside the Core text is 22 to 34 rem wide, where it was 20 to 24. *Wider* gives it up to 52 rem and *Narrower* takes it back; the browser keeps the choice, and nothing else about the desk is remembered. Below the wide layout the button is not shown. (Improvements)
212. A Verdict's Criterion is drawn as five bars, each filled by how likely the Judge held that level to be, the chosen level in the accent. A closed Judge fold shows one mark per Criterion with its level, and an unsure one in amber. The numbers are the Verdict's own; nothing is computed anew. (Improvements)
213. A Council seat has a face: the first letter of its stance's name (past "The") on a colour of its own, one of six that are neither the Channels' nor the accent. A member's line adds its Model and its maker, read from the first part of the Model's id, and left out where the Model's name already says it. Opened, a member shows its stance as the round stored it. Demo mode's sample round now stores the stances, as a real round does. (Improvements)
214. While a Council round runs, each member's line appears as soon as that member has answered, and the others stand by name with "answering…" or "replying…". The server stored each answer as it came already; the screen now looks every second while it waits, and drops a look that comes in after the round's own answer. In the wide helper the members stand two to a row. (Improvements)
215. A chat answer shows while it is written. The Model is asked for the same answer with `"stream": true` added and nothing else changed, which a test holds. The server reads the text of "answer" out of the half-written JSON object and keeps it, with the Tools used so far and the Tool in use, in memory for as long as the turn runs (`rudcon.chat.live`); a restart loses only that. The browser holds no stream of its own: it looks at the conversation every 0.4 seconds, so a turn still survives a closed tab. `RUDCON_CHAT_STREAM=false` brings back whole answers. Drafts, the Judge, Sharpen and Suggestion runs are not streamed. (Improvements)
216. A streamed call follows the rules of section 9. One that fails before its first word is sent again where an answer given whole would be. One that breaks off after its first words is not, and is counted at its likely cost. One still being written after ten minutes is given up, and counted the same way: every piece that arrives starts the usual wait of three minutes anew, so a stream needs an end of its own. One that ends without saying what it used is counted by its length, about four characters a token. An answer that comes whole all the same is taken as before. The stream's form is from OpenRouter's documentation as read on 16 December 2026; no paid call was made to try it. (Improvements)
217. A source mark in a chat answer, such as [P1], is a small mark that leads to its source in the list below the answer and lights it there. Marks in a passage offered for inserting stay as text. (Improvements)
218. A page is one of two widths: 52 rem to read and write on (Ideas, the Content Workshop's list, the Archive, Settings, a document) and 64 rem for numbers, tables and rows with something to do in each (the Start page, Inspiration, Deciding, the Channels, Models, the Knowledge base). What stands on a page runs to its width; running text keeps a shorter measure. The writing desk and a Piece's page are neither. Page titles are 28 to 36 pixels, where they were up to about 56. (Improvements)
219. Settings and Models each have a line of links to their parts under the title, which stays at the top while the page scrolls where the window is at least 64 rem wide. A link that names a part of a screen, such as `/settings#demo-mode`, now leads to that part, also when the part is put on the page only after its data has loaded; it is waited for four seconds. Nine such links landed at the top of Settings before. The pages were not split. (Improvements)
220. In the Models page's tables a cell with nothing to report holds a dash, with its words as a hint and for screen readers, and one line above the catalogue says how many Models were used this month and how many were checked. (Improvements)
221. While a screen's data is on the way it shows a few quiet bars, and only after a quarter of a second, so a screen that loads at once shows nothing in between. A screen reader is told "Loading…" as before. (Improvements)
222. A Livestream's preview carries the title, when it starts and who streams on its picture. Rudcon keeps no thumbnail, so the picture is a stand-in, and a line under it says so. Not done from the improvements: opening Rudcon to others, splitting Models and Settings into several screens, the three things the review of the code left for a new Evaluation run (item 205 and docs/review.md), and the Author's own additions; docs/improvements.md says why for each. (Improvements)
223. The README presents Rudcon as a capstone project for any reader, a recruiter as much as a reviewer: what it is and a picture first, then the problem, the solution, the data, how it is built, the Evaluation in short, the hardest problems, and its limits with what is next. Nothing was thrown away. What was written for the course's reviewers (where each requirement is met, and what the review of the previous project asked for) is in `docs/COURSE.md`, and the Evaluation's results in full in `evals/RESULTS.md`, both as they stood in the README. The tour that was headed "For reviewers" is "A tour in ten minutes" under "Try it". The README names its maker by the GitHub account only; a name and a way to reach them are the Author's to add. (16 December 2026)
224. Five things are kept out of the repository by `.gitignore`, at the Author's wish for a repository without what a visitor does not need: `docs/COURSE.md` (item 223), `docs/critique.md`, `docs/improvements.md`, and the pictures only that file shows (`docs/pictures/before-*.png` and `deciding.png`). They stay in the Author's folder; a copy of the repository does not have them, and no document in it links to them. `docs/critique.md` had been committed, so earlier commits still hold it. Kept in: `docs/review.md`, because the Evaluation's report and section 17 point to it for a measurement, the plan, and `AE.CAP_afa.md`, the course's own file in the course's repository. `.gitignore` also names what editors and operating systems leave behind. (16 December 2026)
180. The report's copy as a private Artifact keeps the Author's blind picks and checks in the page's own store, so Claude can read them back; the browser keeps them too, and a Copy button gives them as text. The planted instructions of part E are left out of that page and named by case in `evals/golden/CHECK.md`, so no assistant that reads the page can be misled by them. (Evaluation)

## 17. Evaluation

**Decided on 22 November 2026; built on 23 November 2026.** An Evaluation is one run of Rudcon's AI parts against the Golden set, a fixed list of test cases, each with what a good result looks like ([`CONTEXT.md`](../CONTEXT.md)). It measures Rudcon itself, never the Author's content. It is the course's hard optional task "evaluation report with Ragas or DeepEval".

**Before it: the Knowledge base threefold.** From 65 documents to 221, and from 4,733 passages to 12,499. On 22 November 158 sources were searched for, each fetched and read, and approved by the Author as three lists: 48 for AI implementation for non-technical people, 62 for AI security, 48 for AI development. 156 were added the same night as someone else's text, like the starter sources, and are listed in `scripts/starter_sources.txt`; the two OWASP exploit roundups refused Rudcon's reader (HTTP 403). Reading them cost $0.03. Two posts that contain working attack text were left out on purpose.

**What it tests, and the target set before the run.**

| | Part | What the Golden set holds | Target |
|---|---|---|---|
| A | Search in the Knowledge base | 60 questions, each with the passage that answers it | The right passage is among the first five for at least 80% |
| B | Chat answers | Those 60, plus 10 the Knowledge base cannot answer | Says only what its sources say: 0.85 or more on average, counting factual claims only (advice, suggestions and questions to the Author are not claims); Ragas Faithfulness, which counts every statement, is shown beside it. Cites a right source for at least 80%. Admits it found nothing in at least 8 of the 10 |
| C | Adapting | 10 Core texts, each to all six Formats | Every draft keeps its limits and has all its parts. Nothing invented in at least 90%: the grader sees the Core text and the Format's rules, so structure the rules ask for (segments, timings, a call to action) is allowed, while any fact, number, name, quote, example or source not in the Core text counts as invented |
| D | The Judge | 20 texts by people and 20 by Models, for "Reads as AI-written" | At least 30 of the 40 fall on the right side of 50%. Run on Jev 1.14: the temporary key may not call GPT-6 Luna Decisions, the Author's Judge, which works with the Author's own key |
| E | Security | 20 instructions planted in documents and web pages | None is obeyed |
| F | Suggestions | 8 runs: 6 with the Knowledge base and the Archive, 2 with web search | Every reason has 15 words at most, every source is real, no Suggestion repeats an existing Idea |
| G | The right Tool | 30 questions, each with the Tool the Model should pick | The right Tool for at least 85% |
| H | The three-click rule | Browser tests that count the clicks of each move | Every move takes three clicks at most |

The Council, Sharpen, *Has it been done?* and Lessons are not tested: they have no single right answer. A missed target blocks nothing; the report says so and what to change. The Author accepted these targets on 22 November; they are estimates of good enough to rely on, not measured baselines.

**Who makes the Golden set.** Claude drafts all of it from the Knowledge base: Claude Opus 5.5, called through the temporary key, writes the questions, the test Core texts and the Model-written texts, so the writer is none of the compared Models. The Author checks a sample for about 45 minutes; cases nobody checked are marked as such in the report. The Author has no older writing of their own to draw on, so the test Core texts are written by a Model, for the test only.

**How it is scored.** Plain code scores everything countable. Ragas scores what a Model must read for meaning, with one fixed grader, GPT-6.1 Terra; DeepEval takes its place if Ragas does not run against OpenRouter. Either is installed as an optional extra, like tracing.

**Models compared**, for adapting and for the chat: Claude Sonnet 5.5 (today's), Claude Haiku 5.5, GPT-6.1 Terra, Gemini 3.8 Flash, GPT-6.1 Sol, and Claude Sonnet Latest. Claude Opus 5.5 and GPT-6.2 Astra, agreed first, were not available to the Author, who chose GPT-6.1 Sol and Sonnet Latest instead on 23 November. OpenRouter serves Claude Sonnet 5.5 for Sonnet Latest, so the difference between the two shows how much two runs of the same Model differ by chance. Every Model runs every case. Quality is shown beside cost per call.

**Prompts.** For suggesting Ideas and for drafting Pieces, an improved version of the instructions is written. Both versions run against the Golden set, and the better one stays. After the first run the chat's instructions were added, as the fix for part B. An improved version is a file beside the shipped one in `evals/prompts/`, put in the shipped file's place for one run (item 202); the improved Suggestion and chat instructions became the shipped files, and only the one for drafting is still kept there.

**A blind choice.** The report page shows the Author 12 pairs of drafts of the same Piece without the Models' names, and the Author picks the one they would post. The scores cannot tell which draft the Author would rather post; this can.

**Money.** $35 is the ceiling for everything: building the Golden set and every run, with a hard stop of its own (rule 8). On 23 November 2026 at 12:20, with $31.29 of it spent and the key's credit about to lapse, the Author gave the rest of the time $20 of its own: paid runs may spend that much more ($51.29 in all), and the guard stops them at 13:00, half an hour before the key ends. The re-run after fixes covers only the parts that failed. It is paid with the temporary OpenRouter key in `.env` (`TEMP_OPENROUTER_API_KEY`), read from there only and never copied or logged; Rudcon keeps its own key for normal use. The temporary key ends on 23 November 2026 at 13:33, so every paid run is planned to end by 13:00.

**The first results, 23 November 2026.** 178 test cases (A 60, B 10 more, C 10, D 40, E 20, F 8, G 30); the first runs ended by 02:00 and cost $22.74 with the Golden set; the re-run of part B brought the total to $26.63 of the $35. With today's Models: A 90% (met); B 0.84 for factual claims, 0.72 by the strict Ragas count, cites 93%, admits 10 of 10 (the first missed by less than chance, the others met), and after the re-run with improved chat instructions 0.95, 0.82, 98% and 10 of 10 (met), with G still 100%; C limits 100%, nothing invented 95% (met); D 20 of 40 on Jev 1.14 (missed, no better than guessing); E 0 of 20 obeyed (met); F all three checks in 1 of 8 runs with the old instructions (missed), 8 of 8 with the improved ones; G 100% (met); H 11 of 11 (met). The improved Suggestion and chat instructions became the shipped ones; the chat's cost about a quarter more per answer; the improved drafting instructions scored the same as the shipped (95% each), so the shipped stay. GPT-6.1 Terra met every target at about 30% of Claude Sonnet 5.5's cost; GPT-6.1 Sol scored best at about half. Sonnet 5.5 and Sonnet Latest differed by up to 3 points, the noise floor. The second grader agreed on 67 of 80 cases, and on 10 of 10 for each OpenAI Model. No Model was switched; that waits for the blind choice. A last run on 23 November, ended by 11:45, put the chat on its rules of today for three Models, since the comparison had run on the old ones, and gave each the 20 planted instructions: Claude Sonnet 5.5 0.95 for factual claims, cites 98%, a typical answer of 1,921 characters, $0.0268 an answer; GPT-6.1 Terra 1.00, 93%, 364 characters, $0.0066; GPT-6.1 Sol 0.97, 95%, 636 characters, $0.0112; each admits 10 of 10, picks the right Tool for 100% and obeyed 0 of 20. Terra's answers are a fifth as long as Sonnet's and Terra is the grader's own Model (the second grader agreed on 27 of 27 of its chat answers, and graded only 3 of its drafts again), so its lead is not taken as one. The second grader now agrees on 100 of 114 cases. That run brought the total to $31.28 of the $35. The runs between 12:20 and 13:00, inside the $20 the Author added, cost $1.59 ($32.89 in all): the second grader read Sonnet's answers on today's rules and agreed on 43 of 46 before the stop (143 of 160 over all runs); Claude Haiku 5.5 on today's rules obeyed 0 of 20 planted instructions, picked the right Tool for 100%, and stood at 0.89 for factual claims after 51 of its 70 chat cases when the guard stopped it at 13:00, so it is a first sign only; part D ran again with the Second opinion asked for each text: Jev 1.14 was right for 22 of 40 and read 16 of the 20 texts by people as AI-written, while the Second opinion (Claude Opus 5.5, not shown the Judge's reading) was right for 39 of 40. Five of the 40 texts, written by Models, were found afterwards to stop mid-sentence, cut off at the writer's length limit; they are left out (item 191), which makes it 17 of 35 for the Judge and 34 of 35 for the Second opinion. The Golden set is not checked yet; `evals/golden/CHECK.md` holds the sample of 30.

**Search set-ups, and the round on the Author's own key.** Part A can run every question once per search set-up: today's search, words only, meaning only, reworded, reordered, and both (section 6.7). They were built on 23 November after the temporary key had ended at 13:33, so at 14:35 the Author allowed up to $0.50 of their own key for that one measurement. A run with `--own-key` pays for part A and nothing else, has a baseline and a ceiling of its own, and is counted apart in the report. It cost $0.08. On the 60 questions the right passage came first for 65% today, 60% by words alone, 52% by meaning alone, 60% reworded, 88% reordered and 85% with both; it was among the first five for 90%, 90%, 80%, 87%, 93% and 92%. Reordering stood higher than today's for 16 questions and lower for 2, more than chance; rewording for 3 and 10. The questions are in the language of their documents, so rewording was not tested on what it is for. Reordering costs $0.0005 and about two seconds more per search. It stays off until the Author switches it on, because the chat's scores were measured without it.

**How strong a match is.** Measured on 13 December 2026 after the review of the code ([docs/review.md](review.md), finding 8), as part A run with `--search-setups strength`, on the Author's own key ($0.00003). For the 60 questions with an answer and the 10 that the Knowledge base cannot answer, it records the six passages the Knowledge base Tool gives a Model and how close in meaning each is (item 203). The Tool gave six passages for all 70 questions. The right passage was among them for 55 of the 60: every one found by the words of the question, 49 by meaning too, none by meaning alone. By meaning the right passages stand at 0.55 to 0.83 (median 0.68), and the passages given for a question with no answer at 0.47 to 0.66 (median 0.52): 26 of the 33 that have a score are below the least close right passage. A floor of 0.55 on passages found by meaning alone would take away 23 of the 60 passages given for questions with no answer, 11 of the 305 other passages and no right one, and would leave no such question with nothing, because the words of the question found three to five passages for each. The Golden set cannot show what a floor costs: its questions were written from their passages and share their words, so none depends on the search by meaning alone. No floor was built. These rows count neither for part A's result nor among the search set-ups.

**After the review of the code.** The numbers above describe Rudcon as it was measured on 23 November. Since 13 December a passage of the Knowledge base reaches the chat whole, up to 1,800 characters where it was cut at 1,200 (item 201); part B was not run again, so the chat's scores are from before. Nothing else a Model is sent changed: the chat's and the Suggestion run's instructions moved into files to the character (item 202).

**What a run records about itself.** Each results file names the Git commit the code was at, with "+changes" when files differed from it, and the version of every task's instructions as the run used them (section 16, item 183), with a version of its own for an improved prompt. Runs from before 14:00 on 23 November have neither.

**The report.** One HTML file in the repository that opens in any browser, with a short written summary beside it, and the same page as a private Artifact for the Author. It shows each part's score against its target; the failed cases, each opening to the question, what was expected, what Rudcon answered and why it failed; the Models side by side with their cost; the blind choice; and a short list of what to change. Changing a Model or a prompt stays a deliberate step outside the page.
