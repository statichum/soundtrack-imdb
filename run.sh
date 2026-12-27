#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
mkdir -p reports
exec 9>reports/lock
flock -n 9 || exit 1
case "${1:-}" in
 ""|--submit-corrections) ;;
 *) exit 2 ;;
esac
stage=setup
tmp=''
finish(){
 local status=$? input=/dev/null
 trap - EXIT
 set +e
 if [[ -n "$tmp" ]]; then rm -rf -- "$tmp"; fi
 if [[ "$status" == 0 ]]; then
  if [[ "$stage" == "live corrections" ]]; then stage=submitted; else stage=complete; fi
  input="reports/$stamp.json"
 fi
 docker compose run --rm -T summary "$SECONDS" "$stage" <"$input" ||
  echo 'Discord summary delivery failed' >&2
 exit "$status"
}
trap finish EXIT
if [[ -f .scan.env ]]; then source .scan.env; fi
tmp=$(mktemp -d reports/.scan.XXXXXXXX)
stage="MusicBrainz export"
psql_in(){
 docker exec -i "$1" psql -XqAt -v ON_ERROR_STOP=1 -U "$2" -d "$3"
}
match(){ docker compose --env-file /dev/null run --rm -T matcher "$@"; }
psql_in "${MB_CONTAINER:-musicbrainz-docker-db-1}" "${MB_USER:-musicbrainz}" "${MB_DB:-musicbrainz_db}" <albums.sql >"$tmp/albums"
stage="title extraction"
match titles <"$tmp/albums" >"$tmp/titles"
stage="film lookup"
{
 echo "begin; set local statement_timeout='120s'; create temporary table wanted(title text primary key); copy wanted from stdin with (format csv);"
 cat "$tmp/titles" films.sql
} | psql_in "${FILM_CONTAINER:-gateweave-db-1}" "${FILM_USER:-gateweave}" "${FILM_DB:-gateweave}" >"$tmp/films"
stage=matching
cat "$tmp/albums" "$tmp/films" | match report >"$tmp/raw.json"
stage="IMDb verification"
docker compose run --rm -T --entrypoint python summary -B /app/corrections.py <"$tmp/raw.json" >"$tmp/report.json"
stage="report generation"
match html <"$tmp/report.json" >"$tmp/index.html"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
mv "$tmp/report.json" "reports/$stamp.json"
ln -sfn "$stamp.json" reports/latest.json
mv "$tmp/index.html" reports/index.html
echo "Completed $stamp"
if [[ "${1:-}" == --submit-corrections ]]; then
 stage="live corrections"
 docker compose run --rm -T --build corrections --submit-corrections <"reports/$stamp.json"
fi
