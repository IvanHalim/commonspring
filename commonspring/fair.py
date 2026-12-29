"""Policy 6. The allocation is the reservation, and its posted journal is the debit.

All decisions use the caller's transaction and clock. Neither a budget nor a
beneficiary allowance is money. Do not maintain a second mutable cash counter.
"""
from . import independent, limits, money, terms
from .domain import DomainError
from .provider import canonical, digest

DAY = 86400


def usage(c, t, who):
    pending = c.execute(f"""SELECT COALESCE(sum(a.amount),0) FROM allocations a
        JOIN needs n ON n.id=a.need WHERE n.term=? AND n.applicant=?
        AND a.kind='grant' AND a.state IN {money.HELD}""", (t["id"], who)).fetchone()[0]
    settled = c.execute("""SELECT COALESCE(-sum(e.amount),0) FROM ownership_entries e
        JOIN payment_orders o ON o.id=e.source WHERE o.term=? AND o.owner=? AND e.kind='grant'""",
                        (t["id"], who)).fetchone()[0]
    return dict(settled=settled, pending=pending)


def exposure(c, t, who, now):
    from .participation import budget, schedule
    rolling_days = schedule(c, t)["rolling_days"]
    accepted = budget(c, t, who)
    request, rolling = c.execute("SELECT request_pct,rolling_pct FROM participation_terms WHERE term=?",
                                 (t["id"],)).fetchone()
    held = c.execute(f"""SELECT COALESCE(sum(amount),0) FROM allocations WHERE term=? AND owner=?
        AND kind='grant' AND state IN {money.HELD}""", (t["id"], who)).fetchone()[0]
    # A return offsets the debit in the same settlement cohort, even across a month boundary.
    spent, recent = c.execute("""SELECT COALESCE(-SUM(e.amount),0),
        COALESCE(-SUM(CASE WHEN s.settled>? THEN e.amount ELSE 0 END),0)
        FROM ownership_entries e JOIN fair_settlements s ON e.source=s.transfer
        WHERE e.term=? AND e.owner=? AND e.kind='grant'""", (now-rolling_days*DAY, t["id"], who)).fetchone()
    caps = {"available commitment": money._funds(c, t, who)["committed_available"],
            "per-request budget": accepted*request//100, f"rolling {rolling_days} days": max(0, accepted*rolling//100-recent-held),
            "term budget": max(0, accepted-spent-held), "pilot assessment": limits.preset(c)["deduction"]}
    return dict(exposure=accepted, exposure_used=held+spent, rolling_used=held+recent,
                capacity=min(caps.values()), caps=caps)


def profile(c, t, who, now):
    from . import participation
    result = participation.profile(c, t, who, now)
    result.update(usage(c, t, who), **exposure(c, t, who, now))
    result.update(remaining=max(0, result["limit"]-result["settled"]-result["pending"]),
                  coverage=independent.covered(c, t, now))
    return result


def allowance(c, t, n, now):
    data = profile(c, t, n["applicant"], now)
    limit = data["limit"]
    if n["urgent"]:
        maximum = independent.emergency(c, n, now)
        limit = max(limit, data["ceiling"]//4)
        data["emergency_maximum"] = maximum
    remaining = max(0, limit-data["settled"]-data["pending"])
    data.update(applicable_limit=limit, remaining=min(remaining, data.get("emergency_maximum", remaining)))
    return data


def voters(c, t, n, now):
    from . import support
    return [r[0] for r in c.execute("SELECT user_id FROM participants WHERE term=? ORDER BY user_id", (t["id"],))
            if terms.eligible(c, t["id"], r[0], now) and not independent.conflicted(c, n, r[0])
            and not support.reviewing(c, n["id"], r[0])]


def required(size):
    return max(1, (3*size+3)//4)


def plan(c, t, n, now):
    """Build the private evidence and the safe public preview in one place."""
    from . import participation
    aid = allowance(c, t, n, now)
    roster = {u: exposure(c, t, u, now) for u, in c.execute(
        "SELECT user_id FROM participants WHERE term=? AND user_id!=? ORDER BY user_id", (t["id"], n["applicant"]))
        if participation.funding(c, t, u, now)}
    size = len(roster)
    electorate = voters(c, t, n, now)
    pool = money._pool(c, t)["available"]
    pilot = max(0, limits.outgoing_available(c)-n["own"])
    caps = {}
    if size:
        caps = {"requested amount": n["grant_amount"]//size, "protected pool": pool//size,
                "recipient allowance": aid["remaining"]//size, "pilot outgoing": pilot//size}
        for name in next(iter(roster.values()))["caps"]:
            caps[name] = min(owner["caps"][name] for owner in roster.values())
    if not electorate or not size:
        caps["no eligible voters or funders"] = 0
    if not aid["coverage"]:
        caps["independent coverage unavailable"] = 0
    if n["urgent"] and not aid.get("emergency_maximum"):
        caps["independent emergency approval required"] = 0
    q = min(caps.values())
    binding = ", ".join(name for name, value in caps.items() if value == q)
    if q == 0 and "available commitment" in binding:
        binding += ". A funder can add a commitment, request a reviewed pause or leave"
    public = dict(common_share=q, funding_count=size, collective=size*q,
                  gap=n["target"]-n["own"]-size*q, binding=binding, required_yes=required(len(electorate)))
    return public, dict(policy=6, beneficiary=n["applicant"], aid=aid, roster=roster,
                        pool=pool, pilot=pilot, caps=caps, electorate=electorate, **public)


def reserve(c, t, n, now):
    from . import support
    if not money._solvent(c, t["id"]):
        raise DomainError("The agreement needs reconciliation.", 409)
    result, snapshot = plan(c, t, n, now)
    q, key = result["common_share"], n["id"]
    if not q:
        raise DomainError(f"No equal share available ({result['binding']}). Gap Rp{result['gap']:,}. "
                          "Consider a separate voluntary request.", 409)
    c.execute("INSERT INTO fair_plans VALUES(?,?,?,?,?,?,?)",
              (key, q, result["funding_count"], result["required_yes"], result["binding"], canonical(snapshot), now))
    c.executemany("INSERT INTO electorate(need,voter) VALUES(?,?)", [(key, u) for u in snapshot["electorate"]])
    if n["own"]:
        money.reserve_own(c, n, now)
    for ordinal, owner in enumerate(snapshot["roster"]):
        limits.check_assessment(c, owner, q)
        c.execute("INSERT INTO assessments VALUES(?,?,?,?,?)", (key, owner, ordinal, q, q))
        money._reserve(c, t, key, owner, "grant", q, now)
    support.event(c, key, None, "equal shares reserved", now, canonical(result))


def cancel(c, n, now, reason):
    """Only the locked, conclusively unsent branch can release money locally."""
    from . import support
    n = support.get(c, n["id"])
    if n["status"] in ("draft", "open"):
        support.expire(c, n, now, "cancelled")
    elif n["status"] == "finalized":
        o = c.execute("""SELECT * FROM payment_orders WHERE need=?
            AND state IN ('finalized','queued')""", (n["id"],)).fetchone()
        if not o or c.execute("SELECT 1 FROM batch_dispatch WHERE transfer=?", (o["id"],)).fetchone():
            return False
        money._cancel(c, o, "cancelled", now)
    else:
        return False
    support.event(c, n["id"], None, "unsubmitted funding closed", now, reason)
    return True


def cutoff(c, t, who, now, reason):
    from . import support
    if reason != "pause":
        for n in c.execute("""SELECT * FROM needs WHERE term=? AND applicant=?
                AND status IN ('draft','open','finalized')""", (t["id"], who)).fetchall():
            if reason == "restriction" and (not n["grant_amount"] or
                    (n["urgent"] and independent.emergency(c, n, now))):
                continue
            cancel(c, n, now, reason)
        c.execute("""INSERT OR IGNORE INTO invalid_verifications
            SELECT e.id,? FROM need_events e JOIN needs n ON e.need=n.id
            WHERE n.term=? AND e.actor=? AND e.event='verify' AND n.status IN ('open','finalized')""",
                  (reason, t["id"], who))
        c.execute("""INSERT OR IGNORE INTO revoked_signatures
            SELECT o.id,s.signer,? FROM order_signatures s JOIN payment_orders o ON s.transfer=o.id
            WHERE o.term=? AND s.signer=? AND o.state IN ('finalized','queued','uncertain')
            AND NOT EXISTS(SELECT 1 FROM batch_dispatch WHERE transfer=o.id)""", (reason, t["id"], who))
    for a in c.execute("""SELECT * FROM allocations WHERE term=? AND owner=? AND state='reserved'
            AND (kind='grant' OR (kind='gift' AND ? IN ('exit','restriction')))""", (t["id"], who, reason)).fetchall():
        c.execute("UPDATE allocations SET state='released' WHERE id=?", (a["id"],))
        support.event(c, a["need"], who, "tentative source released", now, canonical(
            dict(allocation=a["id"], amount=a["amount"], reason=reason)))


def verifier_valid(c, t, n, now):
    from . import support
    invalid = c.execute("""SELECT 1 FROM invalid_verifications WHERE event=(
        SELECT MAX(id) FROM need_events WHERE need=? AND event='verify')""", (n["id"],)).fetchone()
    return bool(not invalid and n["verifier"] in support.reviewers(c, n)
                and terms.eligible(c, t["id"], n["verifier"], now)
                and not independent.conflicted(c, n, n["verifier"]))


def blocker(c, t, n, now):
    """Pending includes this plan in every live state. Do not add the amount twice."""
    from . import support, participation
    if not participation.present(c, t, n["applicant"], now):
        return "Recipient participation closed"
    if not verifier_valid(c, t, n, now):
        return "A replacement independent verifier is required"
    if n["decision"] != "approved":
        return "Waiting for the vote and opt-out windows"
    result = support.tally(c, n["id"])
    if not result["electorate"] or result["yes"] < required(result["electorate"]):
        return "Insufficient valid votes. Request a fresh decision"
    data = allowance(c, t, n, now)
    if data["pending"] + data["settled"] > data["applicable_limit"]:
        return "Corrected qualifying months require review"
    if n["urgent"]:
        amount = money._funded(n, money._sources(c, n["id"]))["grant"]
        if not data["emergency_maximum"] or amount > data["emergency_maximum"]:
            return "Emergency authority is missing or expired"
    elif not terms.eligible(c, t["id"], n["applicant"], now):
        return "Ordinary support is restricted"
    problem = independent.blocker(c, t, n, now)
    if problem:
        return problem
    candidates = support.reviewers(c, n) - {n["verifier"]}
    if sum(1 for who in candidates if not independent.conflicted(c, n, who)) < 2:
        return "Two eligible payment approvers other than the verifier are required"
    return ""


def destination(c, t, n, now):
    if c.execute("SELECT mode FROM environment").fetchone()[0] == "simulation":
        return dict(id=None, version=1, suffix="test", reviewed=True)
    from .payments import Payments
    from .support import reviewers
    d = Payments._latest(c, t["circle_id"], n["applicant"])
    if (d and d["reviewer"] in reviewers(c, n) and not independent.conflicted(c, n, d["reviewer"])
            and terms.eligible(c, t["id"], d["reviewer"], now)):
        return d


def latest(c, key):
    return c.execute("""SELECT f.*,coalesce(r.accepted,0) AS confirmed FROM fair_offers f
        LEFT JOIN fair_responses r USING(digest) WHERE f.need=? ORDER BY f.rowid DESC LIMIT 1""", (key,)).fetchone()


def instructions(t, n, rows, dest, deadline):
    return canonical(dict(term=t["id"], version=t["version"], need=n["id"], applicant=n["applicant"],
                          amount=sum(r["amount"] for r in rows), minimum=n["minimum"], target=n["target"],
                          sources=sorted((r["id"], r["kind"], r["owner"], r["amount"]) for r in rows),
                          destination="bank", dest=dest["id"], version_destination=dest["version"], deadline=deadline))


def offer(c, t, n, now):
    """Issue one version per actual payable plan. Edits never buy another 72 hours."""
    from . import support
    key = n["id"]
    old = latest(c, key)
    from .participation import schedule
    deadline = old["deadline"] if old else min(now+schedule(c, t)["offer_hours"]*3600, n["deadline"])
    rows = money._sources(c, key)
    funds = money._funded(n, rows)
    dest = destination(c, t, n, now)
    plan_text = instructions(t, n, rows, dest, deadline) if dest else None
    unchanged = old and plan_text == old["plan"]
    if now >= deadline and not (unchanged and old["confirmed"]):
        support.expire(c, n, now)
        return
    if not funds["grant"] or not money._ready(n, funds) or unchanged or not dest:
        return
    if blocker(c, t, n, now) or money._paused(c, t) or not money._solvent(c, t["id"]):
        return
    token = digest([plan_text, now, old["digest"] if old else ""])
    c.execute("INSERT INTO fair_offers VALUES(?,?,?,?,?,?,?,?,?)", (
        token, key, n["applicant"], funds["total"], dest["version"], dest["suffix"], plan_text, now, deadline))
    support.event(c, key, None, "payable offer", now, token)
    support.notify(c, n, [n["applicant"]], "offer-"+token, now,
                   "Your approved payout needs confirmation. Check the private amount and deadline.")


def confirmed(c, t, n, rows, now):
    item = latest(c, n["id"])
    dest = destination(c, t, n, now)
    return bool(item and item["confirmed"] and dest and
                item["plan"] == instructions(t, n, rows, dest, item["deadline"]))


def tick(c, now):
    for n in c.execute("""SELECT n.* FROM needs n JOIN terms t ON t.id=n.term
        WHERE t.policy_version=6 AND n.grant_amount>0 AND n.status IN ('open','finalized')
        AND n.decision='approved' ORDER BY n.deadline""").fetchall():
        t = money._term(c, n["term"])
        if n["deadline"] <= now:
            continue
        if n["status"] == "open":
            offer(c, t, n, now)
        problem = blocker(c, t, n, now)
        if problem:
            first = independent.bound(c, n, now, problem)
            if now >= first:
                cancel(c, n, now, problem)
