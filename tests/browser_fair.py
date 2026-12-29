"""Policy 6 browser journeys on disposable loopback servers with a controlled service clock."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from commonspring import independent, money, support, terms, worker
from commonspring.app import create_app
from commonspring.protection import Protection
from commonspring.schemas import Vote
from tests.browser_terms import button, confirm, fits, link, press, serve, visit
from tests.provider_fixture import World
from tests.support import PASSWORD, PASSWORD_HASH

DAY = 86400


def month(number):
    return int(datetime(2027, number, 1, tzinfo=timezone.utc).timestamp())


def prepare(folder, mode):
    w = World(folder, mode=mode)
    w.ballot("appoint", target="eve")
    with w.db.transaction(True) as c:
        c.executemany("INSERT INTO users VALUES (?,?,?,?,?)",
                      [(u, u.title(), u+"@example.test", PASSWORD_HASH, w.clock()) for u in independent.DUTIES])
        independent.configure(c, w.cid, *independent.DUTIES, w.clock())
    for u in (*w.members, *independent.DUTIES):
        if u not in w.secrets:
            secret = w.s.protection.start(u, PASSWORD)["secret"]
            w.s.protection.verify(u, Protection.code(secret, w.clock()//30), enroll=True)
            w.secrets[u] = secret
    w.clock.value = month(3) - DAY
    app = create_app(w.db.path, clock=w.clock, mode=mode, key=w.key, fee_cap=50,
                     provider=w.remote if mode=="fixture" else None, operators=("alice", "cara"))
    return w, app


class Session:
    def __init__(self, base, browser, world):
        self.base, self.browser, self.w = base, browser, world
        self.errors = []
        self.pages = {}

    def login(self, user, url=None):
        if user in self.pages:
            self.pages[user].close()
        page = self.browser.new_page(viewport={"width": 1200 if user=="alice" else 320, "height":820},
                                     timezone_id="Asia/Jakarta", locale="en-GB")
        page.set_default_timeout(7000)
        self.pages[user] = page
        page.on("pageerror", lambda error:self.errors.append(str(error)))
        page.on("response", self.log_response)
        page.goto(url or self.base)
        page.get_by_label("Email", exact=True).fill(user+"@example.test")
        page.get_by_label("Password", exact=True).fill(PASSWORD)
        page.locator("summary", has_text="Authenticator or recovery code").click()
        page.get_by_label("Code", exact=True).fill(Protection.code(self.w.secrets[user], self.w.clock()//30))
        press(page, "Sign in")
        expect(button(page,"Sign out")).to_be_visible()
        return page

    def log_response(self, response):
        if response.status >= 500:
            self.errors.append(str(response.status)+" "+response.url)
        if response.request.method=="POST" and response.status>=400:
            print("Unexpected action response",response.status,response.url,response.text(),flush=True)
            self.errors.append(response.url)

    def finish(self):
        for page in self.pages.values():
            page.close()
        assert not self.errors, self.errors


def review(case_page, remedy):
    dialog = case_page.get_by_role("dialog")
    press(case_page, "Acknowledge case")
    press(case_page, "Record outcome")
    dialog.get_by_label("Remedy to track").select_option(remedy)
    dialog.get_by_label("Reasoned outcome").fill("Checked the synthetic obligation, notices, responses and exceptions.")
    if remedy=="incident":
        dialog.get_by_label("I checked the accepted duties").check()
    press(dialog, "Record outcome")
    expect(dialog).not_to_be_visible()
    press(case_page, "Complete remedy")
    dialog.get_by_label("Completion record").fill("Recorded the independent synthetic decision.")
    press(dialog, "Complete remedy")
    expect(case_page.get_by_role("heading",name="Private cases")).to_be_visible()


def journey(session):
    w, login = session.w, session.login
    steward = login("alice")
    link(steward, "Agreements")
    link(steward, "Draft an agreement")
    expect(steward.get_by_label("Agreement policy")).to_have_value("6")
    steward.get_by_label("Required for each full").fill("100000")
    steward.get_by_label("Ordinary voting window").fill("1")
    steward.get_by_label("Opt-out hours after the scheduled").fill("1")
    steward.get_by_text("Funding and payout schedule", exact=True).click()
    steward.get_by_label("Rolling budget window").fill("28")
    fits(steward)
    press(steward, "Create draft")
    confirm(steward, "Finalize for acceptance")
    expect(button(steward, "Accept agreement")).to_be_visible()
    url = steward.url
    term = url.split("/")[-1]
    funds, requests, obligations = url+"/funds", url+"/support", url+"/obligations"
    for u in w.members:
        p = steward if u=="alice" else login(u, url)
        expect(p.get_by_label("My exposure budget")).to_have_value("500000")
        expect(p.locator("output")).to_contain_text("Rp100.000 per request · Rp200.000 in 28 days")
        expect(p.locator("main")).to_contain_text("Asia/Jakarta")
        fits(p)
        confirm(p, "Accept agreement")
        expect(p.locator("main")).to_contain_text("You accepted this version")
    steward.reload()
    confirm(steward, "Activate agreement")
    expect(steward.locator(".period-nav")).to_contain_text("Requests")
    print("PASS informed policy 6 acceptance by five members, budget disclosure and activation", flush=True)

    # Confirm unequal commitments through the deposit service in three full calendar months.
    for m in (3,4,5):
        w.clock.value = month(m)
        for u in w.members:
            money.deposit(w.s, w.pay, u, term, 150000 if u=="alice" else 100000, "monthly-"+str(m))
    w.clock.value = month(6)
    applicant = login("bob",url+"/ask")
    expect(applicant.locator("main")).to_contain_text("Qualifying months3")
    expect(applicant.locator("main")).to_contain_text("Remaining allowanceRp100.000")
    reviewer = login("primary",session.base+"/#cases")
    expect(reviewer.locator("main")).to_contain_text("Independent assignments")
    expect(reviewer.locator("main")).not_to_contain_text("Agreements and settlement")
    pages = {u:login(u,requests) for u in w.members if u!="bob"}

    def card(page, category):
        return page.locator(".period-request").filter(has_text="Synthetic "+category+" request.")

    def request(category, partial):
        applicant.get_by_label("Need category").select_option(category)
        applicant.get_by_label("Explain the need").fill("Synthetic "+category+" request.")
        applicant.get_by_label("Private evidence or alternative").fill("FICTIONAL-PROTECTED-INVOICE")
        applicant.get_by_label("Target amount").fill("400000")
        applicant.get_by_label("Shared grant requested").fill("400000")
        if partial:
            applicant.get_by_label("A partial payment").check()
            applicant.get_by_label("Minimum useful payment").fill("100000")
        press(applicant, "Check equal shares")
        expect(applicant.locator("[data-quote]")).to_contain_text("4 funders × Rp25.000 = Rp100.000 collective · Rp300.000 gap")
        fits(applicant)
        confirm(applicant, "Save request")
        expect(card(applicant, category)).to_contain_text("Evidence · pending")
        reviewer.reload()
        link(reviewer, "View case")
        expect(reviewer.locator("main")).to_contain_text("Independent payment review")
        press(reviewer, "Read private evidence")
        expect(reviewer.get_by_role("dialog")).to_contain_text("FICTIONAL-PROTECTED-INVOICE")
        reviewer.keyboard.press("Escape")
        reviewer.get_by_label("Authorization", exact=False).select_option("approve")
        reviewer.get_by_label("Decision and evidence basis").fill("Synthetic beneficiary and receipt independently checked.")
        confirm(reviewer, "Record independent review")
        expect(reviewer.get_by_role("heading",name="Private cases")).to_be_visible()
        visit(pages["alice"], requests)
        n = card(pages["alice"],category)
        n.get_by_label("Evidence assessment").select_option("verify")
        n.get_by_label("Review reason").fill("Synthetic receipt and expense checked.")
        press(n, "Record assessment")
        expect(n).to_contain_text("3 of 4 yes votes required")
        applicant.reload()
        own = card(applicant,category)
        expect(own).to_contain_text("My proposed deductionRp0")
        expect(own.get_by_label("My private ballot")).to_have_count(0)
        for u, p in pages.items():
            visit(p,requests)
            n = card(p,category)
            expect(n).to_contain_text("Common shareRp25.000")
            expect(n).to_contain_text("My proposed deductionRp25.000")
            if u=="dan":
                expect(button(n,"Read private evidence")).to_have_count(0)
                expect(n).not_to_contain_text("FICTIONAL-PROTECTED-INVOICE")
            n.get_by_label("My private ballot").select_option("yes")
            press(n, "Record ballot")
            expect(n).to_contain_text("Your ballot · yes")
        fits(pages["eve"])

    request("Housing",False)
    donor = pages["dan"]
    visit(donor,obligations)
    donor.get_by_label("Private reason for a funding pause").fill("SYNTHETIC-HARDSHIP-PRIVATE")
    press(donor, "Request a funding pause")
    expect(donor.locator(".toast")).to_contain_text("Recorded")
    reviewer.reload()
    link(reviewer,"View case")
    expect(reviewer.locator("main")).to_contain_text("SYNTHETIC-HARDSHIP-PRIVATE")
    review(reviewer,"allow_relief")
    donor.reload()
    expect(donor.locator("main")).to_contain_text("FundingPaused")
    confirm(donor,"Resume participation")
    expect(donor.locator("main")).to_contain_text("FundingActive")
    w.clock.advance(2*3600)
    applicant = login("bob",requests)
    n = card(applicant,"Housing")
    expect(n).to_contain_text("Payment blocked. Another Rp325.000")
    expect(n).to_contain_text("4 yes")
    expect(button(n,"Confirm payout")).to_have_count(0)
    expect(n).not_to_contain_text("SYNTHETIC-HARDSHIP-PRIVATE")
    donor = login("dan",funds)
    donor.locator("summary",has_text="Top up without committing").click()
    donor.get_by_label("Wallet top-up").fill("325000")
    confirm(donor,"Record wallet top-up")
    expect(donor.locator("main")).to_contain_text("Personally availableRp325.000")
    visit(donor,requests)
    n = card(donor,"Housing")
    n.get_by_label("My total pledge").fill("325000")
    confirm(n,"Confirm pledge")
    expect(n).to_contain_text("My gift · Rp325.000 · reserved")
    applicant.reload()
    expect(card(applicant,"Housing")).to_contain_text("Waiting for your confirmation")
    w.clock.advance(72*3600)
    applicant = login("bob",requests)
    expect(card(applicant,"Housing")).to_contain_text("Expired")
    expect(card(applicant,"Housing")).to_contain_text("Payout confirmation · expired")
    expect(button(applicant,"Confirm payout")).to_have_count(0)
    expect(applicant.locator("main")).to_contain_text("Pending for meRp0")
    print("PASS unequal balances, requester exemption, private pause, unchanged electorate, minimum, gift and expiry", flush=True)

    reviewer = login("primary",session.base+"/#cases")
    pages = {u:login(u,requests) for u in w.members if u!="bob"}
    visit(applicant,url+"/ask")
    request("Health",True)
    w.clock.advance(2*3600)
    applicant = login("bob",requests)
    n = card(applicant,"Health")
    expect(n).to_contain_text("OfferRp100.000")
    expect(button(n,"Finalize funding")).to_have_count(0)
    confirm(n,"Confirm payout")
    expect(n).to_contain_text("Payout confirmed")
    confirm(n,"Finalize funding")
    expect(applicant.locator("main")).to_contain_text("Support payout · Rp100.000")
    verifier = login("alice",funds)
    expect(verifier.locator("main")).to_contain_text("Support payout · Rp100.000")
    expect(button(verifier,"Authorize payout")).to_have_count(0)
    for u in ("cara","eve"):
        p = login(u,funds)
        confirm(p,"Authorize payout")
        expect(p.locator("main")).to_contain_text("signed by you")
    visit(applicant,requests)
    expect(card(applicant,"Health").locator(".pill").first).to_have_text("Paid")
    expect(card(applicant,"Health")).to_contain_text("Payout confirmation · confirmed")
    print("PASS exact payout consent, verifier separation and two independent signatures", flush=True)

    for u in w.members:
        if u!="bob":
            money.deposit(w.s, w.pay, u, term, 100000, "june-payment")
    for day in (1,7,14):
        w.clock.value = month(7)+day*DAY
        for _ in range(4):
            worker.tick(w.s,w.pay,w.recon)
    applicant = login("bob",obligations)
    expect(applicant.locator("main")).to_contain_text("day 14")
    link(applicant,"Review or appeal")
    expect(applicant.get_by_role("heading",name="Case timeline")).to_be_visible()
    case = applicant.url
    reviewer = login("primary",case)
    review(reviewer,"incident")
    w.clock.value = month(7)+30*DAY
    worker.tick(w.s,w.pay,w.recon)
    applicant = login("bob",obligations)
    expect(applicant.locator("main")).to_contain_text("inactive")
    link(applicant,"Review or appeal")
    press(applicant,"Appeal decision")
    dialog = applicant.get_by_role("dialog")
    dialog.get_by_label("Confidential grounds").fill("New evidence of a verified provider problem.")
    press(dialog,"Appeal decision")
    expect(applicant.locator("main")).to_contain_text("Appeal · Awaiting acknowledgement")
    appeal = login("appeal",case)
    review(appeal,"excused")
    visit(applicant,obligations)
    confirm(applicant,"Resume participation")
    expect(applicant.locator("main")).to_contain_text("FundingActive")
    fits(applicant)
    visit(applicant,url)
    confirm(applicant,"Leave circle")
    expect(applicant.locator("main")).to_contain_text("Closure deadline")
    w.clock.advance(14*DAY)
    worker.tick(w.s,w.pay,w.recon)
    applicant = login("bob",funds)
    expect(applicant.locator("main")).to_contain_text("Personally availableRp300.000")
    expect(applicant.locator("main")).to_contain_text("Collective aid receivedRp100.000")
    expect(applicant.locator("main")).not_to_contain_text("Circle commitments")
    fits(applicant)
    print("PASS day 14 referral, independent decision, inactivity, appeal, consent to resume and owner release", flush=True)



def emergency_and_fallback(session):
    w = session.w
    with w.db.transaction(True) as c:
        term = terms.create(c, "alice", w.cid, terms.Draft(policy_version=6, monthly=100000,
                            ends=terms.anniversary(w.clock()),voting_hours=1,opt_out_hours=1),w.clock())
        terms.act(c,"alice",term,"finalize",1,w.clock())
        for u in w.members:
            terms.act(c,u,term,"accept",1,w.clock(),exposure=500000)
        terms.act(c,"alice",term,"activate",1,w.clock())
    w.clock.value = month(3)
    for u in w.members:
        money.deposit(w.s,w.pay,u,term,100000,"first-deposit")
    w.clock.value = month(4)
    url = session.base+"/#terms/"+term
    user = session.login("bob",url+"/ask")
    expect(user.locator("main")).to_contain_text("Ordinary limit nowRp0")
    user.get_by_label("Need category").select_option("Health")
    user.get_by_label("Explain the need").fill("Synthetic emergency request.")
    user.get_by_label("Private evidence or alternative").fill("FICTIONAL-URGENT-ACCOUNT")
    user.get_by_label("Target amount").fill("400000")
    user.get_by_label("Shared grant requested").fill("400000")
    user.get_by_label("A partial payment").check()
    user.get_by_label("Minimum useful payment").fill("100000")
    user.get_by_label("Request emergency review").check()
    confirm(user,"Save request")
    expect(user.locator(".period-request")).to_contain_text("Urgent review")
    reviewer = session.login("primary",session.base+"/#cases")
    link(reviewer,"View case")
    expect(reviewer.locator("main")).to_contain_text("Emergency exception")
    reviewer.get_by_label("Authorization").select_option("approve")
    reviewer.get_by_label("Emergency maximum").fill("100000")
    reviewer.get_by_label("Decision and evidence basis").fill("Emergency receipt and identity verified independently.")
    fits(reviewer)
    confirm(reviewer,"Record independent review")
    expect(reviewer.get_by_role("heading",name="Private cases")).to_be_visible()
    verifier = session.login("alice",url+"/support")
    verifier.get_by_label("Evidence assessment").select_option("verify")
    verifier.get_by_label("Review reason").fill("Emergency statement and synthetic receipt checked.")
    press(verifier,"Record assessment")
    expect(verifier.locator("main")).to_contain_text("Common shareRp25.000")
    for u in ("alice","cara","eve"):
        voter = verifier if u=="alice" else session.login(u,url+"/support")
        voter.get_by_label("My private ballot").select_option("yes")
        press(voter,"Record ballot")
        expect(voter.locator("main")).to_contain_text("Your ballot · yes")
    w.clock.advance(7200)
    user = session.login("bob",url+"/support")
    expect(user.locator("main")).to_contain_text("OfferRp100.000")
    confirm(user,"Decline offer")
    expect(user.locator(".period-request").locator(".pill").first).to_have_text("Cancelled")
    expect(user.locator(".period-request")).to_contain_text("Payout confirmation · declined")
    expect(user.locator("main")).to_contain_text("Pending for meRp0")
    print("PASS emergency review before month three, equal shares and authenticated offer decline",flush=True)
    # Remove normal settlement staffing. The fallback may only sign a specific owner claim.
    with w.db.transaction(True) as c:
        for u in ("alice","cara","eve"):
            terms.exit_action(c,u,term,terms.ExitRequest(version=1,basis="ordinary"),w.clock())
    visit(user,url)
    user.get_by_label("Exit route").select_option("hardship")
    confirm(user,"Leave circle")
    expect(user.locator("main")).to_contain_text("Closure deadline")
    reviewer = session.login("primary",session.base+"/#cases")
    link(reviewer,"View case")
    expect(reviewer.locator("main")).to_contain_text("Expedited exit requested")
    review(reviewer,"allow_relief")
    visit(user,url+"/funds")
    expect(user.locator("main")).to_contain_text("Personally availableRp100.000")
    user.get_by_label("Personal settlement").fill("100000")
    confirm(user,"Request settlement")
    expect(user.locator("main")).to_contain_text("Balance settlement · Rp100.000")
    reviewer.reload()
    expect(button(reviewer,"Authorize settlement")).to_have_count(0)
    for u in ("settlement1","settlement2"):
        signer = session.login(u,session.base+"/#cases")
        expect(signer.locator("main")).to_contain_text("Bob · Rp100.000")
        expect(signer.locator("main")).not_to_contain_text("FICTIONAL-URGENT-ACCOUNT")
        fits(signer)
        confirm(signer,"Authorize settlement")
        expect(button(signer,"Authorize settlement")).to_have_count(0)
    user.reload()
    expect(user.locator("main")).to_contain_text("WithdrawnRp100.000")
    print("PASS approved hardship exit, former-member wallet access, two scoped fallback approvals",flush=True)


def mixed(session):
    """Drive a real lost-reply branch of the disconnected provider, then inspect through the UI."""
    w = session.w
    with w.db.transaction(True) as c:
        term = terms.create(c, "alice", w.cid, terms.Draft(policy_version=6, ends=terms.anniversary(w.clock()),
                            voting_hours=1,opt_out_hours=1), w.clock())
        terms.act(c,"alice",term,"finalize",1,w.clock())
        for u in w.members:
            terms.act(c,u,term,"accept",1,w.clock(),exposure=500000)
        terms.act(c,"alice",term,"activate",1,w.clock())
    w.clock.value = month(6)
    for u in w.members:
        ref = money.deposit(w.s,w.pay,u,term,100000,"monthly-funds")["id"]
        w.cycle()
        w.remote.settle(ref)
        w.pay.ingest(w.remote._token,w.remote.objects[ref])
        w.cycle()
    d = w.pay.destination("bob",w.cid,"1234567890","Synthetic member")
    w.pay.review_destination("cara",w.cid,d["id"])
    key = support.open_need(w.s,"bob",term,support.Application(
        category="Housing",period="2027-06",summary="Synthetic housing request.",
        evidence="SYNTHETIC-PRIVATE-RECEIPT",target=100000,minimum=100000,grant_amount=100000,
        deadline=w.clock()+14*DAY))["id"]
    independent.decide(w.s,"primary",key,independent.Decision(
        result="approve",reason="Verified synthetic beneficiary and receipt."))
    support.step(w.s,"alice",key,"verify",support.Verification(result="verify",reason="Verified synthetic expense."))
    for u in ("alice","eve","cara"):
        support.step(w.s,u,key,"vote",Vote(choice="yes"))
    w.clock.advance(7200)
    assert w.recon.run(full=True)["state"]=="matched"
    offer = support.page(w.s,"bob",term)["items"][0]["offer"]
    money.respond(w.s,"bob",key,offer["digest"],True)
    order = money.finalize(w.s,w.pay,"bob",key)
    for u in ("cara","eve"):
        money.sign(w.s,w.pay,u,order["id"],order["digest"])
    w.remote.lose_response = True
    w.cycle()
    url = session.base+"/#terms/"+term
    applicant = session.login("bob",url+"/support")
    expect(applicant.locator("main")).to_contain_text("Payment uncertain")
    visit(applicant,url)
    confirm(applicant,"Leave circle")
    expect(applicant.locator("main")).to_contain_text("Closure deadline")
    reporter = session.login("dan",url+"/support")
    expect(reporter.locator("main")).to_contain_text("3 yes")
    expect(reporter.locator("main")).not_to_contain_text("SYNTHETIC-PRIVATE-RECEIPT")
    press(reporter,"Report a concern")
    dialog=reporter.get_by_role("dialog")
    dialog.get_by_label("Type of concern").select_option("misuse")
    dialog.get_by_label("Allegation to share").fill("Check the three approving accounts for involvement.")
    dialog.get_by_label("Confidential concern").fill("Check a possible shared invoice privately.")
    dialog.get_by_label("Requested remedy").fill("Independent review.")
    dialog.get_by_label("Supporting statements").fill("SYNTHETIC-PRIVATE-REPORT")
    press(dialog,"File private case")
    expect(reporter.get_by_role("heading",name="Case timeline")).to_be_visible()
    url = reporter.url
    outsider = session.login("eve",url)
    expect(outsider.get_by_role("heading",name="We couldn’t open that view.")).to_be_visible()
    expect(outsider.locator("main")).not_to_contain_text("SYNTHETIC-PRIVATE-REPORT")
    export = session.base+"/api/cases/"+url.split("/")[-1]+"?download=true"
    assert outsider.request.get(export).status in (403,404)
    assert reporter.request.get(session.base+"/api/needs/"+key+"/evidence?download=true").status in (403,404)
    reviewer = session.login("backup",url)
    expect(reviewer.locator("main")).to_contain_text("SYNTHETIC-PRIVATE-REPORT")
    review(reviewer,"explanation")
    assert reviewer.request.get(export).status in (403,404)
    assert w.remote.sends == 6
    assert money.view(w.s,w.pay,"dan",term)["in_flight"] == 25000
    w.remote.settle(order["intent"])
    w.pay.ingest(w.remote._token,w.remote.objects[order["intent"]])
    w.cycle()
    assert w.remote.sends == 6
    assert money.view(w.s,w.pay,"dan",term)["committed"] == 75000
    print("PASS possible coalition, lost provider reply, recipient exit, private complaint, restricted access and single settlement", flush=True)


def run(config):
    if "executablePath" in config:
        config["executable_path"] = config.pop("executablePath")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**config)
        try:
            for test, mode in ((emergency_and_fallback,"simulation"),(journey,"simulation"),(mixed,"fixture")):
                with tempfile.TemporaryDirectory() as folder:
                    w, app = prepare(folder,mode)
                    with serve(app) as base:
                        session = Session(base,browser,w)
                        try:
                            test(session)
                        except Exception:
                            for user,p in session.pages.items():
                                if not p.is_closed():
                                    print(user,p.url,p.locator(".field-error:visible").all_text_contents())
                            raise
                        session.finish()
        finally:
            browser.close()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser-config",type=Path)
    args = parser.parse_args()
    run(json.loads(args.browser_config.read_text()) if args.browser_config else {})
