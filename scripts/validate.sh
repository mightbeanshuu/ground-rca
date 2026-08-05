#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root/backend"

uv sync --extra dev --locked
uv run ruff check .
uv run pytest --cov=app --cov-report=term-missing
docker-compose -f "$repo_root/docker-compose.yml" config >/dev/null

cd "$repo_root/frontend"
pnpm install --frozen-lockfile
pnpm lint
pnpm test
pnpm build
