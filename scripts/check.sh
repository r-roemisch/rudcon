#!/usr/bin/env bash
# Every check Rudcon has, quickest first; stops at the first that fails. Git runs it before
# every commit (.githooks/pre-commit); run it by hand any time with `scripts/check.sh`.
# It checks the files as they are on disk, staged or not.
set -euo pipefail
cd "$(dirname "$0")/.."

step() { printf '\n── %s\n' "$1"; }

step "Python: lint and format"
uv run ruff check .
uv run ruff format --check .

step "Screens: type check, unit tests and build"
(
  cd frontend
  npm test --silent
  npm run --silent build -- --logLevel warn
)

step "Server tests"
uv run pytest -q -n auto

step "Screens in a browser"
uv run pytest -q -n auto -m browser

printf '\nAll checks passed.\n'
