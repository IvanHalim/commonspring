"""Deterministic, integer-only illustrations; no actuarial predictions."""

import math


def simulate(settings):
    balance = settings.starting_balance
    total_paid = 0
    total_unmet = 0
    rows = []
    # Round missed members UP: a conservative, explicit whole-person assumption.
    missed_members = math.ceil(settings.members * settings.missed_pct / 100)
    inflow = (settings.members - missed_members) * settings.monthly_contribution
    for month in range(1, settings.months + 1):
        opening = balance
        balance += inflow
        count = settings.requests_per_month
        if month == settings.shock_month:
            count += settings.shock_requests
        available = max(0, balance - settings.reserve_floor)
        paid_count = min(count, available // settings.request_amount)
        paid = paid_count * settings.request_amount
        unmet = (count - paid_count) * settings.request_amount
        balance -= paid
        total_paid += paid
        total_unmet += unmet
        rows.append({"month": month, "opening": opening, "contributions": inflow,
                     "requested": count * settings.request_amount, "paid": paid,
                     "unmet": unmet, "funded_requests": paid_count,
                     "unfunded_requests": count - paid_count, "closing": balance,
                     "available": max(0, balance - settings.reserve_floor)})
    return {"rows": rows, "total_paid": total_paid, "total_unmet": total_unmet,
            "ending_balance": balance, "monthly_inflow": inflow,
            "missed_members": missed_members,
            "assumptions": "Illustration only. Fixed monthly inflows; contributions arrive before requests; whole grants are funded in sequence; unmet requests do not roll forward. No fees, returns, loans, or probability estimates."}


def compare_terms(seed=42):
    """Use common random numbers across arrangements and integer IDR source budgets."""
    import random
    from statistics import median

    rng = random.Random(seed)
    # Same needs, resources, recipient order and donation draws for every policy.
    deposits = [0, 10_000, 150_000, 300_000, 500_000, 700_000, 1_000_000, 1_500_000]
    needs = [
        ("newcomer emergency", 0, 800_000, "pass"),
        ("overlooked transport", 1, 400_000, "pass"),
        ("next month's rent", 0, 500_000, "pass"),
        ("routine need", 2, 200_000, "pass"),
        ("missed quorum", 1, 300_000, "no_quorum"),
        ("negative vote", 2, 350_000, "rejected"),
        ("unavailable reviewer", 1, 100_000, "unassigned"),
        ("lost acknowledgement", 0, 200_000, "uncertain"),
        ("last day", 2, 150_000, "late"),
    ]
    draws = [[rng.random() for _ in deposits] for _ in needs]
    output = []
    for scenario, probability, blockers in (("Generous", .85, 1), ("Low participation", .15, 0),
                                              ("Repeated obstruction", .65, 3)):
        for arrangement, share, veto in (("shared", 0, False), ("shared", 0, True),
                                         ("personal", 100, False), ("hybrid", 80, False), ("hybrid", 80, True)):
            owners = [v*share//100 for v in deposits]
            pool = sum(deposits)-sum(owners)
            reserve = min(pool, 100_000)
            unspent = 3 if veto else 0
            amounts = dict(own=0, gifts=0, shared=0)
            outcomes = dict(blocked=0, no_quorum=0, rejected=0, unassigned=0, uncertain=0,
                            expired=0, insufficient=0, reserved=0, review_minutes=0)
            distribution = [0,0,0]
            hours, decisions, events = [], [], []
            for i, (name, applicant, amount, result) in enumerate(needs):
                grant = amount*(100-share)//100
                minimum = amount//2
                event = dict(expense=name, requested=amount, paid=0, outcome="verified")
                events.append(event)
                outcomes["review_minutes"] += 4
                if result == "unassigned" or result == "late" and grant:
                    state = "unassigned" if result == "unassigned" else "expired"
                    outcomes[state] += 1
                    event["outcome"] = state
                    continue
                outcomes["review_minutes"] += 6
                elapsed = 4
                if grant:
                    elapsed += 24
                    lost = None
                    if result in ("no_quorum", "rejected"):
                        lost = result
                    elif pool-reserve < grant:
                        lost = "insufficient"
                    elif veto and i < blockers and unspent:
                        # Two simultaneous attempts on the first approval. Only one succeeds.
                        for _ in range(2 if i == 0 else 1):
                            if lost is None:
                                unspent -= 1
                                lost = "blocked"
                                elapsed += 1
                                outcomes["review_minutes"] += 12
                    elif veto:
                        elapsed += 6 if i == 0 else 48
                    if lost:
                        event["outcome"] = lost
                        outcomes[lost] += 1
                        grant = 0
                decisions.append(elapsed)
                # Independent gifts are budgeted for the original non-grant portion.
                personal_target = amount*share//100
                own = min(owners[applicant], personal_target//2)
                needed = personal_target-own
                pledged = {}
                for donor, available in enumerate(owners):
                    willingness = probability*(.18 if i == 1 else 1)
                    if donor != applicant and draws[i][donor] < willingness and needed:
                        offer = min(available, 180_000, needed)
                        pledged[donor] = offer
                        needed -= offer
                gifts = sum(pledged.values())
                total = own + gifts + grant
                if total < minimum:
                    if event["outcome"] == "verified":
                        outcomes["insufficient"] += 1
                        event["outcome"] = "insufficient"
                    continue
                owners[applicant] -= own
                for donor, gift in pledged.items():
                    owners[donor] -= gift
                pool -= grant
                outcomes["review_minutes"] += 8
                elapsed += 2 + (6 if gifts else 0)
                hours.append(elapsed)
                if result == "uncertain":
                    outcomes["uncertain"] += 1
                    outcomes["reserved"] += total
                    outcomes["review_minutes"] += 25
                    event["outcome"] = "uncertain"
                    continue
                distribution[applicant] += total
                amounts["own"] += own
                amounts["gifts"] += gifts
                amounts["shared"] += grant
                event.update(paid=total, payment_hours=elapsed)
            paid = sum(distribution)
            requested = sum(n[2] for n in needs)
            assert paid == sum(amounts.values()) == sum(deposits)-pool-sum(owners)-outcomes["reserved"]
            output.append(dict(scenario=scenario, arrangement=arrangement, veto=veto, requested=requested,
                paid=paid, fulfillment_pct=round(paid*100/requested,2), distribution=distribution,
                unused=pool+sum(owners), median_hours=median(hours) if hours else None,
                decision_hours=median(decisions), released_at_renewal=unspent, recommitted=0,
                events=events, **outcomes, **amounts))
    return dict(seed=seed, items=output, assumptions=[
        "Eight fictional members make one round of deposits from Rp0 to Rp1,500,000, including a newcomer on an approved pause. Three sustained members commit only in enabled runs. No fees.",
        "Nine expenses include a popular emergency, overlooked transport, a different rent month, an unavailable reviewer, a lost acknowledgement and a late need. Distribution follows recipient order. Unused includes reserves and excludes uncertain payments.",
        "Assumed donor probabilities are 85%, 15% and 65%. Overlooked requests get 18% of that chance. Each donor offers up to Rp180,000. Half funding is useful. The example hybrid is 80% personal.",
        "A shared vote takes 24 hours. Passing grants wait 48 more hours or six for the verified emergency. In generous and obstruction scenarios two holders try to block the first approval. Only one spends. Obstruction assumes up to three distinct blocks. Unused rights release on renewal.",
        "Median hours measure payment eligibility. Review minutes include volunteer effort. This illustration predicts neither member behavior nor fairness."
    ])
