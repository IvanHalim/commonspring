# Software Requirements Specification

Commonspring v0.5, 17 December 2026

## 1  Product overview

Commonspring helps members of a private mutual aid circle set aside money for one another. Members agree in advance on how to use the money. The goal is to make help predictable, limit each person’s contribution and keep unused funds available to their owners at the end of the agreement.

### The problem

Knowing the group’s balance leaves three questions unanswered. How much has each person agreed to spend? What if one person cannot contribute? Who keeps the money left at the end? Unclear answers make it hard for applicants to count on help and for members to judge what they can afford.

### Users and goals

**Members and applicants.** Members choose how much to commit. Applicants state how much help would be useful and can see whether the group can provide it.

**Stewards and independent reviewers.** Stewards verify requests and authorize payments. Reviewers investigate mistakes or misuse without disclosing the case to the circle.

**Operators and custodians.** Operators match payments to records and pause activity when evidence is missing. Custodians help recover access under independent controls.

### What success looks like

Ten members each commit Rp100,000. The circle approves a Rp200,000 request, assigning Rp20,000 to everyone, including the applicant. One other member opts out. If the applicant accepts a minimum of Rp180,000, the group can still pay that amount. The applicant contributes Rp20,000 and receives Rp160,000 in help from others. Nobody else pays more.

At the end of the agreement, the exempt member can use their full Rp100,000. Each of the other nine can use Rp80,000. This example assumes no other activity, fees or outstanding holds.

### Scope of this specification

This specification covers the v0.5 browser application, background worker, local simulation and disconnected payment-provider tests. It uses fictional participants and money. Live custody, real transfers and external message delivery are outside this release.

Numbered requirements define expected behavior. Defaults apply unless the accepted agreement specifies an alternative. Section 10 lists acceptance checks and supporting tests.

**References**  [IMPLEMENTATION_REPORT.md](../IMPLEMENTATION_REPORT.md), [docs/TERMS.md](TERMS.md)

## 2  Circle membership and agreement

A circle is an invitation-only group. A term is a dated contract within a circle. A member can have separate commitments in several circles.

### Who can do what

| Role | Permitted actions | Limit on authority |
| --- | --- | --- |
| Member | Accept terms, commit funds, vote when eligible and offer a gift. | Can direct only their own free balance. |
| Applicant | Submit evidence, set a minimum and confirm the payout. | Cannot verify, vote on, opt out of or sign their own grant. |
| Steward | Invite members, propose terms, verify requests and sign orders. | A payout needs two eligible signers other than the recipient. |
| Case reviewer | Examine assigned evidence, document a hold or decide a remedy. | Must step aside for conflicts. A different reviewer hears an appeal. |
| Operator | Reconcile statements, inspect health, pause and review resumption. | Operator access alone grants no spending power. |
| Custodian | Check identity and issue one recovery fragment. | One custodian cannot restore an account alone. |

### Consent and participation

**CIR-01  Admission.** Show the circle charter before joining. Require a valid invitation and explicit acceptance. Keep circle membership separate from joining a financial term.

**CIR-02  Offer.** A steward must publish the model, dates, roster, split, monthly amount, reserve, grant ceiling, vote rules, exemptions and exit conditions before acceptance. Show a worked example and explain that a no vote or silence can still result in a deduction.

**CIR-03  Activation.** Require at least three active members to finalize the offer. Record unanimous acceptance of the same version and document digest. Any roster change during review invalidates the offer. A steward may activate only one term per circle at a time.

**CIR-04  Dates and renewal.** Allow a start on activation or a scheduled start and an end within five calendar years of drafting. Limit proposal review to seven days or the earlier activation deadline. Require fresh consent and commitments for a new term.

**CIR-05  Later participation.** Admit a late member only after accepting the current terms. Keep earlier rosters fixed. Permit a private request to reduce or pause a full UTC month’s contribution, subject to an independent steward’s review.

**References**  [docs/TERMS.md](TERMS.md), [docs/PERMISSIONS.md](PERMISSIONS.md)

## 3  Ownership, commitments and balances

A free balance is money the owner may use. A commitment authorizes the circle to assess a share under the accepted rules. A reservation sets aside part of an existing balance for a particular request. All amounts use whole Indonesian rupiah (IDR).

### How deposits are allocated

**BAL-01  Confirmation.** Show pending receipts separately. Credit only confirmed principal less evidenced collection charges. Show gross, fee, net and allocation. A wallet top-up must leave the entire net amount free.

**BAL-02  Agreement deposits.** Identify the exact circle, contract version and allocation before confirmation. Apply the accepted split to the net amount. Round the personal portion down to whole rupiah and commit the remainder to the same owner.

| Example agreement | Net deposit | Free balance | Committed balance |
| --- | ---: | ---: | ---: |
| Shared | Rp100,000 | Rp0 | Rp100,000 |
| Personal | Rp100,000 | Rp100,000 | Rp0 |
| Hybrid, 80% personal | Rp100,001 | Rp80,000 | Rp20,001 |

**BAL-03  Explicit commitment.** Let an eligible owner commit free funds to an active shared or hybrid term. Use that term’s free funds first, then other eligible funds of the same owner by earliest term end and stable ID. Reject any shortfall.

### What the balance screen must show

**BAL-04  Member view.** Show the owner’s total, free balance, commitments by contract, reservations, in-flight amount and releases. Identify which amounts are included in others. Never add held funds to the owner’s balance a second time.

**BAL-05  Circle view.** Sum the remaining owner commitments. Calculate new grant capacity by subtracting outstanding grant reservations and the agreed reserve floor, down to zero. Display the aggregate without revealing other members’ balances.

**BAL-06  Conservation.** Link each entry in the append-only journal to its owner, term and source. Commitments and releases change no cash. Balance paired transfers. Serialize commands to prevent double spending. Return the original result for an identical retry and reject conflicting reuse of a member’s reference.

### Boundaries with the founding fund

**BAL-07  Original gifts.** Label contributions to the separate founding fund as communal gifts. Keep its ledger, voting rules and assistance requests separate. Neither an upgrade nor renewal may turn an old donation into an individual claim.

**References**  [docs/MONEY.md](MONEY.md), [docs/SPECIFICATION.md](SPECIFICATION.md)

## 4  Requests, verification and voting

### Opening a request

**REQ-01  Application.** Collect category, expense month, public summary, private evidence, target, useful minimum, funding sources and deadline. Require a positive minimum up to the target. A lower minimum permits partial payment.

**REQ-02  Verification.** Reserve the applicant’s personal portion on submission. A different participating steward must verify, request evidence, deny or recuse. Keep drafts private. Self-funded and gift-only requests need verification without a vote.

**REQ-03  Linked expenses.** Allow one active community request per applicant, term, category and expense month. Link revisions, prevent duplicate payment and allow private challenges. Material changes require a fresh proposal and approval.

**REQ-04  Frequency.** If selected, limit ordinary applications to two per applicant per circle in a rolling 30-day period. Exclude self-only requests and complaints. Urgent requests may bypass this cap but still need verification.

**REQ-05  Sources.** Shared community requests require a grant for the full target. Personal terms prohibit grants. Hybrid terms may combine sources. Enforce the grant ceiling and cap the applicant’s own funds plus grant at the target.

### Published deadlines for collective grants

**VOT-01  Opening.** At verification, freeze separate funding and voting rosters. Exclude the applicant, recused verifiers and assigned case reviewers from voting. Require two or more voters. Publish terms, shares, target, minimum, fees and deadlines.

| Default procedure | Vote duration | Extra time to opt out |
| --- | ---: | ---: |
| Ordinary grant | 7 days | 48 hours |
| Large grant at the agreed threshold or above | 14 days | 48 hours |
| Verified urgency with prior authorization | 48 hours | 12 hours |

**VOT-02  Timing.** Apply the large threshold to the grant portion. Leave at least an hour for funding and approval after opt-outs close. Fit all deadlines within the term. Check server time on each action. Never close a ballot early.

**VOT-03  Ballots.** Allow one revisable yes, no or abstain vote per voter until close. Keep missing responses distinct. Departures and suspensions cannot reduce the original electorate for quorum.

**VOT-04  Decision.** By default, at least half the electorate, rounded up, must vote yes or no. At least 75% of those votes and at least one yes must support the grant. Compare exact fractions. Only rejection starts the same-expense wait, normally 14 days.

**References**  [docs/USER_GUIDE.md](USER_GUIDE.md), [commonspring/support.py](../commonspring/support.py)

## 5  Assessments, exemptions and funding

### What a vote can authorize

**SHR-01  Equal shares.** At opening, include all active consenting funding participants, including the applicant and people with zero available funds. Divide the grant by that count. Assign one extra rupiah to each of the first members in stable ID order until the remainder is zero. Record the order, baseline and actual reservation.

**SHR-02  Shortfalls.** Reserve funds atomically in that order. Cap each reservation at the baseline, the owner’s available commitment and remaining capacity above the reserve. Show the gap. Never create debt or reprice other shares after an exemption, departure or later deposit.

**SHR-03  Personal choice.** Give each shared or hybrid participant one opt-out per term. Personal terms have none. Require a positive reserved share, current participation and recent multifactor authentication (MFA). Exclude the applicant. Allow opt-out from vote opening until just before the published deadline, regardless of ballot choice.

| Allowance state | Required behavior |
| --- | --- |
| Available | The holder may exempt one eligible share. No earning, transfer or carryover applies. |
| Reserved | Release only that person’s share back into the term. Reject a second use on a different request. Keep the allowance reserved during uncertainty. |
| Used | Settlement with the member exempt consumes the allowance. A later payment return leaves it used. |
| Expired | An unused right ends with the contract or approved financial exit. Rejoining cannot reset it. |

**SHR-04  Unpaid outcome.** Release a reserved allowance after definitive rejection, cancellation or failure to fund. Restore availability only if the original financial participation is still in force. Otherwise expire it.

### Closing a funding gap

**SHR-05  Voluntary gifts.** Let another participant pledge free funds from the selected term. Accept a replacement only if affordable and within the target. Zero withdraws the gift before finalization. Leave vote weight and compulsory shares unchanged.

**SHR-06  Minimum.** Show the applicant’s own share, net help from others, funded total and gap. Prevent payment below the accepted minimum. After a failed ballot, release the collective shares. Separate funding may continue only if the original non-grant portion could meet the minimum. Release unsubmitted funds on expiry.

**References**  [docs/MONEY.md](MONEY.md), [tests/test_collective.py](../tests/test_collective.py)

## 6  Payment, settlement and release

### Authorizing and recording a payment

**PAY-01  Confirmation.** After any required vote and opt-out window, let the applicant confirm the exact funded total and destination before the funding deadline. Require the total to fall within the minimum and target. Freeze all sources. Allow cancellation only before submission.

**PAY-02  Signatures.** Reserve sponsor funding for any payout fee cap before creating the order. Require two distinct current participating stewards other than the recipient to sign the same instruction. Bind the agreement, environment, account, request, recipient, amount in IDR, sources, destination version, sponsor and fee cap. Recheck at dispatch. Block stale signatures, changed destinations and active payment holds.

**PAY-03  Simulation.** At the second valid signature, deduct the approved amounts once. A simulated bank payment reduces total funds held. A tracked wallet payment credits the recipient’s free balance by the same amount and leaves total funds unchanged.

**PAY-04  Provider test.** Record each source instruction before sending it. Secure every source before dispatching the payment. If a reply is lost, retain the affected holds and look up the original reference. Never resend on timeout. Require matching provider status, source capture and a settled statement before posting a debit.

**PAY-05  Fees and returns.** Charge evidenced payout fees and tax to a separately funded sponsor. Reserve delayed billing until resolved. Require settled evidence and two approvals for a return. Restore the original owners’ amounts, proportionally for partial returns. Credit returns after expiry to free balances.

### What happens when a member leaves

**END-01  Departure.** End social access on departure. Preserve financial rights and obligations. An independent steward may approve early release for hardship or agreed termination. Keep previously assessed obligations. Early closure of the whole term needs unanimous active participant consent where permitted.

**END-02  Expiry.** Stop new activity under the term and expire unsent support orders. Release unused commitments to each owner without a vote. Paid aid creates no debt. Hold only submitted or uncertain amounts until resolved. Show the owner the amount, responsible role and escalation due within 24 hours of the payment claim.

**END-03  Withdrawal.** Let the owner request a separate transfer of free funds to a reviewed destination without claiming hardship. Require two eligible signers. Expire an unsent withdrawal after 72 hours.

**References**  [docs/MONEY.md](MONEY.md), [docs/TERMS.md](TERMS.md), [tests/test_finance_v5.py](../tests/test_finance_v5.py)

## 7  Access, privacy and dispute resolution

### Account protection

**SEC-01  Sessions.** Reject unauthorized and cross-origin changes. Check the session and request token on authenticated writes. Recheck the session after acquiring the database write lock. Require a multifactor check within five minutes for sensitive actions including pledges, exemptions and signatures. After reauthentication, ask the user to confirm the action again.

**SEC-02  Lost authenticator.** Accept the existing password and an unused recovery code. If the codes are also lost, require two different custodians to record separate identity checks within 30 minutes. Each delivers one private fragment. Require both fragments and the existing password within ten minutes of the second check.

**SEC-03  Revocation.** On completed recovery review, disable the old factor and invalidate existing sessions, codes and pending authority. Require fresh enrollment before sensitive actions. A custodian cannot reset a member’s password.

### What people may see

**SEC-04  Privacy.** Show members their own balances, votes and exemptions alongside circle totals. Restrict private evidence, recovery information and case downloads to authorized users. Protect new sensitive fields with authenticated encryption. Keep private narratives and bank details out of notices, URLs and logs. Restrict exports to the requesting role’s permitted data.

Small circles can infer choices from totals. Earlier records and metadata can remain visible to host administrators. Participants may retain copies of exports. The simulation must use fictional information throughout.

### Governance and remedies

**GOV-01  Appointments.** Allow active members who accepted the charter to nominate another member for a steward change. Give one day of notice and three days to vote. Require two or more yes votes and support from at least two thirds of the original eligible roster. Block spending if eligible signers fall below two.

**GOV-02  Private challenge.** Let current and former participants report errors or misuse, submit private evidence and track their own case. Assign an independent reviewer. Record conflicts, findings, remedies and evidence access. Require separate consent for any proposed external escalation.

**GOV-03  Review.** Allow a documented procedural hold to block payment while deadlines continue. Require a fresh decision if the original authorization was invalid. Assign appeals to a different reviewer. Flag overdue linked cases after four hours for urgent cases or two UTC weekdays for ordinary cases.

**References**  [docs/PERMISSIONS.md](PERMISSIONS.md), [docs/SECURITY_AND_LIMITATIONS.md](SECURITY_AND_LIMITATIONS.md), [docs/INCIDENTS.md](INCIDENTS.md)

## 8  Interfaces and operating limits

### Application and worker

**OPS-01  Member interface.** Support keyboard navigation and agreement workflows at 320 pixels wide. Show the circle, term, rupiah amounts, time zone and deadlines. Explain how to correct errors without echoing private input.

**OPS-02  Service.** Validate bounded JSON requests. Serialize writes to one SQLite primary. Enforce the same account, authorization, balance and deadline rules in the app and worker. Isolate demo data from existing accounts.

**OPS-03  Notices.** Generate private in-app reminders through a durable queue. Track creation, attempts and simulated delivery separately. Stop after five unsuccessful attempts and expose the failure to operators. An unread or failed reminder cannot extend a vote.

**OPS-04  Monitoring.** Show overdue cases, holds and failed notices. Flag a missing worker check-in or one older than 120 seconds. Show remaining capacity separately.

**OPS-05  Emergency stop.** Pause new outgoings on operator request or stale, incomplete or inconsistent evidence. Keep collecting evidence. In provider mode require independent operator review and a fresh matched comparison to resume.

### Limits for the one-circle rehearsal

**OPS-06  Exposure.** Apply all limits below together under the fixed synthetic preset. Within each transaction, reject any operation that exceeds a limit.

| Measure | Maximum |
| --- | ---: |
| Participants in one shared agreement with fixed dates | 10 |
| Commitment per member | Rp100,000 |
| Mandatory share per member per request, before balance checks | Rp20,000 |
| Request or payout | Rp200,000 |
| Total member funds, including pending receipts | Rp1,200,000 |
| Cumulative outgoing activity, including held and reversed amounts | Rp1,500,000 |

Nine eligible participants cannot open a Rp200,000 grant under this preset. Each baseline share would exceed Rp20,000.

**OPS-07  Comparisons.** Run all three models against five matched synthetic scenarios. For the same seed, reproduce payments, unmet needs, fees, holds and releases.

**References**  [docs/PILOT.md](PILOT.md), [commonspring/limits.py](../commonspring/limits.py), [docs/SCENARIOS.md](SCENARIOS.md), [tests/test_simulation.py](../tests/test_simulation.py)

## 9  Migration, recovery and release conditions

### Upgrading earlier agreements

**MIG-01  Preflight.** Inspect the prior database before changing it and again under the write lock. Block a version 4 upgrade for any draft, proposed, ready or active term, outstanding personal balance, pending transfer or application, live hold, uncertain payment or unresolved remedy that depends on the old rules. Complete closure under prior authority first.

**MIG-02  Historical records.** Preserve earlier agreements, donations, ballots, vetoes, evidence and balances as history. Grant no new commitment, consent or exemption from these records. Check account binding and referential integrity before committing the upgrade. Roll back the entire change on failure.

### Restoring a protected installation

**REC-01  Checkpoints.** Use separate encryption keys for private fields and recovery data. In protected mode, save a complete encrypted checkpoint for each changed application transaction. Acknowledge success only after commit and durable storage of its matching receipt. Refuse plaintext snapshots or checkpoints larger than 128 MiB.

**REC-02  Reconstruction.** Isolate the original writers. Check the backup, every linked receipt, database lineage and the latest independently retained receipt fingerprint. Reject gaps, changes or mismatches. Invalidate sessions and keep the rebuilt copy paused. A snapshot alone must leave agreement activity disabled.

**REC-03  Resumption.** Compare owner totals, holds, sponsor funds and every outstanding instruction with the available evidence. Resolve discrepancies. Require two distinct operators with fresh MFA to review within one hour. Preserve unrelated emergency and circle holds.

The proposed recovery targets are zero acknowledged changes lost through the witnessed point and a verified, paused copy within four hours. The disposable demo has no such guarantee.

### Conditions for any future use with real funds

The release is limited to simulation. The existing payment adapter lacks verified control of individual sources. A live pilot would require written custody and provider approval, verified identities and destinations, independent security and privacy review, a retention policy, off-host recovery tests and staffed escalation channels.

The rehearsal plan calls for three stewards, two operators, two custodians, two independent reviewers and at least one substitute. Appointments, real-world independence and external controls remain unverified.

**References**  [docs/MIGRATIONS.md](MIGRATIONS.md), [docs/RECOVERY.md](RECOVERY.md), [docs/READINESS.md](READINESS.md), [docs/PILOT.md](PILOT.md)

## 10  Acceptance criteria and test coverage

### Grant decisions with nine eligible voters

Apply VOT-03 and VOT-04 at the scheduled close. With the default rules, at least five people must vote yes or no. Four of five decisive votes in favor is 80% and meets the 75% threshold.

| Yes | No | Abstain | Missing | Expected outcome |
| ---: | ---: | ---: | ---: | --- |
| 4 | 1 | 0 | 4 | Approve and wait until the opt-out deadline. |
| 3 | 2 | 0 | 4 | Reject and start the same-expense cooldown. |
| 3 | 0 | 0 | 6 | No quorum. Release shares without a cooldown. |
| 3 | 0 | 2 | 4 | No quorum. Record abstentions separately. |

### Acceptance checks by requirement group

The last column names Python modules in the tests directory. Check both the visible outcome and the financial record whenever money is involved.

| Group | Test input and required result | Test modules |
| --- | --- | --- |
| CIR, BAL | Change the roster before activation. Reject the old offer. Submit two commitments against the same balance. Prevent any double spending. | [test_terms](../tests/test_terms.py), [test_money](../tests/test_money.py) |
| REQ, VOT | Verify an applicant’s own-funds request without a vote. For a grant, reproduce all four outcomes above. | [test_support_v4](../tests/test_support_v4.py), [test_collective](../tests/test_collective.py) |
| SHR, PAY | Start with ten commitments of Rp100,000. A full Rp200,000 payout leaves Rp800,000. With one exemption, pay Rp180,000 with Rp160,000 from others. | [test_collective](../tests/test_collective.py), [test_finance_v5](../tests/test_finance_v5.py) |
| SHR, END | With one exemption and a Rp200,000 minimum, wait for an explicit Rp20,000 gift or expire unpaid. Release each owner’s unused commitment at term end. | [test_collective](../tests/test_collective.py), [test_terms](../tests/test_terms.py) |
| SEC, GOV | Revoke stale authority after recovery. Deny an unrelated member access to private case material. | [test_operations_v5](../tests/test_operations_v5.py), [test_cases](../tests/test_cases.py) |
| OPS, PAY | Lose a provider reply. Retain the exact sources and check the original reference without a second send. | [test_finance_v5](../tests/test_finance_v5.py), [test_recovery_v5](../tests/test_recovery_v5.py) |
| OPS | Repeat the five scenarios with the same seed. Match all 15 results and verify each owner’s balance. | [test_simulation](../tests/test_simulation.py) |
| MIG, REC | Refuse an active legacy term before migration. Reject a reconstructed history with a missing receipt. | [test_migration](../tests/test_migration.py), [test_recovery_v5](../tests/test_recovery_v5.py) |

The v0.5 verification record reports 190 passing backend tests and three passing Chromium suites. This evidence covers local synthetic workflows. Independent assessment and real payment processing remain outside that evidence.

**References**  [VERIFICATION.md](../VERIFICATION.md), [tests/browser_smoke.py](../tests/browser_smoke.py), [tests/browser_terms.py](../tests/browser_terms.py), [tests/browser_finance.py](../tests/browser_finance.py)
