// Rudcon's screens, in the order of the sidebar. The words are defined in CONTEXT.md.

export type ChannelKey = "website" | "x" | "youtube" | "linkedin";

export interface Screen {
  path: string;
  name: string;
  purpose: string;
  // A stop on the pipeline, drawn on the route in the sidebar.
  stop?: boolean;
  channel?: ChannelKey;
}

export const START: Screen = {
  path: "/",
  name: "Start page",
  purpose: "How your Channels are doing, your best Pieces, and what is waiting for you.",
};

export const INSPIRATION: Screen = {
  path: "/inspiration",
  name: "Inspiration",
  purpose: "Suggestions for new Ideas, from a Model that looks at what you published and collected.",
  stop: true,
};

export const IDEAS: Screen = {
  path: "/ideas",
  name: "Ideas",
  purpose: "Capture an Idea in a line. When one is worth a closer look, decide on it.",
  stop: true,
};

export const DECIDING: Screen = {
  path: "/deciding",
  name: "Deciding",
  purpose: "Weigh an Idea until you know: write it, or drop it.",
  stop: true,
};

export const WORKSHOP: Screen = {
  path: "/workshop",
  name: "Content Workshop",
  purpose: "Write the Core text of an Idea, then send it to your Channels.",
  stop: true,
};

export const CHANNELS: Screen[] = [
  {
    path: "/channels/website",
    name: "Website",
    purpose: "Blog posts made from your Core texts, ready to hand off to your site.",
    channel: "website",
  },
  {
    path: "/channels/x",
    name: "X",
    purpose: "X posts and threads made from your Core texts.",
    channel: "x",
  },
  {
    path: "/channels/youtube",
    name: "YouTube",
    purpose: "Shorts and Livestreams prepared from your Core texts.",
    channel: "youtube",
  },
  {
    path: "/channels/linkedin",
    name: "LinkedIn",
    purpose: "LinkedIn posts made from your Core texts.",
    channel: "linkedin",
  },
];

export const ARCHIVE: Screen = {
  path: "/archive",
  name: "Archive",
  purpose: "Your published Pieces, grouped by Idea, each with its Core text.",
  stop: true,
};

export const MODELS: Screen = {
  path: "/models",
  name: "Models",
  purpose: "Which Model does each task, and what it costs you this month.",
};

export const KNOWLEDGE: Screen = {
  path: "/knowledge",
  name: "Knowledge base",
  purpose: "What you have collected for each Subject, for the Models to search.",
};

export const SETTINGS: Screen = {
  path: "/settings",
  name: "Settings",
  purpose: "Your Subjects, Voice guide, Criteria, Tools, Lessons, Demo mode and tracing.",
};

export const TOOLS: Screen[] = [MODELS, KNOWLEDGE, SETTINGS];
