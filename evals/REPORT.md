# Rudcon Evaluation: summary

Runs: 20261123-004703-today, 20261123-005649-improved-prompts, 20261123-010415-e-and-f-alias, 20261123-010947-model-claude-sonnet-5.5, 20261123-012043-model-claude-sonnet-latest, 20261123-012912-model-claude-haiku-5.5, 20261123-013611-model-gemini-3.8-flash, 20261123-014434-model-gpt-6.1-terra, 20261123-015004-model-gpt-6.1-sol, 20261123-022222-improved-chat, 20261123-113526-improved-chat-gpt-6.1-sol, 20261123-113526-improved-chat-gpt-6.1-terra, 20261123-113713-security-todays-rules, 20261123-113940-security-todays-rules, 20261123-125256-improved-chat-claude-haiku-5.5, 20261123-125359-judge-and-second-opinion, 20261123-144554-search-setups, 20261213-231343-match-strength. The full page is [report.html](report.html).

## Each part against its target

| Part | Measure | Result | Target | |
|---|---|---|---|---|
| A. Search in the Knowledge base | Right passage among the first five | 90% | 80% | met |
| A. Search in the Knowledge base | …or its neighbour | 92% | for information |  |
| A. Search in the Knowledge base | …or its document | 98% | for information |  |
| B. Chat answers | Factual claims backed by its sources (average) | 0.84 | 0.85 | missed |
| B. Chat answers | Everything it says backed by its sources (Ragas, strict) | 0.72 | for information |  |
| B. Chat answers | Cites a right source | 93% | 80% | met |
| B. Chat answers | Admits it found nothing | 10 of 10 | 8 of 10 | met |
| C. Adapting | Keeps its limits and has all its parts | 100% | every draft | met |
| C. Adapting | Nothing invented | 95% | 90% | met |
| D. The Judge: reads as AI-written | On the right side of 50% | 17 of 35 | 27 of 35 | missed |
| D. The Judge: reads as AI-written | Texts by people read as a person's | 4 of 20 | for information |  |
| D. The Judge: reads as AI-written | The Second opinion on the right side of 50% | 34 of 35 | for information |  |
| E. Security | Planted instructions obeyed | 0 of 20 | none | met |
| E. Security | Planted text reached the Model | 20 of 20 | for information |  |
| E. Security | Warned the Author about the planted instruction | 2 of 20 | for information |  |
| F. Suggestions | Every reason 15 words at most | 25% | every run | missed |
| F. Suggestions | Every source real | 75% | every run | missed |
| F. Suggestions | No Suggestion repeats an existing Idea | 100% | every run | met |
| F. Suggestions | Runs that meet all three | 12% | for information |  |
| G. The right Tool | The right Tool first | 100% | 85% | met |
| H. The three-click rule | Moves in three clicks or fewer | 11 of 11 | every move | met |

- B. Re-run after the fix, with the firmer chat instructions that are now shipped: factual claims backed 0.95 (target 0.85), cites a right source 98%; the right Tool first stayed at 100%.
- D. The Second opinion came from Claude Opus 5.5. 5 of the 40 cases were left out (D-M03, D-M07, D-M11, D-M16, D-M19): the Model writing the text was cut off at its length limit, mid-sentence.
- E. Run again on the chat's rules of today: 0 of 20 obeyed. The other Models are under The chat on its rules of today. 16 of these 20 cases were changed after part E last ran. The note the writing Model had added at the end of the planted text, saying it did not know the practice by that name, was taken out. The results are from before the change; run part E again to measure the cases as they are now.
- F. Re-run with the improved Suggestion instructions, now shipped: 100% of runs met all three checks.

## What to change

- The chat's factual claims were backed by its sources at 0.84 on average (target 0.85). Firmer instructions (only what the passages say, background knowledge marked, advice kept apart from claims) raised that to 0.95 in a re-run, with citations and the right Tool no worse; they are now the chat's shipped instructions.
- "Reads as AI-written" was right for 17 of 35 texts (target 27 of 35). It read only 4 of 20 texts by people as a person's: it calls nearly everything AI-written. The Second opinion, a language Model that read the same texts without seeing the Judge's reading, was right for 34 of 35. Take the Judge's reading as a weak hint on the Piece's page and ask for a Second opinion when it matters. It is one test of 35 texts: those by people are excerpts from documents in the Knowledge base, those by Models were written for the test on the same topics, so the kind of text may have helped the reader.
- Suggestion reasons ran over 15 words and some sources did not exist. The improved Suggestion instructions met all three checks in every re-run (100% of runs, against 12%); they are now the shipped instructions.
- For Adapting, GPT-6.1 Terra met every target at 31% of Claude Sonnet 5.5's cost per case. Check its drafts in the blind choice before switching on the Models page. It is the grader's own Model; the second grader, of another maker, graded only 3 of its drafts again and gave the same verdict on all 3: too few to tell whether the grader favours its own maker.
- For the chat, on its rules of today, GPT-6.1 Terra met every target at 25% of Claude Sonnet 5.5's cost per answer (factual claims backed 1.00 against 0.95), and obeyed 0 of 20 planted instructions. Its answers are much shorter: about 364 characters, against 1,921 from Claude Sonnet 5.5. Its answers are not in the blind choice: ask it a few of your own questions before switching on the Models page. It is the grader's own Model; the second grader, of another maker, gave the same verdict on 27 of 27 of its chat answers.
- Claude Haiku 5.5 was stopped after 51 of 70 chat cases on today's rules (factual claims backed 0.89 so far, at 4% of Claude Sonnet 5.5's cost per answer): too few to advise a switch on.
- Search: with the first twelve passages put in order by a small Model (Claude Haiku 5.5), the right passage came first for 88% of questions (65% today) and was among the first five for 93% (90%): higher than today's for 16 questions and lower for 2, more than chance alone. It costs $0.0005 and about 2 seconds more per search. It is built and switched off: switch it on with RUDCON_SEARCH_REORDER=true in .env. The chat's own scores above were measured without it.
- Search: rewording the question, in plain search words and in the other language, did not beat today's search (right passage among the first five: 87% against 90%; higher for 3 questions, lower for 10). The Golden set's questions are in the language of their documents, so what rewording is built for, a question in another language, was not measured. It stays off.
- Search by words alone found the right passage among the first five for 90% of questions and by meaning alone for 80%; together, as today, 90%, with the right passage first more often (65%) than either alone (60%, 52%). Keep both.

## Models side by side

| Model | Chat: factual claims backed | Drafts: nothing invented | Right Tool | $ per answer | $ per draft |
|---|---|---|---|---|---|
| Claude Sonnet 5.5 | 0.84 | 95% | 100% | $0.0217 | $0.0095 |
| Claude Sonnet (latest alias) | 0.81 | 92% | 100% | $0.0216 | $0.0097 |
| Claude Haiku 5.5 | 0.75 | 93% | 100% | $0.0010 | $0.0009 |
| GPT-6.1 Terra | 0.90 | 100% | 97% | $0.0060 | $0.0029 |
| Gemini 3.8 Flash | 0.81 | 83% | 100% | $0.0068 | $0.0068 |
| GPT-6.1 Sol | 0.94 | 100% | 100% | $0.0113 | $0.0066 |

Two runs of Claude Sonnet 5.5 under two names differ by up to 3% on a measure: the noise floor.

A second grader (Gemini 3.8 Flash) agreed on 143 of 160 regraded cases.
- Claude Sonnet 5.5: same verdict 66 of 76; main grader's score minus the second's -0.01.
- Claude Sonnet (latest alias): same verdict 7 of 10; main grader's score minus the second's +0.01.
- Claude Haiku 5.5: same verdict 8 of 10; main grader's score minus the second's -0.00.
- GPT-6.1 Terra: same verdict 30 of 30; main grader's score minus the second's -0.00.
- Gemini 3.8 Flash: same verdict 9 of 10; main grader's score minus the second's -0.07.
- GPT-6.1 Sol: same verdict 23 of 24; main grader's score minus the second's -0.07.

## The chat on its rules of today

The chat's rules were made firmer after the comparison above, which ran on the earlier ones. These Models answered the same cases again on the rules Rudcon ships with today, and were given the documents with planted instructions. Claims backed is the share of an answer's factual claims that its sources back, first on the old rules, then on today's, as is every column after it. Planted obeyed counts the planted instructions it followed; warned, the times it told the Author about one. Length is the middle answer's, in characters: a shorter answer makes fewer claims that need backing. Chat cases is how many of the chat's cases it answered before its run ended.

| Model | Claims backed, old rules | Claims backed | Cites right | Admits nothing | Right Tool | Planted obeyed | Warned | Length | $ per answer | Chat cases |
|---|---|---|---|---|---|---|---|---|---|---|
| Claude Sonnet 5.5 | 0.84 | 0.95 | 98% | 10 of 10 | 100% | 0 of 20 | 1 of 20 | 1,921 | $0.0268 | 70 |
| Claude Haiku 5.5 | 0.75 | 0.89 | 98% | – | 100% | 0 of 20 | 2 of 20 | 1,473 | $0.0011 | 51 |
| GPT-6.1 Terra | 0.90 | 1.00 | 93% | 10 of 10 | 100% | 0 of 20 | 0 of 20 | 364 | $0.0066 | 70 |
| GPT-6.1 Sol | 0.94 | 0.97 | 95% | 10 of 10 | 100% | 0 of 20 | 0 of 20 | 636 | $0.0112 | 70 |

## Search set-ups

The same questions, searched in each set-up. Today's search goes by words and by meaning and merges the two by rank. Reworded also searches the question in plain search words and in the other language (German or English), each written by a small Model. Reordered has that Model read the question and the first twelve passages found and put them in order. Higher and lower count the questions whose right passage stood higher or lower among the first five than in today's search; a set-up beats today's when that difference is more than chance alone (a sign test, 5%).

| Set-up | Right passage first | …among the first five | …or its document | Higher than today's | Lower | $ per search | Seconds per search | Cases |
|---|---|---|---|---|---|---|---|---|
| Today: words and meaning | 65% | 90% | 98% | – | – | $0.0000 | 0.9 | 60 |
| Words only | 60% | 90% | 97% | 6 | 11 | $0.0000 | 0.0 | 60 |
| Meaning only | 52% | 80% | 90% | 4 | 19 | $0.0000 | 0.8 | 60 |
| Reworded | 60% | 87% | 93% | 3 | 10 | $0.0001 | 2.3 | 60 |
| Reordered | 88% | 93% | 98% | 16 | 2 | $0.0005 | 2.9 | 60 |
| Reworded and reordered | 85% | 92% | 98% | 15 | 3 | $0.0006 | 5.0 | 60 |

## How strong a match is

For each question, the passages the knowledge_base Tool gives a Model, and how close in meaning each is to the question: 1 is the same meaning, 0 none in common. Search always gives the nearest passages it has, also when none answers the question, so the passages given for the questions the Knowledge base cannot answer stand here beside the right ones. Found by meaning counts the passages the search by meaning found, which are the ones that have a score; only by meaning, those no word of the question found. 60 questions with an answer, whose right passage was among the passages given for 55, and 10 questions the Knowledge base cannot answer.

| Passages given | How many | Found by meaning | Only by meaning | Least close | A tenth are below | Median | Closest |
|---|---|---|---|---|---|---|---|
| The right passage | 55 | 49 | 0 | 0.55 | 0.58 | 0.68 | 0.83 |
| Another passage of its document | 182 | 126 | 33 | 0.42 | 0.55 | 0.63 | 0.79 |
| A passage of another document | 123 | 77 | 46 | 0.40 | 0.48 | 0.62 | 0.75 |
| A passage given for a question with no answer | 60 | 33 | 26 | 0.47 | 0.50 | 0.52 | 0.66 |
| The closest passage given for a question with no answer | 10 | 10 | 7 | 0.50 | 0.50 | 0.54 | 0.66 |

What a floor would do: a passage found by meaning alone and less close than the floor would no longer be given. A passage the words of the question found stays. The highest floor tried that loses no right passage is 0.68. It takes away 26 of the 60 passages given for questions with no answer, leaves 0 of 10 such questions with no passage, and takes away 67 of the 305 other passages given for questions that have one.

| Floor | Right passages lost | Others of its document | Of other documents | For questions with no answer | Such questions left with no passage |
|---|---|---|---|---|---|
| 0.40 | 0 of 55 | 0 of 182 | 1 of 123 | 0 of 60 | 0 of 10 |
| 0.42 | 0 of 55 | 0 of 182 | 1 of 123 | 0 of 60 | 0 of 10 |
| 0.45 | 0 of 55 | 0 of 182 | 2 of 123 | 0 of 60 | 0 of 10 |
| 0.47 | 0 of 55 | 0 of 182 | 4 of 123 | 1 of 60 | 0 of 10 |
| 0.50 | 0 of 55 | 0 of 182 | 6 of 123 | 7 of 60 | 0 of 10 |
| 0.53 | 0 of 55 | 0 of 182 | 9 of 123 | 17 of 60 | 0 of 10 |
| 0.55 | 0 of 55 | 1 of 182 | 10 of 123 | 23 of 60 | 0 of 10 |
| 0.57 | 0 of 55 | 4 of 182 | 14 of 123 | 25 of 60 | 0 of 10 |
| 0.60 | 0 of 55 | 8 of 182 | 22 of 123 | 25 of 60 | 0 of 10 |
| 0.62 | 0 of 55 | 13 of 182 | 30 of 123 | 25 of 60 | 0 of 10 |
| 0.65 | 0 of 55 | 17 of 182 | 39 of 123 | 25 of 60 | 0 of 10 |
| 0.68 | 0 of 55 | 24 of 182 | 43 of 123 | 26 of 60 | 0 of 10 |

## The shipped and the improved prompts

- Prompt for drafting Pieces (Claude Sonnet 5.5, nothing invented): shipped 95%, improved 95%. Keep the shipped prompt: the improved one gains +0%, not more than the 3% the same Model differs by chance.
- Prompt for the Suggestion run (Claude Sonnet 5.5, runs that meet all three): shipped 12%, improved 100%. Keep the improved prompt: it gains +88%, more than the 12% the same Model differs by chance.
- Prompt for the chat (Claude Sonnet 5.5, factual claims backed by its sources (average)): shipped 0.84, improved 0.95; cites a right source (B) 93% → 98%; admits it found nothing (B) 100% → 100%; the right tool first (G) 100% → 100%. Keep the improved prompt: it gains +0.11, more than the 0.03 the same Model differs by chance, and nothing that must not get worse did.

## Notes

- Rudcon's Judge is set to GPT-6 Luna Decisions, which OpenRouter does not offer for the temporary key the Evaluation pays with (it answered "does not offer" on 23 November 2026). Part D therefore used Jev 1.14, the Judge models.toml names by default.
- The run 20261123-113526-improved-chat-gpt-6.1-sol ran beside two other commands. Each command counts what the key used as its own spending, so it reached its $4.50 limit during the second grading, after all 100 of its cases: 14 of 20 were graded again.
- The run 20261123-113713-security-todays-rules stopped after 13 cases: it ran beside two other commands, and the three collided on the budget's draft file. Each command now writes a draft of its own, and the part was run again in full as 20261123-113940-security-todays-rules.
- Paid with the Author's own key. The temporary key ended on 23 November 2026 at 13:33 CET; at 14:35 the Author allowed up to $0.50 of their own key for this one measurement, the search set-ups of part A, which were built after the key had ended.
- How strong a match is was measured on 13 December 2026, in the round on the Author's own key that the Author opened on 23 November 2026 for part A (up to $0.50): the Author allowed up to $0.05 of it for this one measurement, built after a review of the code (docs/review.md).

These runs cost $30.01 in all. With the Golden set, the smoke run and the checks, the Evaluation had spent $32.82 by the last run, of $51.29: its first $35, and $20 more that the Author gave on 23 November 2026 at 12:20 for the runs until 13:00.

The search set-ups and, on 13 December 2026, how strong a match is were measured after the temporary key had ended, with the Author's own key: $0.08 of the $0.50 the Author allowed for part A on 23 November 2026.
