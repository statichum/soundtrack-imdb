# Soundtrack IMDb helper

A monthly, read-only shortlist of missing MusicBrainz release group IMDb relationships. Review the evidence before editing. There is no automatic submission.

## Run

Run `./run.sh` on a Linux host with Bash, flock, Docker Compose and the two PostgreSQL containers. Optional shell settings in .env override MB_CONTAINER, MB_USER, MB_DB, FILM_CONTAINER, FILM_USER and FILM_DB. The default adapters expect a MusicBrainz mirror and Gateweave's active TMDB film catalogue. The host runs psql inside each DB container with local authentication. The matcher has no network, credentials or Docker socket. Only title keys enter a temporary table in the film database and the transaction rolls back.

Open reports/index.html locally. The latest JSON and timestamped snapshots stay under reports. A failed job leaves the previous report in place. The HTML includes a separate warning for title collisions. The JSON also retains strict conflicts for auditing. Run `python3 -m unittest` for synthetic checks.

Example crontab for 04:20 on the first day of each month in the host timezone

    20 4 1 * * cd /path/to/project && ./run.sh >> scan.log 2>&1

## Evidence

Limit the scan to Album groups with the Soundtrack secondary type and a single artist credit excluding Various Artists. Remove common score or soundtrack suffixes. Match the exact lowercased title against the active film catalogue and compare the credited artist name to Original Music Composer. Require an explicit film suffix, same year, official release, no group disambiguation or pending group edits, a single composer, a unique candidate, a title of at least four characters and a valid film IMDb ID. Existing links serve as controls. Never replace them. Names are not identity proof. The local catalogue and pending counts may be incomplete.

Check a label or composer source, the official release group and open edits before adding the IMDb title URL in the official editor. Leave contradictions unresolved. Do not submit work using an automated account until MusicBrainz designates it as Bot and its source is published. See [bot conduct](https://musicbrainz.org/doc/Code_of_Conduct/Bots) and [IMDb relationship](https://musicbrainz.org/relationship/85b0a010-3237-47c7-8476-6fcefd4761af).
