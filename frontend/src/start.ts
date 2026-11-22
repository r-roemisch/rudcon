// The start page: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/start.py and src/rudcon/start.py.

import { api } from "./api";
import type { ChannelKey } from "./screens";

export interface Tile {
  channel: ChannelKey;
  name: string;
  kind: "youtube" | "x" | "none";
  on: boolean;
  last_error: string;
  numbers: {
    taken_at: string;
    audience: number | null;
    audience_change: number | null;
    reach: number | null;
    reach_before: number | null;
  } | null;
}

export interface BestPiece {
  id: number;
  idea_id: number;
  idea_title: string;
  channel: ChannelKey;
  channel_name: string;
  format_name: string;
  url: string;
  score: number;
  score_label: string;
}

export interface Counted {
  total: number;
  by_channel: Partial<Record<ChannelKey, number>>;
}

export interface StartPageData {
  tiles: Tile[];
  best: BestPiece[];
  waiting: {
    ideas_to_look_at: number;
    ideas_to_decide: number;
    core_texts_in_work: number;
    to_approve: Counted;
    to_draft: Counted;
    to_hand_off: Counted;
  };
}

export const readStart = () => api<StartPageData>("/api/start");

export const refreshStart = (force = false) =>
  api<StartPageData>(`/api/start/refresh${force ? "?force=true" : ""}`, { method: "POST" });
