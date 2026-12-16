# Custody decision record

**17 December 2026 · No partner appointed. Live use remains blocked.** The ledger records who is owed what. A legal right to safeguard money, restrict redemption, apply a group decision or administer insolvency needs separate written evidence. No business-specific permission, credentialed API result or price quote has been obtained.

## Structures to evaluate

| Candidate | What the system could record | What remains to prove |
| --- | --- | --- |
| Individual bank or electronic-money accounts | Provider customer identity and each personal balance | Whether the exact product can lawfully reserve an amount, allow a collective instruction, preserve redemption rights and enforce release |
| Provider subaccounts | Separate platform balances and transaction identifiers | Account title, beneficial interests, customer eligibility, dashboard and key privileges, withdrawal and recovery controls |
| Common provider account plus member ledger | Member claims and commitments, as modeled here | Segregation, shortfall allocation, insolvency, trust rights and enforceability against the account holder |
| Independent bank escrow or trust arrangement | Agent instructions and a reconciled schedule of beneficiaries | Accepted purpose, onboarding, decision evidence, enforceable mandate, dispute process, pricing and minimum scale |

A virtual account can identify a payment into any of several structures. A separate balance in software or a signed in-app agreement alone cannot settle legal title.

## Primary material checked

- Bank Indonesia lists [PADG 32/2025](https://www.bi.go.id/id/publikasi/peraturan/pages/padg_322025.aspx) as effective 31 March 2026. [The regulation, Article 26(2) and (3)(b), printed page 14](https://www.bi.go.id/id/publikasi/peraturan/Documents/PADG-322025-Rev.pdf#page=14) addresses using the balance to zero and prohibits unilateral withholding or blocking of e-money value by the relevant issuer. Obtain qualified advice on this particular product, custody and redemption design. The word unilateral supplies no affirmative approval of contract locks.
- [ShopeePay Indonesia's account terms](https://shopeepay.co.id/terms) describe adding money through payment identifiers and transferring funds to a registered bank account. They establish no Commonspring authority over such a wallet.
- [XenPlatform overview](https://docs.xendit.co/docs/xenplatform-overview) describes subaccount balances. The [Accounts V3 migration guide](https://docs.xendit.co/docs/xenplatform-v3-api-migration-guide) changes the V2 type and identity fields, removes the prior type selector and announces an in-house transfer pause from 1 February 2027. Confirm timing, account cohort and alternatives in writing. A split at payment time cannot be assumed to enable later collective deductions.
- The [Xendit payout guide](https://docs.xendit.co/docs/integration-payouts) documents idempotency, lookup and V3 amount conventions. The existing adapter uses V2 test calls. [Indonesian service terms](https://www.xendit.co/id/syarat-dan-ketentuan/) discuss reserves for merchant liabilities. They provide no evidence of member-controlled mutual-aid reservations.
- [Bank Mandiri Trust Services](https://www.bankmandiri.co.id/en/jasa-trust-services) lists an escrow agent service. Eligibility, instruction format, fixed minimum, fees and any API all remain unknown.

These findings document public pages as read on the date above. Account-specific terms and the actual law applicable at launch require fresh verification.

## Written decisions required before real money

1. **Indonesian counsel and partner compliance, unassigned.** Identify the licensed custodian, product version, underlying account holder and beneficiaries. Obtain the signed mandate and legal analysis covering collection, consent withdrawal, commitment duration, collectively authorized debits despite a no vote, hardship exit, expiry, redemption, insolvency, privacy, AML/KYC, consumer redress and unclaimed funds.
2. **Partner security owner and independent assessor, unassigned.** Demonstrate enforcement across member apps, API scopes, dashboards, automated withdrawals, support overrides, key issuance, role changes, device loss and recovery. Test alternate-channel withdrawals while committed. Prove maker and checker independence outside Commonspring.
3. **Reconciliation lead and provider engineering, unassigned.** Bind the exact business, permitted participants, IDR rail, version, callback verification, source references, independent statement, charges including tax, delayed billing, partial source failure, ambiguous outcome, return and release tests. Save only redacted evidence and match attribution and cash.
4. **Finance and operations, unassigned.** Obtain quotes for each unit, identify and pre-fund the fee sponsor, set exposure and shortfall backstops, appoint dispute and closure owners, and rehearse partner failure. No assumption of free internal transfers is permitted.

[Capability checks](PROVIDER.md) · [Pilot gates](READINESS.md) · [Runbook](PILOT.md)
