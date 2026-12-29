"""Chromium on loopback; separate synthetic fixture database, real sessions and TOTP."""
import argparse
import json
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import expect,sync_playwright
from commonspring.app import create_app
from commonspring.protection import Protection
from tests.provider_fixture import World
from tests.support import PASSWORD


def run(config):
    if "executablePath" in config:
        config["executable_path"]=config.pop("executablePath")
    with tempfile.TemporaryDirectory() as folder:
        w=World(folder)
        w.collect(10000)
        w.recon.run()
        req,old=w.payout()
        # A revised recipient version must be separately inspected and reauthorized.
        new=w.pay.destination("bob",w.cid,"2345678901","Updated Synthetic Member")
        app=create_app(w.db.path,clock=w.clock,mode="fixture",provider=w.remote,key=w.key,operators=("alice","cara"),fee_cap=50)
        sock=socket.socket()
        sock.bind(("127.0.0.1",0))
        base="http://127.0.0.1:"+str(sock.getsockname()[1])
        server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False))
        thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.04)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(**config)
                errors=[]
                def login(name):
                    ctx=browser.new_context(viewport={"width":375,"height":812})
                    page=ctx.new_page()
                    page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(base)
                    page.get_by_label("Email",exact=True).fill(name+"@example.test")
                    page.get_by_label("Password",exact=True).fill(PASSWORD)
                    if name in w.secrets:
                        w.clock.advance(31)
                        page.locator("summary",has_text="Authenticator or recovery code").click()
                        page.get_by_label("Code",exact=True).fill(Protection.code(w.secrets[name],w.clock()//30))
                    page.get_by_role("button",name="Sign in",exact=True).click()
                    expect(page.locator("h1",has_text="Our shared safety net.")).to_be_visible()
                    return page
                bob=login("bob")
                bob.goto(base+"/#payments")
                expect(bob.get_by_role("heading",name="Test payments",exact=True)).to_be_visible()
                expect(bob.get_by_text("Awaiting review",exact=False)).to_be_visible()
                bob.goto(base+"/#operations")
                expect(bob.get_by_text("Operator access required.")).to_be_visible()
                bob.goto(base+"/#governance")
                expect(bob.get_by_role("heading",name="Circle history",exact=True)).to_be_visible()
                bob.get_by_role("button",name="Publish proposal").focus()
                assert bob.evaluate("document.documentElement.scrollWidth<=innerWidth")
                cara=login("cara")
                cara.goto(base+"/#payments")
                cara.get_by_role("button",name="Inspect protected details").click()
                expect(cara.get_by_role("dialog")).to_contain_text("2345678901")
                cara.keyboard.press("Escape")
                cara.get_by_role("button",name="Confirm reviewed destination").click()
                expect(cara.get_by_text("Version 2",exact=False)).to_contain_text("Reviewed")
                alice=login("alice")
                alice.goto(base+"/#request/"+req)
                alice.get_by_role("button",name="Propose test payout").click()
                alice.get_by_role("dialog").get_by_role("button",name="Propose payout").click()
                expect(alice.get_by_role("dialog")).not_to_be_visible()
                cara.goto(base+"/#payments")
                cara.reload()
                candidate=cara.locator(".v3-record").filter(has=cara.get_by_role("button",name="Approve exact payout"))
                expect(candidate).to_contain_text("Destination v2")
                candidate.get_by_role("button",name="Approve exact payout").click()
                expect(cara.get_by_role("button",name="Approve exact payout")).to_have_count(0)
                w.cycle()
                with w.db.transaction() as c:
                    key=c.execute("SELECT external_reference FROM intents WHERE request_id=? AND state='pending'",(req,)).fetchone()[0]
                w.remote.settle(key,10)
                w.pay.ingest(w.remote._token,w.remote.objects[key])
                w.cycle()
                alice.goto(base+"/#operations")
                comparison=alice.get_by_role("button",name="Run full comparison")
                comparison.click()
                # Earlier fixture runs can already be matched while this comparison is in flight.
                expect(comparison).to_be_enabled()
                expect(alice.locator(".toast")).to_contain_text("Change recorded")
                expect(alice.locator("main")).to_contain_text("matched")
                expect(alice.locator("main")).to_contain_text("Overdue votes")
                expect(alice.locator("main")).to_contain_text("Backup health")
                expect(alice.locator("main")).to_contain_text("Unresolved releases")
                assert alice.evaluate("document.documentElement.scrollWidth<=innerWidth")
                alice.get_by_label("Reason or review evidence").fill("Synthetic emergency stop drill")
                alice.get_by_role("button",name="Pause activity").click()
                expect(alice.locator("main")).to_contain_text("Emergency pause active")
                alice.get_by_label("Reason or review evidence").fill("Same reviewer must not resume")
                alice.get_by_role("button",name="Resume after independent checks").click()
                expect(alice.locator(".field-error:visible")).to_contain_text("Another operator")
                cara.goto(base+"/#operations")
                comparison=cara.get_by_role("button",name="Run full comparison")
                comparison.click()
                expect(comparison).to_be_enabled()
                expect(cara.locator(".toast")).to_contain_text("Change recorded")
                cara.get_by_label("Reason or review evidence").fill("Independent matched review")
                cara.get_by_role("button",name="Resume after independent checks").click()
                expect(cara.locator("main")).to_contain_text("No emergency pause")
                assert w.funds()["payouts"]==300 and not errors,errors
                browser.close()
                print("PASS: fixture member privacy and governance, independent destination review, exact payout signatures, operator reconciliation and independent emergency resumption, 375px layout and keyboard focus")
        finally:
            server.should_exit=True
            thread.join(timeout=10)
            sock.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--browser-config",type=Path)
    a=p.parse_args()
    run(json.loads(a.browser_config.read_text()) if a.browser_config else {})
