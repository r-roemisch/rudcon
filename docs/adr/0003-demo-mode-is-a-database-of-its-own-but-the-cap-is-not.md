# Demo mode is a database of its own, but the spending cap is not

Demo mode (spec section 5) must fill every screen with sample data and never mix it with the Author's own. Rudcon therefore switches to a separate SQLite database in `data/demo` while a flag file exists, instead of marking sample rows inside the real database. Every query, migration and search index works unchanged on either database, and switching back cannot leave sample rows behind.

The spending ledger and the monthly cap are the exception: they always live in the Author's own database, even in Demo mode. With a key present, the Models work live on the sample data, and that is real money. A separate demo ledger would let a demonstration spend past the cap unseen.

## Considered

- **A "sample" flag on every row.** Every query would need the filter, and a forgotten one would show sample data in real use, or real data in a demonstration. Rejected.
- **A read-only snapshot of the samples.** Simpler, but a demonstration could not show anything being done: drafting, judging, chatting. Rejected.
- **No Models in Demo mode.** Safe for the cap, but the review would see a still life. Rejected; the samples work without keys, and with a key the Models run live.

## Consequences

- Connections never read the real platforms in Demo mode: their numbers are samples, and the YouTube sign-in lives with the real data.
- The samples are built once, offline, and kept between switches; a version number rebuilds them when a step adds to them.
- The chat's, Council's and Suggestion runs' saved state sits in `data/runs.db` for both, keyed by threads that cannot collide.

## Revisit when

- Rudcon gets more than one user: then each needs a database of their own anyway, and Demo mode becomes one more of them.
