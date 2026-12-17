#!/usr/bin/env bash
# Run the same browser suite against any local mode.
# E2E_BASE_URL, E2E_PASSWORD and DATABASE_URL describe the app. Arguments load the demo data.
set -euo pipefail

cd "$(dirname "$0")/.."

run=(uv run --locked --project backend)
"${run[@]}" pytest -q tests/test_sources_e2e.py
"$@"
if [[ -n ${E2E_SNAPSHOT:-} ]]; then
    "${run[@]}" python tests/api_snapshot.py "$E2E_SNAPSHOT"
fi
"${run[@]}" pytest -q tests/test_tenders_e2e.py tests/test_relevance_e2e.py tests/test_access_e2e.py
