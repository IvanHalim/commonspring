"""Rerunnable IDR monthly planning scenarios. Inputs are estimates, never member charges."""
import argparse
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

DEFAULT=Path(__file__).resolve().parents[1]/"docs"/"cost_inputs.json"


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
    accrued=channel+processing
    minimum=a["monthly_min_usd"]*a["fx_idr_usd"] if accrued and not a["first_month"] else 0
    provider=math.ceil(max(accrued,minimum)*(1+a["assumed_fee_tax"]))
    reads=members*a["reads_per_member"]
    writes=seats*a["writes_per_seat"]+attempts+refunds
    deliveries=math.ceil((payments+payouts+refunds)*(1+a["callback_retry_rate"]))
    notifications=seats*a["notices_per_seat"]
    # Capacity steps are explicit planning assumptions, independent of actual vendors' limits.
    units=max(1,math.ceil(reads/a["reads_per_unit"]),math.ceil(writes/a["writes_per_unit"]),math.ceil(a["peak_concurrency"]/a["concurrency_per_unit"]))
    hosting=units*a["host_month_usd"]*a["fx_idr_usd"]
    storage=math.ceil((a["history_months"]*(writes+deliveries)*a["bytes_per_record"])/(1024**3))
    protected_storage=max(1,storage*a["backup_copies"])*a["storage_gb_idr"]
    logs=max(0,reads*a["log_bytes_per_read"]/1024**2-a["free_log_mb"])*a["log_mb_idr"]+a["monitor_idr"]
    notices=max(0,notifications-a["free_notices"])*a["notice_idr"]
    exceptions=attempts*a["exception_rate"]
    disputes=circles*a["disputes_per_circle"]
    platform_hours=a["platform_fixed_hours"]+(exceptions*a["exception_minutes"]+disputes*a["staff_dispute_minutes"])/60
    steward_hours=(2*payouts*a["approval_minutes"]+circles*a["steward_minutes"]+disputes*a["steward_dispute_minutes"])/60
    staff=platform_hours*a["staff_hour_idr"]
    steward=steward_hours*a["steward_hour_idr"]
    occasional=a["annual_review_idr"]/12+a["incident_monthly_probability"]*a["incident_idr"]+disputes*a["external_fraction"]*a["external_case_idr"]
    total=round(provider+hosting+protected_storage+logs+notices+staff+steward+occasional)
    return dict(active=members,seats=seats,circles=circles,collections=payments,payouts=payouts,refunds=refunds,attempts=attempts,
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
