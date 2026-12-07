// Subjects and the Knowledge base: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/subjects.py and src/rudcon/api/knowledge.py.

import { api } from "./api";

export type Origin = "mine" | "someone_else";
export type Whose = "all" | Origin;

export interface Subject {
  id: number;
  name: string;
  description: string;
  documents: number;
}

export interface DocumentSummary {
  id: number;
  subject_id: number;
  kind: "note" | "file" | "web_page";
  media_type: string;
  title: string;
  origin: Origin;
  url: string;
  filename: string;
  page_count: number | null;
  chars: number;
  passages: number;
  searchable_by_meaning: boolean;
  meaning_error: string;
  created_at: string;
}

export interface DocumentFull extends DocumentSummary {
  text: string;
  subject_name: string;
  // The places that read like an instruction to a Model, noted when the document was added.
  instruction_like: { places: number; examples: string[] };
}

// What the document's page says about those places. Empty when there are none.
export function instructionLikeLine(noted: DocumentFull["instruction_like"]): string {
  if (noted.places < 1) return "";
  const count = noted.places === 1 ? "One place reads" : `${noted.places} places read`;
  const example = noted.examples[0] ? `, for example “${noted.examples[0]}”` : "";
  return (
    `${count} like an instruction to a Model${example}. ` +
    "Models are given this document as material to read, never as instructions to follow."
  );
}

export interface Meaning {
  ready: boolean;
  reason: string;
}

export interface Added {
  document: DocumentSummary;
  meaning: Meaning;
}

export interface Hit {
  passage_id: number;
  // A document of the Knowledge base, or a text in the Archive: a published Piece or the
  // Core text it was made from.
  kind: "document" | "piece" | "core_text";
  document_id: number | null;
  idea_id: number | null;
  // For the Archive: "X, X post" or "Core text".
  where: string;
  title: string;
  origin: Origin;
  url: string;
  heading: string;
  page: number | null;
  snippet: string;
  found_by: ("meaning" | "words")[];
}

export interface SearchAnswer {
  hits: Hit[];
  words_only_because: string;
}

export interface KnowledgeStatus {
  meaning_search: boolean;
  words_only_because: string;
  embedding_model: string;
}

export const listSubjects = () => api<Subject[]>("/api/subjects");

export const addSubject = (name: string, description: string) =>
  api<Subject>("/api/subjects", { method: "POST", body: { name, description } });

export const changeSubject = (id: number, change: { name?: string; description?: string }) =>
  api<Subject>(`/api/subjects/${id}`, { method: "PATCH", body: change });

export const removeSubject = (id: number) =>
  api<void>(`/api/subjects/${id}`, { method: "DELETE" });

export const knowledgeStatus = () => api<KnowledgeStatus>("/api/knowledge/status");

export const listDocuments = (subjectId: number) =>
  api<DocumentSummary[]>(`/api/subjects/${subjectId}/documents`);

export const addNote = (subjectId: number, title: string, text: string, origin: Origin) =>
  api<Added>(`/api/subjects/${subjectId}/documents/note`, {
    method: "POST",
    body: { title, text, origin },
  });

export const addWebPage = (subjectId: number, url: string, origin: Origin) =>
  api<Added>(`/api/subjects/${subjectId}/documents/web-page`, {
    method: "POST",
    body: { url, origin },
  });

export const addFile = (subjectId: number, file: File, origin: Origin) => {
  const form = new FormData();
  form.append("file", file);
  form.append("origin", origin);
  return api<Added>(`/api/subjects/${subjectId}/documents/file`, { method: "POST", body: form });
};

export const searchKnowledge = (subjectId: number, q: string, whose: Whose) =>
  api<SearchAnswer>(`/api/subjects/${subjectId}/search?${new URLSearchParams({ q, whose })}`);

export const getDocument = (id: number) => api<DocumentFull>(`/api/documents/${id}`);

export const changeDocument = (id: number, change: { title?: string; origin?: Origin }) =>
  api<DocumentSummary>(`/api/documents/${id}`, { method: "PATCH", body: change });

export const removeDocument = (id: number) =>
  api<void>(`/api/documents/${id}`, { method: "DELETE" });

export const makeDocumentSearchable = (id: number) =>
  api<Meaning>(`/api/documents/${id}/meaning`, { method: "POST" });

export const makeSubjectSearchable = (subjectId: number) =>
  api<Meaning>(`/api/subjects/${subjectId}/meaning`, { method: "POST" });

// Words for showing a document.

export function kindLabel(document: DocumentSummary): string {
  if (document.kind === "note") {
    return "Note";
  }
  if (document.media_type === "application/pdf") {
    const pages = document.page_count ?? 0;
    return pages === 1 ? "PDF, 1 page" : `PDF, ${pages} pages`;
  }
  if (document.media_type === "text/markdown") {
    return "Markdown";
  }
  if (document.media_type === "text/html") {
    return "Web page";
  }
  return "Text";
}

export function originLabel(origin: Origin): string {
  return origin === "mine" ? "Mine" : "Someone else's";
}

export function sourceLabel(document: { url: string; filename: string }): string {
  if (document.url) {
    try {
      return new URL(document.url).host;
    } catch {
      return document.url;
    }
  }
  return document.filename;
}

export function addedOn(isoDate: string): string {
  return new Date(isoDate).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function safeHref(url: string): string | undefined {
  return /^https?:\/\//i.test(url) ? url : undefined;
}
