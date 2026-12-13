# Rudcon

Rudcon is one person's command center for content creation. It carries an Idea through a Core text to Pieces adapted for each Channel, and shows how those Channels are doing.

## Language

### People

**Author**:
The one person Rudcon belongs to, who chooses every Idea and approves everything that is published.
_Avoid_: User, creator, owner

### Channels

**Channel**:
A destination where Pieces are published and whose statistics are read. There are four, one of each: Website, X, YouTube and LinkedIn.
_Avoid_: Account, platform, outlet

**Website**:
The Channel for the Author's own site. Its blog section is where Blog posts appear.
_Avoid_: Blog (as the name of the Channel)

**Connection**:
Rudcon's link to a Channel through which that Channel's statistics are read. A Connection is either on or off, and a Channel may have none.
_Avoid_: Activation, integration, account

**Adaptation rules**:
A Channel's own instructions for adapting a Core text to it: its Formats, length limits and style notes.
_Avoid_: Template, prompt, channel settings

**Hand-off**:
Publishing a Piece by hand outside Rudcon, then marking it published and recording its URL.
_Avoid_: Manual post, export

### Content

**Subject**:
A field the Author makes content about. The Author keeps a short list of Subjects.
_Avoid_: Topic, niche

**Idea**:
A captured thought that may become content. An Idea leads to exactly one Core text, and stays open until the Author closes it. One without a Core text can be discarded instead. Until it has a Core text, an open Idea waits on the Ideas screen, then on the Deciding screen once the Author decides on it.
_Avoid_: Topic, note

**Drop**:
To discard an Idea on the Deciding screen as not worth the time. The Author may say why in one line, which becomes Feedback for the Suggestion run. A dropped Idea can be restored.
_Avoid_: Reject, archive

**Suggestion**:
A proposed Idea offered by a Model, with a one-line reason and what it rests on: web sources, passages from the Knowledge base, Pieces from the Archive, or existing Ideas. Sharpen's variants are Suggestions too, resting on the vague Idea they reformulate. It becomes an Idea only when the Author accepts it.
_Avoid_: Proposal, recommendation, trend

**Sharpen**:
To reformulate a vague Idea. A Model offers up to three variants as Suggestions; accepting one rewrites that same Idea and keeps the original note.
_Avoid_: Rewrite, refine, expand

**Core text**:
The polished, Channel-neutral text of an Idea, written by the Author and as long or as short as the Idea deserves. Every Piece is made from a Core text; there is no other route.
_Avoid_: Master, polished content, manuscript, source text

**Adapt**:
To make a Piece from a Core text for one Channel and Format. A Model drafts; the Author edits and approves.
_Avoid_: Repurpose, tailor, convert

**Piece**:
One publishable unit: a Core text adapted for exactly one Channel in exactly one Format. It is a draft until the Author approves it, and published once it has been handed off.
_Avoid_: Content, post (unqualified), item

**Preview**:
How a Piece will look once posted on its Channel, shown in that platform's layout but without its logos.
_Avoid_: Mockup, render

**Archive**:
Where published Pieces stay, grouped by Idea together with their Core text. A Piece enters it when it is marked published.
_Avoid_: History, library

### Formats

**Format**:
The shape a Piece takes on its Channel. One Core text can yield several Pieces of the same Format.
_Avoid_: Template, type

**Blog post**:
The Website's Format: the Core text with a title, a summary and a file header.
_Avoid_: Article

**X post**:
An X Format: a single post.
_Avoid_: Tweet

**X thread**:
An X Format: a sequence of connected posts.

**Short**:
A YouTube Format. In Rudcon it is the hook, script, title and description; the video itself is made elsewhere.

**Livestream**:
A YouTube Format. In Rudcon it is the title, description, run-of-show and scheduled time; the stream itself happens elsewhere.

**LinkedIn post**:
LinkedIn's Format: a single post.

### Statistics

**Audience size**:
How many people a Channel currently has: followers on X, subscribers on YouTube, visitors over the last 28 days on the Website.

**Reach**:
How often a Channel's Pieces were seen over the last 28 days: impressions on X, views on YouTube, pageviews on the Website.

**Demo mode**:
A state in which clearly labelled sample data stands in for the Author's real data, kept apart from it.
_Avoid_: Test mode, fake data

### AI

**Model**:
An AI model Rudcon can call for a task. Two kinds are used: language models, which write, and decision models, which answer fixed questions with probabilities and write nothing.
_Avoid_: Using "model" for a voice, persona or template

**Tool**:
Something a Suggestion run or the chat may draw on: web search, the Archive, Channel statistics, the Ideas and the Knowledge base, which the Model calls when it chooses to. The Author can switch each Tool on or off.
_Avoid_: Plugin, function, capability

**Knowledge base**:
What the Author has collected about one Subject: documents added by hand and web sources the Author chose to keep. Each document is marked as the Author's own or someone else's. The Archive is not part of it.
_Avoid_: Material, library, database

**Passage**:
A stretch of a document in the Knowledge base, or of a published Core text in the Archive, that search finds and a Model cites on its own.
_Avoid_: Chunk, snippet, excerpt

**Feedback**:
What the Author's actions tell Rudcon about a Model's output: thumbs, edits to drafts, redraft notes, accepting or dismissing Suggestions, reasons for dropping Ideas, corrections to Verdicts, and the statistics of published Pieces.
_Avoid_: Rating, signal

**Lesson**:
A short rule a Model proposes from collected Feedback. It applies only after the Author switches it on, and belongs to one place: one Channel's adapting, the Suggestion run, or the chat.
_Avoid_: Learning, memory, preference

**Example**:
A Piece the Author approved before, given to a Model when it adapts a Core text for the same Channel and Format.
_Avoid_: Sample, template

**Judge**:
The assessment of an Idea or a finished Core text against the Criteria the Author ticked, made by a decision model. A Piece is judged on one Criterion only: whether it reads as AI-written.
_Avoid_: Evaluation, review, rating

**Criterion**:
One named question the Judge asks, such as Fit or Timeliness. Most are answered on a ladder of five written levels; a yes-or-no Criterion is answered as a percentage. Criteria come in two sets, one for Ideas and one for finished texts; the Author ticks which apply and may add their own.
_Avoid_: Metric, rule, dimension

**Verdict**:
The Judge's result: for each ticked Criterion a level from 1 to 5 or a percentage, marked sure or unsure, with no overall score. A Verdict advises the Author and never blocks or discards anything.
_Avoid_: Score, rating, grade

**Council**:
A group of up to six language models, chosen by the Author, that discuss a question about a Core text among themselves. Each seat holds one Model and a one-sentence stance, such as the Reader or the Skeptic, and one seat is the chair, who writes the summary.
_Avoid_: Panel, committee, jury

**Second opinion**:
A language model's own level and written reason for one Criterion of a Verdict, given only when the Author asks for it.
_Avoid_: Explanation, escalation

**Voice guide**:
The Author's description of how their writing should sound, given to a Model whenever it drafts.
_Avoid_: Persona, tone, style guide

### Testing Rudcon

**Golden set**:
A fixed list of test cases for Rudcon's AI parts, each with what a good result looks like.
_Avoid_: Test data, benchmark, dataset

**Evaluation**:
One run of Rudcon's AI parts against the Golden set, ending in a report. It measures Rudcon itself, never the Author's content; assessing content is the Judge's work.
_Avoid_: Test run, benchmark; "evaluation" for a Verdict
