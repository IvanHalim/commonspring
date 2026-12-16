"""Inspect the sandbox boundary offline. Never transmit credentials or commands."""
import argparse
import json
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from commonspring.provider import MEMBER_CAPABILITIES, Xendit
from commonspring.fixture_provider import Fixture


EVIDENCE = {
    "authorization": "Written sandbox permission, account and rail scope, support owner",
    "version": "Product, API version, entity eligibility, test funds and currency",
    "identity_binding": "Separate member binding, destination ownership and verification status",
    "collection": "Paid and expired product lookups plus settled and pending statement examples",
    "member_balances": "Independent balances by member and common timestamp matched to custody cash",
    "commitment_reservation": "Duration, exclusion through every withdrawal channel, insolvency treatment",
    "authorized_debit": "Independent approvals, immutable child and parent references, partial failure",
    "payout": "Exact IDR destination and amount, lost response, restart and read-back proof",
    "release": "Early exit and expired commitments released with only evidenced holds outstanding",
    "statement": "Pagination, duplicate and reordered callbacks, verified statement and cash comparison",
    "fees": "Tax, retained charge, sponsor deposit, allowance, delayed instruction-linked billing",
    "returns": "Refund and returned payout linked to the original sources and fees",
    "credential_scope": "Test-only keys, callback rotation, restricted dashboard, independent recovery",
    "provider_review": "Dated provider confirmation and independent review of redacted evidence",
}


def inspect_boundary(env):
    keys = ("XENDIT_SECRET_KEY", "XENDIT_BUSINESS_ID", "XENDIT_CALLBACK_TOKEN")
    supplied = all(env.get(k) for k in keys)
    shape = "absent or incomplete"
    if supplied:
        try:
            # Constructor validates local syntax. Transport is never invoked.
            Xendit(*(env[k] for k in keys), transport=lambda *_: None)
            shape = "development format only"
        except ValueError:
            shape = "rejected"
    return dict(
        network_calls=0, authorized_for_live_money=False,
        external_trial="blocked", credentials=shape,
        legacy_adapter="single business / v2 invoices and payouts / IDR BCA",
        missing_member_capabilities=sorted(MEMBER_CAPABILITIES - Xendit.capabilities),
        disconnected_fixture=sorted(Fixture.capabilities),
        outstanding_external_evidence=EVIDENCE,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="Return 2 while the external trial is blocked.")
    parser.add_argument("--exercise", action="store_true", help="Run only disconnected payment contract tests.")
    args = parser.parse_args()
    status = inspect_boundary(os.environ)
    if args.exercise:
        suite = unittest.defaultTestLoader.loadTestsFromNames(
            ["tests.test_finance_v5", "tests.test_money", "tests.test_payments_v3"])
        checks = unittest.TextTestRunner().run(suite)
        status["offline_tests"] = dict(total=checks.testsRun, passed=checks.wasSuccessful())
        if not checks.wasSuccessful():
            print(json.dumps(status,indent=2))
            return 1
    print(json.dumps(status,indent=2))
    return 2 if args.strict and status["external_trial"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
