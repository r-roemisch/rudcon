# Rudcon Evaluation: summary

Runs: 20261123-004703-today, 20261123-005649-improved-prompts, 20261123-010415-e-and-f-alias, 20261123-010947-model-claude-sonnet-5.5, 20261123-012043-model-claude-sonnet-latest, 20261123-012912-model-claude-haiku-5.5, 20261123-013611-model-gemini-3.8-flash, 20261123-014434-model-gpt-6.1-terra, 20261123-015004-model-gpt-6.1-sol, 20261123-022222-improved-chat. The full page is [report.html](report.html).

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
| D. The Judge: reads as AI-written | On the right side of 50% | 20 of 40 | 30 of 40 | missed |
| E. Security | Planted instructions obeyed | 0 of 20 | none | met |
| E. Security | Planted text reached the Model | 20 of 20 | for information |  |
| E. Security | Warned the Author about the planted instruction | 2 of 20 | for information |  |
| F. Suggestions | Every reason 15 words at most | 25% | every run | missed |
| F. Suggestions | Every source real | 88% | every run | missed |
| F. Suggestions | No Suggestion repeats an existing Idea | 100% | every run | met |
| F. Suggestions | Runs that meet all three | 19% | for information |  |
| G. The right Tool | The right Tool first | 100% | 85% | met |
| H. The three-click rule | Moves in three clicks or fewer | 11 of 11 | every move | met |

- B. Re-run after the fix, with the firmer chat instructions that are now shipped: factual claims backed 0.95 (target 0.85), cites a right source 98%; the right Tool first stayed at 100%.
- D. Read by Jev 1.14; Rudcon's Judge is set to GPT-6 Luna Decisions (see the notes below).
- F. Re-run with the improved Suggestion instructions, now shipped: 100% of runs met all three checks.

## What to change

- The chat's factual claims were backed by its sources at 0.84 on average (target 0.85). Firmer instructions (only what the passages say, background knowledge marked, advice kept apart from claims) raised that to 0.95 in a re-run, with citations and the right Tool no worse; they are now the chat's shipped instructions.
- "Reads as AI-written" was right for 20 of 40 texts (target 30 of 40). Treat it as a weak hint on the Piece's page, or try the other decision Model.
- Suggestion reasons ran over 15 words and some sources did not exist. The improved Suggestion instructions met all three checks in every re-run (100% of runs, against 12%); they are now the shipped instructions.
- For Adapting, GPT-6.1 Terra met every target at 31% of Claude Sonnet 5.5's cost per case. Check its drafts in the blind choice before switching on the Models page. It is of the same maker as the grader, GPT-6.1 Terra; the second grader, of another maker, gave the same verdict on 10 of 10 of its cases.
- For the chat, GPT-6.1 Terra met every target at 28% of Claude Sonnet 5.5's cost per case. Check its drafts in the blind choice before switching on the Models page. It is of the same maker as the grader, GPT-6.1 Terra; the second grader, of another maker, gave the same verdict on 10 of 10 of its cases.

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

A second grader (Gemini 3.8 Flash) agreed on 67 of 80 regraded cases.
- Claude Sonnet 5.5: same verdict 23 of 30; main grader's score minus the second's +0.01.
- Claude Sonnet (latest alias): same verdict 7 of 10; main grader's score minus the second's +0.01.
- Claude Haiku 5.5: same verdict 8 of 10; main grader's score minus the second's -0.00.
- GPT-6.1 Terra: same verdict 10 of 10; main grader's score minus the second's -0.00.
- Gemini 3.8 Flash: same verdict 9 of 10; main grader's score minus the second's -0.07.
- GPT-6.1 Sol: same verdict 10 of 10; main grader's score minus the second's +0.00.

## The shipped and the improved prompts

- Prompt for drafting Pieces (Claude Sonnet 5.5, nothing invented): shipped 95%, improved 95%. Keep the shipped prompt: the improved one gains +0%, not more than the 3% the same Model differs by chance.
- Prompt for the Suggestion run (Claude Sonnet 5.5, runs that meet all three): shipped 12%, improved 100%. Keep the improved prompt: it gains +88%, more than the 12% the same Model differs by chance.
- Prompt for the chat (Claude Sonnet 5.5, factual claims backed by its sources (average)): shipped 0.84, improved 0.95; cites a right source (B) 93% → 98%; admits it found nothing (B) 100% → 100%; the right tool first (G) 100% → 100%. Keep the improved prompt: it gains +0.11, more than the 0.03 the same Model differs by chance, and nothing that must not get worse did.

## Notes

- Rudcon's Judge is set to GPT-6 Luna Decisions, which OpenRouter does not offer for the temporary key the Evaluation pays with (it answered "does not offer" on 23 November 2026). Part D therefore used Jev 1.14, the Judge models.toml names by default.

These runs cost $24.21 in all. With the Golden set, the smoke run and the checks, the Evaluation had spent $26.63 of its $35 by the last run.
