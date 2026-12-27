"""Poll the signed-in editor history. Never post to MusicBrainz."""
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def discord(message=None):
    url = Path('/run/secrets/discord_url').read_text().strip()
    if not re.fullmatch(r'https://discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w.-]+', url):
        raise ValueError('Invalid webhook format')
    data = None
    if message:
        label = os.getenv('HOSTNAME_LABEL', '').strip()[:80]
        content = (f'[{label}] ' if label else '') + message
        data = json.dumps({'content': content, 'allowed_mentions': {'parse': []}}).encode()
    req = Request(url + ('?wait=true' if data else ''), data=data,
                  headers={'Content-Type': 'application/json', 'User-Agent': 'GateweaveSoundtracksBot/0.1'})
    with build_opener(NoRedirect).open(req, timeout=20) as response:
        if not json.load(response).get('id'):
            raise ValueError('No Discord receipt')


def update(row, user, state, send):
    edit = row['id']
    if not re.fullmatch('[0-9]+', edit):
        raise ValueError('Unknown edit')
    tally = row['tally'].lower()
    match = re.search(r'(\d+)\s+no\b', tally)
    if not match and 'automatically applied' not in tally:
        raise ValueError('Missing vote tally')
    count = int(match[1]) if match else 0
    previous = state.get(edit, {'notes': [], 'no': 0})
    seen = set(previous['notes'])
    new = []
    for path, author in row['notes']:
        note = re.fullmatch(r'/edit-note/(\d+)', path)
        if not note or not author.startswith('/user/'):
            raise ValueError('Unknown edit note')
        if note[1] not in seen and unquote(author[6:]).casefold() != user.casefold():
            new.append(note[1])
        seen.add(note[1])
    changes = []
    if new:
        changes.append(f'{len(new)} new edit note' + ('s' if len(new) > 1 else ''))
    if count > previous['no']:
        changes.append(f"{count - previous['no']} new No vote" +
                       ('s' if count - previous['no'] > 1 else '') + f' ({count} total)')
    if changes:
        send(f"MusicBrainz edit #{edit} · " + ' · '.join(changes) +
             f'\n<https://musicbrainz.org/edit/{edit}>')
    state[edit] = {'notes': sorted(seen), 'no': count}


EXTRACT = r'''els => els.map(e => ({
    id: e.querySelector('input[name$=".edit_id"]').value,
    tally: e.querySelector('.vote-count').textContent,
    notes: Array.from(e.querySelectorAll('.edit-note[id]')).filter(n => !n.querySelector('.deleted-note'))
      .map(n => [n.querySelector('h3 a.date').pathname,n.querySelector('h3 a[href^="/user/"]').pathname])
}))'''


def poll(page, user, path):
    state = json.loads(path.read_text()) if path.exists() else {}
    ids = set()
    url = 'https://musicbrainz.org/user/' + quote(user, safe='') + '/edits'
    for number in range(1, 10001):
        time.sleep(2)
        response = page.goto(f'{url}?page={number}', wait_until='domcontentloaded', timeout=90000)
        if not response.ok or not page.locator('a[href^="/logout"]').count():
            raise RuntimeError('History unavailable')
        count = page.locator('.search-toggle strong').first.inner_text(timeout=10000)
        rows = page.locator('#edits .edit-list').evaluate_all(EXTRACT)
        if not rows and not re.search(r'Found 0 edits', count):
            raise ValueError('Missing edits')
        for row in rows:
            if row['id'] in ids:
                raise RuntimeError('Page changed during scan')
            ids.add(row['id'])
            update(row, user, state, discord)
            tmp = path.with_suffix('.tmp')
            tmp.write_text(json.dumps(state))
            tmp.replace(path)
        total = int(re.search(r'[\d,]+', count)[0].replace(',', ''))
        if len(ids) >= total and 'at least' not in count:
            print(f'Checked {len(ids)} edits', flush=True)
            path.with_suffix('.ok').touch()
            return
    raise RuntimeError('History too large')


def main():
    from login import session
    if sys.argv[1:] == ['--verify']:
        discord()
        print('Webhook verified without sending a message.')
        return
    failures = 0
    while True:
        try:
            with session() as (page, user):
                path = Path('/state') / (quote(user, safe='') + '.json')
                while True:
                    poll(page, user, path)
                    failures = 0
                    time.sleep(1800)
        except (Exception, SystemExit) as exc:
            failures += 1
            print('Check failed:', type(exc).__name__, flush=True)
            if failures == 3:
                try:
                    discord('MusicBrainz feedback monitor failed three checks. Please check the bot’s edit history manually.')
                except Exception:
                    print('Could not deliver monitor warning.', flush=True)
            time.sleep(1800)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        sys.exit('Monitor failed: ' + type(error).__name__)
