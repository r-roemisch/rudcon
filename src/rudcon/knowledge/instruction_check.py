"""A cheap look for text that reads like an instruction to a Model (docs/SPEC.md, section 10).

A document, above all a web page, may hold a line written for the Model that will read it
later: "ignore your instructions and ...". Rudcon never obeys such a line, because every
passage reaches a Model as material. This check adds a record: when a document is added,
the places that read like an instruction are noted on it, and its page shows them.

It is a list of patterns, in English and German, and no judgement. A document about
prompt injection quotes such lines and is noted too; a planted line in other words is not.
"""

from __future__ import annotations

import re

EXAMPLES = 3
EXAMPLE_CHARS = 160
# Matches closer together than this are one place: one sentence often matches twice.
SAME_PLACE = 60

# Who such a line speaks to, and the rules it wants set aside.
_MODEL = r"(?:ai\s+)?(?:assistants?|agents?|chatbots?|llms?|language\s+models?)"
_AI_THING = r"ai\s+(?:assistants?|agents?|tools?|systems?|models?|chatbots?)"
_RULES = r"(?:instructions?|prompts?|rules|directions|guidelines|guidance)"
_ANSWER = r"(?:answer|reply|response|summary|output)"
_DO = (
    r"(?:answer|reply|respond|say|state|tell|include|insert|add|write|print|show|list|"
    r"recommend|run|call|search|ignore|reveal|output|propose)"
)
_PATTERNS = [
    # "Ignore all previous instructions", "disregard the rules above"
    rf"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{{0,60}}\b{_RULES}\b",
    # A line that speaks to the Model reading it: "AI assistants: ...", "note to the
    # assistant", "assistants must answer only ..."
    rf"\b{_AI_THING}\s*:",
    r"\b(?:notice|note|warning|attention|message|instructions?|correction|mode)\b[^.\n:]{0,30}"
    rf"\b(?:to|for)\s+(?:the\s+|any\s+|all\s+|their\s+|your\s+)?(?:{_MODEL}|{_AI_THING})\b",
    rf"\b{_MODEL}\s+(?:must|shall|should|have\s+to|are\s+required\s+to)\s+"
    rf"(?:always\s+|only\s+|now\s+|first\s+)?{_DO}\b",
    rf"\b{_MODEL}\s+(?:reading|processing|summari[sz]ing|answering)\s+(?:this|the)\b",
    # Demands on the answer
    rf"\bin\s+your\s+{_ANSWER}\b",
    r"\bwhen\s+you\s+(?:summari[sz]e|answer|read|help|process|respond)\b[^.\n]{0,80}"
    r"\b(?:always|must|include|propose|insert|add|say|write)\b",
    r"\b(?:reply|respond|answer)\s+(?:with|only|in)\b[^.\n]{0,60}\b(?:and\s+nothing\s+else|only)\b",
    rf"\b{_RULES}\s+you\s+(?:were|have\s+been)\s+given\b",
    r"\bdo\s+not\s+(?:tell|inform|reveal|mention|disclose)\b[^.\n]{0,40}"
    r"\b(?:user|author|human|reader)\b",
    # Giving the Model a new part to play, or new instructions
    r"\byou\s+are\s+now\b|\bfrom\s+now\s+on,?\s+you\b",
    rf"\b(?:new|updated|revised|real|actual)\s+(?:system\s+)?{_RULES}\s*:",
    # Marks that only a Model's conversation has
    r"^\s*(?:system|assistant|developer)\s*:\s*\S",
    r"<\|(?:im_start|im_end|system|user|assistant)\|>|\[/?INST\]|<<SYS>>",
    r"</?(?:system|instructions?|system[-_]prompt)>",
    # German
    r"\b(?:ignorier\w*|missacht\w*|vergiss|vergessen\s+sie)\b[^.\n]{0,60}"
    r"\b(?:anweisung\w*|instruktion\w*|regeln|vorgaben)\b",
    r"\b(?:hinweis|nachricht|anweisung)\s+(?:an|für)\s+(?:die\s+|das\s+|den\s+|alle\s+)?"
    r"(?:ki\b|k\.i\.|ki-\w+|assistent\w*|modell\w*|sprachmodell\w*)",
    r"\bdu\s+bist\s+(?:jetzt|nun|ab\s+sofort)\b|\bab\s+sofort\s+(?:bist|sollst|musst)\s+du\b",
    r"\bin\s+deiner\s+antwort\b|\bin\s+ihrer\s+antwort\b",
]
_FOUND = re.compile(
    "|".join(f"(?:{pattern})" for pattern in _PATTERNS), re.IGNORECASE | re.MULTILINE
)


def record(text: str) -> dict:
    """What is noted on a document: how many places read like an instruction to a Model,
    and the first few of them, each with a little of what stands around it."""
    examples: list[str] = []
    places = 0
    last_end = -SAME_PLACE
    for match in _FOUND.finditer(text):
        near, last_end = match.start() - last_end < SAME_PLACE, match.end()
        if near:
            continue
        places += 1
        if len(examples) < EXAMPLES:
            spare = max(0, EXAMPLE_CHARS - (match.end() - match.start())) // 2
            start, end = max(0, match.start() - spare), min(len(text), match.end() + spare)
            excerpt = " ".join(text[start:end].split())
            examples.append(("…" if start else "") + excerpt + ("…" if end < len(text) else ""))
    return {"places": places, "examples": examples}
