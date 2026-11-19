# The ChatGPT critique

The course asks for a critique of Rudcon by ChatGPT from three sides: usability, security and prompt engineering. This file holds the prompt, ChatGPT's answer, and what was changed because of it.

**Status:** the prompt is ready. Running it is the Author's; the answer and the changes go in the two sections at the end.

## How to run it

1. Open a new ChatGPT conversation.
2. Paste the prompt below.
3. Attach, or paste after it, these files in this order: `README.md`, `docs/SPEC.md`, and the prompts in `src/rudcon/prompts/` (at least `adapt_system.txt`, `council_opinion.txt`, `council_summary.txt`, `second_opinion.txt`, `review_feedback.txt`). Add `src/rudcon/chat/agent.py`, which holds the chat's instructions and its fence for untrusted material. Screenshots of the Content Workshop and a Channel page help the usability part.
4. Copy the whole answer into "The answer" below, then work through it and record what changed.

## The prompt

```
You are reviewing Rudcon, a local web app that helps one person create content: it carries
an Idea through a written "Core text" to Pieces for a blog, X, YouTube and LinkedIn, with
AI help at every stage (a chat, a council of models from different makers, a judge built
on decision models, suggestions, and lessons learned from the author's feedback). The
files below are its README, its specification, and the prompts it sends to the models.

Critique it from three sides, as a demanding reviewer would. For each side, list the five
most important problems first, most serious first, each with where you saw it and a
concrete fix. Then name anything you would keep exactly as it is, and why.

1. Usability. Could a non-technical author find their way from an Idea to a published
   post without the user guide? Where would they get lost, wait without knowing why, or
   lose work? Are the words on the screens plain and consistent? Is anything shown that
   the author does not need?

2. Security. The app listens on 127.0.0.1 only, refuses cross-site requests, fences web
   and document text as material when passing it to models, keeps keys out of the
   browser, database and log, and lets no model publish, delete or change settings. Where
   could text from the web, an uploaded document or a model's own answer still steer
   another model into doing something the author did not ask for? What would an attacker
   with only a malicious web page do? What data leaves the machine, and is the author told?

3. Prompt engineering. Read the prompts. Are the instructions unambiguous, and are the
   JSON shapes the models must answer in robust? Where would a model likely misbehave:
   copy instead of adapt, invent sources, flatter, drift from the author's Voice guide,
   ignore a limit? Is the separation between instructions and material sound? Which
   prompt would you rewrite first, and how?

Be specific. Quote the lines you mean. Do not praise in general terms.
```

## The answer

(ChatGPT's answer goes here, unedited.)

## What was changed because of it

(For each point taken up: what it was, what was changed, and where. For each point left
aside: why.)
