"""Disposable Chromium exercise of the agreement, assessment, opt-out and closure workflows."""
import argparse
from contextlib import contextmanager
import os
from unittest.mock import patch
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
from commonspring import worker, terms, limits
from commonspring.demo import PASSWORD
from commonspring.protection import Protection
from tests.provider_fixture import World
from tests.support import Clock, PASSWORD_HASH, PASSWORD as TEST_PASSWORD


def setup(folder):
    clock = Clock()
    app = create_app(Path(folder) / "demo.sqlite3", demo=True, clock=clock)
    service = app.state.service
    with service.db.transaction(True) as db:
        users = {email.split("@")[0]: key for key, email in db.execute("SELECT id,email FROM users WHERE id IN (SELECT user_id FROM memberships WHERE active)")}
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


def run_ui(base, browser, clock, keys, app):
    errors, pages = [], {}
    day = 86400
    for name in keys:
        page = browser.new_page(viewport={"width": 1370 if name in ("maya","nadia") else 320, "height": 820},
                                timezone_id="Asia/Jakarta", locale="en-GB")
        pages[name] = page
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("response", lambda r: errors.append(str(r.status)+" "+r.url) if r.status>=500 else None)
        page.set_default_timeout(7000)

    def login(name, url):
        # A new TOTP login after each multi-day clock jump. Real session expiry is retained.
        page = pages[name]
        visit(page,url)
        page.get_by_label("Email", exact=True).fill(name+"@commonspring.test")
        page.get_by_label("Password", exact=True).fill(PASSWORD)
        page.locator("summary", has_text="Authenticator or recovery code").click()
        page.get_by_label("Code", exact=True).fill(Protection.code(keys[name], clock()//30))
        press(page, "Sign in")
        expect(page.get_by_role("button",name="Sign out")).to_be_visible()
        return page

    for name in keys:
        page=login(name,base)
        expect(page.locator(".fund-amount")).to_have_text("Rp2.450.000")
        link(page,"Agreements")
        expect(page.locator("main")).to_contain_text("No agreements here yet")
        fits(page)

    steward, applicant, donor, exempt = (pages[x] for x in ("maya", "ben", "sari", "arif"))
    link(steward, "Draft an agreement")
    steward.get_by_label("Agreement policy").select_option("5")
    steward.get_by_role("combobox", name="Arrangement").select_option("personal")
    expect(steward.locator("input[name=opt_out_hours]")).not_to_be_visible()
    steward.get_by_role("combobox", name="Arrangement").select_option("hybrid")
    steward.get_by_label("Personal share (%)").fill("80")
    expect(steward.locator("input[name=voting_hours]")).to_have_value("168")
    press(steward, "Create draft")
    expect(steward.get_by_role("heading", name="Agreement terms")).to_be_visible()
    url = steward.url
    confirm(steward, "Finalize for acceptance")
    expect(button(steward, "Accept agreement")).to_be_visible()
    for page in pages.values():
        visit(page, url)
        expect(page.locator("main")).to_contain_text("Voting no or missing a vote")
        expect(page.locator("main")).to_contain_text("Rp180,000")
        fits(page)
        confirm(page, "Accept agreement")
        expect(page.locator("main")).to_contain_text("You accepted this version.")
    steward.reload()
    confirm(steward, "Activate agreement")
    expect(steward.locator(".period-nav")).to_contain_text("Requests")
    expect(steward.locator("main")).to_contain_text("My opt-out · 1 available")
    print("PASS: hybrid drafting, informed acceptance by six members and activation", flush=True)

    funds, support = url+"/funds", url+"/support"
    for name,page in pages.items():
        visit(page,funds)
        if name=="lila":
            page.locator("summary",has_text="Top up without committing").click()
            page.get_by_label("Wallet top-up").fill("100001")
            confirm(page,"Record wallet top-up")
            expect(page.locator("main")).to_contain_text("Rp100.001 personal · Rp0 committed")
            page.locator("summary",has_text="Commit existing").click()
            page.get_by_label("Commitment amount").fill("100001")
            confirm(page,"Commit funds")
            expect(page.locator("main")).to_contain_text("Personally availableRp0")
        else:
            page.get_by_label("Deposit amount").fill("500001")
            expect(page.locator("output")).to_contain_text("Rp400.000 personal · Rp100.001 committed")
            confirm(page, "Record simulated deposit")
            expect(page.locator("main")).to_contain_text("Fee Rp0 · net Rp500.001 · Rp400.000 personal · Rp100.001 committed")
        expect(page.locator("main")).to_contain_text("Still committedRp100.001")
        fits(page)
    donor.reload()
    expect(donor.locator("main")).to_contain_text("Total remainingRp600.006")
    print("PASS: hybrid and explicit wallet commitments preserve each owner's available amount",flush=True)

    def request(page, category):
        return page.locator(".period-request").filter(has_text="Synthetic "+category+" expense")

    def apply(category,target,minimum):
        visit(applicant,url+"/ask")
        applicant.get_by_label("Need category").select_option(category)
        applicant.get_by_label("Explain the need").fill("Synthetic "+category+" expense.")
        applicant.get_by_label("Private evidence or alternative").fill("FICTIONAL-PRIVATE-EVIDENCE")
        applicant.get_by_label("Target amount").fill(str(target))
        applicant.get_by_label("Shared grant requested").fill(str(target))
        if minimum<target:
            applicant.get_by_label("A partial payment").check()
            applicant.get_by_label("Minimum useful payment").fill(str(minimum))
        fits(applicant)
        confirm(applicant,"Save request")
        expect(request(applicant,category)).to_contain_text("Evidence · pending")
        visit(steward,support)
        current=request(steward,category)
        if category=="Housing":
            press(current,"Read private evidence")
            expect(steward.get_by_role("dialog")).to_contain_text("FICTIONAL-PRIVATE-EVIDENCE")
            steward.keyboard.press("Escape")
        current.get_by_label("Evidence assessment").select_option("verify")
        current.get_by_label("Review reason").fill("Expense period and alternative statement checked.")
        press(current,"Record assessment")
        expect(current).to_contain_text("Evidence · verified")
        expect(current).to_contain_text("Vote closes")
        expect(current).to_contain_text("Opt-out closes")
        expect(current).to_contain_text("Asia/Jakarta")

    # Four simultaneous applications, one verified, frozen assessment for each.
    apply("Housing",120000,100000)
    apply("Education",60000,60000)
    apply("Essentials",120000,120000)
    apply("Health",90000,90000)
    for name,page in pages.items():
        if name=="ben":
            continue
        visit(page,support)
        expect(request(page,"Housing")).to_contain_text("Funding roster6")
        expect(request(page,"Housing")).to_contain_text("My proposed deductionRp20.000")
        if name in ("sari","arif"):
            expect(page.locator("main")).not_to_contain_text("FICTIONAL-PRIVATE-EVIDENCE")
            expect(button(page,"Read private evidence")).to_have_count(0)
        for category in ("Health","Essentials","Housing"):
            current=request(page,category)
            choice="no" if name=="lila" else "yes"
            current.get_by_label("My private ballot").select_option(choice)
            press(current,"Record ballot")
            expect(current).to_contain_text("Your ballot · "+choice)
        if name=="arif":
            current=request(page,"Education")
            current.get_by_label("My private ballot").select_option("abstain")
            press(current,"Record ballot")
            expect(current).to_contain_text("Your ballot · abstain")
        fits(page)
    exempt.reload()
    expect(request(exempt,"Housing")).to_contain_text("4 yes · 1 no")
    expect(button(exempt,"Close vote")).to_have_count(0)
    confirm(request(exempt,"Housing"),"Opt out of my share")
    expect(request(exempt,"Housing")).to_contain_text("Reserved for this request")
    expect(request(exempt,"Housing")).to_contain_text("My proposed deductionRp0")
    expect(button(request(exempt,"Essentials"),"Opt out of my share")).to_have_count(0)
    applicant.reload()
    expect(button(applicant,"Finalize funding")).to_have_count(0)
    expect(request(applicant,"Housing")).not_to_contain_text("Arif")
    print("PASS: concurrent applications, private evidence, ballot secrecy, no early close, positive voter exemption and single use",flush=True)

    clock.advance(6*day)
    # Drain only the test adapter. A reminder leaves missing ballots untouched.
    for _ in range(4):
        worker.tick(app.state.service, app.state.payments, app.state.recon)
    login("sari",funds)
    press(donor,"Notifications")
    notice=donor.get_by_role("dialog").get_by_role("button",name="Voting closes soon",exact=False)
    expect(notice).to_contain_text("Test delivery delivered")
    notice.click()
    expect(request(donor,"Education")).to_contain_text("4 yet to vote")
    print("PASS: bounded local delivery, authenticated reminder link and no default ballot",flush=True)
    clock.advance(day)
    login("sari",support)
    expect(request(donor,"Housing")).to_contain_text("Approved · opt-out window open")
    expect(request(donor,"Education")).to_contain_text("Expired without quorum")
    expect(request(donor,"Education")).to_contain_text("1 abstain · 4 did not vote")
    confirm(request(donor,"Essentials"),"Opt out of my share")
    expect(request(donor,"Essentials")).to_contain_text("Reserved for this request")
    login("ben",support)
    expect(button(applicant,"Finalize funding")).to_have_count(0)
    print("PASS: seven-day close, no quorum distinct from rejection, post-vote exemption and blocked early payment",flush=True)

    clock.advance(2*day)
    for name in ("arif","ben","maya","nadia","sari"):
        login(name,support)
    due=request(applicant,"Essentials")
    expect(due).to_contain_text("Payment blocked. Another Rp20.000")
    expect(button(due,"Finalize funding")).to_have_count(0)
    expect(request(applicant,"Housing")).to_contain_text("Help from othersRp80.000")
    expect(request(applicant,"Housing")).to_contain_text("Minimum reached")
    optional=request(exempt,"Essentials")
    optional.get_by_label("My total pledge").fill("20000")
    expect(optional.locator("output")).to_contain_text("Rp380.000")
    clock.advance(301)
    confirm(optional,"Confirm pledge")
    expect(optional.locator(".field-error:visible")).to_contain_text("verify your authenticator")
    expect(optional).not_to_contain_text("My gift · Rp20.000 · reserved")
    for name in ("arif","ben","maya","nadia","sari"):
        page=pages[name]
        press(page,"Verify my authenticator")
        dialog=page.get_by_role("dialog")
        dialog.get_by_label("Current password").fill(PASSWORD)
        dialog.get_by_label("Authenticator code").fill(Protection.code(keys[name],clock()//30))
        press(dialog,"Verify for five minutes")
        expect(dialog).not_to_be_visible()
    expect(optional.get_by_label("My total pledge")).to_have_value("20000")
    confirm(optional,"Confirm pledge")
    expect(optional).to_contain_text("My gift · Rp20.000 · reserved")
    print("PASS: minimum blocks unfunded payment, expired MFA and explicit additional gift",flush=True)

    def settle(category,amount,wallet=False):
        visit(applicant,support)
        current=request(applicant,category)
        if wallet:
            current.get_by_label("Receive support in").select_option("wallet")
        confirm(current,"Finalize funding")
        title="Support payout · "+amount
        expect(applicant.locator("main")).to_contain_text(title)
        if wallet:
            expect(applicant.locator("main")).to_contain_text("Personal wallet")
        for name in ("maya","nadia"):
            page=pages[name]
            visit(page,funds)
            payment=page.locator(".period-record",has_text=title)
            confirm(payment,"Authorize payout")
            expect(payment).to_contain_text("signed by you")
        visit(applicant,support)
        expect(current.locator(".pill").first).to_have_text("Paid")
        fits(applicant)

    settle("Health","Rp90.000",wallet=True)
    settle("Housing","Rp100.000")
    settle("Essentials","Rp120.000")
    visit(applicant,funds)
    expect(applicant.locator("main")).to_contain_text("Personally availableRp490.000")
    expect(applicant.locator("main")).to_contain_text("Total remainingRp310.006")
    visit(exempt,funds)
    expect(exempt.locator("main")).to_contain_text("Gifts paidRp20.000")
    expect(exempt.locator("main")).to_contain_text("Still committedRp65.001")
    visit(donor,url)
    expect(donor.locator("main")).to_contain_text("My opt-out · Used")
    press(donor,"Notifications")
    expect(donor.get_by_role("dialog")).to_contain_text("In-app notices only")
    donor.keyboard.press("Escape")
    print("PASS: ordinary wallet payout, partial support and voluntary top-up, two signatures each and exact residual holdings",flush=True)

    visit(applicant,support)
    press(request(applicant,"Housing"),"Open a private dispute")
    applicant.get_by_label("Allegation to share").fill("Please recheck the accepted deadlines.")
    applicant.get_by_label("Confidential concern").fill("Request an independent procedure review.")
    applicant.get_by_label("Requested remedy").fill("Explain the decision.")
    applicant.get_by_label("Supporting statements").fill("Synthetic timeline and request outcome.")
    press(applicant,"File private case")
    expect(applicant.get_by_role("heading",name="Case timeline")).to_be_visible()
    expect(applicant.locator("main")).to_contain_text("Unresolved · independent review needed")
    fits(applicant)
    link(donor,"Our circle")
    press(donor,"Leave this circle")
    press(donor.get_by_role("dialog"),"Leave circle")
    expect(donor.get_by_role("heading",name="Start your first circle")).to_be_visible()
    link(donor,"Cases")
    link(donor,"Agreements and settlement")
    donor.locator(".period-entry",has_text="Hybrid").get_by_role("link").click()
    open_section(donor,"Funds and payments")
    expect(donor.locator("main")).to_contain_text("Still committedRp65.001")
    expect(donor.locator("main")).not_to_contain_text("Circle commitments")
    donor.get_by_label("Personal settlement").fill("400000")
    confirm(donor,"Request settlement")
    expect(donor.locator("main")).to_contain_text("Balance settlement · Rp400.000")
    for name in ("maya","nadia"):
        page=pages[name]
        visit(page,funds)
        confirm(page,"Authorize payout")
        expect(page.locator(".period-record",has_text="Balance settlement")).to_contain_text("signed by you")
    donor.reload()
    expect(donor.locator("main")).to_contain_text("Personally availableRp0")
    expect(donor.locator("main")).to_contain_text("WithdrawnRp400.000")
    fits(donor)
    print("PASS: linked private dispute, former-member access, no premature release and independently authorized settlement",flush=True)

    clock.advance(366*day)
    for name,amount in (("sari","Rp65.001"),("arif","Rp65.001"),("ben","Rp45.001"),("lila","Rp45.001")):
        page=login(name,funds)
        expect(page.locator("main")).to_contain_text("Already released"+amount)
        expect(page.locator("main")).to_contain_text("Still committedRp0")
        expect(button(page,"Record simulated deposit")).to_have_count(0)
        fits(page)
    expect(donor.locator("main")).to_contain_text("Personally availableRp65.001")
    open_section(pages["lila"],"Agreement")
    expect(pages["lila"].locator("main")).to_contain_text("My opt-out · Expired")
    print("PASS: expiry releases exact balances to owners, including a former member",flush=True)
    link(exempt,"Agreements")
    link(exempt,"Compare scenarios")
    button(exempt,"Compare scenarios").focus()
    exempt.keyboard.press("Enter")
    expect(exempt.locator("#period-results .period-record")).to_have_count(15)
    exempt.locator("#period-results summary").first.click()
    expect(exempt.locator("#period-results details").first).to_contain_text("Median payment eligibility")
    expect(exempt.locator("#period-results")).to_contain_text("25% of the 4 requests")
    expect(exempt.locator("#period-results")).to_contain_text("2.5% of the 40 requests")
    expect(exempt.locator("#period-results")).not_to_contain_text("undefined")
    fits(exempt)
    assert not errors, errors
    print(f"PASS: keyboard comparison and 320px layouts in Chromium {browser.version}",flush=True)


def pilot_ui(folder, browser):
    """Use a fresh capped simulation, separate from the founding-fund demo."""
    w = World(folder, mode="simulation")
    w.ballot("appoint",target="eve")
    roles = dict(circle=w.cid,stewards=["alice","cara","eve"],reviewers=["bob","dan"],
                 custodians=["u5","u6"],operators=["u7","u8"],substitutes=["u9"])
    with w.db.transaction(True) as c:
        c.executemany("INSERT INTO users VALUES (?,?,?,?,?)", [
            (f"u{i}","Synthetic member",f"u{i}@example.test",PASSWORD_HASH,w.clock()) for i in range(5,10)])
    for i in range(5,10):
        name=f"u{i}"
        w.s.join(name,w.s.create_invite("alice",w.cid)["token"],3)
        w.members.append(name)
    for name in w.members:
        if name not in w.secrets:
            secret=w.s.protection.start(name,TEST_PASSWORD)["secret"]
            w.s.protection.verify(name,Protection.code(secret,w.clock()//30),enroll=True)
            w.secrets[name]=secret
    for name in roles["reviewers"]:
        w.s.volunteer(name,w.cid,True)
    w.clock.advance(31)
    start=w.clock()+60
    with w.db.transaction(True) as c:
        limits.configure_pilot(c,w.cid,start,start+30*86400)
    role_file=Path(folder)/"synthetic-roles.json"
    role_file.write_text(json.dumps(roles))
    with patch.dict(os.environ,COMMONSPRING_ROLES=str(role_file)):
        app=create_app(w.db.path,clock=w.clock,key=w.key)
    errors=[]
    with serve(app) as base:
        def login(name, recovery_code=None):
            p=browser.new_page(viewport={"width":320,"height":812},timezone_id="Asia/Jakarta")
            p.on("pageerror",lambda error:errors.append(str(error)))
            p.on("response",lambda r:errors.append(str(r.status)+" "+r.url) if r.status>=500 else None)
            p.set_default_timeout(7000)
            p.goto(base)
            p.get_by_label("Email",exact=True).fill(name+"@example.test")
            p.get_by_label("Password",exact=True).fill(TEST_PASSWORD)
            p.locator("summary",has_text="Authenticator or recovery code").click()
            p.get_by_label("Code",exact=True).fill(recovery_code or Protection.code(w.secrets[name],w.clock()//30))
            if recovery_code:
                p.get_by_label("Use a one-use recovery code").check()
            press(p,"Sign in")
            expect(p.locator("main")).to_contain_text("Private pilot")
            expect(button(p,"Contribute")).to_have_count(0)
            fits(p)
            return p

        steward=login("alice")
        link(steward,"Draft an agreement")
        steward.get_by_label("Agreement policy").select_option("5")
        expect(steward.locator("select[name=arrangement] option")).to_have_count(1)
        assert steward.locator("input[name=starts]").get_attribute("readonly") is not None
        assert steward.locator("input[name=ends]").get_attribute("readonly") is not None
        expect(steward.get_by_label("Grant cap")).to_have_value("200000")
        fits(steward)
        press(steward,"Create draft")
        confirm(steward,"Finalize for acceptance")
        expect(button(steward,"Accept agreement")).to_be_visible()
        url=steward.url
        key=url.split("/")[-1]
        # Six interactive acceptances were tested above. Use the real consent
        # service to prepare the separate ten-member operating profile.
        with w.db.transaction(True) as c:
            for name in w.members:
                terms.act(c,name,key,"accept",1,w.clock())
        steward.reload()
        confirm(steward,"Activate agreement")
        expect(steward.locator(".period-nav")).to_contain_text("Funds and payments")
        w.clock.advance(60)
        member=login("bob")
        member.goto(url+"/funds")
        member.get_by_label("Deposit amount").fill("100001")
        confirm(member,"Record simulated deposit")
        expect(member.locator(".field-error:visible")).to_contain_text("Member commitment limit")
        member.get_by_label("Deposit amount").fill("100000")
        confirm(member,"Record simulated deposit")
        expect(member.locator("main")).to_contain_text("Still committedRp100.000")
        member.locator("summary",has_text="My wallet across agreements").click()
        expect(member.locator("main")).to_contain_text("All member-owned fundsRp100.000")
        link(member,"Our circle")
        press(member,"Leave this circle")
        press(member.get_by_role("dialog"),"Leave circle")
        expect(member.get_by_role("heading",name="Start your first circle")).to_be_visible()
        member.goto(url)
        member.get_by_label("Basis for early release").select_option("hardship")
        confirm(member,"Request early exit")
        expect(member.locator("main")).to_contain_text("pending")
        steward.reload()
        steward.get_by_label("Independent decision").select_option("yes")
        confirm(steward,"Record exit decision")
        expect(button(steward,"Record exit decision")).to_have_count(0)
        member.goto(url+"/funds")
        expect(member.locator("main")).to_contain_text("Personally availableRp100.000")
        expect(member.locator("main")).to_contain_text("Already releasedRp100.000")
        fits(member)
        print("PASS: fixed ten-member simulation, over-limit block, former-member exit review and early release",flush=True)

        def verify_identity(custodian, review=None):
            page=login(custodian)
            link(page,"Account security")
            page.get_by_label("Member account ID").fill("dan")
            page.get_by_label("Independent evidence reference").fill("synthetic-check-"+custodian)
            if review:
                page.get_by_label("Review ID for second check only").fill(review)
            page.get_by_label("I checked this identity independently").check()
            press(page,"Record independent check")
            dialog=page.get_by_role("dialog")
            expect(dialog).to_contain_text("One-time recovery fragment")
            key=dialog.get_by_text("Review ID ·",exact=False).inner_text().split(" · ")[1]
            return key,dialog.locator("code").inner_text()

        user=login("dan")
        review,first=verify_identity("u5")
        second_review,second=verify_identity("u6",review)
        assert review==second_review and first!=second
        user.reload()
        expect(button(user,"Sign in")).to_be_visible()
        recovered=login("dan",first+second)
        link(recovered,"Account security")
        expect(button(recovered,"Set up authenticator")).to_be_visible()
        expect(button(recovered,"Record independent check")).to_have_count(0)
        assert not errors,errors
        print("PASS: two synthetic identity checks, prior session invalidated, one-use recovery and re-enrollment required",flush=True)


@contextmanager
def serve(app):
    with socket.socket() as sock:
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
            yield base
        finally:
            server.should_exit=True
            thread.join(timeout=10)


def run(config):
    if "executablePath" in config:
        config["executable_path"] = config.pop("executablePath")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**config)
        try:
            with tempfile.TemporaryDirectory() as folder:
                pilot_ui(folder,browser)
            with tempfile.TemporaryDirectory() as folder:
                app,clock,keys=setup(folder)
                with serve(app) as base:
                    run_ui(base,browser,clock,keys,app)
        finally:
            browser.close()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser-config",type=Path)
    args=parser.parse_args()
    run(json.loads(args.browser_config.read_text()) if args.browser_config else {})
