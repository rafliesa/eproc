#!/usr/bin/env bash
# Compare both modes and measure the complete stack with synthetic portals (U-17, U-18, U-22).
# Everything runs in a temporary Compose project. No real portal or paid API is contacted.
set -euo pipefail

cd "$(dirname "$0")/.."

work=$(mktemp -d)
export EPROC_ENV_FILE=$work/env EPROC_PROJECT=eproc-acceptance-$$ EPROC_VERSION=local
export EPROC_OVERRIDE=scripts/compose.acceptance.yaml TLS_DIR=$work/tls ACME_DIR=$work/acme
portals=$EPROC_PROJECT-portals

remove_stack() {
    docker rm --force "$portals" >/dev/null 2>&1 || true
    scripts/production.sh compose --profile tools down --volumes >/dev/null 2>&1 || true
}
trap 'remove_stack; rm -rf "$work"' EXIT

describe_stack() {
    E2E_BASE_URL=https://$(scripts/production.sh compose port web 443)
    DATABASE_URL=postgresql+psycopg://eproc:$(sed -n 's/^POSTGRES_PASSWORD=//p' "$EPROC_ENV_FILE")
    DATABASE_URL+=@$(scripts/production.sh compose port postgres 5432)/eproc
    export E2E_BASE_URL DATABASE_URL
    scripts/production.sh password <<<"$E2E_PASSWORD"
}

echo "== Mode hibrida"
(cd frontend && pnpm build >/dev/null)
E2E_SNAPSHOT=$work/hybrid.json bash scripts/local.sh e2e

echo "== Compose lengkap"
scripts/production.sh init
scripts/production.sh compose --profile tools build --quiet
docker run --rm eproc-backup:local age-keygen >"$work/identity" 2>/dev/null
sed -i -e "s/^AGE_RECIPIENT=.*/AGE_RECIPIENT=$(sed -n 's/^# public key: //p' "$work/identity")/" \
    -e 's/^AI_PROVIDER=.*/AI_PROVIDER=simulation/' "$EPROC_ENV_FILE"
export E2E_PASSWORD="sandi-uji-$RANDOM$RANDOM$RANDOM"

# The hybrid browser tests run without background processes, so stop them here too.
scripts/production.sh compose up -d --wait web
describe_stack
E2E_SNAPSHOT=$work/compose.json bash scripts/browser-tests.sh \
    scripts/production.sh compose exec -T api python -m app.demo
diff "$work/hybrid.json" "$work/compose.json"
echo "Hasil API kedua mode sama."

echo "== Beban 54 sumber"
remove_stack
scripts/production.sh compose up -d --wait
describe_stack
scripts/production.sh check-browser
aliases=()
for number in $(seq -w 54); do
    aliases+=(--network-alias "portal-$number.uji.example")
done
docker run -d --name "$portals" --network "${EPROC_PROJECT}_portals" "${aliases[@]}" \
    --user root -v "$PWD/tests/portals/server.py:/portal.py:ro" eproc-api:local python /portal.py >/dev/null
uv run --locked --project backend python tests/load.py "${1:-$work/result.json}" "$work/identity"
echo "Penerimaan selesai."
