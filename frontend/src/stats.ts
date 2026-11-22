// Statistics and Connections: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/stats.py and src/rudcon/stats/.

import { api } from "./api";

export interface ConnectionState {
  kind: "youtube" | "x" | "none";
  on: boolean;
  account: string;
  connected_at: string | null;
  last_refresh_at: string | null;
  last_success_at: string | null;
  last_error: string;
  // Demo mode: the numbers are samples, and nothing is read from the platform.
  demo: boolean;
  // YouTube: whether the Google sign-in client is in .env, and whether Rudcon holds a sign-in.
  set_up?: boolean;
  signed_in?: boolean;
  // X: whether the credentials are in .env, and what the Connection is expected to cost.
  credentials?: boolean;
  monthly_cost_usd?: number | null;
}

export interface Day {
  day: string;
  reach: number;
}

export interface Numbers {
  taken_at: string;
  audience: number | null;
  audience_change: number | null;
  reach: number | null;
  reach_before: number | null;
  window_end: string | null;
  details: {
    title?: string;
    total_views?: number | null;
    videos?: number | null;
    subscribers_hidden?: boolean;
    split?: { shorts: number; livestreams: number; other: number } | null;
    [key: string]: unknown;
  };
  days: Day[];
}

export interface PieceNumbers {
  views?: number | null;
  likes?: number | null;
  comments?: number | null;
  impressions?: number | null;
  reposts?: number | null;
  replies?: number | null;
  taken_at: string;
}

export interface PublishedRow {
  id: number;
  idea_id: number;
  idea_title: string;
  format_name: string;
  url: string;
  published_at: string | null;
  numbers: PieceNumbers | null;
}

export interface Statistics {
  connection: ConnectionState;
  numbers: Numbers | null;
  pieces: PublishedRow[];
}

export const readStatistics = (channel: string) => api<Statistics>(`/api/statistics/${channel}`);

export const youtubeSignIn = () => api<{ url: string }>("/api/connections/youtube/sign-in", { method: "POST" });

export const refreshConnection = (channel: string) =>
  api<Statistics>(`/api/connections/${channel}/refresh`, { method: "POST" });

export const xOn = () => api<Statistics>("/api/connections/x/on", { method: "POST" });

export const xOff = () => api<Statistics>("/api/connections/x/off", { method: "POST" });

export const disconnectYoutube = () => api<Statistics>("/api/connections/youtube", { method: "DELETE" });

// "1,234 views, 56 likes, 7 comments": the numbers a Piece has, in plain words.
export function numbersLine(numbers: PieceNumbers | null | undefined): string {
  if (!numbers) {
    return "";
  }
  const parts: [number | null | undefined, string, string][] = [
    [numbers.impressions, "impression", "impressions"],
    [numbers.views, "view", "views"],
    [numbers.likes, "like", "likes"],
    [numbers.reposts, "repost", "reposts"],
    [numbers.replies, "reply", "replies"],
    [numbers.comments, "comment", "comments"],
  ];
  return parts
    .filter(([value]) => typeof value === "number")
    .map(([value, one, many]) => `${(value as number).toLocaleString()} ${value === 1 ? one : many}`)
    .join(", ");
}

// "up 18% on the 28 days before", or "" when there is nothing to compare.
export function trend(now: number | null, before: number | null): string {
  if (now === null || before === null) {
    return "";
  }
  if (before === 0) {
    return now === 0 ? "the same as the 28 days before" : "up from none in the 28 days before";
  }
  const change = Math.round(((now - before) / before) * 100);
  if (change === 0) {
    return "the same as the 28 days before";
  }
  return `${change > 0 ? "up" : "down"} ${Math.abs(change)}% on the 28 days before`;
}

// A Channel without a Connection: one line, and the rest behind More.
export const NO_CONNECTION: Partial<Record<string, [string, string]>> = {
  website: [
    "No Connection yet, so no numbers.",
    "The Website gets a Connection once the site is live and has an analytics tool.",
  ],
  linkedin: [
    "No Connection, so no numbers.",
    "LinkedIn gives no statistics to a personal account. Your LinkedIn posts still go through Rudcon and the Archive.",
  ],
};

// How a Channel's Connection stands, in a few words, for its fold on the Channel page.
export function connectionLine(channel: string, connection: ConnectionState): string {
  if (connection.kind === "none") return NO_CONNECTION[channel]?.[0] ?? "No Connection";
  if (connection.demo) return "Demo mode: sample numbers, nothing is read";
  if (connection.on) {
    const problem = connection.last_error ? "; the last refresh failed" : "";
    return `${connection.account ? `Connected as ${connection.account}` : "Connected"}${problem}`;
  }
  if (connection.kind === "x") return connection.credentials ? "Off" : "Off; the credentials are not in .env yet";
  return connection.set_up ? "Not connected" : "Not set up";
}

// A Channel's numbers in a few words, for the Statistics fold.
export function numbersSummary(channel: string, numbers: Numbers | null): string {
  if (!numbers) return "No numbers yet";
  const audience =
    numbers.audience === null
      ? "Subscribers hidden"
      : `${numbers.audience.toLocaleString()} ${channel === "youtube" ? "subscribers" : "followers"}`;
  const reach = numbers.reach === null ? "" : `, ${numbers.reach.toLocaleString()} ${channel === "youtube" ? "views" : "impressions"} in 28 days`;
  return audience + reach;
}
