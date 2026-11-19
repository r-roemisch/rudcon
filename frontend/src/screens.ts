// Rudcon's screens, in the order of the sidebar. The words are defined in CONTEXT.md.
//
// `steps` names the steps of docs/PLAN.md that build each screen. A screen shows them
// until it is built; each step removes its own entries.

export type ChannelKey = "website" | "x" | "youtube" | "linkedin";

// The last step of docs/PLAN.md that is built. Screens say "used from step N" for later ones.
export const BUILT_THROUGH_STEP = 8;

export interface PlannedStep {
  step: number;
  what: string;
}

export interface Screen {
  path: string;
  name: string;
  purpose: string;
  steps: PlannedStep[];
  note?: string;
  // A stop on the pipeline, drawn on the route in the sidebar.
  stop?: boolean;
  channel?: ChannelKey;
}

export const START: Screen = {
  path: "/",
  name: "Start page",
  purpose: "How your Channels are doing, your best Pieces, and what is waiting for you.",
  steps: [{ step: 11, what: "Channel numbers, your best Pieces, and what is waiting for you" }],
};

export const IDEAS: Screen = {
  path: "/ideas",
  name: "Ideas",
  purpose: "Capture Ideas, judge them, and get Suggestions for new ones.",
  steps: [
    { step: 12, what: "Judge an Idea against the Criteria you tick" },
    { step: 15, what: "Suggestions, and Sharpen for vague Ideas" },
  ],
  stop: true,
};

export const WORKSHOP: Screen = {
  path: "/workshop",
  name: "Content Workshop",
  purpose: "Write the Core text of an Idea, then send it to your Channels.",
  steps: [
    { step: 13, what: "The chat beside the text" },
    { step: 14, what: "The Council" },
  ],
  stop: true,
};

export const CHANNELS: Screen[] = [
  {
    path: "/channels/website",
    name: "Website",
    purpose: "Blog posts made from your Core texts, ready to hand off to your site.",
    steps: [
      { step: 12, what: "How strongly each draft reads as AI-written" },
      { step: 16, what: "Thumbs up or down on each draft" },
      { step: 17, what: "Drafts that learn from your earlier approved Pieces" },
    ],
    note: "The Website gets its numbers once the site is live and has an analytics tool.",
    channel: "website",
  },
  {
    path: "/channels/x",
    name: "X",
    purpose: "X posts and threads made from your Core texts.",
    steps: [
      { step: 10, what: "The X Connection, off until you turn it on" },
      { step: 12, what: "How strongly each draft reads as AI-written" },
      { step: 16, what: "Thumbs up or down on each draft" },
      { step: 17, what: "Drafts that learn from your earlier approved Pieces" },
    ],
    channel: "x",
  },
  {
    path: "/channels/youtube",
    name: "YouTube",
    purpose: "Shorts and Livestreams prepared from your Core texts.",
    steps: [
      { step: 9, what: "YouTube's numbers, split into Shorts and Livestreams" },
      { step: 12, what: "How strongly each draft reads as AI-written" },
      { step: 16, what: "Thumbs up or down on each draft" },
      { step: 17, what: "Drafts that learn from your earlier approved Pieces" },
    ],
    channel: "youtube",
  },
  {
    path: "/channels/linkedin",
    name: "LinkedIn",
    purpose: "LinkedIn posts made from your Core texts.",
    steps: [
      { step: 12, what: "How strongly each draft reads as AI-written" },
      { step: 16, what: "Thumbs up or down on each draft" },
      { step: 17, what: "Drafts that learn from your earlier approved Pieces" },
    ],
    note: "LinkedIn has no Connection, so this page will show no numbers.",
    channel: "linkedin",
  },
];

export const ARCHIVE: Screen = {
  path: "/archive",
  name: "Archive",
  purpose: "Your published Pieces, grouped by Idea, each with its Core text.",
  steps: [
    { step: 9, what: "YouTube's numbers beside each Short and Livestream" },
    { step: 10, what: "X's numbers beside each post, once the X Connection is on" },
  ],
  note: "The Website and LinkedIn have no Connection yet, so their Pieces show no numbers.",
  stop: true,
};

export const MODELS: Screen = {
  path: "/models",
  name: "Models",
  purpose: "Which Model does each task, and what it costs you this month.",
  steps: [
    { step: 14, what: "The Council's seats" },
    { step: 16, what: "How often each Model's answers got a thumbs up" },
  ],
};

export const KNOWLEDGE: Screen = {
  path: "/knowledge",
  name: "Knowledge base",
  purpose: "What you have collected for each Subject, for the Models to search.",
  steps: [],
};

export const SETTINGS: Screen = {
  path: "/settings",
  name: "Settings",
  purpose: "Your Subjects, Voice guide, Criteria and Lessons.",
  steps: [
    { step: 11, what: "Demo mode" },
    { step: 12, what: "Criteria" },
    { step: 17, what: "Lessons" },
  ],
};

export const TOOLS: Screen[] = [MODELS, KNOWLEDGE, SETTINGS];

export const ALL_SCREENS: Screen[] = [START, IDEAS, WORKSHOP, ...CHANNELS, ARCHIVE, ...TOOLS];
