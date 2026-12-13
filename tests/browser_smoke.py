"""Optional end-to-end checks against a disposable local app and demo database.

Run from the project root: python tests/browser_smoke.py
Requires requirements-browser.txt and `python -m playwright install chromium`.
"""

import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from browser_release import check_release_views


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screenshots', type=Path, help='Optional screenshot output directory.')
    parser.add_argument('--browser-config', type=Path,
                        help='Optional JSON with executablePath and args for an installed Chromium.')
    args = parser.parse_args()
    launch = {'headless': True}
    if args.browser_config:
        config = json.loads(args.browser_config.read_text())
        launch.update(executable_path=config['executablePath'], args=config.get('args', []))
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with socket.socket() as port_picker:
        port_picker.bind(('127.0.0.1', 0))
        port = port_picker.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    with tempfile.TemporaryDirectory(prefix='commonspring-browser-') as temp:
        with open(Path(temp) / 'server.log', 'w+') as log:
            server = subprocess.Popen([
                sys.executable, str(ROOT / 'run.py'), '--demo', '--port', str(port),
                '--database', str(Path(temp) / 'demo.sqlite3')
            ], cwd=ROOT, stdout=log, stderr=log)
            try:
                for _ in range(100):
                    if server.poll() is not None:
                        log.seek(0)
                        raise RuntimeError('Test server failed: ' + log.read())
                    try:
                        with urlopen(base + '/api/health', timeout=1) as response:
                            if response.status == 200:
                                break
                    except OSError:
                        time.sleep(.2)
                else:
                    raise RuntimeError('Test server did not become ready.')
                run_browser(base, launch, args.screenshots)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def run_browser(base, launch, screenshots):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**launch)
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 1080},
                                    locale='en-GB', timezone_id='Asia/Jakarta')
            page.set_default_timeout(10000)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('response', lambda response: errors.append(f'HTTP {response.status}: {response.url}')
                    if response.status >= 500 else None)

            def screenshot(name):
                if screenshots:
                    page.screenshot(path=str(screenshots / name), full_page=True)

            import sys
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
            from commonspring.protection import Protection
            authenticators={}
            last_step={}
            def next_code(name):
                step=int(time.time())//30
                while step<=last_step.get(name,-1):
                    time.sleep(.3)
                    step=int(time.time())//30
                last_step[name]=step
                return Protection.code(authenticators[name],step)

            def sign_in(name):
                if page.get_by_role('button', name='Sign out', exact=True).count():
                    page.get_by_role('button', name='Sign out', exact=True).click()
                expect(page.get_by_role('heading', name='Welcome to your circle.')).to_be_visible()
                if name in authenticators:
                    page.get_by_label('Email',exact=True).fill(name+'@commonspring.test')
                    page.get_by_label('Password',exact=True).fill('CommonspringDemo1!')
                    page.locator('summary',has_text='Authenticator or recovery code').click()
                    page.get_by_label('Code',exact=True).fill(next_code(name))
                    page.get_by_role('button',name='Sign in',exact=True).click()
                else:
                    page.locator(f'[data-action="demo-login"][data-email="{name}@commonspring.test"]').click()
                expect(page.get_by_role('heading', name='Our shared safety net.')).to_be_visible()

                if name in ('maya','nadia') and name not in authenticators:
                    go('security')
                    page.locator('form[data-api="/security/enroll"]').get_by_label('Current password').fill('CommonspringDemo1!')
                    page.get_by_role('button',name='Set up authenticator').click()
                    dlg=page.get_by_role('dialog')
                    authenticators[name]=dlg.locator('code').inner_text()
                    dlg.get_by_label('Current password').fill('CommonspringDemo1!')
                    dlg.get_by_label('Authenticator code').fill(next_code(name))
                    dlg.get_by_role('button',name='Confirm enrollment').click()
                    expect(dlg.get_by_text('One-use recovery codes',exact=True)).to_be_visible()
                    page.keyboard.press('Escape')
                    go('overview')

            def go(section):
                page.locator(f'.nav a[href="#{section}"]').click()

            def open_request(title):
                go('requests')
                page.locator('.request-card').filter(has=page.get_by_role('heading', name=title, exact=True)).get_by_role('link').click()
                expect(page.get_by_role('heading', name=title, exact=True)).to_be_visible()

            page.goto(base)
            sign_in('maya')
            expect(page.locator('.fund-amount')).to_have_text('Rp2.450.000')
            screenshot('desktop-overview.png')
            page.get_by_role('button', name='Contribute', exact=True).click()
            page.get_by_label('Contribution amount (Rp)').fill('100000')
            page.get_by_role('button', name='Record contribution', exact=True).click()
            expect(page.locator('.fund-amount')).to_have_text('Rp2.550.000')
            go('ledger')
            expect(page.locator('tbody tr')).to_have_count(7)
            with page.expect_download() as download_info:
                page.get_by_role('link', name='Export CSV').click()
            download = download_info.value
            assert download.failure() is None
            assert '100000' in Path(download.path()).read_text()
            print('PASS: login, persisted contribution, ledger, and CSV download', flush=True)

            title = 'Supporting a family through recovery'
            for member in ('ben', 'sari'):
                sign_in(member)
                open_request(title)
                expect(page.get_by_role('heading', name='Private clarification')).to_have_count(0)
                page.get_by_role('button', name='Support', exact=True).click()
                expect(page.get_by_role('button', name='Support', exact=True)).to_have_attribute('aria-pressed', 'true')
            page.get_by_role('button', name='Finalize decision', exact=True).click()
            page.locator('dialog').get_by_role('button', name='Finalize decision', exact=True).click()
            expect(page.locator('.detail-header .pill')).to_have_text('Funds reserved')
            sign_in('maya')
            open_request(title)
            expect(page.get_by_role('heading', name='Private clarification')).to_be_visible()
            page.get_by_role('button', name='Propose simulated payout').click()
            page.get_by_role('button', name='Propose payout', exact=True).click()
            expect(page.get_by_text('Signed by Maya Putri (1/2)')).to_be_visible()
            expect(page.get_by_role('button', name='Execute simulated action')).to_have_count(0)
            sign_in('nadia')
            open_request(title)
            page.get_by_role('button', name='Approve exact proposal').click()
            page.get_by_role('button', name='Sign proposal', exact=True).click()
            page.get_by_role('button', name='Execute simulated action').click()
            page.get_by_role('button', name='Execute action', exact=True).click()
            expect(page.locator('.detail-header .pill')).to_have_text('Paid · simulated')
            go('overview')
            expect(page.locator('.fund-amount')).to_have_text('Rp1.350.000')
            print('PASS: member voting, finalization, reservation, and steward payout', flush=True)

            sign_in('arif')
            page.get_by_role('button', name='Request help', exact=True).click()
            page.get_by_label('A short title').fill('Transit help <b>demo</b>')
            page.get_by_label('Amount requested (Rp)').fill('200000')
            page.get_by_label('Category', exact=True).select_option('Other')
            page.get_by_label('Summary for the circle').fill('Temporary transport support for this fictional household.')
            page.get_by_label('Private details (optional)').fill('PRIVATE-BROWSER-NOTE')
            page.get_by_role('button', name='Submit request', exact=True).click()
            expect(page.get_by_role('heading', name='Transit help <b>demo</b>', exact=True)).to_be_visible()
            assert page.locator('h1 b').count() == 0
            page.get_by_label('Your message', exact=True).fill('PRIVATE-BROWSER-COMMENT')
            page.get_by_label('Message visibility').select_option('private')
            page.get_by_role('button', name='Post message').click()
            expect(page.locator('.comment').filter(has_text='PRIVATE-BROWSER-COMMENT')).to_be_visible()
            sign_in('ben')
            open_request('Transit help <b>demo</b>')
            assert 'PRIVATE-BROWSER' not in page.locator('body').inner_text()
            page.get_by_label('Your message', exact=True).fill('A public question about the requested support.')
            page.get_by_role('button', name='Post message').click()
            expect(page.locator('.comment').filter(has_text='A public question')).to_be_visible()
            print('PASS: request submission, escaped text, private clarification, and discussion', flush=True)

            go('simulator')
            page.get_by_role('button', name='Run scenario').click()
            expect(page.get_by_role('heading', name='Month by month')).to_be_visible()
            expect(page.locator('#scenario-results tbody tr')).to_have_count(12)
            screenshot('desktop-simulator.png')
            page.set_viewport_size({'width': 390, 'height': 844})
            for section in ('overview', 'requests', 'ledger', 'circle', 'simulator'):
                go(section)
                expect(page.locator(f'.nav a[href="#{section}"]')).to_have_attribute('aria-current', 'page')
                screenshot(f'mobile-{section}.png')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), section + ' overflows'
            print('PASS: simulator and five mobile views without page overflow', flush=True)

            page.set_viewport_size({'width': 1440, 'height': 1080})
            check_release_views(page, sign_in, go, screenshot)
            page.get_by_role('button', name='Sign out', exact=True).click()
            page.get_by_role('button', name='Create an account', exact=True).click()
            page.get_by_label('Your name').fill('Nora Demo')
            page.get_by_label('Email', exact=True).fill('nora@example.test')
            page.get_by_label('Password', exact=True).fill('BrowserTestPassword1!')
            page.get_by_role('button', name='Create account', exact=True).click()
            expect(page.get_by_role('heading', name='Start your first circle')).to_be_visible()
            page.get_by_role('button', name='Create a circle', exact=True).first.click()
            page.get_by_label('Circle name', exact=True).fill('Browser test circle')
            page.get_by_label('What brings you together?').fill('A disposable group for checking invitations and shared rules.')
            page.get_by_role('button', name='Review agreement').click()
            page.locator('dialog summary').click()
            expect(page.locator('dialog')).to_contain_text('Stewards never appoint a reviewer')
            page.locator('dialog input[name="accept_rules"]').check()
            page.get_by_role('button', name='Create circle', exact=True).click()
            expect(page.get_by_role('heading', name='Our circle, our agreement.')).to_be_visible()
            page.get_by_role('button', name='Invite a member').click()
            invite = page.locator('.invite-token').inner_text()
            page.get_by_role('button', name='Close dialog').click()
            sign_in('maya')
            page.goto(invite)
            expect(page.get_by_role('button', name='Join the circle')).to_be_visible()
            page.locator('input[name="accept_rules"]').check()
            page.get_by_role('button', name='Join the circle').click()
            expect(page.locator('.fund-amount')).to_have_text('Rp0')
            expect(page.get_by_text('2 members', exact=True)).to_be_visible()
            go('circle')
            with page.expect_download() as agreement_file:
                page.get_by_role('link',name='Download text').click()
            doc=Path(agreement_file.value.path()).read_text()
            assert 'Agreement version 3' in doc and 'Your recorded acceptance (UTC)' in doc
            print('PASS: registration, circle creation, invitation, charter acceptance and download', flush=True)
            assert not errors, '\n'.join(errors)
            print(f'Browser checks passed: Chromium {browser.version}; no uncaught JavaScript or HTTP 5xx errors.', flush=True)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
