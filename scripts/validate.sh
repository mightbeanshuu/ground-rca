#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root/backend"

uv sync --extra dev --extra postgres --locked
uv run ruff check .

# The SQLite fallback is what the stateless serverless demo runs, so it must pass on its
# own before the PostgreSQL suite is considered.
GROUND_RCA_TEST_DATABASE_URL="postgresql+psycopg://localhost:59999/unreachable" \
  uv run pytest -q

uv run pytest --cov=app --cov-report=term-missing

# A skipped PostgreSQL suite is reported, not hidden: pgvector and full-text-search
# coverage either ran or it did not.
if uv run pytest tests/test_postgres_retrieval.py -q --no-header 2>&1 | grep -qi skipped; then
  echo
  echo "WARNING: PostgreSQL tests were SKIPPED. pgvector and FTS were not validated."
  echo "         Set GROUND_RCA_TEST_DATABASE_URL to a reachable pgvector database."
  echo
fi

docker compose -f "$repo_root/docker-compose.yml" config >/dev/null

cd "$repo_root/frontend"
pnpm install --frozen-lockfile
pnpm lint
pnpm test
pnpm build
