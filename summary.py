"""One aggregate Discord message per catalogue scan."""
import json
import sys
from alerts import discord


def summary(seconds, stage, report=None):
    duration = f'{seconds // 60}m {seconds % 60}s'
    if report is None:
        return (f'**Soundtrack scan failed** · {duration}\n'
                f'Stopped during {stage}. Check the scan log.\nNo MusicBrainz edits submitted.')
    counts = report['counts']
    def total(*keys):
        return sum(counts.get(k, 0) for k in keys)
    collisions = (f"{total('same_year_collision'):,} same-year collisions · "
                  if total('same_year_collision') else '')
    return (f'**Soundtrack scan complete** · {duration}\n'
            f"{report['albums']:,} albums checked · {total('review'):,} candidates for review\n"
            f"{collisions}"
            f"{total('ambiguous'):,} ambiguous · {total('missing_id'):,} missing IDs · "
            f"{total('withheld'):,} withheld\n"
            f"Existing IMDb links · {total('strict_agree','other_agree'):,} agreed · "
            f"{total('strict_conflict','other_conflict'):,} conflicts · "
            f"{total('multiple_or_invalid_links'):,} multiple or invalid\n"
            'No MusicBrainz edits submitted.')


if __name__ == '__main__':
    try:
        stage = sys.argv[2]
        data = json.load(sys.stdin) if stage == 'complete' else None
        text = summary(int(sys.argv[1]), stage, data)
        if '--preview' in sys.argv:
            print(text)
        else:
            discord(text)
    except Exception as exc:
        sys.exit('Discord summary failed: ' + type(exc).__name__)
