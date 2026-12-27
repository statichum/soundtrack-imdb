"""Check existing links separately. The default action never edits MusicBrainz."""
import json
import re
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from matcher import classify, IMDB


def lookup(identifier):
    time.sleep(1)
    with urlopen('https://v3.sg.media-imdb.com/suggestion/t/' + identifier + '.json',
                 timeout=12) as response:
        matches = [v for v in json.load(response)['d'] if v.get('id') == identifier]
    return matches[0] if len(matches) == 1 else None


def reason(row, fetch=lookup):
    album, film = row['album'], row['film']
    if row['state'] != 'strict_conflict':
        return {'other_conflict': 'Weaker match', 'linked_ambiguous': 'Multiple film matches',
                'linked_missing_id': 'Missing film ID'}.get(row['state'], 'Multiple or invalid links')
    if not film or (classify(album, [film]) or (None,))[0] != 'strict_conflict':
        return 'Unconfirmed title or composer'
    old = IMDB.fullmatch(album['imdb'][0])[1]
    try:
        current, target = fetch(old), fetch(film['imdb'])
    except Exception:
        return 'IMDb unavailable'
    if not current or not target or current.get('id') != old or target.get('id') != film['imdb']:
        return 'Unresolved ID or redirect'
    name = film['title'].casefold()
    if (target.get('qid') != 'movie' or target.get('y') != album['year']
            or target.get('l','').casefold() != name):
        return 'IMDb does not confirm proposed film'
    if not current.get('l') or not current.get('y') or current['y'] == album['year']:
        return 'Existing film not ruled out'
    if current['l'].casefold() == name and not (
            current.get('qid') in ('tvSeries','tvMiniSeries') and current['y'] > album['year']):
        return 'Possible alternative edition'
    return None


def audit(report, fetch=lookup):
    for row in report['checks']:
        row['hold'] = reason(row, fetch)
    return report


def prepare(page, row):
    from pilot import check_pending, visit
    album, film = row['album'], row['film']
    base = 'https://musicbrainz.org/release-group/' + album['group']
    old = album['imdb'][0]
    new = 'https://www.imdb.com/title/' + film['imdb'] + '/'
    check_pending(page, base)
    visit(page, base + '/edit', '.external-link-item input[type=url]')
    if (page.locator('input[name="edit-release-group.name"]').input_value() != album['title']
            or page.locator('input[name="edit-release-group.comment"]').input_value()
            or not page.locator('a[href="/artist/' + album['artist_id'] + '"]').count()
            or album['artist'] not in page.title()):
        raise ValueError('Album changed')
    urls = page.locator('.external-link-item a.url')
    read = 'els=>els.map(e=>e.getAttribute("href")).sort()'
    before = urls.evaluate_all(read)
    if [s for s in before if 'imdb.com' in s.lower()] != [old]:
        raise ValueError('Existing links changed')
    link = page.locator('.external-link-item a.url[href="' + old + '"]')
    if 'IMDb' not in link.evaluate('e=>e.closest("tbody").innerText'):
        raise ValueError('Unexpected relationship')
    link.locator('xpath=ancestor::tr[1]').get_by_title('Edit URL', exact=True).click()
    popup = page.locator('#url-input-popover')
    popup.locator('input.raw-url').fill(new)
    popup.get_by_role('button', name='Done', exact=True).click()
    replaced = page.locator('.external-link-item a.url[href="' + new + '"]')
    replaced.wait_for(timeout=12000)
    if ('IMDb' not in replaced.evaluate('e=>e.closest("tbody").innerText')
            or urls.evaluate_all(read) != sorted([u for u in before if u != old] + [new])):
        raise ValueError('Unexpected link change')
    page.locator('textarea[name="edit-release-group.edit_note"]').fill(
        f"Correcting the IMDb link for {film['title']} ({album['year']}). "
        f"The release group title and artist match the film and its composer {album['artist']}. "
        f"The existing ID identifies a different production.\n{old}\n{new}\n"
        f"https://www.themoviedb.org/movie/{film['tmdb']}/cast\n"
        "https://github.com/statichum/soundtrack-imdb")
    votable = page.locator('input[name="edit-release-group.make_votable"]')
    if votable.is_visible() and votable.is_enabled():
        votable.check()
    return page.get_by_role('button', name='Enter edit', exact=True)


def submit(report):
    from login import session
    from pilot import PendingIMDb, visit
    from alerts import discord
    candidates = [r for r in report['checks'] if r.get('hold', True) is None]
    if not candidates:
        return
    with session() as (page, user):
        if user != 'GateweaveSoundtracksBot':
            sys.exit('Unexpected bot account')
        visit(page, 'https://musicbrainz.org/user/' + user, '#content')
        if not re.search(r'User type:\s*Bot\b', page.locator('#content').inner_text()):
            sys.exit('Bot designation required')
        for row in candidates:
            group = row['album']['group']
            if not re.fullmatch('[0-9a-f-]{36}', group):
                sys.exit('Invalid group')
            marker = Path('/state') / ('correction-' + group)
            url = 'https://musicbrainz.org/release-group/' + group
            if marker.exists():
                continue
            try:
                if reason(row):
                    raise ValueError('Evidence changed')
                button = prepare(page, row)
                marker.touch(exist_ok=False)
                button.click()
                visit(page, url + '/edits', '#edits .edit-list')
                first = page.locator('#edits .edit-list').first
                if user not in first.inner_text() or row['film']['imdb'] not in first.inner_text():
                    raise ValueError('Submission not confirmed')
                edit = first.locator('input[name$=".edit_id"]').input_value()
            except PendingIMDb as exc:
                discord(f'{exc} · correction deferred · <{url}/open_edits>')
                continue
            except Exception:
                discord(f'Check correction manually · <{url}/edits>')
                sys.exit('Stopped on unexpected live state')
            discord(f'IMDb correction submitted · <https://musicbrainz.org/edit/{edit}>')


if __name__ == '__main__':
    data = json.load(sys.stdin)
    if sys.argv[1:] == ['--submit-corrections']:
        submit(data)
    else:
        json.dump(audit(data), sys.stdout)
