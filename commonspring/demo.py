"""Opt-in, synthetic data. Never loads into an existing non-demo database."""

from contextlib import nullcontext
from copy import copy
from types import SimpleNamespace

from .schemas import AidRequest, CaseFile, CircleCreate, Profile, Register

PASSWORD = "CommonspringDemo1!"
ACCOUNTS = [
    {"name": "Maya Putri", "email": "maya@commonspring.test", "role": "Steward"},
    {"name": "Nadia Wijaya", "email": "nadia@commonspring.test", "role": "Steward"},
    {"name": "Arif Santoso", "email": "arif@commonspring.test", "role": "Member"},
    {"name": "Ben Hartono", "email": "ben@commonspring.test", "role": "Member"},
    {"name": "Sari Lestari", "email": "sari@commonspring.test", "role": "Member"},
    {"name": "Lila Dewi", "email": "lila@commonspring.test", "role": "Steward"},
]


def seed_demo(service):
    if service.db.mode != "simulation":
        raise RuntimeError("Demo accounts require a simulation database.")
    with service.db.transaction(write=True) as conn:
        if conn.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone():
            return
        if conn.execute("""SELECT EXISTS(SELECT 1 FROM users) OR EXISTS(SELECT 1 FROM circles)
                           OR EXISTS(SELECT 1 FROM settings) OR EXISTS(SELECT 1 FROM login_attempts)""").fetchone()[0]:
            raise RuntimeError("Demo seeding requires an empty database. Choose a separate --database path.")
        # Run normal domain operations on this one locked transaction. An interrupted
        # seed or simultaneous registration can never leave half a fictional circle.
        seed = copy(service)
        seed.db = SimpleNamespace(mode="simulation",transaction=lambda write=False: nullcontext(conn))
        _populate(seed)
        conn.execute("INSERT INTO settings VALUES ('demo_seeded','true')")


def _populate(service):
    from . import terms
    # Only new, explicitly requested demo files receive this fictional history.
    # Create the original roster before its participation starts.
    original_clock = service.clock
    start = service.now() - 367 * 86400
    service.clock = lambda: start
    users = [service.register(Register(name=a["name"], email=a["email"], password=PASSWORD)) for a in ACCOUNTS]
    maya, nadia, arif, ben, sari, lila = [u["id"] for u in users]
    circle = service.create_circle(maya, CircleCreate(
        name="Tangerang Neighbors", description="A small circle of neighbors building a little more breathing room, together.",
        version=2, accept_rules=True))["id"]
    for user in [nadia, arif, ben, sari, lila]:
        token = service.create_invite(maya, circle)["token"]
        service.join(user, token, 2)
    nomination = service._v2_seed_nomination(maya, circle, nadia)
    service._v2_seed_endorse(ben, circle, nomination["id"])
    nomination = service._v2_seed_nomination(maya, circle, lila)
    service._v2_seed_endorse(nadia, circle, nomination["id"])
    with service.db.transaction(True) as c:
        end = terms.anniversary(start)
        period = terms.create(c, maya, circle, terms.Draft(ends=end), start)
        version = terms.act(c, maya, period, "finalize", 1, start)
        for member in users:
            terms.act(c, member["id"], period, "accept", version, start)
        terms.act(c, maya, period, "activate", version, start)
        terms.tick(c, end)
        c.execute("INSERT INTO settings VALUES ('synthetic_period',?)", (period,))
    service.clock = original_clock
    for user in [maya, nadia, arif, ben, sari]:
        service.contribute(user, circle, 1_000_000, f"demo-opening-{user}")

    def request(applicant, title, category, summary, amount, private="", share=False):
        return service.create_request(applicant, circle, AidRequest(
            title=title, category=category, summary=summary, amount=amount,
            private_details=private, share_name=share))["id"]

    def vote_all(request_id, applicant, choice):
        for user in [maya, nadia, arif, ben, sari, lila]:
            if user != applicant:
                service.vote(user, request_id, choice)
        service.finalize(maya, request_id)

    paid = request(ben, "Getting back on the road", "Livelihood", "A repair to a work bicycle helped restore a daily source of income.", 600_000, share=True)
    vote_all(paid, ben, "yes")
    proposal = service.pay(maya, paid)
    service.authorize(nadia, proposal["id"], proposal["digest"])
    service.authorize(maya, proposal["id"], proposal["digest"], execute=True)
    ready = request(nadia, "A little breathing room for rent", "Housing", "Short-term help with this month's rent after an unexpected interruption in work.", 950_000,
                    "Synthetic private note: the applicant has shared a fictional rent schedule with the stewards.")
    vote_all(ready, nadia, "yes")
    pending = request(arif, "Supporting a family through recovery", "Health", "Help with transport and household essentials while a family member recovers.", 1_200_000,
                      "Synthetic private note: recovery is expected to take two weeks. No real health records are stored.")
    service.vote(maya, pending, "yes")
    service.vote(nadia, pending, "yes")
    service.vote(lila, pending, "yes")
    service.comment(maya, pending, "The requested amount is within our assistance cap. Please review the summary before casting your vote.", "circle")
    service.comment(arif, pending, "I have clarified the fictional cost breakdown for the stewards.", "private")
    rejected = request(sari, "Replacing essential equipment", "Livelihood", "A request to replace an item used for occasional freelance work; further context may help the circle decide.", 750_000, share=True)
    vote_all(rejected, sari, "no")
    for member in (arif, sari, ben):
        service.volunteer(member, circle, True)
    service.edit_profile(sari, Profile(name="Sari Lestari", introduction="I enjoy meeting neighbors in the garden.",
                                       interests="Gardening", skills="Seed saving", offers="Plant cuttings", shared=True))
    service.publish(maya,circle,"Our next circle meeting is on Saturday. Bring questions about our agreement.","announcement")
    offer = service.publish(sari,circle,"I have basil seedlings to share this weekend.","offer")["id"]
    service.publish(ben,circle,"I can bring a pot on Saturday.","comment",offer)
    service.change_content(ben,circle,offer,"thank")
    service.file_case(ben,circle,CaseFile(category="steward",respondent=maya,
        allegation="Please clarify who can approve a correction to a simulated record.",
        concern="Fictional example for a reviewer outside the steward team.",
        requested="A written explanation of the two-account rule."))
    service.file_case(sari,circle,CaseFile(category="assistance",link_kind="request",link_id=rejected,
        allegation="I would like an independent review of the earlier voting procedure.",
        requested="Explain the reconsideration option."))


def is_demo(db):
    with db.transaction() as conn:
        return bool(conn.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone())


def demo_accounts(db):
    if not is_demo(db):
        return []
    with db.transaction() as conn:
        return [a for a in ACCOUNTS if conn.execute("SELECT 1 FROM users WHERE email=?", (a["email"],)).fetchone()]
