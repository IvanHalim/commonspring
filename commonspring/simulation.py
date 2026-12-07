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
