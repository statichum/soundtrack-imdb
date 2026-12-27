"""Manual three-record pilot. Never invoked by the scheduled scanner."""
import sys
import time
from pathlib import Path
import re

PILOT = [
    ('bec518e1-f7ff-4fc8-831d-8203e3338ace', 'A Big Bold Beautiful Journey', 2025,
     'Joe Hisaishi', 'tt13650700', 'https://www.youtube.com/watch?v=klwCDoroduM'),
    ('4a00857e-a1b2-4733-9075-da11194b6067', 'A Minecraft Movie', 2025,
     'Mark Mothersbaugh', 'tt3566834', 'https://www.youtube.com/watch?v=YU6OEayAdZk'),
    ('a3cf8346-3881-4b19-9859-ea9dd822610c', 'A Quiet Place: Day One', 2024,
     'Alexis Grapsas', 'tt13433802', 'https://music.paramount.com/albums/a-quiet-place-day-one/'),
]


def visit(page, url, selector):
    time.sleep(2)
    response = page.goto(url, wait_until='domcontentloaded', timeout=90000)
    if not response.ok:
        raise ValueError('Page unavailable')
    print('Waiting for',selector)
    page.locator(selector).first.wait_for(state='attached', timeout=65000)
    if page.url.split('?')[0] != url.split('?')[0] or not page.locator('a[href^="/logout"]').count():
        raise ValueError('Unexpected page')


class PendingIMDb(ValueError):
    pass


def check_pending(page, base):
    seen = set()
    total = None
    number = 1
    while True:
        url = base + '/open_edits' + (f'?page={number}' if number > 1 else '')
        visit(page, url, '.search-toggle strong')
        label = page.locator('.search-toggle strong').first.inner_text().strip()
        count = re.fullmatch(r'Found ([0-9,]+) edits?', label)
        if not count:
            raise ValueError('Unknown open edit count')
        current = int(count[1].replace(',', ''))
        if total is None:
            total = current
        if current != total:
            raise ValueError('Open edits changed')
        rows = page.locator('#edits .edit-list').evaluate_all("""els => els.map(e => {
            const details = e.querySelector('.edit-details');
            return [e.querySelector('input[name$=".edit_id"]')?.value,
                    e.querySelector('.edit-header')?.className,
                    details?.textContent,
                    details && Array.from(details.querySelectorAll('a'), a => a.href)];
        })""")
        for identifier, header, details, links in rows:
            if not identifier or identifier in seen or not header or not details:
                raise ValueError('Incomplete open edit')
            seen.add(identifier)
            if 'relationship' in header and (
                    re.search(r'(?i)\bimdb\.com/', ' '.join(links + [details]))
                    or re.search(r'(?i)\bimdb\b', details)):
                raise PendingIMDb('Pending IMDb edit ' + identifier)
        if len(seen) == total:
            return
        if not rows or len(seen) > total:
            raise ValueError('Incomplete open edit list')
        number += 1


def prepare(page, group, film, year, artist, imdb, source):
    base = 'https://musicbrainz.org/release-group/' + group
    url = 'https://www.imdb.com/title/' + imdb + '/'
    check_pending(page, base)
    visit(page, base + '/edit', '.external-link-item input[type=url]')
    title = page.locator('input[name="edit-release-group.name"]').input_value()
    if not title.startswith(film) or 'Soundtrack' not in title or artist not in page.title():
        raise ValueError('Unexpected album')
    links = page.locator('.external-link-item input[type=url]')
    saved = page.locator('.external-link-item a.url')
    read = 'els=>els.map(e=>e.getAttribute("href")).sort()'
    before = saved.evaluate_all(read)
    if any('imdb.com' in s.lower() for s in before) or links.last.input_value():
        raise ValueError('Existing IMDb link or missing empty slot')
    field = links.last
    field.fill(url)
    page.locator('textarea[name="edit-release-group.edit_note"]').click()
    page.wait_for_timeout(2200)
    print('Link type',page.locator('.external-link-item').last.evaluate('e=>e.parentElement.innerText').strip()[-120:])
    if 'IMDb' not in page.locator('.external-link-item a.url[href="' + url + '"]').evaluate('e=>e.closest("tbody").innerText'):
        raise ValueError('No IMDb relationship type')
    if saved.evaluate_all(read) != sorted(before + [url]):
        raise ValueError('Unexpected link changes')
    page.locator('textarea[name="edit-release-group.edit_note"]').fill(
        f'Adding the IMDb link for {film} ({year}). The film title, release year and composer '
        f'({artist}) match this soundtrack.\n{source}\n{url}\n'
        'GateweaveSoundtracksBot pilot · https://github.com/statichum/soundtrack-imdb')
    votable = page.locator('input[name="edit-release-group.make_votable"]')
    if votable.is_visible() and votable.is_enabled():
        votable.check()
    submit = page.get_by_role('button', name='Enter edit', exact=True)
    if not submit.is_enabled():
        raise ValueError('Submit disabled')
    print('Prepared', film, imdb, flush=True)
    return submit


def main():
    from login import session
    execute = sys.argv[1:] == ['--submit-three']
    with session() as (page, user):
        if user != 'GateweaveSoundtracksBot':
            sys.exit('Unexpected account')
        for record in PILOT:
            print('Checking', record[1], flush=True)
            marker = Path('/state') / record[0]
            if marker.exists():
                print('Already attempted. Inspect history.')
                continue
            try:
                submit = prepare(page, *record)
            except PendingIMDb as exc:
                print(exc)
                continue
            if execute:
                marker.touch(exist_ok=False)
                with page.expect_response(lambda r: r.request.method == 'POST' and
                        r.url.split('?')[0] == page.url.split('?')[0], timeout=60000) as sent:
                    submit.click(no_wait_after=True)
                print('Submission response', sent.value.status, flush=True)
                page.wait_for_timeout(4000)
                visit(page, 'https://musicbrainz.org/release-group/' + record[0] + '/edits', '#edits .edit-list')
                first = page.locator('#edits .edit-list').first
                if user not in first.inner_text() or record[4] not in first.inner_text():
                    sys.exit('Check latest edit manually before continuing.')
                print('Verified edit', first.locator('input[name$=".edit_id"]').input_value(), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        import traceback
        print([t.lineno for t in traceback.extract_tb(error.__traceback__) if t.filename == '<stdin>'])
        sys.exit(type(error).__name__ + (' ' + str(error) if isinstance(error, ValueError) else ''))
