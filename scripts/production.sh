#!/usr/bin/env bash
# Operate the complete Compose stack. Needs only Bash, Docker and standard Unix tools.
set -euo pipefail

cd "$(dirname "$0")/.."

env_file=${EPROC_ENV_FILE:-.env.production}
project=${EPROC_PROJECT:-eproc-production}

usage() {
    cat >&2 <<'TEXT'
Penggunaan: scripts/production.sh PERINTAH
  init                     buat .env.production dan sertifikat sementara
  up                       bangun image, migrasikan, lalu jalankan semua layanan
  password                 buat atau ganti kata sandi internal
  status                   tampilkan umur antrean dan jumlah data
  check-browser            pastikan sandbox Chromium berjalan di pekerja
  reload-tls               muat sertifikat baru tanpa menghentikan Nginx
  backup [DIREKTORI]       simpan cadangan terenkripsi (bawaan: backups)
  restore BERKAS IDENTITAS pulihkan ke basis data kosong
  verify BERKAS IDENTITAS  uji cadangan di basis data sementara tanpa jaringan luar
  compose ...              teruskan argumen lain ke Docker Compose
TEXT
    exit 2
}

fail() {
    echo "$1" >&2
    exit 1
}

if [[ -z ${EPROC_VERSION:-} ]] && EPROC_VERSION=$(git rev-parse --short HEAD 2>/dev/null); then
    [[ -z $(git status --porcelain 2>/dev/null) ]] || EPROC_VERSION+=-dirty
fi
export EPROC_VERSION=${EPROC_VERSION:-local}

compose() {
    [[ -f $env_file ]] || fail "Berkas $env_file belum ada. Jalankan scripts/production.sh init."
    local files=(-f compose.production.yaml)
    [[ -z ${EPROC_OVERRIDE:-} ]] || files+=(-f "$EPROC_OVERRIDE")
    docker compose --project-name "$project" --env-file "$env_file" "${files[@]}" "$@"
}

init() {
    [[ ! -e $env_file ]] || fail "Berkas $env_file sudah ada dan tidak diubah."
    umask 077
    cat >"$env_file" <<TEXT
# Rahasia produksi. Simpan salinannya terpisah dari cadangan data.
POSTGRES_PASSWORD=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
PORTAL_SESSION_KEY=$(head -c 32 /dev/urandom | base64 | tr '+/' '-_')
# Kunci publik age untuk cadangan. Simpan kunci privatnya di luar server ini.
AGE_RECIPIENT=
# Kosong berarti analisis AI nonaktif. Lihat .env.example untuk tarif.
AI_PROVIDER=
DEEPSEEK_API_KEY=
AI_MONTHLY_BUDGET_IDR=0
AI_PRICE_INPUT_USD=
AI_PRICE_CACHED_USD=
AI_PRICE_OUTPUT_USD=
AI_USD_IDR=
TEXT
    local tls=${TLS_DIR:-tls}
    local acme=${ACME_DIR:-acme}
    mkdir -p "$tls" "$acme"
    chmod 755 "$acme"
    if [[ ! -e $tls/privkey.pem ]]; then
        # Lets Nginx start before a trusted certificate exists.
        docker run --rm --network none --user "$(id -u):$(id -g)" -v "$(realpath "$tls"):/tls" postgres:17 \
            openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=localhost \
            -addext subjectAltName=DNS:localhost,IP:127.0.0.1 \
            -keyout /tls/privkey.pem -out /tls/fullchain.pem 2>/dev/null
    fi
    echo "Tersimpan: $env_file dan sertifikat sementara 30 hari di $tls."
}

backup() {
    local folder=${1:-backups} name partial
    mkdir -p "$folder"
    name=$folder/eproc-$(date -u +%Y%m%dT%H%M%SZ).dump.age
    partial=$name.partial
    # Browser and vendor sessions stay out, so a restore cannot revive revoked access.
    # shellcheck disable=SC2016
    if ! (umask 077 && compose run --rm -T --no-deps backup '
        [[ -n $AGE_RECIPIENT ]] || { echo "AGE_RECIPIENT belum diisi." >&2; exit 1; }
        pg_dump --format=custom --exclude-table-data=app_sessions \
            --exclude-table-data=portal_sessions | age --recipient "$AGE_RECIPIENT"' >"$partial"); then
        rm -f "$partial"
        fail "Cadangan gagal dibuat."
    fi
    mv "$partial" "$name"
    echo "$name"
}

restore() {
    [[ $# -eq 2 && -f $1 && -f $2 ]] || usage
    compose up -d --wait postgres >&2
    # Decrypt completely first: a damaged file must not reach the database.
    # shellcheck disable=SC2016
    compose run --rm -T --no-deps -v "$(realpath "$2"):/run/identity:ro" backup '
        tables=$(psql -Atc "SELECT count(*) FROM pg_tables WHERE schemaname = '\''public'\''")
        [[ $tables == 0 ]] || { echo "Basis data tujuan tidak kosong. Tidak ada yang diubah." >&2; exit 1; }
        age --decrypt --identity /run/identity >/tmp/restore.dump
        pg_restore --dbname="$PGDATABASE" --no-owner --single-transaction --exit-on-error /tmp/restore.dump' <"$1"
}

verify() {
    [[ $# -eq 2 && -f $1 && -f $2 ]] || usage
    project=eproc-verify-$$
    trap 'compose down --volumes >/dev/null 2>&1' EXIT
    local started=$SECONDS
    restore "$1" "$2"
    echo "Pulih dalam $((SECONDS - started)) detik." >&2
    compose run --rm -T --no-deps migrate alembic current >&2
    compose run --rm -T --no-deps migrate python -m app.status
}

command=${1:-}
[[ $# -eq 0 ]] || shift
case "$command" in
    init) init ;;
    up)
        compose --profile tools build
        compose up -d --wait --remove-orphans
        ;;
    password)
        tty=()
        [[ -t 0 ]] || tty=(-T)
        compose exec "${tty[@]}" api python -m app.set_password
        ;;
    status) compose exec -T api python -m app.status ;;
    check-browser) compose exec -T worker python -m app.scraping.browser ;;
    reload-tls) compose exec -T web nginx -s reload ;;
    backup) backup "$@" ;;
    restore) restore "$@" ;;
    verify) verify "$@" ;;
    compose) compose "$@" ;;
    *) usage ;;
esac
