# Pieces are published by Hand-off, and Connections only read statistics

Rudcon publishes nothing through an API in v1: the Author posts each Piece by hand, marks it published and records its URL. A Connection reads statistics and does nothing else. The Author stays the final gate before anything goes public, and the platform rules below, checked on 2026-11-18, make API publishing either forbidden or not worth its cost yet.

## What was checked, per Channel

- **LinkedIn: no Connection.** LinkedIn's API Terms of Use, section 3.1, forbid using the APIs "to automate posting on the LinkedIn Services". The API for a member's own post statistics exists, but only inside the Community Management API, which is open to registered legal organisations and not to individuals. Statistics could later come from the export file LinkedIn lets a member download; that import is not built.
- **X: Connection built, off until the Author turns it on.** X has no free tier. Reading one's own posts and follower count costs roughly 1 to 3 USD a month in prepaid credits (worked out more closely in step 10: about 0.60 USD a month with ten posts, spec item 59). Posting by API is possible (0.015 USD a post, 0.20 USD with a link) and is the cheapest thing to add later.
- **YouTube: Connection built, on once the Author connects.** Its APIs are free and can tell Shorts and Livestreams apart. Uploading stays by hand because the video is made outside Rudcon.
- **Website: no Connection yet.** The site is not live and no analytics tool has been chosen. Rudcon writes each Blog post as a Markdown file into a folder the Author chooses, and the Author deploys it.

## Sources

- https://www.linkedin.com/legal/l/api-terms-of-use
- https://learn.microsoft.com/en-us/linkedin/marketing/increasing-access
- https://docs.x.com/x-api/getting-started/pricing
- https://developers.google.com/youtube/analytics/dimensions

## Revisit when

- The Website goes live: choose an analytics tool with an API and add its Connection.
- The Author wants X posting from inside Rudcon: the first Rudcon's X client already covers it.
- LinkedIn opens member statistics to individuals.
