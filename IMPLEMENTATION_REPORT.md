# Commonspring v0.5 implementation report

**17 December 2026 · Local simulation and disconnected provider tests. Live use is blocked.**

## What changed

New shared and hybrid agreements retain individual ownership. A wallet top-up stays free. An explicit commitment or accepted agreement deposit locks a specified amount. Verification snapshots equal baseline assessments in stable member-ID order, including the requester, and reserves only available funds. Missing shares never increase anyone else's share. Personal agreements remain voluntary.

The default ordinary vote lasts seven days. Optional large nonurgent grants use 14 days. Verified authorized urgency uses 48 hours. Decisive quorum is 50% rounded up and approval requires 75% of yes/no ballots with at least one yes. Abstention and no response are distinct. Neither a no vote nor silence exempts an owner. The opt-out deadline is fixed at opening, normally another 48 hours or 12 for urgency. At least one additional hour is required for funding authorization. These are prospective working defaults. [Templates](docs/TERMS.md)

One personal opt-out per collective contract can exempt an owner's positive assessment on someone else's request. It stays reserved through remote uncertainty, is spent at settlement and remains spent after a return. A conclusively unpaid request releases it within the same term. No active blocking veto engine remains. Private complaints, evidence review, holds and appeal continue separately.

An applicant can accept partial funding above a declared minimum. Extra gifts require separate consent. Two eligible stewards independently authorize the exact payment. A sponsor must cover payout fees. At closure each owner receives access to the actual unused balance. In-flight sources remain held. Social departure keeps financial obligations. Early release requires independent review.

## Evidence and migration

- [Change map and removal audit](docs/V0_3_TO_V0_5_CHANGE_MAP.md) records the actual v0.3 to v0.4 Git review, retained safeguards, historical exceptions and replacement tests. Work remains in the checkout based on `9a0963297b3ba05835a7891b0ad3fe5ddb9bf53c`.
- [Cutover](docs/MIGRATIONS.md) protects prior gifts, terms, signatures, events and original rights as evidence. Open periods, personal claims or unsupported unresolved instructions block migration. Finish under the isolated prior release or an explicitly accepted transition. The existing local schema-4 database contained zero financial periods and no preflight blockers at read-only inspection. It was left unchanged.
- [Verification](VERIFICATION.md) records 190 backend tests, three Chromium suites, migration rollback and retry, build checks and archive verification on macOS arm64 with Python 3.15.2. A ten-member Rp200,000 grant debited Rp20,000 each. One exemption and a Rp180,000 minimum released Rp820,000 at closure, exactly Rp100,000 plus nine times Rp80,000. A full minimum required an additional Rp20,000 gift or expiry. Wallet credit increased no total assets.
- [Recovery](docs/RECOVERY.md) reconstructed votes, allowances, ownership and original source and payment references after primary loss. The fixture retained provider evidence, looked up unknown outcomes and resumed after independent operator checks. Missing or tampered evidence prevents recovery. Ordinary restored copies remain quarantined. The demo has no independent durability guarantee.
- [Performance](docs/PERFORMANCE.md) measured 636.22 mixed operations per second at ten people and 415.69 with protected local checkpoints. The [cost model](docs/COST_AND_SCALING.md) estimates Rp5,129,420 monthly for the small scenario, including fixed review and custody assumptions. These are local measurements and planning estimates.

## Limits and external decisions

The disconnected fixture exercises collection, individual source reservation, failure and compensation, payout, delayed fees, returns and reconciliation. The legacy Xendit test adapter lacks six necessary capabilities. No authorized test credentials or callback endpoint were available. No provider call, live transfer, deployment, account opening, push, publication or real message occurred. The [provider checklist](docs/PROVIDER.md) and [custody record](docs/CUSTODY.md) identify the evidence still required.

Recovery uses full-image checkpoints with a 128 MiB ceiling. Off-host storage, independently retained witnesses and sustained operations require external proof. Historical case plaintext remains in older evidence. The deployed proxy and supervision configuration was reviewed locally. No independent security assessment, legal opinion, partner approval, verified identity onboarding or staffing is claimed. The [readiness register](docs/READINESS.md) and [pilot runbook](docs/PILOT.md) keep every live gate open.

[Startup](README.md) · [Member guide](docs/USER_GUIDE.md) · [Engineering handoff](CODEX_HANDOFF.md)
