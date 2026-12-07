"""Opt-in, synthetic data. Never loads into an existing non-demo database."""

from .schemas import AidRequest, CircleCreate, Register

PASSWORD = "CommonspringDemo1!"
ACCOUNTS = [
    {"name": "Maya Putri", "email": "maya@commonspring.test", "role": "Steward"},
    {"name": "Nadia Wijaya", "email": "nadia@commonspring.test", "role": "Steward"},
    {"name": "Arif Santoso", "email": "arif@commonspring.test", "role": "Member"},
    {"name": "Ben Hartono", "email": "ben@commonspring.test", "role": "Member"},
    {"name": "Sari Lestari", "email": "sari@commonspring.test", "role": "Member"},
]


def seed_demo(service):
    with service.db.transaction() as conn:
        if conn.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone():
            return
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            raise RuntimeError("Demo seeding requires an empty database. Choose a separate --database path.")
    users = [service.register(Register(name=a["name"], email=a["email"], password=PASSWORD)) for a in ACCOUNTS]
    maya, nadia, arif, ben, sari = [u["id"] for u in users]
    circle = service.create_circle(maya, CircleCreate(
        name="Tangerang Neighbors", description="A small circle of neighbors building a little more breathing room, together.",
        accept_rules=True))["id"]
    for user in [nadia, arif, ben, sari]:
        token = service.create_invite(maya, circle)["token"]
        service.join(user, token)
    service.promote(maya, circle, nadia)
    for user in [maya, nadia, arif, ben, sari]:
        service.contribute(user, circle, 1_000_000, f"demo-opening-{user}")

    def request(applicant, title, category, summary, amount, private="", share=False):
        return service.create_request(applicant, circle, AidRequest(
            title=title, category=category, summary=summary, amount=amount,
            private_details=private, share_name=share))["id"]

    def vote_all(request_id, applicant, choice):
        for user in [maya, nadia, arif, ben, sari]:
            if user != applicant:
                service.vote(user, request_id, choice)
        service.finalize(maya, request_id)

    paid = request(ben, "Getting back on the road", "Livelihood", "A repair to a work bicycle helped restore a daily source of income.", 600_000, share=True)
    vote_all(paid, ben, "yes")
    service.pay(maya, paid)
    ready = request(nadia, "A little breathing room for rent", "Housing", "Short-term help with this month's rent after an unexpected interruption in work.", 950_000,
                    "Synthetic private note: the applicant has shared a fictional rent schedule with the stewards.")
    vote_all(ready, nadia, "yes")
    pending = request(arif, "Supporting a family through recovery", "Health", "Help with transport and household essentials while a family member recovers.", 1_200_000,
                      "Synthetic private note: recovery is expected to take two weeks. No real health records are stored.")
    service.vote(maya, pending, "yes")
    service.vote(nadia, pending, "yes")
    service.comment(maya, pending, "The requested amount is within our assistance cap. Please review the summary before casting your vote.", "circle")
    service.comment(arif, pending, "I have clarified the fictional cost breakdown for the stewards.", "private")
    rejected = request(sari, "Replacing essential equipment", "Livelihood", "A request to replace an item used for occasional freelance work; further context may help the circle decide.", 750_000, share=True)
    vote_all(rejected, sari, "no")
    with service.db.transaction(write=True) as conn:
        conn.execute("INSERT INTO settings VALUES ('demo_seeded','true')")


def is_demo(db):
    with db.transaction() as conn:
        return bool(conn.execute("SELECT 1 FROM settings WHERE key='demo_seeded'").fetchone())
