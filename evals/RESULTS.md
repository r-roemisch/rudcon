# The Evaluation's first results

What the Evaluation is, and what its first runs found, in full. The [README](../README.md) has the short version, and [README.md](README.md) in this folder says how to run it.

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

Answers that need judgement are graded with [Ragas](https://docs.ragas.io), with GPT-6.1 Terra as the grader; the rest is checked by code. Every run works on a copy of the database, never the real data, and a budget guard stops it before it costs more than its limit. [README.md](README.md) has the exact commands: make the Golden set, run the parts, then write the report.

The report: [report.html](report.html), and in short, [REPORT.md](REPORT.md).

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
- **Search set-ups:** built after the review of the Author's previous project, and measured on the 60 search questions, each searched six ways:

  | Set-up | Right passage first | Among the first five | $ per search | Seconds per search |
  |---|---|---|---|---|
  | Today: words and meaning | 65% | 90% | $0.0000 | 0.9 |
  | Words only | 60% | 90% | $0.0000 | 0.0 |
  | Meaning only | 52% | 80% | $0.0000 | 0.8 |
  | Reworded: also searched in plain search words and in the other language | 60% | 87% | $0.0001 | 2.3 |
  | Reordered: Claude Haiku 5.5 puts the first twelve passages in order | 88% | 93% | $0.0005 | 2.9 |
  | Reworded and reordered | 85% | 92% | $0.0006 | 5.0 |

  Reordering moved the right passage higher for 16 questions and lower for 2, more than chance alone. It is built and off: `RUDCON_SEARCH_REORDER=true` in `.env` switches it on. It is not on by default, because the chat's scores above were measured without it. Rewording did not beat today's search (higher for 3 questions, lower for 10); the Golden set's questions are in the language of their documents, so what rewording is for, a question in another language, is not measured yet. This ran after the temporary key had ended: the Author allowed up to $0.50 of their own key for this one measurement, and it cost $0.08.
- **Not yet done:** nobody has checked the Golden set's cases yet. A sample of 30 is in [golden/CHECK.md](golden/CHECK.md). Search has not been measured with questions in another language than the documents, nor the chat with reordering switched on.
