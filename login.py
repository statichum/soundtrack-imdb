"""Interactive launch only. No changes to metadata or persistent session."""
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

HOSTS = {'musicbrainz.org', 'metabrainz.org'}
USER_AGENT = 'GateweaveSoundtracksBot/0.1 (https://github.com/statichum/soundtrack-imdb)'


def official(url):
    parsed = urlsplit(url)
    return parsed.scheme == 'https' and parsed.netloc in HOSTS


def check():
    probe = sys.argv[1:] == ['--probe']
    user = os.environ.get('MB_BOT_USERNAME', '').strip()
    password = '' if probe else Path('/run/secrets/bot_password').read_text().rstrip('\n')
    if not probe and (not user or not password):
        sys.exit('Set MB_BOT_USERNAME and MB_BOT_PASSWORD in .env first.')
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(user_agent=USER_AGENT, locale='en-US')
        page.route('**/*', lambda r: r.continue_() if official(r.request.url) else r.abort())
        page.goto('https://musicbrainz.org/login', wait_until='domcontentloaded', timeout=60000)
        field = page.locator('input[type=password]:visible')
        field.wait_for(timeout=20000)
        form = field.locator('xpath=ancestor::form[1]')
        name = form.locator('input:is([type=text],[type=email],[autocomplete=username],[name=username]):visible')
        if not official(page.url) or not official(form.evaluate('f => f.action')) or name.count() != 1:
            sys.exit('Unexpected login form. No credentials entered.')
        if probe:
            print('Official sign-in form found. No credentials entered.')
            return
        name.fill(user)
        field.fill(password)
        field.press('Enter')
        page.wait_for_url('https://musicbrainz.org/**', timeout=30000)
        page.locator('a[href*="/user/"]').filter(has_text=user).first.wait_for(state='attached',timeout=15000)
        print('MusicBrainz login verified. No edits submitted.')


if __name__ == '__main__':
    try:
        check()
    except Exception:
        sys.exit('Login check did not complete. Check account access, additional authentication or form changes.')
