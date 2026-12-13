"""Disposable Chromium exercise of the agreement, grant, veto and support workflows."""
import argparse
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from commonspring.app import create_app
from commonspring.demo import PASSWORD
from commonspring.protection import Protection
from tests.support import Clock


def setup(folder):
    # The synthetic demo contains a completed agreement with simulated awards.
    clock = Clock()
    app = create_app(Path(folder) / "demo.sqlite3", demo=True, clock=clock)
    service = app.state.service
    with service.db.transaction(True) as db:
        users = {email.split("@")[0]: key for key, email in db.execute("SELECT id,email FROM users")}
    keys = {}
    for name, member in users.items():
        key = service.protection.start(member, PASSWORD)["secret"]
        service.protection.verify(member, Protection.code(key, clock()//30), enroll=True)
        keys[name] = key
    clock.advance(31)
    return app, clock, keys


def button(page, text):
    return page.get_by_role("button", name=text, exact=True)


def press(page, text):
    button(page, text).click()


def link(page, text):
    page.get_by_role("link", name=text, exact=True).click()


def confirm(page, action):
    target = button(page, action)
    target.locator("xpath=ancestor::form").locator("input[type=checkbox][required]").check()
    target.click()


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url


def visit(page, url):
    if page.url == url:
        page.reload()
    else:
        page.goto(url)


def open_section(page, name):
    page.get_by_role("navigation", name="Agreement sections").get_by_role("link", name=name, exact=True).click()


def run_ui(base, browser, clock, keys):
    errors = []
    pages = {}
    for name in keys:
        page = browser.new_page(viewport={"width": 1370 if name in ("maya","nadia") else 320, "height": 820},
                                timezone_id="Asia/Jakarta", locale="en-GB")
        pages[name] = page
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("response", lambda r: errors.append(str(r.status)+" "+r.url) if r.status>=500 else None)
        page.set_default_timeout(7000)
        page.goto(base)
        page.get_by_label("Email", exact=True).fill(name+"@commonspring.test")
        page.get_by_label("Password", exact=True).fill(PASSWORD)
        page.locator("summary", has_text="Authenticator or recovery code").click()
        page.get_by_label("Code", exact=True).fill(Protection.code(keys[name], clock()//30))
        press(page, "Sign in")
        expect(page.locator(".fund-amount")).to_have_text("Rp2.450.000")
        link(page, "Agreements")
        expect(page.locator("main")).to_contain_text("Available to commit")
        expect(page.locator("main")).to_contain_text("Fictional example")
        fits(page)

    steward, applicant, donor, holder = (pages[x] for x in ("maya", "ben", "sari", "arif"))
    link(steward, "Draft an agreement")
    expect(steward.locator("main")).to_contain_text("Choose the terms")
    steward.get_by_role("combobox", name="Arrangement").select_option("personal")
    expect(steward.locator("input[name=veto]")).not_to_be_visible()
    steward.get_by_role("combobox", name="Arrangement").select_option("hybrid")
    steward.get_by_label("Personal share (%)").fill("80")
    steward.get_by_label("Allow a committed holder").check()
    press(steward, "Create draft")
    expect(steward.get_by_role("heading", name="Agreement terms")).to_be_visible()
    url = steward.url
    holder.goto(url)
    confirm(holder, "Commit my veto")
    expect(holder.locator("main")).to_contain_text("Your choice here · held")
    steward.reload()
    confirm(steward, "Finalize for acceptance")
    expect(button(steward, "Accept agreement")).to_be_visible()
    for page in pages.values():
        visit(page, url)
        expect(button(page, "Accept agreement")).to_be_visible()
        expect(page.locator("main")).to_contain_text("6 members and 1 committed veto")
        fits(page)
        confirm(page, "Accept agreement")
        expect(page.locator("main")).to_contain_text("You accepted this version.")
    steward.reload()
    confirm(steward, "Activate agreement")
    expect(steward.locator(".period-nav")).to_contain_text("Requests")
    print("PASS: hybrid drafting, exclusive commitment, six acceptances and activation", flush=True)

    donor.reload()
    open_section(donor, "Funds and payments")
    donor.get_by_label("Deposit amount").fill("1000001")
    expect(donor.locator("output")).to_contain_text("Rp800.000 personal · Rp200.001 shared")
    confirm(donor, "Record simulated deposit")
    expect(donor.locator("main")).to_contain_text("Original split · Rp800.000 personal · Rp200.001 shared · Rp0 fee")
    fits(donor)
    applicant.reload()
    open_section(applicant, "Ask for support")
    applicant.get_by_label("Explain the need").fill("A synthetic housing expense.")
    applicant.get_by_label("Private evidence or alternative").fill("FICTIONAL-PRIVATE-EVIDENCE")
    applicant.get_by_label("Target amount").fill("500000")
    applicant.get_by_label("Shared grant requested").fill("200000")
    applicant.get_by_label("A partial payment").check()
    applicant.get_by_label("Minimum useful payment").fill("300000")
    fits(applicant)
    confirm(applicant, "Save request")
    expect(applicant.locator("main")).to_contain_text("Evidence · pending")
    support = applicant.url
    steward.goto(support)
    press(steward, "Read private evidence")
    expect(steward.get_by_role("dialog")).to_contain_text("FICTIONAL-PRIVATE-EVIDENCE")
    steward.keyboard.press("Escape")
    steward.get_by_label("Evidence assessment").select_option("verify")
    steward.get_by_label("Review reason").fill("Expense period and alternative statement checked.")
    press(steward, "Record assessment")
    expect(steward.locator("main")).to_contain_text("Evidence · verified")
    donor.goto(support)
    expect(donor.locator("main")).not_to_contain_text("FICTIONAL-PRIVATE-EVIDENCE")
    expect(button(donor, "Read private evidence")).to_have_count(0)
    donor.get_by_label("My total pledge").fill("300000")
    expect(donor.locator("output")).to_contain_text("Rp500.000")
    # An expired proof must leave the entered pledge unposted. A fresh challenge
    # keeps the form intact and still requires a separate, deliberate confirmation.
    clock.advance(301)
    confirm(donor, "Confirm pledge")
    expect(donor.locator(".field-error:visible")).to_contain_text("verify your authenticator")
    expect(donor.locator("main")).not_to_contain_text("My gift · Rp300.000 · reserved")
    for name in ("sari", "arif", "ben", "maya", "nadia"):
        page = pages[name]
        if page is not donor:
            visit(page, support)
        expect(page.get_by_role("heading", name="Support requests")).to_be_visible()
        press(page, "Verify my authenticator")
        dialog = page.get_by_role("dialog")
        expect(dialog).to_be_visible()
        dialog.get_by_label("Current password").fill(PASSWORD)
        dialog.get_by_label("Authenticator code").fill(Protection.code(keys[name], clock()//30))
        press(dialog, "Verify for five minutes")
        expect(dialog).not_to_be_visible()
    expect(donor.get_by_label("My total pledge")).to_have_value("300000")
    confirm(donor, "Confirm pledge")
    expect(donor.locator("main")).to_contain_text("My gift · Rp300.000 · reserved")
    print("PASS: 320px deposit split, private evidence, independent verification, expired proof, reauthentication and pledge preview", flush=True)

    for page in pages.values():
        if page is applicant:
            continue
        visit(page, support)
        choice = "no" if page is holder else "yes"
        page.get_by_label("My private ballot").select_option(choice)
        press(page, "Record ballot")
        expect(page.locator("main")).to_contain_text("Your ballot · "+choice)
    holder.reload()
    press(holder, "Close vote")
    expect(holder.locator("main")).to_contain_text("4 yes · 1 no")
    holder.locator("summary",has_text="Consider blocking").click()
    holder.get_by_label("Private explanation").fill("Fictional exercise under the agreed procedure.")
    fits(holder)
    confirm(holder, "Exercise absolute veto")
    expect(holder.locator("main")).to_contain_text("Shared grant blocked by veto")
    applicant.reload()
    confirm(applicant, "Finalize funding")
    expect(applicant.locator("main")).to_contain_text("Support payout · Rp300.000")
    for name in ("maya","nadia"):
        page = pages[name]
        visit(page, applicant.url)
        confirm(page, "Authorize payout")
        expect(page.locator("main")).to_contain_text("signed by you")
    donor.goto(applicant.url)
    expect(donor.locator(".period-summary").first).to_contain_text("Gifts paidRp300.000")
    expect(donor.locator(".period-summary").first).to_contain_text("AvailableRp500.000")
    expect(donor.locator(".period-summary").nth(1)).to_contain_text("Rp200.001")
    print("PASS: ordinary ballots, blocking veto, accepted partial funding and two independent payment signatures", flush=True)

    applicant.goto(support)
    press(applicant, "Open a private dispute")
    applicant.get_by_label("Allegation to share").fill("Please recheck the accepted deadlines.")
    applicant.get_by_label("Confidential concern").fill("Request an independent procedure review.")
    applicant.get_by_label("Requested remedy").fill("Explain the decision.")
    applicant.get_by_label("Supporting statements").fill("Synthetic timeline and request outcome.")
    press(applicant, "File private case")
    expect(applicant.get_by_role("heading",name="Case timeline")).to_be_visible()
    fits(applicant)
    print("PASS: linked private dispute without spending a veto", flush=True)
    expect(applicant.locator("main")).to_contain_text("Unresolved · independent review needed")
    link(donor, "Our circle")
    press(donor, "Leave this circle")
    press(donor.get_by_role("dialog"), "Leave circle")
    expect(donor.get_by_role("heading", name="Start your first circle")).to_be_visible()
    link(donor, "Cases")
    link(donor, "Agreements and settlement")
    donor.locator(".period-entry", has_text="Hybrid").get_by_role("link").click()
    open_section(donor, "Funds and payments")
    donor.get_by_label("Personal settlement").fill("500000")
    confirm(donor, "Request settlement")
    expect(donor.locator("main")).to_contain_text("Balance settlement · Rp500.000")
    fits(donor)
    for name in ("maya","nadia"):
        page = pages[name]
        visit(page, donor.url)
        confirm(page, "Authorize payout")
        expect(page.locator(".period-record", has_text="Balance settlement")).to_contain_text("signed by you")
    donor.reload()
    expect(donor.locator(".period-summary").first).to_contain_text("AvailableRp0")
    expect(donor.locator(".period-summary").first).to_contain_text("WithdrawnRp500.000")
    print("PASS: former member settlement and independent signatures", flush=True)
    link(holder, "Agreements")
    link(holder, "Compare scenarios")
    press(holder, "Compare scenarios")
    expect(holder.locator("#period-results .period-record")).to_have_count(15)
    holder.locator("#period-results summary").first.click()
    expect(holder.locator("#period-results details").first).to_contain_text("Median payment eligibility")
    fits(holder)
    print("PASS: fifteen synthetic comparisons and recipient outcomes at 320px", flush=True)
    assert not errors, errors
    print(f"Browser checks passed with Chromium {browser.version}.",flush=True)


def run(config):
    if "executablePath" in config:
        config["executable_path"] = config.pop("executablePath")
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        app, clock, keys = setup(folder)
        sock.bind(("127.0.0.1",0))
        base = "http://127.0.0.1:"+str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False))
        thread = threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.04)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(**config)
                try:
                    run_ui(base, browser, clock, keys)
                finally:
                    browser.close()
        finally:
            server.should_exit=True
            thread.join(timeout=10)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser-config",type=Path)
    args=parser.parse_args()
    run(json.loads(args.browser_config.read_text()) if args.browser_config else {})
