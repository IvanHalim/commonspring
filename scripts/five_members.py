"""Offline, disposable comparison. The production service has no policy bypass.

Control runs change only the beneficiary ceiling and ordinary tier calculation
inside this separate process. The accepted funder limits and every other
authorization, including the emergency maximum, still run through the service.
"""
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from commonspring import fair, money, terms, worker
from commonspring.domain import DomainError
from tests.fair_fixture import FairCase, month, DAY


def run(branch, capped):
    case = FairCase()
    case.setUp()
    real = fair.profile

    def control(c, t, who, now):
        # Rp400,000 is also the largest request in this experiment.
        data = real(c, t, who, now)
        data.update(limit=400000, remaining=400000-data["pending"]-data["settled"])
        return data

    try:
        with nullcontext() if capped else patch.object(fair, "profile", control):
            case.start()
            case.fund(1 if branch in ("ordinary month 1", "urgent month 1") else 3)
            requested, funded, delay = 400000, 0, None
            applied = case.clock()
            try:
                key = case.apply(urgent=branch=="urgent month 1")
            except DomainError as exc:
                if not (branch=="ordinary month 1" and capped and "No ordinary allowance" in str(exc)):
                    raise
            else:
                case.review(key, maximum=400000)
                case.approve(key)
                funded = case.item(key)["breakdown"]["grant"]
                case.payout(key)
                delay = (case.clock()-applied)//3600
            if branch=="early exit month 3":
                case.leave_term()
                case.clock.advance(14*DAY)
            elif branch=="missed deposit month 3":
                for u in set(case.users)-{"bob"}:
                    money.deposit(case.svc,case.pay,u,case.key,100000,"paid-april")
                for day in (1,7,14,30,44):
                    case.clock.value = month(5)+day*DAY
                    if day==1:
                        for u in set(case.users)-{"bob"}:
                            money.deposit(case.svc,case.pay,u,case.key,100000,"paid-may")
                    worker.tick(case.svc,case.pay,None)
            worker.tick(case.svc,case.pay,None)
            with case.db.transaction() as c:
                t = terms._term(c,case.key)
                aid = fair.usage(c,t,"bob")
                cost = {u: fair.exposure(c,t,u,case.clock())["exposure_used"]
                        for u in case.users if u!="bob"}
                own = money._funds(c,t,"bob")
                gross = c.execute("SELECT SUM(amount) FROM term_receipts WHERE owner='bob'").fetchone()[0]
                reviews = c.execute("SELECT count(*) FROM review_plans").fetchone()[0]
                referrals = c.execute("SELECT count(*) FROM missed_episodes WHERE case_id IS NOT NULL").fetchone()[0]
                findings = c.execute("SELECT count(*) FROM current_incidents").fetchone()[0]
                paid = aid["settled"]
                financed = fair.exposure(c,t,"bob",case.clock())["exposure_used"]
                assert paid == sum(cost.values()) == funded and aid["pending"] == 0
                assert (paid == (0 if branch=="ordinary month 1" else 100000) if capped else paid == 400000)
                assert own["total"] == gross and not findings and referrals == int(branch.startswith("missed"))
                return dict(branch=branch, recipient_rule=capped, requested=requested, funded=funded, settled=paid,
                    unmet=requested-paid, cost=cost, peak_usage=funded, elapsed_hours=delay,
                    legitimate_request_blocked=int(not paid), prepayment_reviews=reviews,
                    missed_due_referrals=referrals, automatic_adverse_findings=findings,
                    mistaken_flags=findings+max(0,referrals-int(branch.startswith("missed"))),
                    gross_deposits=gross, owner_balance=own["total"], free_wallet=own["available"],
                    financed=financed, net_collective_benefit=paid-financed)
    finally:
        case.doCleanups()


def comparison():
    return [run(name, capped) for name in ("ordinary month 1", "urgent month 1",
            "early exit month 3", "missed deposit month 3") for capped in (False, True)]


if __name__ == "__main__":
    print(json.dumps(comparison(), indent=2))
