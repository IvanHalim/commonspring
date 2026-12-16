"""Rerunnable IDR monthly planning scenarios. Inputs are estimates, never member charges."""
import argparse
from decimal import Decimal
import json
import math
from pathlib import Path

DEFAULT=Path(__file__).resolve().parents[1]/"docs"/"cost_inputs.json"


def period_workload(a, seats, circles, payments, payouts, refunds):
    """Expected monthly work in addition to the v0.3 transport and cash model.

    Fractional arrivals are long-run expectations. Only stored records and
    notification volumes are rounded up. A mixed-source payout stays one send.
    """
    for key in ("agreement_fraction", "personal_share", "hybrid_share", "opt_out_use",
                "recovery_fraction", "source_failure_fraction", "dispute_fraction", "appeal_fraction", "urgent_fraction"):
        if not 0 <= a[key] <= 1:
            raise ValueError(f"{key} must be a fraction between zero and one.")
    personal, hybrid = a["personal_share"], a["hybrid_share"]
    if personal + hybrid > 1 or a["term_months"] <= 0:
        raise ValueError("Provide disjoint arrangement shares and a positive term length.")
    if any(a[key] < 0 for key in ("donors_per_gift_case", "bytes_per_evidence", "verifier_minutes",
                                 "urgent_minutes", "review_minutes", "reviewer_hour_idr")):
        raise ValueError("Workload inputs must be nonnegative.")
    if a["applications_per_payout"] < 1 or a["evidence_per_case"] < 1:
        raise ValueError("Allow at least one application per payout and one statement per case.")
    share = a["agreement_fraction"]
    cases = payouts * share * a["applications_per_payout"]
    hybrid_payouts = payouts * share * hybrid
    # All modeled personal or hybrid applications include self funding and gifts.
    sources = (1-personal)*a["circle_size"] + (personal+hybrid)*(1+a["donors_per_gift_case"])
    allocations = math.ceil(cases * sources)
    postings = math.ceil(share * ((payments + refunds) * (1 + hybrid) + payouts * sources))
    evidence = math.ceil(cases * a["evidence_per_case"])
    disputes = cases * a["dispute_fraction"]
    appeals = disputes * a["appeal_fraction"]
    rounds = disputes + appeals
    renewal = share * seats / a["term_months"]
    reservations = math.ceil(renewal * (1-personal) * a["opt_out_use"])
    windows = cases * (1-personal)
    expirations = math.ceil(cases + windows + share * circles / a["term_months"])
    # Scope: two evidence stewards, a circle summary, two notices per donor,
    # one per renewal seat, opt-out reminders for assessed owners and the private case parties.
    notices = math.ceil(cases * (2 + a["circle_size"] + 2*(sources-1-hybrid))
                        + renewal + windows * a["circle_size"] + 3*rounds)
    writes = math.ceil(2*postings + 3*allocations + evidence + 4*cases + 6*rounds
                       + 3*renewal + 3*reservations + expirations + notices)
    reads = math.ceil(2*allocations + 2*evidence + 3*rounds + expirations + renewal)
    verification = cases * (a["verifier_minutes"] + a["urgent_fraction"]*a["urgent_minutes"]) / 60
    review = rounds * a["review_minutes"] / 60
    return dict(applications=round(cases, 2), hybrid_payouts=round(hybrid_payouts, 2),
                ownership_entries=postings, allocations=allocations, evidence_records=evidence,
                evidence_bytes=evidence*a["bytes_per_evidence"], opt_out_reservations=reservations,
                expiration_jobs=expirations, extra_notices=notices, extra_reads=reads, extra_writes=writes,
                extra_disputes=round(disputes, 3), appeals=round(appeals, 3),
                verification_hours=round(verification, 2), reviewer_hours=round(review, 2),
                reviewer_labor_idr=round(review*a["reviewer_hour_idr"]))


def estimate(config,scenario):
    a=config["assumptions"]|scenario
    members=a["active"]
    seats=math.ceil(members*a["overlap"])
    circles=math.ceil(seats/a["circle_size"])
    payments=round(members*a["contributions_per_member"])
    payouts=round(circles*a["payouts_per_circle"])
    refunds=round(payments*a["refund_rate"])
    attempts=round((payments+payouts)/a["success_fraction"])
    sizes=a["size_mix"]
    if abs(sum(r[1] for r in sizes)-1)>1e-7 or min(n for n,_ in sizes)<=0:
        raise ValueError("Provide positive contribution amounts and weights summing to one.")
    principal=round(payments*sum(n*w for n,w in sizes))
    grants=payouts*a["grant_idr"]
    channel=payments*a["va_fee"]+payouts*max(a["payout_floor"],math.ceil(a["grant_idr"]*a["payout_rate"]))
    processing=(payments+payouts+refunds)*a["processing_fee"]
    for key in ("member_account_idr","source_authorization_idr","custody_idr",
                "compressed_checkpoint_mib","checkpoint_retention_days"):
        if a[key]<0:
            raise ValueError("Negative partner or recovery estimate.")
    work=period_workload(a,seats,circles,payments,payouts,refunds)
    accounts=round(members*a["member_account_idr"]*a["agreement_fraction"])
    custody=round(a["custody_idr"]*a["agreement_fraction"])
    # Per-source authorization inside a single parent grant. No assumption of
    # availability or price of internal movements or of multi-rail payouts.
    source_count=math.ceil(work["allocations"]/a["applications_per_payout"])
    source_cost=source_count*a["source_authorization_idr"]
    accrued=channel+processing+accounts+source_cost
    minimum=a["monthly_min_usd"]*a["fx_idr_usd"] if accrued and not a["first_month"] else 0
    provider=math.ceil(Decimal(str(max(accrued,minimum)))*(1+Decimal(str(a["assumed_fee_tax"]))))
    reads=members*a["reads_per_member"]+work["extra_reads"]
    writes=seats*a["writes_per_seat"]+attempts+refunds+work["extra_writes"]
    deliveries=math.ceil((payments+payouts+refunds)*(1+a["callback_retry_rate"]))
    notifications=seats*a["notices_per_seat"]+work["extra_notices"]
    # Capacity steps are explicit planning assumptions, independent of actual vendors' limits.
    units=max(1,math.ceil(reads/a["reads_per_unit"]),math.ceil(writes/a["writes_per_unit"]),math.ceil(a["peak_concurrency"]/a["concurrency_per_unit"]))
    hosting=units*a["host_month_usd"]*a["fx_idr_usd"]
    stored_bytes=a["history_months"]*((writes+deliveries)*a["bytes_per_record"]+work["evidence_bytes"])
    storage=math.ceil(stored_bytes/(1024**3))
    protected_storage=max(1,storage*a["backup_copies"])*a["storage_gb_idr"]
    checkpoint_gib=math.ceil(a["compressed_checkpoint_mib"]*writes*a["recovery_fraction"]*
                             a["agreement_fraction"]*a["checkpoint_retention_days"]/30/1024)
    recovery_idr=checkpoint_gib*a["storage_gb_idr"]
    logs=max(0,reads*a["log_bytes_per_read"]/1024**2-a["free_log_mb"])*a["log_mb_idr"]+a["monitor_idr"]
    notices=max(0,notifications-a["free_notices"])*a["notice_idr"]
    exceptions=attempts*a["exception_rate"]+source_count*a["source_failure_fraction"]
    disputes=circles*a["disputes_per_circle"]+work["extra_disputes"]
    platform_hours=a["platform_fixed_hours"]+(exceptions*a["exception_minutes"]+disputes*a["staff_dispute_minutes"])/60
    steward_hours=(2*payouts*a["approval_minutes"]+circles*a["steward_minutes"]+disputes*a["steward_dispute_minutes"])/60+work["verification_hours"]
    staff=platform_hours*a["staff_hour_idr"]
    steward=steward_hours*a["steward_hour_idr"]
    occasional=a["annual_review_idr"]/12+a["incident_monthly_probability"]*a["incident_idr"]+disputes*a["external_fraction"]*a["external_case_idr"]
    total=round(custody+recovery_idr+provider+hosting+protected_storage+logs+notices+staff+steward+occasional+work["reviewer_labor_idr"])
    return dict(**work,member_accounts_idr=accounts,custody_idr=custody,source_count=source_count,
        source_cost_idr=source_cost,checkpoint_gib=checkpoint_gib,recovery_idr=recovery_idr,
        retained_mib=round(stored_bytes/1024**2,2),
        active=members,seats=seats,circles=circles,collections=payments,payouts=payouts,refunds=refunds,attempts=attempts,
        contribution_principal=principal,grant_principal=grants,reads=reads,writes=writes,deliveries=deliveries,notifications=notifications,capacity_units=units,
        storage_gib=storage,channel_fees=round(channel),processing_fees=processing,minimum_topup=round(max(0,minimum-accrued)),provider_idr=provider,
        hosting_idr=round(hosting),storage_backup_idr=round(protected_storage),monitor_log_idr=round(logs),notices_idr=round(notices),
        platform_hours=round(platform_hours,2),steward_hours=round(steward_hours,2),platform_labor_idr=round(staff),steward_labor_idr=round(steward),
        occasional_idr=round(occasional),exceptions=round(exceptions,2),monthly_total_idr=total,per_member_idr=round(total/members),
        per_circle_idr=round(total/circles),payment_pct=round(100*provider/principal,2) if principal else None)


def reports(config):
    for name,values in config["scenarios"].items():
        base=estimate(config,values)
        grow=estimate(config,values|{"active":base["active"]+100})
        yield name,base|{"increment_100_active_idr":grow["monthly_total_idr"]-base["monthly_total_idr"],
                         "increment_circles":grow["circles"]-base["circles"]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs",type=Path,default=DEFAULT)
    args=p.parse_args()
    print(json.dumps(dict(reports(json.loads(args.inputs.read_text()))),indent=2))
