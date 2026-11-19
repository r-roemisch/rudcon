# Rudcon

Rudcon is a command center for one person's content creation. It carries an Idea to published Pieces on a website, X, YouTube and LinkedIn, and shows how those Channels are doing.

It is being built step by step. What exists so far is listed in [docs/PLAN.md](docs/PLAN.md).

## Start it

You need [uv](https://docs.astral.sh/uv/) and Node.js 22 (20.19 and newer also works). In this folder, run:

```
uv run rudcon serve
```

Then open http://127.0.0.1:8000. The first start takes a minute longer, because it builds the screens. No keys are needed to start.

## Working on Rudcon itself

- Tests and checks: `uv run pytest`, `uv run ruff check src tests`, and `npm run check` in `frontend/`.
- Changing the screens with live reload: run `uv run rudcon serve --dev` in one terminal and `npm run dev` in `frontend/` in another, then open http://127.0.0.1:5173.
- A change to the database needs a migration: `uv run alembic revision -m "what changes"`, then fill it in. A test checks that the migrations and `src/rudcon/tables.py` agree.

## Read more

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): how to use Rudcon
- [docs/SPEC.md](docs/SPEC.md): what Rudcon is meant to do
- [docs/PLAN.md](docs/PLAN.md): the build plan and what is built
- [CONTEXT.md](CONTEXT.md): the words Rudcon uses, and what each means
- [docs/adr/](docs/adr/): decisions and why they were made
