"""Interactive launch only. No changes to metadata or persistent session."""
from contextlib import contextmanager
import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from playwright.sync_api import sync_playwright

HOSTS = {'musicbrainz.org', 'metabrainz.org'}
USER_AGENT = 'GateweaveSoundtracksBot/0.1 (https://github.com/statichum/soundtrack-imdb)'


def official(url):
    parsed = urlsplit(url)
    return parsed.scheme == 'https' and parsed.netloc in HOSTS


@contextmanager
def session():
    probe = sys.argv[1:] == ['--probe']
    user = os.environ.get('MB_BOT_USERNAME', '').strip()
    password = '' if probe else Path('/run/secrets/bot_password').read_text().rstrip('\n')
    if not probe and (not user or not password):
        sys.exit('Set MB_BOT_USERNAME and MB_BOT_PASSWORD in .env first.')
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(user_agent=USER_AGENT, locale='en-US')
        page.route('**/*', lambda r: r.continue_() if official(r.request.url) or (r.request.method == 'GET' and r.request.url.startswith('https://static.metabrainz.org/')) else r.abort())
        def status(response):
            if response.request.resource_type == 'document' and official(response.url):
                print(urlsplit(response.url).hostname, response.status, flush=True)

        page.on('response', status)
        page.goto('https://musicbrainz.org/login', wait_until='domcontentloaded', timeout=60000)
        print('Looking for login form', flush=True)
        field = page.locator('input[type=password]:visible')
        field.wait_for(timeout=20000)
        form = field.locator('xpath=ancestor::form[1]')
        name = form.locator('input:is([type=text],[type=email],[autocomplete=username],[name=username]):visible')
        if not official(page.url) or not official(form.evaluate('f => f.action')) or name.count() != 1:
            sys.exit('Unexpected login form. No credentials entered.')
        if probe:
            print('Official sign-in form found. No credentials entered.')
            yield page, user
            return
        name.fill(user)
        field.fill(password)
        print('Submitting login once', flush=True)
        field.press('Enter', no_wait_after=True)
        page.wait_for_url(lambda url: urlsplit(url).hostname == 'musicbrainz.org' or
                          urlsplit(url).path == '/oauth2/authorize', wait_until='domcontentloaded', timeout=75000)
        target = urlsplit(page.url)
        if target.hostname == 'metabrainz.org':
            params = parse_qs(target.query)
            if (params.get('scope') != ['profile'] or
                    params.get('redirect_uri') != ['https://musicbrainz.org/metabrainz/oauth2/callback'] or
                    params.get('client_id') != ['Xe88DZesznjEzGaxAjBZYfqI']):
                sys.exit('Unexpected OAuth request.')
            page.get_by_role('button', name='Allow access', exact=True).click(timeout=20000)
        try:
            page.wait_for_url('https://musicbrainz.org/**', timeout=75000, wait_until='commit')
        except Exception:
            for phrase in ('invalid', 'incorrect', 'two-factor', 'verification code', 'authorize', 'captcha', 'too many', 'confirm your', 'security code', 'password reset', 'temporarily unavailable'):
                if phrase in page.locator('body').inner_text().lower():
                    print('Sign-in prompt:', phrase, flush=True)
            raise
        print('Checking for signed-in editor', flush=True)
        page.locator('a[href^="/logout"]').first.wait_for(state='attached', timeout=45000)
        paths = page.locator('a[href^="/user/"]').evaluate_all(
            'links => links.map(a => a.pathname)')
        if not any(unquote(path).casefold() == '/user/' + user.casefold() for path in paths):
            sys.exit('Authenticated, but the expected editor profile was not found.')
        print('MusicBrainz login verified. No edits submitted.', flush=True)
        yield page, user


if __name__ == '__main__':
    try:
        with session():
            pass
    except Exception:
        sys.exit('Login check did not complete. Check account access, additional authentication or form changes.')
