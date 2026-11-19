"""The Channels and their Formats (CONTEXT.md; docs/SPEC.md, section 4.4).

Fixed in code: Rudcon has exactly these four Channels, and a Piece is always one of these
Formats. The screens read them from the API, so this is the one place they are listed.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Format:
    key: str
    name: str


@dataclass(frozen=True, slots=True)
class Channel:
    key: str
    name: str
    formats: tuple[Format, ...]


CHANNELS: tuple[Channel, ...] = (
    Channel("website", "Website", (Format("blog_post", "Blog post"),)),
    Channel("x", "X", (Format("x_post", "X post"), Format("x_thread", "X thread"))),
    Channel("youtube", "YouTube", (Format("short", "Short"), Format("livestream", "Livestream"))),
    Channel("linkedin", "LinkedIn", (Format("linkedin_post", "LinkedIn post"),)),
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


def as_data() -> list[dict]:
    return [
        {
            "key": channel.key,
            "name": channel.name,
            "formats": [{"key": fmt.key, "name": fmt.name} for fmt in channel.formats],
        }
        for channel in CHANNELS
    ]
