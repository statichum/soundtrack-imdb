"""One aggregate Discord message per catalogue scan."""
import json
import re
import sys
from alerts import discord


def summary(seconds, stage, report=None):
    duration = f'{seconds // 60}m {seconds % 60}s'
    if stage == 'live corrections':
        return f'**Correction run stopped** · {duration} · Check the last edit before retrying.'
    if report is None:
        return (f'**Soundtrack scan failed** · {duration}\n'
                f'Stopped during {stage}. Check the scan log.\nNo MusicBrainz edits submitted.')
    counts = report['counts']
    ready = sum(r.get('hold', True) is None for r in report.get('checks', []))
    status = ('Correction results reported separately.' if stage == 'submitted'
              else 'No MusicBrainz edits submitted.')
    def total(*keys):
        return sum(counts.get(k, 0) for k in keys)
    films = len({r['film']['imdb'] for r in report['items'] if r['state'] == 'review'})
    held = len(report.get('checks', [])) - ready
    return (f'**Soundtrack scan complete** · {duration} · {report["albums"]:,} albums checked\n'
            f"**{total('review'):,} missing IMDb links matched across {films:,} films** · pending live checks\n"
            f"Other unlinked albums · {total('ambiguous'):,} ambiguous · {total('missing_id'):,} missing IDs · "
            f"{total('withheld'):,} withheld\n"
            f"Existing links · Proposed corrections {ready:,} · {held:,} held for review\n"
            f"{status}")


def holds(report):
    lines = []
    for row in report.get('checks', []):
        if not row.get('hold'):
            continue
        group = row['album']['group']
        if not re.fullmatch('[0-9a-f-]{36}', group):
            continue
        title = ' '.join(row['album']['title'].split())[:60]
        line = f"{title} · {row['hold']} · <https://musicbrainz.org/release-group/{group}>"
        if sum(map(len, lines)) + len(line) > 1650:
            yield '**IMDb links left unchanged for review**\n' + '\n'.join(lines)
            lines = []
        lines.append(line)
    if lines:
        yield '**IMDb links left unchanged for review**\n' + '\n'.join(lines)


if __name__ == '__main__':
    try:
        stage = sys.argv[2]
        data = json.load(sys.stdin) if stage in ('complete','submitted') else None
        text = summary(int(sys.argv[1]), stage, data)
        send = print if '--preview' in sys.argv else discord
        send(text)
        for message in holds(data or {}):
            send(message)
    except Exception as exc:
        sys.exit('Discord summary failed: ' + type(exc).__name__)
