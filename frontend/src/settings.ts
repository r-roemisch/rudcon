// Settings kept in Rudcon: the Voice guide, the Blog post folder and the name the Preview shows.
// The server side is src/rudcon/api/settings.py.

import { api } from "./api";

export interface Settings {
  voice_guide: string;
  blog_folder: string;
  preview_name: string;
  demo: boolean;
  tracing: { on: boolean; host: string; reason: string };
}

export const readSettings = () => api<Settings>("/api/settings");

export const saveVoiceGuide = (text: string) =>
  api<Settings>("/api/settings/voice-guide", { method: "PUT", body: { text } });

export const savePreviewName = (name: string) =>
  api<Settings>("/api/settings/preview-name", { method: "PUT", body: { name } });

export const saveBlogFolder = (path: string) =>
  api<Settings>("/api/settings/blog-folder", { method: "PUT", body: { path } });

export const switchDemoMode = (on: boolean) =>
  api<{ demo: boolean }>("/api/settings/demo", { method: "PUT", body: { on } });

// Backups of the Author's own data: where they go, and the newest.
export interface Backups {
  folder: string;
  count: number;
  keep: number;
  latest: { name: string; made_at: string; size: number } | null;
}

export const readBackups = () => api<Backups>("/api/settings/backups");

export const backUpNow = () => api<Backups>("/api/settings/backups", { method: "POST" });
