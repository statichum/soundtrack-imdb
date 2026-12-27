"""Read JSON lines from local catalogue snapshots. Never submit edits."""
import csv
import html
import json
import re
import sys
from collections import defaultdict

SUFFIX = re.compile(r'[: (–—-]+(?:original )?(?:motion picture |movie |film )?(?:soundtrack|score)\)?$', re.I)
FILM = re.compile(r'\b(?:motion picture|film|movie) (?:soundtrack|score)\)?$', re.I)
IMDB = re.compile(r'https?://(?:www\.)?imdb\.com/title/(tt[0-9]{7,})/?')


def key(album):
    return SUFFIX.sub('', album['title']).strip().lower()


def classify(album, films):
    artist = album['artist'].casefold()
    matches = [f for f in films if artist and f['key'] == key(album) and artist in [n.casefold() for n in f['composers'] if n]]
    if not matches:
        return None
    if len(matches) != 1:
        return ('linked_ambiguous' if album['imdb'] else 'ambiguous'), None
    f = matches[0]
    if not re.fullmatch(r'tt[0-9]{7,}', f['imdb'] or ''):
        return ('linked_missing_id' if album['imdb'] else 'missing_id'), None
    same_year = album['year'] and str(album['year']) == (f['date'] or '')[:4]
    strict = bool(same_year and album['official']
                  and not album['pending'] and not album['comment']
                  and len(f['composers']) == 1 and len(key(album)) >= 4
    )
    if album['imdb']:
        ids = [m[1] for u in album['imdb'] if (m := IMDB.fullmatch(u))]
        if len(ids) != 1 or len(album['imdb']) != 1:
            return 'multiple_or_invalid_links', None
        return ('strict_' if strict else 'other_') + ('agree' if ids[0] == f['imdb'] else 'conflict'), f
    return ('review' if strict else 'withheld'), f


def scan(rows):
    albums, films = [], defaultdict(list)
    for row in rows:
        if 'group' in row:
            albums.append(row)
        else:
            films[row['key']].append(row)
    if not albums or not films:
        raise ValueError('Incomplete catalogue export')
    counts, items, checks = defaultdict(int), [], []
    for a in albums:
        result = classify(a, films[key(a)])
        if not result:
            continue
        state, f = result
        counts[state] += 1
        if state in ('strict_conflict','other_conflict','multiple_or_invalid_links','linked_ambiguous','linked_missing_id'):
            checks.append(dict(state=state, album=a, film=f))
        if state == 'review':
            if not FILM.search(a['title']):
                counts['without_suffix'] += 1
            items.append(dict(state=state, album=a, film=f))
    items.sort(key=lambda r: (-r['album']['year'],r['album']['title'],r['album']['group']))
    return dict(albums=len(albums), counts=dict(counts), items=items, checks=checks)


def render(report):
    print('''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Soundtrack review</title><style>body{max-width:850px;margin:4vw auto;padding:1rem;background:#10141c;color:#eee;font:16px/1.5 system-ui}a{color:#ffdb98;margin-right:1em}article{border-top:1px solid #454957;padding:1em 0}h3{margin:0}input{padding:.7em;width:90%}</style>
<h1>Soundtrack review</h1><p>Check the official album credits, the film and pending edits before adding a relationship. No edits have been sent.</p>
<input placeholder="Filter by film or composer" oninput="for(const a of document.querySelectorAll('article'))a.hidden=!a.textContent.toLowerCase().includes(this.value.toLowerCase())">''')
    for r in report['items']:
        a, f = r['album'], r['film']
        if r['state'] != 'review':
            continue
        esc = html.escape
        mb = 'https://musicbrainz.org/release-group/' + esc(a['group'])
        tmdb = 'https://www.themoviedb.org/movie/' + str(int(f['tmdb']))
        imdb = 'https://www.imdb.com/title/' + esc(f['imdb']) + '/'
        warning = '<b>Same title and year on multiple films · manual investigation only</b>' if r['state'] == 'same_year_collision' else ''
        print(f"""<article>{warning}<h3>{esc(a['title'])} ({int(a['year'])})</h3>
{esc(a['artist'])} · {esc(f['title'])} · {esc(f['date'])}<br>
<a href="{mb}">Release group</a><a href="{mb}/open_edits">Pending edits</a><a href="{tmdb}/cast">Film credits</a><a href="{imdb}">{imdb}</a>
<details><summary>Prepare an edit</summary><p>Verify the specific film with a label or composer source. Check the existing links and pending edits first. In the release group editor, add the IMDb URL under external links and include your evidence.</p>
<p>Draft note · {esc(a['artist'])} is credited for {esc(f['title'])} ({int(a['year'])}). Album and film credits agree. {tmdb}/cast</p>
<a href="{mb}/edit">Open MusicBrainz editor</a></details></article>""")


if __name__ == '__main__':
    command = sys.argv[1]
    if command == 'titles':
        writer = csv.writer(sys.stdout, quoting=csv.QUOTE_ALL, lineterminator='\n')
        for title in sorted(set(map(key, map(json.loads, sys.stdin)))):
            if title and not any(ch in title for ch in '\r\n\x00'):
                writer.writerow([title])
    elif command == 'report':
        data = scan(map(json.loads, sys.stdin))
        print(data['albums'], data['counts'], file=sys.stderr)
        json.dump(data, sys.stdout)
    elif command == 'html':
        render(json.load(sys.stdin))
    else:
        raise ValueError(command)
