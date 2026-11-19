"""The Channels, their Formats, and the parts each Format is made of (CONTEXT.md;
docs/SPEC.md, section 4.4).

Fixed in code: Rudcon has exactly these four Channels, and a Piece is always one of these
Formats. Each Format is a set of parts with the platform's own limits, which plain code
checks (rudcon.lengths). `rules` is Rudcon's default adaptation rules for the Format; the
Author can rewrite them on the Channel's page. The screens read all of this from the API,
so this is the one place it is written down.
"""

from __future__ import annotations

from dataclasses import dataclass

# How a part's length is counted.
X_CHARS = "x"  # characters as X counts them: a web address is 23, emoji and CJK are 2
CHARS = "chars"
WORDS = "words"


@dataclass(frozen=True, slots=True)
class Part:
    key: str
    name: str
    # line: one line of text. text: running text. posts: a list of texts.
    # datetime: a date and time, set by the Author.
    kind: str
    what: str
    limit: int | None = None
    unit: str = CHARS
    # False for parts the Model does not write: a Blog post's body is the Core text itself,
    # and a Livestream's time is the Author's to set.
    by_model: bool = True
    required: bool = True


@dataclass(frozen=True, slots=True)
class Format:
    key: str
    name: str
    parts: tuple[Part, ...]
    rules: str
    # For a thread: how many posts it may have.
    min_posts: int = 0
    max_posts: int = 0


@dataclass(frozen=True, slots=True)
class Channel:
    key: str
    name: str
    formats: tuple[Format, ...]
    # Host names a published address on this Channel may have. Empty: any web address.
    hosts: tuple[str, ...] = ()


BLOG_POST = Format(
    "blog_post",
    "Blog post",
    (
        Part("title", "Title", "line", "The post's title. It says what the reader gets.", 100),
        Part(
            "summary",
            "Summary",
            "text",
            "One or two sentences for search results and link previews.",
            300,
        ),
        Part("body", "Text", "text", "The Core text itself.", by_model=False),
    ),
    rules=(
        "Propose a title that says plainly what the reader gets, under 70 characters, with no "
        "clickbait and no colon followed by a teaser. The summary is one or two sentences, "
        "under 160 characters, that a search result or link preview can show on its own."
    ),
)

X_POST = Format(
    "x_post",
    "X post",
    (Part("text", "Post", "text", "The post.", 280, X_CHARS),),
    rules=(
        "One idea per post. Open with the point, not a warm-up. Plain words. No hashtags, and "
        "at most one emoji. Leave links out unless the Core text depends on one."
    ),
)

X_THREAD = Format(
    "x_thread",
    "X thread",
    (Part("posts", "Posts", "posts", "The posts of the thread, in order.", 280, X_CHARS),),
    rules=(
        "Three to seven posts. The first post states what the thread gives the reader and "
        "works on its own. One step per post. Number the posts only if their order matters. "
        "End with the takeaway, not with a request to follow or share."
    ),
    min_posts=2,
    max_posts=25,
)

SHORT = Format(
    "short",
    "Short",
    (
        Part(
            "hook",
            "Hook",
            "line",
            "The first sentence said on camera; it must hold a viewer in under three seconds.",
            150,
        ),
        Part(
            "script",
            "Script",
            "text",
            "What is said on camera after the hook, in short spoken sentences.",
            450,
            WORDS,
        ),
        Part("title", "Title", "line", "The video's title on YouTube.", 100),
        Part("description", "Description", "text", "The video's description on YouTube.", 5000),
    ),
    rules=(
        "About 45 to 60 seconds spoken, which is 110 to 150 words of script. The hook makes a "
        "promise or names a surprise; it is not a greeting. Short spoken sentences, one thought "
        "each. Title under 60 characters. Description: two sentences, then any sources."
    ),
)

LIVESTREAM = Format(
    "livestream",
    "Livestream",
    (
        Part("title", "Title", "line", "The stream's title on YouTube.", 100),
        Part(
            "description",
            "Description",
            "text",
            "The stream's description: what it covers, for whom, and when.",
            5000,
        ),
        Part(
            "run_of_show",
            "Run-of-show",
            "text",
            "The plan of the stream: segments in order, with rough minutes.",
        ),
        Part(
            "scheduled_at",
            "Scheduled time",
            "datetime",
            "When the stream starts.",
            by_model=False,
            required=False,
        ),
    ),
    rules=(
        "The title says what viewers will learn. The description says what is covered, for "
        "whom, and why live. The run-of-show lists segments with rough minutes, a break for "
        "questions about every 15 minutes, and a clear end."
    ),
)

LINKEDIN_POST = Format(
    "linkedin_post",
    "LinkedIn post",
    (Part("text", "Post", "text", "The post.", 3000),),
    rules=(
        "Written for professionals who skim. The first two lines carry the point, because only "
        "they show before 'see more'. Short paragraphs. No block of hashtags: at most three, at "
        "the end. End with a question only if it is a real one."
    ),
)

CHANNELS: tuple[Channel, ...] = (
    Channel("website", "Website", (BLOG_POST,)),
    Channel("x", "X", (X_POST, X_THREAD), hosts=("x.com", "twitter.com")),
    Channel("youtube", "YouTube", (SHORT, LIVESTREAM), hosts=("youtube.com", "youtu.be")),
    Channel("linkedin", "LinkedIn", (LINKEDIN_POST,), hosts=("linkedin.com",)),
)

BY_KEY = {channel.key: channel for channel in CHANNELS}


def find_format(channel_key: str, format_key: str) -> tuple[Channel, Format] | None:
    channel = BY_KEY.get(channel_key)
    if channel is None:
        return None
    for fmt in channel.formats:
        if fmt.key == format_key:
            return channel, fmt
    return None


def part_data(part: Part) -> dict:
    return {
        "key": part.key,
        "name": part.name,
        "kind": part.kind,
        "what": part.what,
        "limit": part.limit,
        "unit": part.unit,
        "by_model": part.by_model,
        "required": part.required,
    }


def format_data(fmt: Format) -> dict:
    return {
        "key": fmt.key,
        "name": fmt.name,
        "parts": [part_data(part) for part in fmt.parts],
        "min_posts": fmt.min_posts,
        "max_posts": fmt.max_posts,
    }


def as_data() -> list[dict]:
    return [
        {
            "key": channel.key,
            "name": channel.name,
            "formats": [{"key": fmt.key, "name": fmt.name} for fmt in channel.formats],
        }
        for channel in CHANNELS
    ]
