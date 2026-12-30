# Software Requirements Specification

Commonspring v0.6, 30 December 2026

Bahasa Indonesia: [Markdown](Commonspring_v0.6_Software_Requirements_Specification.id.md), [Word](Commonspring_v0.6_Software_Requirements_Specification.id.docx).

## 1  Product overview

Commonspring is a human company, enabled by technology. It helps people build communities of mutual support. The current focus is financial mutual aid in private circles. Members agree in advance on how to use the money they set aside and how much each can commit. They can see what unused funds remain theirs when the term ends.

The [vision and principles](../VISION.md) explore how people might also share time, skills and goods. Ideas such as organized mentoring and equipment lending fall outside this release. The project would need to specify and approve each proposal before it becomes part of the product.

### People and technology

Commonspring invests in the employees and collaborators who build and support it. Human judgment, creativity and collaboration are central to the company. The [commitment to investing in our people](../VISION.md#investing-in-our-people) describes the trust, responsibility, support and opportunities for growth we want to provide through meaningful ownership, learning and mentorship.

Technology should support people’s capabilities and reduce routine work. The software must preserve the human verification, voting and payment approvals specified in REQ-02, VOT-03 and PAY-02, and the independent human findings and appeals specified in DUE-04 and GOV-02. Automated calculations, limits and deadlines continue to follow the accepted agreement.

AI and LLM features are outside v0.6. Any future proposal requires separate specification and approval. It must keep AI recommendations advisory, prevent model output from substituting for required human approvals or adverse findings, and preserve access to human review and appeal.

### The problem

A member can leave immediately after receiving help. The circle must decide what it can afford to give even if that member never contributes again. An approval, a transfer and a missed deposit each need separate evidence.

### Users and goals

**Members and applicants.** Members choose how much to commit. Applicants state how much help would be useful and can see whether the group can provide it.

**Stewards and independent reviewers.** Stewards verify requests and authorize payments. Reviewers investigate mistakes or misuse without disclosing the case to the circle.

**Operators and custodians.** Operators match payments to records and pause activity when evidence is missing. Custodians help recover access under independent controls.

### What success looks like

Five members each deposit Rp100,000 for three months. One requests Rp400,000 and would accept Rp100,000. The recipient’s first tier allows Rp100,000. With sufficient exposure budgets, each of four funders reserves Rp25,000. The gap is Rp300,000.

If the recipient leaves after settlement, the grant stands. Their own Rp300,000 remains theirs. If they disappear before confirming, release the unpaid offer at expiry. An uncertain payment must first be reconciled.

### Scope of this specification

Policy 6 applies only after explicit acceptance. Existing policy 5 orders and votes retain their rules. The browser, worker and disconnected provider use fictional participants, statements, messages and money.

Numbered requirements define expected behavior. Defaults apply unless the accepted agreement specifies an alternative. Section 10 lists acceptance checks and supporting tests.

**References**  [IMPLEMENTATION_REPORT.md](../IMPLEMENTATION_REPORT.md), [docs/TERMS.md](TERMS.md)

## 2  Circle membership and agreement

A circle is an invitation-only group. A term is a dated contract within a circle. A member can have separate commitments in several circles.

### Who can do what

| Role | Permitted actions | Limit on authority |
| --- | --- | --- |
| Member | Accept terms, commit funds, vote when eligible and offer a gift. | Can direct only their own free balance. |
| Applicant | Submit evidence, set a minimum and confirm the payout. | Cannot verify, vote on, opt out of or sign their own grant. |
| Steward | Invite members, propose terms, verify requests and sign orders. | The verifier and recipient cannot sign the same payment. |
| Case reviewer | Examine assigned evidence, document a hold or decide a remedy. | Use scoped outside appointments and a separate appeal reviewer. |
| Operator | Reconcile statements, inspect health, pause and review resumption. | Operator access alone grants no spending power. |
| Custodian | Check identity and issue one recovery fragment. | One custodian cannot restore an account alone. |

### Consent and participation

**CIR-01  Admission.** Show the circle charter before joining. Require a valid invitation and explicit acceptance. Keep circle membership separate from joining a financial term.

**CIR-02  Offer.** Publish dates, roster, split, deposit schedule, reserve, vote, equal shares, opt-out, beneficiary tiers, emergency and exit rules. Show IDR limits and achievable dates before consent.

**CIR-03  Activation.** Require at least three active members, unanimous signatures over the same snapshot, accepted exposure budgets and independent coverage. Roster changes invalidate the offer. Permit one active term per circle.

**CIR-04  Dates and renewal.** Allow a start on activation or a scheduled start and an end within five calendar years of drafting. Limit proposal review to seven days or the earlier activation deadline. Require fresh consent and commitments for a new term.

**CIR-05  Later participation.** Require separate late consent. Preserve earlier rosters. A reviewed funding pause affects assessments only. A deposit adjustment affects the identified obligation only.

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

**BAL-05  Circle view.** Subtract outstanding grants, unavailable commitments and the protected reserve before new spending. Reveal only aggregates and the viewer’s own figures.

**BAL-06  Conservation.** Link each entry in the append-only journal to its owner, term and source. Commitments and releases change no cash. Balance paired transfers. Serialize commands to prevent double spending. Return the original result for an identical retry and reject conflicting reuse of a member’s reference.

### Boundaries with the founding fund

**BAL-07  Original gifts.** Label contributions to the separate founding fund as communal gifts. Keep its ledger, voting rules and assistance requests separate. Neither an upgrade nor renewal may turn an old donation into an individual claim.

**References**  [docs/MONEY.md](MONEY.md), [docs/SPECIFICATION.md](SPECIFICATION.md)

## 4  Requests, verification and voting

### Opening a request

**REQ-01  Application.** Collect category, expense month, public summary, private evidence, target, useful minimum, funding sources and deadline. Require a positive minimum up to the target. A lower minimum permits partial payment.

**REQ-02  Verification.** For collective aid, check the recipient and reserve all sources at independent verification. Self-funded and gift-only requests require evidence review and no collective ballot.

**REQ-03  Linked expenses.** Allow one active community request per applicant, term, category and expense month. Link revisions, prevent duplicate payment and allow private challenges. Material changes require a fresh proposal and approval.

**REQ-04  Frequency.** If selected, limit ordinary applications to two per applicant per circle in a rolling 30-day period. Exclude self-only requests and complaints. Urgent requests may bypass this cap but still need verification.

**REQ-05  Sources.** Allow a collective component below the total in shared and hybrid terms. Personal terms prohibit grants. Cap the grant plus own funds at the target. Separate authorized gifts may fill a gap.

### Published deadlines for collective grants

**VOT-01  Opening.** Freeze funding and voting rosters separately at verification. Exclude the applicant from both and substantive conflicts from authorization. Require a nonempty electorate. Publish shares, minimum, fees and deadlines.

| Default procedure | Vote duration | Extra time to opt out |
| --- | ---: | ---: |
| Ordinary grant | 7 days | 48 hours |
| Large grant at the agreed threshold or above | 14 days | 48 hours |
| Verified urgency with prior authorization | 48 hours | 12 hours |

**VOT-02  Timing.** Apply the large threshold to the grant portion. Leave at least an hour for funding and approval after opt-outs close. Fit all deadlines within the term. Check server time on each action. Never close a ballot early.

**VOT-03  Ballots.** Allow one revisable yes, no or abstain vote per voter until close. Keep missing responses distinct. Departures and suspensions cannot reduce the original electorate for quorum.

**VOT-04  Decision.** Require at least one yes and three quarters of the full frozen electorate rounded up. Invalid votes cannot count or shrink the denominator. Rejection starts the same-expense wait. Preserve founding and steward ballots.

**References**  [docs/USER_GUIDE.md](USER_GUIDE.md), [commonspring/support.py](../commonspring/support.py)

## 5  Assessments, exemptions and funding

### What a vote can authorize

**SHR-01  Equal shares.** Exclude the applicant automatically. Include every other active eligible funder, even at zero. Stop new assessments at exit, an approved funding pause or a participation restriction. A pause alone never cancels voting rights.

**SHR-02  Shortfalls.** Divide the collective request, available pool and beneficiary headroom separately by the funder count. Round down. Take the smallest of these and all individual capacities. If zero or no funders, explain the gap. Otherwise reserve that same amount per owner atomically. Never reprice upward.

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

**PAY-01  Confirmation.** Issue a payable collective offer after the windows close. Require the recipient’s authenticated consent to the exact plan before the earlier of 72 elapsed hours and expiry. Source or destination changes require fresh consent without extending time.

**PAY-02  Signatures.** Reserve sponsor fees. Require two distinct eligible signatures apart from the verifier, recipient and conflicts. Bind agreement, account, request, amount, sources, destination and fees. Recheck consent, eligibility and holds at dispatch.

**PAY-03  Simulation.** At the second valid signature, debit the exact sources once. Collective offers specify a test bank destination. Where supported, wallet delivery credits the recipient’s free balance.

**PAY-04  Provider test.** Record each source instruction before sending it. Secure every source before dispatching the payment. If a reply is lost, retain the affected holds and look up the original reference. Never resend on timeout. Require matching provider status, source capture and a settled statement before posting a debit.

**PAY-05  Fees and returns.** Charge evidenced payout fees and tax to a separately funded sponsor. Reserve delayed billing until resolved. Require settled evidence and two approvals for a return. Restore the original owners’ amounts, proportionally for partial returns. Credit returns after expiry to free balances.

### What happens when a member leaves

**END-01  Departure.** Stop new exposure at submission. Close within 14 days. Expedite safety, hardship or breach review within 72 hours. Release tentative shares only. Cancel an exiting recipient’s safely unsent grant. Preserve unresolved sources.

**END-02  Expiry.** On closure, release unused funds by owner. An uncertain payment retains only the affected amounts. A paid grant creates no debt. Display retained obligations, deadlines and appeals.

**END-03  Withdrawal.** Withdraw free money to a verified destination. Require two signatures. If stewards are unavailable, use two scoped settlement authorizers. Keep dormant claims recoverable. Unsent orders expire in 72 hours.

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

**GOV-03  Review.** Triage new evidence. Log expiring case access and holds. Target four hours for urgent misuse, two weekdays otherwise and seven days for a decision. The earliest internal blocker bounds unresolved unsent authority to 14 days. Preserve appeals.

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

With nine funders, the per-person pilot cap limits the collective portion to Rp180,000 even if the request is larger. Owner settlements have separate controls.

**OPS-07  Comparisons.** Keep the 15 historical model comparisons. Replay the five-member case with and without the recipient limit. Report exposure, unmet need, delays and referrals. A blocked grant proves no fraud.

**References**  [docs/PILOT.md](PILOT.md), [commonspring/limits.py](../commonspring/limits.py), [docs/SCENARIOS.md](SCENARIOS.md), [tests/test_simulation.py](../tests/test_simulation.py)

## 9  Migration, recovery and release conditions

### Upgrading earlier agreements

**MIG-01  Preflight.** Inspect the prior database before changing it and again under the write lock. Block a version 4 upgrade for any draft, proposed, ready or active term, outstanding personal balance, pending transfer or application, live hold, uncertain payment or unresolved remedy that depends on the old rules. Complete closure under prior authority first.

**MIG-02  Historical records.** Keep earlier agreements, donations, ballots, pending payments, dates, gifts and ownership intact. Never infer consent, incidents or new gates. Verify account binding and foreign keys. Roll back all changes on failure.

### Restoring a protected installation

**REC-01  Checkpoints.** Use separate encryption keys for private fields and recovery data. In protected mode, save a complete encrypted checkpoint for each changed application transaction. Acknowledge success only after commit and durable storage of its matching receipt. Refuse plaintext snapshots or checkpoints larger than 128 MiB.

**REC-02  Reconstruction.** Isolate the original writers. Check the backup, every linked receipt, database lineage and the latest independently retained receipt fingerprint. Reject gaps, changes or mismatches. Invalidate sessions and keep the rebuilt copy paused. A snapshot alone must leave agreement activity disabled.

**REC-03  Resumption.** Compare owner totals, holds, sponsor funds and every outstanding instruction with the available evidence. Resolve discrepancies. Require two distinct operators with fresh MFA to review within one hour. Preserve unrelated emergency and circle holds.

The proposed recovery targets are zero acknowledged changes lost through the witnessed point and a verified, paused copy within four hours. The disposable demo has no such guarantee.

### Conditions for any future use with real funds

The release is limited to simulation. The existing payment adapter lacks verified control of individual sources. A live pilot would require written custody and provider approval, verified identities and destinations, independent security and privacy review, a retention policy, off-host recovery tests and staffed escalation channels.

Plan for three independent stewards besides the applicant, a primary and backup outside reviewer, a separate appeal reviewer and two settlement authorizers. Keep operator and recovery duties separate. Accounts alone cannot establish independence.

**References**  [docs/MIGRATIONS.md](MIGRATIONS.md), [docs/RECOVERY.md](RECOVERY.md), [docs/READINESS.md](READINESS.md), [docs/PILOT.md](PILOT.md)

## 10  Acceptance criteria and test coverage

### Grant decisions with nine eligible voters

Apply VOT-03 and VOT-04 at scheduled close. Seven of nine eligible members must vote yes. Five allies cannot authorize a grant by relying on silence.

| Yes | No | Abstain | Missing | Expected outcome |
| ---: | ---: | ---: | ---: | --- |
| 5 | 0 | 0 | 4 | Reject. Four silent members add no votes. |
| 5 | 4 | 0 | 0 | Reject. The threshold stays at seven. |
| 6 | 0 | 3 | 0 | Reject. Abstention adds no support. |
| 7 | 0 | 0 | 2 | Approve, then wait for opt-outs. |

### Acceptance checks by requirement group

The last column names Python modules in the tests directory. Check both the visible outcome and the financial record whenever money is involved.

| Group | Test input and required result | Test modules |
| --- | --- | --- |
| CIR, BAL | Change the roster before activation. Reject the old offer. Submit two commitments against the same balance. Prevent any double spending. | [test_terms](../tests/test_terms.py), [test_money](../tests/test_money.py) |
| REQ, VOT | With a nine-person electorate, check the four outcomes above. | [test_fair_v6](../tests/test_fair_v6.py) |
| SHR, PAY | Four funders reserve Rp25,000 each. One leaves before finalization. Reconfirm Rp75,000 or cancel if below minimum. | [test_fair_v6](../tests/test_fair_v6.py) |
| SHR, END | After settlement, return Rp300,000 of unused deposits without changing a Rp100,000 grant. | [test_participation_v6](../tests/test_participation_v6.py) |
| SEC, GOV | Revoke access after reassignment. Protect evidence from former stewards and other members. | [test_independent_v6](../tests/test_independent_v6.py) |
| OPS, PAY | Lose a provider reply. Retain the exact sources and check the original reference without a second send. | [test_provider_v6](../tests/test_provider_v6.py) |
| OPS | Repeat the five scenarios with the same seed. Match all 15 results and verify each owner’s balance. | [test_simulation](../tests/test_simulation.py) |
| MIG, REC | Interrupt migration. Retry with a signed order, live vote and paid grant. Preserve every source and original right. | [test_cutover_v6](../tests/test_cutover_v6.py) |

See the acceptance matrix for additional boundaries. These tests cannot establish live financial, legal or operational readiness.

**References**  [VERIFICATION.md](../VERIFICATION.md), [tests/browser_smoke.py](../tests/browser_smoke.py), [tests/browser_terms.py](../tests/browser_terms.py), [tests/browser_finance.py](../tests/browser_finance.py)

## 11  Limits before payment

### Capacity and recipient allowance

**CAP-01  Exposure.** Apply whole-rupiah floors to each owner’s accepted budget. Default caps are 20% per request, 40% over 30 days and 100% for the term. Count all open shares at every age plus applicable settled debits net of verified returns. Only the owner can raise future exposure.

**CAP-02  Eligibility.** With a Rp400,000 ceiling, ordinary aid is zero before three qualifying months, Rp100,000 at three, Rp200,000 at six and Rp400,000 at nine. Subtract all settled and pending collective support to this beneficiary in this term, even after a change of invoice or destination.

**CAP-03  Months.** Count each closed full UTC month with a positive adjusted obligation fully met by confirmed receipts. Allocate oldest first through the receipt month. Exclude advances for future months, free top-ups and full waivers. Count active tenure only in terms with no scheduled deposits.

**CAP-04  Emergency.** An independent decision may allow use of the first tier early or permit consideration during a restriction. Record the reason, maximum, expiry, scope and reviewer. Prior use still counts. No exception restores closed participation or waives a payment check.

### Review before dispatch

**REV-01  Triggers.** Freeze actual available commitments at submission. Require outside review for requests reaching 10%, another request within 30 days, material relationships, emergency exceptions or evidence-based concerns. Link revisions and related expenses privately.

**REV-02  Independence.** Check conflicts at every authorization. Assign an external primary or backup and a separate appeal reviewer. A valid majority can collude. Missing coverage stops new collective spending while exits and personal claims remain available.

**REV-03  Consent.** Keep a versioned offer and authenticated reply. Release a declined or expired offer once. A timely confirmation survives silence, subject to the underlying deadline. Before dispatch, recheck all sources, roles and approvals. Preserve the original reference after a dispatch claim.

## 12  Missed obligations and owner claims

### Independent decisions after payment

**DUE-01  Due instant.** Use 00:00 UTC on the first day after each full month. Cancel dues at or after an exit or expiry. Keep earlier unresolved obligations reviewable. Never infer a missed payment from inactivity, an unresolved provider result or a refusal to give.

**DUE-02  Timeline.** From the oldest unresolved due instant, remind privately on days 1 and 7. At day 14 restrict new participation and stop further scheduled dues. Issue closure notice on day 30. Close on day 44. Record each transition once. Allow explicit resumption after correction before closure.

**DUE-03  Referral.** Use the first required positive due date strictly after actual settlement. Link relevant grants to the same unresolved episode. At day 14 open one private case. Correct the links after new evidence. A grant adds no penalty.

**DUE-04  Finding.** Require a verified duty, shortfall, notice, response opportunity, checked exceptions and an independent human decision. Limit incidents to one per episode. Allow correction and separate appeal. Treat evidence of fabrication as a distinct misuse report.

**DUE-05  Recognition.** Keep one global credit per member and UTC month with a positive confirmed contribution. Link corrections. A small payment can earn recognition while a due amount remains unpaid. Limit admission review to relevant current findings.

### Conservation on departure

**END-04  Statement.** Show gross deposits, financed aid, received aid, available balance, release date, retained sources, fees and appeals separately. Preserve private recovery after departure. Never offset a grant against an owner’s funds.

**END-05  Example.** Rp100,000 less Rp20,000 spent leaves Rp80,000. Hold Rp10,000 for a finalized payment and release Rp70,000. Settlement consumes the hold once. A verified failure releases it. No other owner inherits this amount.
