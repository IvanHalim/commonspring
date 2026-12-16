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
    """Common synthetic schedules. Use the service's apportionment, clock and ballot functions."""
    from random import Random
    from statistics import median
    from .money import equal_shares
    from .support import outcome, timeline

    rng = Random(seed)
    roster = list(range(10))
    output = []
    # Requests open in pairs before either can settle. Keep the same willingness
    # and recipient schedule across models, including failed or held payouts.
    draws = [[rng.randrange(100) for _ in roster] for _ in range(40)]
    for scenario, months, count, varied, turnout in (
            ("Four requests", 3, 4, False, 85),
            ("Forty requests", 12, 40, False, 85),
            ("Unequal deposits and late join", 6, 8, True, 75),
            ("Low turnout and early exit", 6, 8, True, 25),
            ("Overlapping circles and payment failures", 12, 12, True, 85)):
        for mode, pct in (("shared",0),("personal",100),("hybrid",80)):
            deposits = [0,5000,25000,70000,100000,100000,125000,150000,175000,250000] if varied else [100000]*10
            free = [value*pct//100 for value in deposits]
            locked = [value-own for value,own in zip(deposits,free)]
            overlap = count == 12
            other = 25000 if overlap else 0
            if overlap:
                # One transfer of free money to a second contract before locking
                # the remainder in this one. Neither can spend the other's share.
                free[9] -= other*pct//100
                locked[9] -= other-other*pct//100
            held = [0]*10
            deductions = [0]*10
            distribution = [0]*10
            used, pending = set(), set()
            events, hours, decisions = [], [], []
            totals = dict(own=0,gifts=0,shared=0,rejected=0,no_quorum=0,fees=0,shortfall=0,
                          review_minutes=0,manual_interventions=0,declined_attempts=0)
            ballots = electors = released = 0
            sponsor = 100000
            policy = dict(urgent=True,urgent_opt_out_hours=12,large_threshold=180000,voting_hours=168,opt_out_hours=48)
            for first in range(0,count,2):
                simultaneous = []
                if first==4 and turnout==25:
                    free[6] += locked[6]
                    released += locked[6]
                    locked[6] = 0
                members = [m for m in roster if not (varied and first==0 and m==9)
                           and not (turnout==25 and first>=4 and m==6)]
                for i in (first,first+1):
                    recipient = i%5
                    urgent = i==0
                    target = 200000 if i==2 else 100000 if i==0 else 20001
                    minimum = (target+1)//2
                    grant = target*(100-pct)//100
                    event = dict(expense=f"Expense {i+1}",requested=target,minimum=minimum,paid=0,
                                 outcome="verified",recipient=recipient,urgent=urgent,opens_day=first*months*30//count)
                    events.append(event)
                    totals["review_minutes"] += 6
                    if varied and i==4:
                        event["outcome"]="steward_unavailable"
                        totals["manual_interventions"] += 1
                        continue
                    takes, gifts, exempt = {}, {}, set()
                    delay = 0
                    if grant:
                        deadline, end = timeline(policy,dict(urgent=urgent,grant_amount=grant),0)
                        delay = end//3600
                        decisions.append(deadline//3600)
                        eligible = len(members)-1
                        votes = min(eligible,round(eligible*turnout/100))
                        no = 3 if i==5 else min(1,votes)
                        ballots += votes
                        electors += eligible
                        decision = outcome(eligible,votes-no,no)
                        event.update(decision=decision,yes=votes-no,no=no,did_not_vote=eligible-votes,
                                     vote_hours=deadline//3600,opt_out_deadline_hours=delay)
                        for m, share in equal_shares(grant,members).items():
                            take = min(share,locked[m])
                            # Two simultaneous exemptions, a second attempt and
                            # one member who saves the allowance for the large vote.
                            attempts = {0:{5,7},1:{5},2:{8},count-1:{4}}.get(i,set())
                            if take and m in attempts and m!=recipient:
                                if m in used or m in pending:
                                    totals["declined_attempts"] += 1
                                else:
                                    pending.add(m)
                                    exempt.add(m)
                                    take = 0
                            takes[m] = take
                            locked[m] -= take
                        if decision!="approved":
                            totals["no_quorum" if decision=="expired_no_quorum" else "rejected"] += 1
                            event["outcome"]=decision
                    remaining = target-sum(takes.values())
                    if event["outcome"]=="verified":
                        for m in members:
                            if m!=recipient and remaining and draws[i][m] < 60:
                                gifts[m] = min(free[m],remaining,30000)
                                free[m] -= gifts[m]
                                remaining -= gifts[m]
                        totals["shortfall"] += remaining
                    simultaneous.append((i,event,takes,gifts,exempt,delay))
                for i,event,takes,gifts,exempt,delay in simultaneous:
                    amount = sum(takes.values())+sum(gifts.values())
                    state = event["outcome"]
                    if state=="verified":
                        if amount<event["minimum"]:
                            state="expired_unfunded"
                        elif overlap and i==6:
                            state="source_failed"
                        elif overlap and i==count-1:
                            state="uncertain"
                        else:
                            state="paid"
                    event.update(outcome=state,proposed=amount,exemptions=len(exempt))
                    if state in ("uncertain","source_failed"):
                        totals["manual_interventions"] += 1
                        totals["review_minutes"] += 25
                    if state!="uncertain":
                        pending.difference_update(exempt)
                    if state=="paid":
                        used.update(exempt)
                        totals["shared"] += sum(takes.values())
                        totals["gifts"] += sum(gifts.values())
                        totals["fees"] += 2000
                        totals["review_minutes"] += 8
                        distribution[event["recipient"]] += amount
                        event["paid"]=amount
                        hours.append(delay+2)
                    for m in roster:
                        amount_m = takes.get(m,0)+gifts.get(m,0)
                        if state=="paid":
                            deductions[m] += amount_m
                        elif state=="uncertain":
                            held[m] += amount_m
                        else:
                            locked[m] += takes.get(m,0)
                            free[m] += gifts.get(m,0)
            requested = sum(e["requested"] for e in events)
            paid = sum(distribution)
            remaining = [free[m]+locked[m]+(other if m==9 else 0) for m in roster]
            assert all(remaining[m]+held[m]+deductions[m]==deposits[m] for m in roster)
            assert sum(deductions)==paid and totals["fees"]<=sponsor
            output.append(dict(scenario=scenario,arrangement=mode,months=months,requests=count,
                requested=requested,paid=paid,unmet=requested-paid,unused=sum(remaining),reserved=sum(held),
                opt_outs=len(used),pending_opt_outs=len(pending),protection_pct=round(100/count,2) if pct<100 else 0,
                participation_pct=round(100*ballots/electors,2) if electors else 0,
                decision_hours=median(decisions) if decisions else None,median_hours=median(hours) if hours else None,
                deductions=deductions,remaining_claims=remaining,held_by_owner=held,distribution=distribution,
                releases=released+sum(locked),other_circle=other,recommitted=0,events=events,**totals))
    return dict(seed=seed,items=output,assumptions=[
        "Ten synthetic owners start with Rp1,000,000 total. Shared, personal and 80% personal hybrid use the same inputs within each schedule. These are examples, not forecasts.",
        "Pairs open together. Half the target is useful. Two members try to opt out early, one tries twice and one waits for the large request. One allowance covers 25% of four requests or 2.5% of forty.",
        "An urgent vote takes 48 hours plus 12 for exemptions. Other votes take seven days or fourteen for a grant of at least Rp180,000, then two days. Payment review adds two hours.",
        "Each willing donor offers up to Rp30,000 from free funds. The test sponsor has Rp100,000 and pays Rp2,000 per completed payout. Uncertain amounts stay held through closure.",
        "Unequal schedules include a late entrant and a steward absence. Low turnout includes a reviewed exit. The overlapping run sets aside Rp25,000 in another circle. Unused includes those separate funds."
    ])
