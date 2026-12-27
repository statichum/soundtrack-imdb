# Soundtrack IMDb helper

A monthly, read-only shortlist of missing MusicBrainz release group IMDb relationships. Review the evidence before editing. Scheduled scans do not submit edits.

## Run

Run `./run.sh` on a Linux host with Bash, flock, Docker Compose and the two PostgreSQL containers. Optional trusted shell settings in .scan.env override MB_CONTAINER, MB_USER, MB_DB, FILM_CONTAINER, FILM_USER and FILM_DB. The default adapters expect a MusicBrainz mirror and Gateweave's active TMDB film catalogue. The host runs psql inside each DB container with local authentication. The matcher has no network, credentials or Docker socket. Only title keys enter a temporary table in the film database and the transaction rolls back.

Open reports/index.html locally. The latest JSON and timestamped snapshots stay under reports. A failed job leaves the previous report in place. A same-year title collision is resolved when just one film matches the album artist by composer credit. Multiple matching films remain ambiguous. The JSON also retains strict conflicts for auditing. Run `python3 -m unittest` for synthetic checks.

Example crontab for 04:20 on the first day of each month in the host timezone

    20 4 1 * * cd /path/to/project && ./run.sh >> scan.log 2>&1

## Evidence

Limit the scan to Album groups with the Soundtrack secondary type and a single artist credit excluding Various Artists. Remove common score or soundtrack suffixes. Match the exact lowercased title against the active film catalogue and compare the credited artist name to Original Music Composer. Require the same year, official release, no group disambiguation, a single composer, a unique candidate, a title of at least four characters and a valid film IMDb ID. Existing links are evaluated separately for corrections. Names are not identity proof. The live editor checks open edits for IMDb changes by any editor. Unrelated edits can proceed. Incomplete edit listings stop submission.

Check a label or composer source, the official release group and open edits before adding the IMDb title URL in the official editor. Leave contradictions unresolved. Do not submit work using an automated account until MusicBrainz designates it as Bot and its source is published. See [bot conduct](https://musicbrainz.org/doc/Code_of_Conduct/Bots) and [IMDb relationship](https://musicbrainz.org/relationship/85b0a010-3237-47c7-8476-6fcefd4761af).

## Sign-in check

The monthly job ignores .env. The login checker and feedback watcher use the bot identity. Run these commands from the project directory. Create .env only if it does not exist.

    test -e .env || install -m 600 .env.example .env
    nano .env
    docker compose build login
    docker compose run --rm -T login --probe
    docker compose run --rm -T login

Use the dedicated MetaBrainz username and password, single-quoted in .env. Never commit or share them. Compose passes the password as a mounted secret. Probe mode checks the official login form without filling it. Login mode makes one sign-in attempt, checks the account link and discards the browser session. Extra authentication or consent may require manual setup. Neither mode edits MusicBrainz or runs on schedule.

## Discord feedback alerts

Set DISCORD_WEBHOOK_URL and optionally HOSTNAME_LABEL in the private .env file. Use a Discord webhook dedicated to the intended channel. Verify it without sending a message, then start the separate watcher.

    docker compose run --rm -T feedback --verify
    docker compose up -d --build feedback
    docker compose logs --tail=20 feedback

Every 30 minutes the watcher reads the authenticated editor’s history, including closed edits. It sends an edit link and counts for new notes by other editors or an increase in active No votes. The first check includes existing feedback. No note bodies or voter identities are sent. A vote withdrawn or replaced between polls may go undetected. Messages cannot trigger mentions. If three consecutive checks fail the watcher tries to warn the same channel. Monitor Docker health separately in case Discord itself fails.

The named feedback_state volume retains note IDs and last seen vote counts. Keep this volume when upgrading to avoid repeat alerts. Login sessions stay in memory. The watcher has no editing or voting actions.

## Scan summaries

Each run of run.sh that acquires the scan lock attempts one Discord summary on exit. The summary service gets the webhook and label only. It reports elapsed time, candidate totals and existing link checks, or the failed stage. A delivery error goes to stderr and preserves the original scan exit code. Preview the previous report without posting or scanning with

    docker compose run --rm -T summary 0 complete --preview < reports/latest.json

Feedback polling and the manual pilot are separate from the monthly scan.

## Corrections

Soundtrack album classification comes from MusicBrainz. Film wording in the album name is optional. The additions count includes only matching groups without IMDb links in the snapshot. Check live links and pending edits before any submission.

The scan checks conflicts separately against IMDb title metadata. Missing IDs, possible redirects, ambiguous matches and weak evidence stay unchanged and appear in the Discord review list. No catalogue uploads are needed. Only the conflicting title identifiers are looked up.

After approval, an operator can run `./run.sh --submit-corrections` for a fresh scan plus verified replacements. This requires Bot status, checks live album details and pending edits again and stops on an unexpected form or unverified submission. Inspect the attempt marker and edit history before retrying. The ordinary monthly command never writes to MusicBrainz.
