#!/usr/bin/env bash
set -e
# Give each server its own process group so shutdown includes its child processes.
set -o monitor

cd "$(dirname "$0")/.."

app_groups=()
test_compose=()

cleanup() {
    if (( ${#app_groups[@]} )); then
        kill -TERM -- "${app_groups[@]}" 2>/dev/null || true
        wait 2>/dev/null || true
    fi
    if (( ${#test_compose[@]} )); then
        "${test_compose[@]}" down
    fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

start_app() {
    (
        cd backend
        exec uv run --locked "$@" uvicorn app.main:app --host 127.0.0.1 --port "$api_port"
    ) &
    app_groups+=("-$!")

    (
        cd frontend
        export API_TARGET="http://127.0.0.1:$api_port"
        if [[ "$mode" == e2e ]]; then
            exec ./node_modules/.bin/vite preview --host 127.0.0.1 --port "$web_port" --strictPort
        fi
        exec ./node_modules/.bin/vite --port "$web_port"
    ) &
    app_groups+=("-$!")
}

start_test_db() {
    test_compose=(docker compose --env-file .env.example -f compose.yaml
        -f scripts/compose.test.yaml -p "eproc-test-$$-$RANDOM" --profile test)
    "${test_compose[@]}" up -d --wait postgres-test
    local endpoint
    endpoint=$("${test_compose[@]}" port postgres-test 5432)
    export TEST_DATABASE_URL="postgresql+psycopg://eproc:eproc@$endpoint/eproc_test"
    export DATABASE_URL="$TEST_DATABASE_URL"
}

wait_for_app() {
    local attempt
    for (( attempt=0; attempt<60; attempt++ )); do
        if ! kill -0 -- "${app_groups[@]}" 2>/dev/null; then
            break
        fi
        if curl --noproxy '*' --max-time 1 -fsS "http://127.0.0.1:$api_port/openapi.json" >/dev/null 2>&1 &&
           curl --noproxy '*' --max-time 1 -sS -o /dev/null "$E2E_BASE_URL/api/session" >/dev/null 2>&1; then
            return
        fi
        sleep 1
    done
    echo "Aplikasi uji tidak siap di $E2E_BASE_URL." >&2
    return 1
}

mode=$1
case "$mode" in
    dev)
        api_port=${API_PORT:-8000}
        web_port=${WEB_PORT:-5173}
        start_app --env-file "$2"
        wait -n
        ;;
    test)
        start_test_db
        (cd backend && uv run --locked pytest)
        ;;
    e2e)
        start_test_db
        (cd backend && uv run --locked alembic upgrade head)
        export AI_PROVIDER=simulation COOKIE_SECURE=false E2E_PASSWORD="sandi-uji-$RANDOM$RANDOM$RANDOM"
        PORTAL_SESSION_KEY=$(uv run --locked --project backend python -c '
from cryptography.fernet import Fernet

print(Fernet.generate_key().decode())')
        export PORTAL_SESSION_KEY
        (cd backend && uv run --locked python -m app.set_password <<<"$E2E_PASSWORD")
        ports=$(uv run --locked --project backend python -c '
import socket

with socket.socket() as api, socket.socket() as web:
    api.bind(("127.0.0.1", 0))
    web.bind(("127.0.0.1", 0))
    print(api.getsockname()[1], web.getsockname()[1])
')
        read -r api_port web_port <<<"$ports"
        export E2E_BASE_URL="http://127.0.0.1:$web_port"
        start_app
        wait_for_app
        uv run --locked --project backend pytest -q tests/test_sources_e2e.py
        (cd backend && uv run --locked python -m app.demo)
        uv run --locked --project backend pytest -q tests/test_tenders_e2e.py \
            tests/test_relevance_e2e.py tests/test_access_e2e.py
        ;;
    *)
        echo "Gunakan $0 dev|test|e2e." >&2
        exit 2
        ;;
esac
