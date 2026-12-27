#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
mkdir -p reports
exec 9>reports/lock
flock -n 9 || exit 1
if [[ -f .scan.env ]]; then source .scan.env; fi
tmp=$(mktemp -d reports/.scan.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
psql_in(){
 docker exec -i "$1" psql -XqAt -v ON_ERROR_STOP=1 -U "$2" -d "$3"
}
match(){ docker compose --env-file /dev/null run --rm -T matcher "$@"; }
psql_in "${MB_CONTAINER:-musicbrainz-docker-db-1}" "${MB_USER:-musicbrainz}" "${MB_DB:-musicbrainz_db}" <albums.sql >"$tmp/albums"
match titles <"$tmp/albums" >"$tmp/titles"
{
 echo "begin; set local statement_timeout='120s'; create temporary table wanted(title text primary key); copy wanted from stdin with (format csv);"
 cat "$tmp/titles" films.sql
} | psql_in "${FILM_CONTAINER:-gateweave-db-1}" "${FILM_USER:-gateweave}" "${FILM_DB:-gateweave}" >"$tmp/films"
cat "$tmp/albums" "$tmp/films" | match report >"$tmp/report.json"
match html <"$tmp/report.json" >"$tmp/index.html"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
mv "$tmp/report.json" "reports/$stamp.json"
ln -sfn "$stamp.json" reports/latest.json
mv "$tmp/index.html" reports/index.html
echo "Completed $stamp"
