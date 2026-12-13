# Commonspring v0.4 rules

The following period rules govern only agreements finalized from the Agreements workspace. The v0.3 rules below continue to describe the separate founding charter. [Defaults and decisions](PRODUCT_DECISIONS_V0_4.md) · [Agreement text and examples](TERMS.md) · [Ownership and cash](MONEY.md)

## Agreement period

A steward chooses the arrangement, dates and bounded numerical settings. Finalize after the membership and optional exclusive veto holds are resolved. Everyone accepts a single digest containing the roster, rules and committed identities. The public view gives counts. A changed commitment or roster requires a new version with new acceptance. Unanimous acceptance enables activation. Material amendments and renewals start separate periods. A later member accepts the current agreement without changing existing rosters or veto capacity. An optional absolute veto affects only a shared grant. A member must have completed the qualifying calendar year and consented to the exclusive reservation before activation. The original charter and scoring rules cannot create a token.

## Support and payment

A need groups proposals by applicant, category, expense month and term. A superseding application links to the prior submitted one. A self-only withdrawal has its own private route and avoids ordinary submission limits. The public summary is separate from encrypted statements. A participating steward other than the applicant verifies the explanation, evidence and any urgent exception. They must recuse for a conflict. Asking for clarification permits new private evidence. It triggers no fresh ballot. A denial is reviewable. Member summaries appear after verification.

A shared grant freezes the non-applicant electorate at submission. Verification starts the clock. One ballot can be revised before close. All ballots or deadline permit closure. Abstaining counts for quorum. Zero decisive votes cannot pass. A vote below the accepted decisive threshold produces rejection and an in-app outcome notice. The default 14-day wait starts with that recorded communication. An invalidated rejection loses its cooldown. A different month is a separate expense. A verified urgent exception may bypass the optional rolling cap. Neither an exception nor a new identifier overrides a veto. An ordinary submission on the exact 30-day boundary drops out of the count.

The server reserves approved shared funds before opening any veto window. A member with a frozen, eligible commitment and a current no ballot must give a reason and use step-up authentication to block the exact grant. A winning exercise consumes the right. Other attempts cannot consume another one. An account's later earnings cannot be introduced. Delivery requires sufficient independently authorized sources and an accepted minimum. If a veto or other lost decision puts that minimum beyond the remaining permitted components, release all unsubmitted reservations. Otherwise retain just the independent sources. Gift and self funding never receive a discretionary vote.

## Reviews and ending

The existing private case channel accepts agreement and request links. An independent assigned volunteer checks procedure, explains the evidence, discloses conflicts, and can record or release a reasoned payment hold. No deadline pauses. A complaint alone cannot force delay. Hold release applies only to that case. Closure requires resolution of its hold. One independent appeal remains available. With no eligible reviewer the case stays visibly unresolved. The target for linked cases is two UTC weekdays or four urgent hours. The older targets below remain on base-charter cases.

A reviewed denial or rejected procedure can require a fresh proposal. Ballot invalidation requires the voter's misuse report. Exercise invalidation requires the holder's misuse report or an independently invalidated source award. A reviewer can void only an award flagged by changed source evidence. Corrections are linked to the original event. A completed payment is never rewritten. The service relies on an independent human to assess evidence of compromise. A phase change or mere disagreement cannot reinstate a veto. New money or a changed destination needs new authorization.

Unfinished applications and unclaimed commands expire. An already submitted transfer can settle against its original records. Financial review neither reopens the previous veto window nor delays release of unused rights. Available personal funds remain attributable for independently authorized settlement without a hardship statement. Leftover shared money remains restricted to the originating period. No automatic rollover or liquidation runs.

---

# Commonspring v0.3 rules

## Fixed agreements and participation

The founding charter records its purpose, monthly guide, per-request cap, reserve goal, quorum, approval threshold, voting window and member limit of 3–50. Founder and invitee inspect the summary and full terms and submit explicit acceptance with the version. Immutable circle-specific documents and dated acceptance events support personal downloads. The original v0.1 charter remains available on upgrade. Each request retains its numeric snapshot and agreement version.

V1 members may continue their original participation, including requests, voting, contributions and departure, while considering v2. A new request from such a member refers to v1. Spending from every circle requires the v2 controls. Accepting v2 enables stewardship authorization, reviewer enrollment and new community posting. Filing a concern or responding to one's own case is available without v2 consent. The original charter stays readable. Members may propose prospective amendments to the aid cap and an optional future monthly arrangement.

## Fund and ballots

All amounts are positive whole rupiah at input. Contributions add to the shared simulated fund. The monthly guide and UTC monthly progress create no personal withdrawal entitlement. Assistance is discretionary, non-repayable and conditional. Contributions, cases, activity and appreciation do not affect vote weight or aid eligibility.

An applicant may have one open request in voting, approved or unfunded status. At least three active members are needed at submission. The roster is frozen then and excludes the applicant. Each roster member can change their one ballot until closure. The quorum is the ceiling of eligible voters times the quorum percentage. Yes, no and abstain count. Approval requires at least one decisive ballot and the exact inequality `yes * 100 >= approval_pct * (yes + no)`.

Any active member can finalize after the deadline or when all eligible ballots are present. Missing quorum expires the request. Insufficient support rejects it. A passing vote reserves the full amount if available, otherwise it becomes unfunded. A steward may later reserve it under the same fund limits. An applicant may withdraw an open request. An original rejected or expired request permits one linked reconsideration with a new roster and vote.

| Fund measure | Definition |
| --- | --- |
| Balance B | Signed sum of contributions, payouts and linked reversals |
| Committed C | Sum of approved, unpaid requests |
| Protected | Smaller of the fixed reserve goal R and the nonnegative remainder B − C |
| Available | max(0, B − C − R) |

Approval changes C. Execution of a payout decreases both B and C by the same amount. Competing reservations serialize in finalization order. A correction appends the exact opposite of one original entry, once. It must preserve a nonnegative balance and all outstanding commitments plus their reserve floor. A payout reversal closes the request as reversed. Original entries, ballots and agreements remain in place.

A departure withdraws the applicant’s open requests, releases reservations and revokes future voting on existing open rosters. Already cast ballots and their denominator remain. Rejoining needs a new invite and acceptance and grants ordinary membership. The final steward cannot leave other active members unmanaged. The final active member’s departure revokes unused invitations. A suspension preserves existing requests and reserves, revokes future ballots on open rosters, and prevents a payout to the inactive applicant. The suspended seat counts toward capacity until reinstatement.

## Financial authority

For appointment, removal, replacement or amendment, an active accepting member publishes a reasoned proposal. Nominees, targets and successors are excluded from the fixed electorate. A target cannot propose their own appointment. After 24 hours of notice and a 72-hour vote, at least half the frozen roster and at least two members must cast ballots. Passage requires two yes votes and two thirds of the original eligible roster, rounded up. One ballot may be revised before close. Previously valid ballots survive departure; rejoining cannot restore voting on the old roster. Any active member may finalize after close. Stale changes, conflicted reviewers and insufficient eligible accounts cannot silently gain power. An applicant has a private procedure appeal route. No founder override exists.

A passed amendment records its before and after values, effective time and policy version. Each new request snapshots the applicable version. Accepting revised request rules and opting in to a monthly amount are separate choices. Explicit monthly consent starts the amount in the next UTC month. A private, independently approved reduction or pause retains the original amount. No consent or debt is inferred from older contribution guidance.

In simulation, proposing a payout or reversal records one eligible signature. The immutable action identifies circle, kind, target record, subject, request, signed amount and reason. Each signature binds its digest and proposal ID. A changed reason supersedes the proposal. An appointment or change to the steward roster stales all pending actions. The second account reviews and signs. Either signer explicitly executes. A steward cannot sign their own assistance payout or its reversal. The service rechecks active membership, consent, both signers, payload, source state, reservation and sufficiency in the same write transaction as the ledger movement. Exact retries return the recorded result.

## Private case procedure

Case categories cover assistance procedure, transaction records, steward conduct/conflicts, community conduct and suspected misuse. Separate fields hold the shared allegation, confidential concern, desired remedy, evidence and optional record reference. Filers and respondents can submit private or deliberately shared statements. The case is separate from the financial request and its discussion.

The agreement appoints reviewers through automatic assignment among active, accepting, enrolled ordinary members. Selection favors the fewest open assignments, then enrollment time and account ID. Stewards, parties, declared conflicts and linked participants are excluded. For a request these include the applicant, voters and recorded decision actors. For ledger records they include the parties and recorded signers. For content they include the author. Appeals exclude everyone who decided the initial case.

| From | Actor and operation | Result |
| --- | --- | --- |
| Filed | Automatic receipt and classification | Assigned if an eligible reviewer exists, otherwise escalated and unresolved |
| Assigned | Assigned reviewer acknowledges | Reviewing |
| Assigned or reviewing | Assigned reviewer classifies urgency | Same stage, revised response target |
| Reviewing | Assigned reviewer records reasons and a permitted remedy | Decided, remedy pending |
| Decided | Assigned reviewer completes a validated domain remedy | Closed, completion recorded |
| Assigned, reviewing or decided | Reviewer recuses | Reassigned or unresolved |
| Active merits review | Party files a reasoned conflict challenge | Review paused for a separate eligible checker, or unresolved if unavailable |
| Conflict check | Checker upholds or dismisses with shared reasons | Challenged reviewer excluded and reassigned, or prior stage resumed |
| Decided or closed, initial round | Either party appeals | New round, separate assignment or unresolved |
| Escalated | Either party retries | Eligible reviewer or checker assigned, or remains unresolved |
| Any party’s case | Request outside fallback | Request audited, current assignment retained |

A checker receives only the challenge and challenged reviewer’s name plus routing metadata. A checker may recuse. A party cannot repeatedly relitigate the same dismissed challenge against the same reviewer in that round. Reviewers losing membership, enrollment or eligibility are reassigned. A successor reviewing an unfinished outcome must acknowledge and reason their own decision. An appeal pauses any uncompleted initial remedy. Earlier outcomes and completed operations remain in the timeline.

The initial response target is measured from filing, or from appeal for a new round. Standard is 72 hours and urgent is 24 hours. Overdue is calculated on read while awaiting a response. Suspected financial misuse is always urgent, receives a priority event and appears first among open cases. There is no background monitoring. The agreed fallback is a mutually chosen independent person or organization, contacted outside the app only by willing participants. An unresolved case cannot be closed by an interested administrator.

Correction and reconsideration remedies send a neutral operational reference to eligible stewards or the applicant. Completion verifies the actual linked reversal or fresh request. A moderation remedy records a reason and changes only the relevant content or membership. Reinstatement and restoration refer to the original restriction. Private case content never appears in the feed or a general reputation display.

## Community and simulation

Profiles expose a display name, role and joining date within an active shared circle. Introduction, interests, skills and offers are private by default, with explicit sharing to active peers. Affiliations, activity histories and assistance history have no profile fields. The feed includes offers, nonfinancial help requests, events, resources, updates and steward announcements. Posts and comments use newest-first pages of ten, ordered by creation time and insertion order. Help status is author-reported. Thanks is a unique per-account, per-item appreciation. No cumulative scores are computed.

The existing deterministic simulator applies monthly contributions, missed contributors, whole-grant funding, the reserve goal and an optional shared shock. It reports monthly inflow, paid and unmet amounts and closing balance. It runs independently of membership decisions and the real ledger.

## Provider test money and participation

Each database binds one financial environment and account. A provider intent, browser return or callback cannot fund a circle. A validated product read and matching settled source transaction determine gross, fee, net and source time. A lost outbound response retains the reference and reservation. Test payouts bind the applicant, request, IDR amount, destination version, policy and fee cap. Two MFA stewards authorize and the durable worker revalidates before dispatch. Returns and refunds need separately sourced evidence and two reviewed signatures. Ordinary members see their own payment progress. The members-only ledger masks other members. Operators see redacted discrepancy evidence and cannot acquire voting or financial authority from that role.

Each member receives one private consistency point per UTC month with at least one remaining confirmed positive contribution in the bound environment. The date is the posting time in simulation or verified provider paid time for a collection. Each source retains original and remaining principal and circle; the unique credit spans all circles in that database. The final full reversal removes the credit and records why. Earlier credits persist across missed months and approved pauses. Points never enter vote weight, eligibility, permissions or dispute decisions. An agreed amount is fulfilled only to the extent separately paid or adjusted.

The members-only history describes requests opened in the previous 90 days. Denominator includes all states, including withdrawn; the passed-decision count can overlap awaiting-payout, unfunded and paid states. Mean time to decision and oldest pending age are reported per status. Current counts are not a promise of outcomes, anonymity or response times.
