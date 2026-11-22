// The Preview's arithmetic (docs/SPEC.md, section 4.4): the name and picture a Piece is
// shown under, where LinkedIn cuts a post, and how long a Short takes to say. The drawing
// is components/Preview.tsx.

import { addresses, count, type Unit } from "./pieces";

// The name the Preview shows when the Author has not set one in Settings.
export const DEFAULT_NAME = "You";

// The picture: the first letters of the first and last word of the name.
export function initials(name: string): string {
  const words = (name.trim() || DEFAULT_NAME).split(/\s+/);
  const first = words[0]?.[0] ?? "";
  const last = words.length > 1 ? (words[words.length - 1]?.[0] ?? "") : "";
  return (first + last).toUpperCase();
}

// A text cut into plain stretches and web addresses, so the Preview can show addresses as
// links the way X and LinkedIn do. Addresses are found as X finds them (pieces.ts).
export function withLinks(text: string): { text: string; link: boolean }[] {
  const parts: { text: string; link: boolean }[] = [];
  let at = 0;
  for (const [start, end] of addresses(text)) {
    if (start > at) {
      parts.push({ text: text.slice(at, start), link: false });
    }
    parts.push({ text: text.slice(start, end), link: true });
    at = end;
  }
  if (at < text.length) {
    parts.push({ text: text.slice(at), link: false });
  }
  return parts;
}

// LinkedIn shows about the first three lines of a post, or about 210 characters, before
// "…see more". Both are approximate: LinkedIn does not publish them, and its app differs.
export const LINKEDIN_FOLD_LINES = 3;
export const LINKEDIN_FOLD_CHARS = 210;

// What LinkedIn shows before "…see more", and whether there is more. A cut by length falls
// at the last space before the limit, so no word is broken.
export function linkedInFold(text: string): { shown: string; more: boolean } {
  const whole = text.trimEnd();
  let shown = whole.split("\n").slice(0, LINKEDIN_FOLD_LINES).join("\n");
  if (shown.length > LINKEDIN_FOLD_CHARS) {
    const cut = shown.lastIndexOf(" ", LINKEDIN_FOLD_CHARS);
    shown = shown.slice(0, cut > 0 ? cut : LINKEDIN_FOLD_CHARS);
  }
  shown = shown.trimEnd();
  return { shown, more: shown.length < whole.length };
}

// A Short is said at about 150 words a minute; Rudcon's rule for a Short asks for 45 to
// 60 seconds of hook and script together.
export const WORDS_PER_MINUTE = 150;
export const SHORT_SECONDS = { least: 45, most: 60 };

function words(text: string): number {
  return text.split(/\s+/).filter(Boolean).length;
}

export function spokenSeconds(text: string): number {
  return Math.round((words(text) / WORDS_PER_MINUTE) * 60);
}

// 0:03, 1:05.
export function clock(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

// The hook and script as lines to read while filming: the hook first, then one line per
// sentence of the script, each with roughly when it starts.
export function cueLines(hook: string, script: string): { at: string; text: string }[] {
  const lines = [hook.trim(), ...script.split(/(?<=[.!?…])\s+|\n+/).map((line) => line.trim())].filter(Boolean);
  let spoken = 0;
  return lines.map((text) => {
    const at = clock((spoken / WORDS_PER_MINUTE) * 60);
    spoken += words(text);
    return { at, text };
  });
}

// Where a text goes over its limit, so the Preview can mark the part that is too long: the
// index of the first character (or, for words, the first word) past the limit, or null when
// it fits. X counts an address as 23 whatever its length, so for X the place is found by
// counting ever longer beginnings of the text.
export function overFrom(text: string, limit: number | null, unit: Unit): number | null {
  if (limit === null || count(text, unit) <= limit) {
    return null;
  }
  if (unit === "words") {
    const words = [...text.matchAll(/\S+/g)];
    return words[limit]?.index ?? null;
  }
  const chars = [...text];
  let at = 0;
  for (let n = 0; n < chars.length; n += 1) {
    if (unit === "chars" ? n + 1 > limit : count(text.slice(0, at + chars[n]!.length), unit) > limit) {
      return at;
    }
    at += chars[n]!.length;
  }
  return null;
}

// A text cut into stretches, each with the marks that apply from where they start to the
// end of the text: the Preview draws them under the words as they are typed.
export function markedStretches(text: string, marks: { from: number | null; kind: string }[]) {
  const starts = marks.filter((m): m is { from: number; kind: string } => m.from !== null && m.from < text.length);
  const cuts = [...new Set([0, ...starts.map((m) => m.from)])].sort((a, b) => a - b);
  return cuts.map((start, index) => ({
    text: text.slice(start, cuts[index + 1] ?? text.length),
    kinds: starts.filter((m) => m.from <= start).map((m) => m.kind),
  }));
}
