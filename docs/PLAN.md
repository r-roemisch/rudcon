# Rudcon implementation plan

Status: agreed by the Author on 19 November 2026. Progress is recorded below the overview.

This plan turns [`SPEC.md`](SPEC.md) into 19 steps. Capitalised terms are defined in [`CONTEXT.md`](../CONTEXT.md). Section references such as "spec 6.7" point into the spec.

## How the plan works

- **One go per step.** Building starts only when the Author names a step and says go. A go covers that step and nothing after it.
- **Every step ends in something usable.** After each step the Author can open Rudcon and do something they could not do before.
- **Stop and report.** After each step, building stops. The report says what was built, what was checked and how, and what could not be checked.
- **Nothing is thrown away.** Every step adds to the real tool. There are no prototypes.
- **Documentation grows with the tool.** Each step writes its own walk-through into the user guide.
- **One commit per finished step.** The project is under version control, so every step can be undone cleanly. Nothing is pushed anywhere.

A step counts as done when:

1. Its automated tests pass, and the earlier ones still do.
2. Rudcon was started and the step's walk-through was carried out against the running app.
3. The Author has looked at the screen. Screens cannot be checked visually from the terminal unless the browser connection works, so the Author's look is part of every step.
4. The user guide and the spec match what was built.

## Overview

| Phase | Step | What the Author gets | Size |
|---|---|---|---|
| A. Foundation and Knowledge base | 1 | Rudcon starts and shows its eight screens, still empty | Small |
| | 2 | The three Subjects, each with a Knowledge base that takes documents and can be searched | Large |
| | 3 | The three Knowledge bases filled with starter documents | Medium |
| B. The pipeline, end to end | 4 | The Models page: which Model does what, and what it costs | Medium |
| | 5 | Ideas can be captured, listed and closed | Small |
| | 6 | A Core text can be written and finished in the Content Workshop | Medium |
| | 7 | Pieces are drafted, fine-tuned, approved and handed off on the Channel pages | Large |
| | 8 | Published Pieces are kept in the Archive | Small |
| C. Statistics and the start page | 9 | YouTube statistics | Medium |
| | 10 | The X Connection, built and switched off | Medium |
| | 11 | The start page, and Demo mode for the review | Medium |
| D. The AI helpers | 12 | The Judge | Large |
| | 13 | The chat beside the Core text | Large |
| | 14 | The Council | Medium |
| | 15 | The Suggestion run and Sharpen | Large |
| E. Learning | 16 | Feedback is collected | Medium |
| | 17 | Examples, Lessons and the Judge's calibration | Large |
| F. Ready for the review | 18 | Tracing, optional | Small |
| | 19 | Documentation, the ChatGPT critique and the final check | Medium |

After phase B the whole route from Idea to Archive works by hand and with adapting. Phases C to E add to a tool that is already usable.

## Progress

| Step | State | Checked |
|---|---|---|
| 1 | Built and committed on 19 November 2026. | 65 backend tests; type check and build of the screens; the start command run with no `.env`; 14 requests against the running app; the menu, colours switch, keyboard focus, server-unreachable notice and unknown address driven in headless Chromium, with no browser errors |
| 2 | Built and committed on 19 November 2026. | 157 backend tests; a real web page, a real 64-page PDF from the web, a Markdown file and a note added in the running app with the real OpenRouter key; real searches by words and by meaning; refusals of a private address and a duplicate; the ledger read back (16 calls, $0.0007); the Knowledge base, a document and Settings driven in headless Chromium at desktop and phone width, light and dark |
| 3 | Done and committed on 19 November 2026. The Author kept all 55 main sources, chose the 2026 OWASP LLM Top 10 as 10 documents, and added two reserves: 66 in all. 65 were added; the Five Eyes agentic AI guidance was refused by its site (HTTP 403) and can be added as a downloaded file. | Every address read by Rudcon's own reader before the Author chose; added through Rudcon's own API from `scripts/starter_sources.txt`; three real searches, one per Subject; search by meaning for all 65 cost $0.0157 for 785,000 tokens |
| 4 | Built and committed on 19 November 2026. | 190 backend tests; the real Model check against OpenRouter for all 20 catalogue Models (13 answer, 7 blocked by a workspace guardrail; 20 calls, $0.0006); both decision Models answer on the alpha decisions endpoint; the Models page driven in headless Chromium at desktop and phone width |
| 5 | Built and committed on 19 November 2026. | 208 backend tests; capturing, editing, filtering by Subject, closing, discarding, restoring and deleting driven in headless Chromium at desktop and phone width, light and dark, with no browser errors |
| 6 | Built and committed on 19 November 2026. | 223 backend tests, including a restart in the middle of writing and a check that every route commits before it answers; in headless Chromium: saving as one types, every save failing with the page closed and the text restored on return, a second window saving first, Finish, sending to three Formats, withdrawing one, and the mark on Pieces older than the Core text, at desktop and phone width, light and dark |
| 7 | Built and committed on 19 November 2026. | 252 backend tests, 29 of them for Pieces with a stand-in Model for every Format; one real Piece per Format drafted by Claude Sonnet 5.5 in the running app, plus two redrafts with notes (8 calls, $0.04); in headless Chromium: sending to all six Formats with drafting in turn, a post pushed over its limit and blocked, a redraft that followed its note, approval, copying, a wrong and a right published address, the Markdown file refused without a folder and written after choosing one in Settings, the Voice guide, rules changed and reset, at desktop and phone width, light and dark, with no browser errors |
| 8 | Built and committed on 19 November 2026. | 268 backend tests, 12 of them for the Archive and 4 for shortening a draft over its limit; one Idea taken through the whole route in the running app with the real Models: captured with a Subject, its Core text written and finished, sent to X and LinkedIn, the X post drafted (285 characters, over the limit, so it could not be approved; a redraft came back at 274), approved, published, then found in the Archive, narrowed by Channel, its address corrected, and found by Knowledge base search by words and by meaning (6 calls, under $0.01); a Piece published in step 7 taken into the search at start-up; driven in headless Chromium at desktop and phone width, light and dark, with no browser errors |
| 9 | Built and committed on 19 November 2026. The real refresh against the Author's channel is still to do: it needs the Author's Google sign-in client (user guide, "Connecting YouTube"). | 288 backend tests, 20 of them for YouTube against a stand-in for Google: the sign-in with PKCE, a forged or cancelled sign-in, the token kept out of the database, log and API, the numbers and their trends, numbers per Piece through the address, the split refused, a failed refresh keeping the last numbers, withdrawn access, disconnecting, the daily refresh, and deleting numbers not re-checked for 30 days; the YouTube page driven in headless Chromium with sample numbers seeded through Rudcon's own store, at desktop and phone width, light and dark |
| 10 | Built and committed on 19 November 2026. No real call to X: the Author has no X credentials in `.env` yet. | 300 backend tests, 12 of them for X against a stand-in: the signing checked against X's own worked example, the switch greyed out without credentials, the test call and the first read, numbers per post through the address, pages of posts, the ledger at X's prices and the monthly estimate, a change in followers, turning off, rejected credentials, and the cap stopping the read; the X page driven in headless Chromium without credentials, with credentials but off, and on with sample numbers |
| 11 | Built and committed on 19 November 2026. | 308 backend tests, 8 of them for the start page and Demo mode: the tiles, what is waiting, the best Pieces, reading only old numbers on opening, the samples shown and the real data untouched after switching back, no real platform read in Demo mode, money spent in Demo mode counted toward the real cap, and the samples built once and anew when they change; the start page and the switch driven in headless Chromium on real scratch data and in Demo mode, at desktop and phone width, light and dark |
| 12 | Built and committed on 19 November 2026. | 323 backend tests, 15 of them for the Judge against a stand-in decision Model; real Verdicts from Jev 1.14 and GPT-6 Luna Decisions on the same Idea (they agreed on Fit and Effort; Luna was surer throughout), a real Second opinion from GPT-6.1 Terra, which led to giving it the Judge's full material instead of titles, a finished Core text and a Piece judged; the Judge on an Idea, a Core text, a draft and the Criteria in Settings driven in headless Chromium |
| 13 | Built and committed on 19 November 2026. | 333 backend tests, 10 of them for the chat against a scripted stand-in: what it reads, a Model per message, a Tool's passages cited and fenced with an attempt to give it instructions inside a document, a Tool switched off, plain words when the shape is wrong, the pause before a web search with the confirmed search run as edited, skipping it, resuming and discarding after a restart, the cap, and the Core text left unchanged; real conversations with Claude Sonnet 5.5 in the running app: a Knowledge base search with cited passages, Tighten selection with Insert replacing the selection, and a real web search confirmed at the pause that found the EchoLeak case with five sources (6 answers $0.09, 3 searches $0.05) |
| 14 | Built and committed on 19 November 2026. | 345 backend tests, 12 of them for the Council against stand-in Models: the seats and their checks, the strong switch skipping blocked Models, the estimate, opinions given alone and at the same time, a failing member retried, the discussion and the chair's summary, a follow-up that knows the earlier round, resuming after a restart, and one seat addressed in the chat; a real session with four makers in the running app (opinions in 11 s, discussion and summary in 14 s, 9 calls for $0.009), which drew on what the chat had found |
| 15 | Built and committed on 19 November 2026. | 353 backend tests, 8 of them for Suggestions and Sharpen against a scripted stand-in: a run with Tools and what each Suggestion rests on, the web search waiting for confirmation, accepting into an Idea with its sources as links, dismissing, the Judge Tool, a run with no usable Suggestions, resuming after a restart, Sharpen rewriting the Idea and keeping the original, and a ticked web search always planned first; real runs with Claude Sonnet 5.5 in the running app: one with the Archive, statistics, Ideas, Knowledge base and Judge (five Suggestions with reasons drawn from the numbers), one with three confirmed web searches (five Suggestions resting on current sources, one page kept in the Knowledge base), and a Sharpen used on a vague Idea (3 runs about 4 cents each, searches about 2 cents each). The first web run showed the Model skipping a ticked web search, which led to rule 91 |
| 16 | Built and committed on 19 November 2026. | 362 backend tests, 9 of them checking that each action leaves the right Feedback behind: a thumb kept, changed and taken back, thumbs on chat answers and Council opinions naming their Model and seat, the counts per Model, the edits kept at approval and none for an untouched draft, a redraft note, decisions on Suggestions, corrections to a Verdict, and the counts since the last review; thumbs given in the running app on a real chat answer, a Council opinion and a draft, and read back on the Models page |
| 17 | Built and committed on 19 November 2026. | 370 backend tests, 8 of them for Lessons, Examples and calibration: a Lesson changes nothing until switched on and stops when switched off, reaching only its place; the review keeps only Lessons resting on three items in a known place, marks what it read, and needs enough Feedback; Examples follow similar approved Pieces, never of the same Idea, the best performer first; corrections propose a line that is accepted or declined, and too few propose nothing; a real review in the running app proposed one Lesson for the Suggestion run from five thumbs with reasons, switched on there |
| 18 | Built and committed on 19 November 2026. Not tried against a Langfuse project: the Author has no Langfuse keys in `.env`. | 374 backend tests, 4 of them for tracing with Langfuse 5.2 writing into memory: off without keys, a chat turn traced as its LangGraph run with its nodes and its Model call as a generation, adapting not traced, and a tracing failure leaving the answer intact |
| 19 | Done and committed on 19 November 2026. The ChatGPT critique came after the fixes below. | The README rewritten; the user guide brought up to the finished tool, with nine walk-throughs checked against the screens; ADR 0003 on Demo mode's database; the course requirements (spec 13) and the to-verify list (spec 15) passed over; 374 backend tests, lint, type check and build |

### After the build: fixing what the review found

A review of the finished tool listed possible improvements, the bugs first; the list itself is not kept in the repository. The bugs were fixed in seven commits, called Fix A1 to A7 (the first group of fixes; not this plan's phase A), each with tests written to fail first. Decisions taken while fixing are spec 16, items 106 to 113.

| Fix | What changed | Checked |
|---|---|---|
| A1 | X's follower change survives later refreshes; a web page wrapped in a form or header is read; the Models page accepts a length of 4000 and a cap with cents | 4 new tests; the two fields in headless Chromium |
| A2 | The chat and Suggestion runs keep the Models page's length limit; a seat whose Model left the catalogue is empty and says why | 4 new tests |
| A3 | A Piece is drafted once at a time and other screens show it; a Council round that breaks waits to be resumed; a failed summary can be asked for again; panels follow work still running after a reload | 4 new tests, each seen failing without the fix; in headless Chromium with real Models: a draft asked for elsewhere shown and arriving on the Channel page by itself, a Council round followed after a reload |
| A4 | Demo mode switches only when no work runs, and lets nothing in while it switches | 3 new tests; refused in the running app while a real draft ran |
| A5 | Verdicts go with what they judged; Feedback on something removed is kept but marked, so a new record with the same number starts clean (migration 0013) | 2 new tests, seen failing without the fix |
| A6 | Insert never replaces text; the selected passage goes with a chat message only when ticked; the chat no longer moves the page below the wide layout | in headless Chromium |
| A7 | A failed reload keeps the screen; the start page can be tried again; forms with unsaved text ask before they are left; five removals ask first | in headless Chromium: 16 checks, no browser errors |

All 391 backend tests, lint, type check and build pass after A7. The browser checks with real Models cost $0.014.

Then two fixes made the work last:

| Fix | What changed | Checked |
|---|---|---|
| B1 | The leftovers of the step-by-step build are gone: the "Not built yet" placeholder, the plan steps on screens and Model tasks, and code nothing used. The Archive's note, which only the placeholder showed, now stands on each Website and LinkedIn Piece without numbers. | all tests; the note in the browser tests below |
| B2 | Tests that catch regressions. The browser checks from fixes A1 to A7 are now 15 tests in `tests/browser`, run against stand-in Models and Demo mode's samples, so they cost nothing. The server and the screens count a Piece's length from one set of cases, `tests/length_cases.json`. The Council test that could not fail now can, and the restart tests stop real runs partway, so resuming starts from what was saved. `scripts/check.sh` runs every check, and Git runs it before each commit. | each new test seen failing: the browser tests with a fix undone, the length cases on the old screen code, the restart tests with resuming from scratch |

The shared length cases found the screens counting differently from the server in three places, now fixed: a few rare spaces (U+0085, U+001C to U+001F, U+FEFF), thousands written as "3.001" in a browser set to German, and a thread holding something other than text, which stopped the screen's check. Both sides now say "This X thread needs at least 2 posts." instead of "A X thread". The tests now run in parallel: the server's 438 in about 20 seconds instead of 100, and every check together in about 45.

Then three fixes for safety and upkeep, with backups before real use, and two faults found since:

| Fix | What changed | Checked |
|---|---|---|
| C1 | Every prompt fences what a Model must not obey: drafting now fences the Idea's title, the Core text, the Examples and an earlier draft; the chat its earlier answers; a second opinion what the Judge read. The YouTube sign-in's return address changes nothing unless this Rudcon started that sign-in. | new and changed tests in five test files, each seen failing on the old code |
| C2 | A Model call that timed out is not sent again blindly, and every attempt is in the spending ledger. Saved runs are forgotten once finished. A long document no longer holds up the rest of Rudcon. Daily backups, with Back up now and a restore command. | 17 new tests; the call, saved-run and long-document tests seen failing on the old code |
| C3 | Lists and headings in Model answers show as such. X's addresses without https://, like example.com, count 23 on both sides, as on X. | 7 tests of the screens' text reading; 15 new shared length cases, nine of which the old screens failed |

Decisions taken in these fixes are spec 16, items 114 to 123.

### Before the course review: an audit and the ChatGPT critique

On 19 November 2026, three checks read the documents against the code: the claims in the README and the spec, the user guide against the screens, and the documents against each other, with leftovers. The ChatGPT critique was run the same evening ([critique.md](critique.md)). What both found was worked in, in five commits; decisions taken are spec 16, items 124 to 131.

| Commit | What changed | Checked |
|---|---|---|
| Review prep 1 | The documents claim only what the code does: the Council has no Tools, the Judge is a switch rather than a Tool a Model calls, how a Model calls a Tool is explained, and the spec no longer contradicts itself | the documentation tests |
| Review prep 2 | The chat cites only passages it received; an answer in neither form is asked for again; a redraft keeps the version it replaced, which can be brought back | 6 new tests, each seen failing first; one in the browser |
| Review prep 3 | Every JSON example in the prompts is valid; Council prompts no longer reward invented points; a Second opinion may say there is not enough to judge; adapting names which instruction wins; a failed answer and a web search's label are handled as the critique asked | a test over every prompt, seen failing on seven; 3 changed chat tests; one Judge test |
| Review prep 4 | Write it myself, so the route works with no key; a closed Idea says how to reopen it; Connect again when Google refuses; Demo mode's Connections say they are samples, and its tour Idea has a chat answer; a backup each day while Rudcon runs | 9 new or changed tests, the backup and write-by-hand ones seen failing first; one in the browser |
| Review prep 5 | Leftovers from building and code nothing used are gone; the OpenRouter and X addresses are fixed in the code | all tests |

523 server tests, 81 tests of the screens' own logic and 23 tests in the browser pass. Once, a browser test failed in the commit check and could not be repeated in fourteen runs since; it is noted here in case it comes back.

### After the review preparation: Inspiration, Ideas and Deciding

On 21 November 2026 the Author found the Ideas screen a wall of text with no overview of the Suggestions, and wanted two things from it: inspiration for an Idea, and a place to work on one until convinced it is worth the time or a waste of it. The design was agreed in two rounds of questions and written into the spec (4.2, and items 138 to 149 in section 16) before it was built.

| What changed | Checked |
|---|---|
| Ideas became three screens. **Inspiration**: Suggestions one row each, grouped by run, the newest on top; an older group can be cleared unread. **Ideas**: capture and one line per Idea, with **Decide on this**. **Deciding**: the Ideas on the table and the one opened, with Sharpen, the Judge one line per Criterion, and **Has it been done?**; it ends in Go, Later or Drop | 5 new server tests of the moves between Ideas and Deciding; 5 new tests in the browser: Inspiration, the way from Ideas through Deciding into the Workshop, Later and Drop, *Has it been done?*, and *Close the Idea* on the Core text's page; every screen at desktop and phone width |
| **Has it been done?**: the searches and their cost first, then a web search and two or three sentences from the Suggest Model, kept with the Idea; its pages can join the Idea's links | 7 new server tests against a stand-in web and Model, among them the pages fenced as material and nothing searched before the Author confirms; the new prompt is in the test of every prompt's JSON |
| Suggestion runs no longer judge; their reasons are asked for in at most 15 words; a reason for dropping an Idea is Feedback for the Suggestion run's Lessons | changed Suggestion tests, a new Lessons test, and the Demo mode test, which now finds samples on all three screens |

539 server tests, 87 tests of the screens' own logic and 28 tests in the browser pass. Not yet checked against the real services: *Has it been done?* with a real web search, and a real Suggestion run keeping its reasons to 15 words.

### After the design round of 22 November: three clicks, calmer screens, the Evaluation

On 22 November 2026 the Author asked for three things: to move on in the pipeline in three clicks at most, the Preview as the main part of the Piece's page, and a Golden set with Evaluations inside $35. The design was agreed in three rounds of questions and written into the spec (2, 4.9, 16 items 150 to 153, and 17). The Author gave the go on 22 November, choosing GPT-6.1 Sol and Claude Sonnet Latest for the two Models that were not available; steps 1 to 8 were built on 22 and 23 November.

The last push of significant changes is on 23 November 2026 at 17:00; after it, only fixes and Evaluations. The temporary OpenRouter key ends on 23 November at 13:33, so every Evaluation run that uses it is planned to end by 13:00. The runs of steps 2 and 3 ended by 02:00 on 23 November and cost $22.74; the re-run of step 8 brought the total to $26.63, and a last run before the key ended, of the chat on its rules of today for three Models, to $31.28. At 12:20 on 23 November the Author raised the ceiling by $20 for the runs until 13:00, where the guard now stops them; those runs cost $1.59, $32.89 in all.

| Step | What | Checked by |
|---|---|---|
| 1 | The Knowledge base threefold: the 158 approved sources added, each as someone else's text | The count per Subject, and what each site refused |
| 2 | The Golden set, the Evaluation's runner, a first Evaluation of parts A to G, the report page. The Author checks a sample of the Golden set for about 45 minutes | The report itself; the runner's own tests against stand-in Models |
| 3 | The comparison of six Models, the two improved prompts and the blind choice, run beside the steps below | The report |
| 4 | The way on: a button into the next stage, the Formats ticked as last time, *Next Piece*; browser tests that count the clicks of each move (part H) | Those browser tests |
| 5 | The writing desk: the Core text's page with its step strip, tabs and one Channels list | Browser tests; pictures of before and after on the canvas |
| 6 | The Piece's page with the Preview first, and changes 1 to 4 of spec 4.9 | Browser tests; the canvas |
| 7 | The other screens, one commit each: Deciding, Inspiration, Ideas, the Start page, the Channel lists | The canvas after each |
| 8 | Changes 5 to 8 of spec 4.9; a second Evaluation of the parts that failed; the user guide, README and workflow chart brought up to date | Every test, and the report |

Where each step stands on 23 November:

- Steps 1 to 7 are done as planned: 221 documents and 12,499 passages, the Golden set of 178 cases, the first Evaluation and the comparison, and the screens, each checked by its browser tests and shown before and after on the canvas.
- Step 8: changes 5 to 8 are done; the user guide, README and workflow chart are up to date. The second Evaluation ran part E again after a fix to its scoring (0 of 20 obeyed), F with the improved Suggestion instructions (8 of 8 runs) and B with improved chat instructions (0.95 instead of 0.84, G still 100%); both improved versions were kept. D cannot be run on the Author's Judge with the temporary key.
- After step 8, on 23 November by 11:45: the comparison of Models had run on the chat's old rules, so parts B, G and E ran again on the rules of today for Claude Sonnet 5.5, GPT-6.1 Terra and GPT-6.1 Sol. All three meet every target and none obeyed any of the 20 planted instructions; Terra costs a quarter of Sonnet per answer, in answers a fifth as long. Part E now asks every Model named for a run, the report has a table of the chat on its rules of today, and two commands run side by side no longer collide on the budget's file.
- Between 12:20 and 13:00 on 23 November: the second grader agreed on 43 of 46 of Sonnet's answers on today's rules; part D can ask the Second opinion beside the Judge (34 of 35 right, the Judge 17 of 35, once the 5 texts by Models found cut off mid-sentence are left out; 39 and 22 of 40 with them); Claude Haiku 5.5 on today's rules was stopped by the guard at 13:00 after 51 of 70 chat cases (0.89 so far).
- What waits for the Author: checking 30 cases of the Golden set and the blind choice of 12 drafts, both on the report page.

Each step is committed on its own with every test passing, so stopping anywhere leaves a working Rudcon. If time runs out, the first to go are changes 5 to 8, then the screens of step 7 from the end of their list.

### After the review of the previous project: five areas, 23 November

On 23 November 2026 the Author brought the areas for improvement named in the review of their previous project and asked whether Rudcon takes each into account. One was covered, three partly, one mostly not. The Author asked for everything missing to be built, the same afternoon, before the last push at 17:00.

| Step | What | Checked by |
|---|---|---|
| 1 | Logging: an id for every request, on its log lines, its Model calls and its answer; a database error logged without its values | Tests that follow one request from its answer to the log and the ledger, and that a failed statement keeps the Author's text out of the log |
| 2 | Text in prompts: the Voice guide, a Format's rules and the Lessons marked under a second random name; a document that reads like an instruction to a Model noted on its page | Tests that a text naming either mark cannot close its block; the check finds all 20 instructions planted for the Evaluation, which it was written with in view, so that is no proof for others; a browser test of the document's page |
| 3 | Prompt versions: a hash of each task's instructions with every Model call, every version of a draft and every Evaluation run, beside the Git commit | Tests that the version changes exactly when the shipped instructions change |
| 4 | Search: the question reworded and translated, the passages reordered by a small Model, both optional; six search set-ups in the Evaluation's part A | Tests on stand-in Models; then the measurement itself, on the Author's own key (below) |
| 5 | The five files of 1,000 lines or more split by moving code only: the Piece's page, `pieces.py`, and the Evaluation's report, Golden set maker and runner | Every test before and after; each old line found again in the new files; the report byte for byte the same; the old and the new runner giving the same results on stand-in Models |

Where each stands:

- All five are done and committed, each with every test passing: 669 server tests, 100 of the screens' own logic, 50 in a browser.
- The search set-ups were measured at 14:46, after the temporary key had ended. The Author allowed up to $0.50 of their own key for it; it cost $0.08. Reordering puts the right passage first for 88% of the 60 questions instead of 65%; rewording did not help, and was not tested on a question in another language, which is what it is for.
- Reordering is built and off. It is one line in `.env`; switching it on is the Author's decision, since the chat's scores were measured without it.
- One screen changed: a document's page shows one more fact, *Reads like instructions*, when the check found such a place.

### What comes next

| Step | What | Who |
|---|---|---|
| Real Connections | A Google sign-in client for YouTube, and X credentials if X's numbers are wanted; then one real refresh each | The Author |
| A first Voice guide | Then one real draft per Channel, to see it followed | The Author |
| The Evaluation's two checks | Check 30 cases of the Golden set and make the blind choice of 12 drafts; then decide whether to switch a Model | The Author |
| Search | Decide whether to switch reordering on (`RUDCON_SEARCH_REORDER=true`); measure search with questions in German, and the chat with reordering on | The Author decides; an Evaluation run measures |
| Two weeks of real use | No new features; whatever gets in the way is fixed | The Author uses, Rudcon is fixed |
| Then features | In the order real use suggests; likely live progress for long jobs, Core text history, a calendar of planned Pieces | |

## What the Author needs to have ready

| Before step | What | Why |
|---|---|---|
| 2 | The OpenRouter key in `.env` | Search by meaning. Without it the step is built and tested, but not proven against the real service. |
| 3 | A few minutes to strike sources from three lists | Nothing enters a Knowledge base without the Author |
| 4 | A look at which Models the OpenRouter account allows | The Council needs a Chinese maker's Model |
| 7 | A first Voice guide, even a few sentences | Adapting uses it |
| 9 | A Google Cloud project with a sign-in client for YouTube | The YouTube Connection. A guided walk-through can be prepared for this. |
| 10 | Optional: an X developer account with credits | Only to turn the X Connection on. The step is built and tested without it. |
| 19 | Fifteen minutes with ChatGPT | The critique |

---

## Phase A. Foundation and Knowledge base

### Step 1. Foundation and the empty shell

- **The Author gets:** Rudcon starts with one command and no keys, and shows the sidebar with its eight entries. Each screen says it is not built yet.
- **Built:**
  - Project setup for the Python backend and the React frontend.
  - The database with migrations from the first table on.
  - The spending ledger and the monthly cap, ready for the first Model call.
  - The error base: every failure reaches the screen in plain words, and errors are logged locally without keys (spec 9).
  - The security base: the app answers only on this machine and refuses requests coming from other websites (spec 10).
  - The visual design of the shell: sidebar, typography, colours, light and dark.
- **Checked by:** tests for the migrations, the cap and the refused requests; starting the app with an empty `.env`.
- **Lifted from the first Rudcon:** the cost ledger.

### Step 2. Subjects and the Knowledge base

- **The Author gets:** the three Subjects (AI implementation for non-technical people, AI security, AI development), each with a Knowledge base. Documents can be added, marked "mine" or "someone else's", searched and removed.
- **Built:**
  - Subjects in Settings: add, rename, remove. A Subject with documents cannot be removed.
  - The Knowledge base screen (spec 4.7, 6.7): add a PDF, a text or Markdown file, a web page by URL, or a typed note.
  - Search by words, working from the first document on and without any key.
  - Search by meaning through an embedding Model, merged with the word search.
  - The rule that a document is never half-added. If only the meaning index fails, the document is kept, marked "not yet searchable by meaning", and can be retried.
  - Safe fetching of web pages, and PDF reading in a separate process, so a damaged file cannot take the app down.
- **Checked by:** tests for every document kind, for refused internal addresses, for the half-added rule and for the cap; then adding real documents in the running app.
- **Proves an open risk:** whether embeddings work through OpenRouter. The first Rudcon was built for them but never ran them against a real Model (spec 15). If they do not work, the fallback is word search only, and the Author decides what to do.
- **Lifted from the first Rudcon:** the combined word-and-meaning search, the PDF reader, the safe page fetcher.

### Step 3. Starter documents

- **The Author gets:** the three Knowledge bases filled, so that the tool is useful from the first Idea.
- **What is collected:** about 15 documents per Subject, in English. Durable and trustworthy sources are preferred: standards bodies, official guides, research papers and respected practitioners, from the last two years where the field moves fast.
- **What each Subject covers:**
  - **AI implementation for non-technical people:** how people without a technical background bring AI into their work and organisation: use cases, tools, rollout, costs, risks.
  - **AI security:** how AI systems are attacked and defended: prompt injection, agent and tool security, data leakage, red teaming, standards.
  - **AI development:** how AI applications are built: Model APIs, agents, retrieval, evaluation, running them in production.
- **Done:**
  1. A web search per Subject.
  2. A list per Subject for the Author: title, source, date, and one line on why it belongs.
  3. The Author strikes what they do not want. Nothing is added before that.
  4. The rest is added through Rudcon's own "add a web page" and "add a file", all marked "someone else's".
  5. A report of what was added and what could not be read, with the reason.
- **Checked by:** a handful of searches per Subject that should find known passages.
- **Note:** this step uses the tool exactly as the Author will later, when they add more documents themselves. Adding more later needs nothing new.
- **Learned in step 2:** pick the page that holds the content itself. The OWASP project's overview page, for example, names none of the ten risks; its search finds nothing on prompt injection. The full document, often a PDF, is the one to add.

---

## Phase B. The pipeline, end to end

### Step 4. The Models page and the Model gateway

- **The Author gets:** the Models page (spec 4.5): one row per task with its Model and settings, this month's tokens and cost, and the monthly cap, which can be changed there.
- **Built:**
  - The catalogue of Models as a file, with prices.
  - The client for language Models through OpenRouter, with the retry and error rules (spec 9).
  - A check of which Models the OpenRouter account allows.
  - Room for a local Model later: the gateway does not assume OpenRouter everywhere.
- **Checked by:** tests against a stand-in Model; one real call per chosen Model.
- **Lifted from the first Rudcon:** the OpenRouter client.

### Step 5. Ideas

- **The Author gets:** the Ideas screen (spec 4.2): capture with one box and Enter, a list, and closing or discarding an Idea.
- **Built:** Ideas with title, note and links. No Model is involved yet; Suggestions, Sharpen and the Judge come in phase D.
- **Checked by:** tests; capturing Ideas in the running app.

### Step 6. Content Workshop: the Core text

- **The Author gets:** an Idea can be taken into the Content Workshop, its Core text written, and Finish pressed (spec 4.3).
- **Built:**
  - The editor, saving as the Author types, so writing is never lost.
  - Finish, and the choice of Channels and Formats to send the Core text to.
  - The view of where each of the Idea's Pieces stands.
- **Checked by:** tests for saving and statuses, including a restart in the middle of writing.

### Step 7. Channel pages: adapting, approving, Hand-off

- **The Author gets:** the four Channel pages (spec 4.4). A Core text sent to a Channel becomes a draft Piece, which the Author fine-tunes, approves, hands off and marks published.
- **Built:**
  - The Voice guide and the Blog post folder in Settings.
  - Adaptation rules per Channel, with sensible defaults for all six Formats.
  - Adapting: a Model drafts each Piece from the Core text, the Adaptation rules and the Voice guide.
  - Editing a draft, and asking for a redraft with a note. The Model's first draft is kept beside the edited one, because Feedback in step 16 compares the two.
  - Length limits checked by plain code.
  - Approval, the optional planned date, and Hand-off: copy the text, record the URL, mark published. A Blog post is written as a Markdown file into the folder.
  - The mark on Pieces that are older than their Core text.
- **Checked by:** tests with a stand-in Model for every Format; one real Piece per Format in the running app.
- **Lifted from the first Rudcon:** the X length counting and the Markdown export.

### Step 8. Archive

- **The Author gets:** the Archive (spec 4.6): published Pieces grouped by Idea with their Core text, filtered by Channel.
- **Built:** the Archive screen, and the Archive's texts added to the search index, so they are found alongside the Knowledge base.
- **Checked by:** tests; one Idea taken through the whole route in the running app.
- **Milestone:** the route from Idea to Archive now works end to end.

---

## Phase C. Statistics and the start page

### Step 9. The YouTube Connection

- **The Author gets:** YouTube's numbers on the YouTube page: subscribers, views, the split into Shorts and Livestreams, and numbers per published Piece (spec 7).
- **Built:** the one-time Google sign-in with read-only access, the refresh, a snapshot at each refresh, and the matching of Pieces to videos through their URL.
- **Checked by:** tests against a stand-in for YouTube; a real refresh against the Author's channel.
- **To verify here:** YouTube's rule on re-checking authorisation every 30 days (spec 15).

### Step 10. The X Connection

- **The Author gets:** the X page with its Connection, switched off. The button is greyed out until the credentials are in `.env`. Pressing it makes one test call and shows the estimated monthly cost (spec 7.2).
- **Built:** the daily read of the Author's own timeline, counted against the monthly cap, and the button to turn it off again.
- **Checked by:** tests against a stand-in for X. A real call only if the Author has credentials and wants one.
- **Lifted from the first Rudcon:** the X client.

### Step 11. The start page and Demo mode

- **The Author gets:** the start page (spec 4.1): a tile per Channel, the best Pieces, and the "waiting for you" strip. Demo mode is a switch in Settings that is off in normal use; switched on for the review, it fills every screen with labelled sample data.
- **Built:** the tiles with their trends, the list, the strip, and the sample data, kept in a separate database so it can never mix with real data.
- **Checked by:** tests; switching Demo mode on and off and confirming the real data is untouched.

---

## Phase D. The AI helpers

### Step 12. The Judge

- **The Author gets:** the Judge on Ideas, on a finished Core text, and "Reads as AI-written" on every Piece draft (spec 6.3).
- **Built:**
  - The Criteria in Settings: both sets, the Author's own Criteria, and the boxes that remember what was ticked.
  - The call to the decision Models (Jev, GPT-6 Luna Decisions), each with its own line between sure and unsure.
  - The Verdict, the Second opinion, and correcting a Verdict.
  - What the Judge is shown, including the three most similar past Core texts.
- **Checked by:** tests against a stand-in; real Verdicts from both decision Models on the same Idea.
- **Proves an open risk:** the decisions endpoint is alpha, and its prices could not be confirmed (spec 15). If it has changed or is gone, the Second opinion's language Model can stand in, and the Author decides.

### Step 13. The chat

- **The Author gets:** a conversation per Idea beside the Core text, with a Model chosen per message, the three shortcut buttons, and Insert (spec 6.4).
- **Built:**
  - The conversation kept between sessions, and resumed or discarded after a restart.
  - The Tools the chat may use: Knowledge base, Archive, Channel statistics, Ideas, and web search with its pause for confirmation.
  - Answers that list the passages they used, with links.
  - Web text and document text passed to the Model as untrusted material.
- **Checked by:** tests against a stand-in, including a text that tries to give the Model instructions; real conversations in the running app.
- **Proves an open risk:** the web search tool is beta (spec 15).
- **Lifted from the first Rudcon:** the saved-state setup for LangGraph.

### Step 14. The Council

- **The Author gets:** the Council in the Content Workshop (spec 6.5): seats set up on the Models page, opinions side by side, "Let them discuss", and the chair's summary with Insert buttons.
- **Built:** the seats with Model, stance and chair; the staged flow; the cost estimate before a session; the switch to strong Models; addressing one seat in the chat.
- **Checked by:** tests, including one member failing while the others answer; a real session with four makers.

### Step 15. The Suggestion run and Sharpen

- **The Author gets:** Suggest and Sharpen on the Ideas screen (spec 4.2, 6.2): Suggestions with their reasons and sources, to accept or dismiss.
- **Built:** the run with its six Tools and their switches, the pause before any web search, the Keep button that adds a web source to a Knowledge base, and Sharpen with up to three variants.
- **Checked by:** tests against a stand-in; real runs with and without web search.

---

## Phase E. Learning

### Step 16. Feedback

- **The Author gets:** thumbs on Suggestions, chat answers, Council opinions and Piece drafts. Everything else is collected without extra work (spec 6.8).
- **Built:** the six kinds of Feedback, stored with what they refer to, and the thumbs per Model and seat on the Models page.
- **Checked by:** tests that each action leaves the right Feedback behind.

### Step 17. Examples, Lessons and calibration

- **The Author gets:** drafts that follow earlier approved Pieces, a Lessons section in Settings, and proposals for the Judge's sure/unsure line.
- **Built:**
  - Examples: when adapting, the most similar approved Pieces for the same Channel and Format, favouring those that performed best.
  - "Review feedback": a Model proposes Lessons, each with the Feedback behind it. A Lesson applies only once switched on.
  - Calibration proposals from the Author's corrections.
- **Checked by:** tests that a Lesson changes nothing until switched on, and that switching it off undoes it.

---

## Phase F. Ready for the review

### Step 18. Tracing (optional)

- **The Author gets:** traces of the chat, the Council and the Suggestion run in Langfuse, when its keys are in `.env`. Off by default.
- **To verify here:** whether Langfuse still attaches to LangGraph as in the first Rudcon (spec 15).

### Step 19. Documentation, the critique and the final check

- **The Author gets:** a README, a complete user guide, and the review material.
- **Done:**
  - The README: what Rudcon is, why it is useful, who it is for, how to start it.
  - The user guide's nine walk-throughs read through once more against the finished tool.
  - The ChatGPT critique: the Author runs a prepared prompt, and the answer and the changes made because of it are recorded.
  - A last pass over the course requirements (spec 13) and the "to verify" list (spec 15).

---

## One change the Author may still make

The Judge (step 12) can be pulled forward to right after Ideas (step 5) if judging Ideas matters more than seeing the whole route work first. The agreed order keeps it in phase D.
