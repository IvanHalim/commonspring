# Commonspring v0.1 — product and rules

## Purpose

Test whether a small community can understand and operate a shared emergency-assistance fund. The prototype covers a complete member journey with simulated IDR balances. It does not infer need, rank people, lend money, invest pooled funds, promise coverage, or move real money.

The chosen model is a solidarity fund: contributions become non-refundable shared funds, and eligible assistance takes the form of non-repayable discretionary grants. Contribution history is not a personal withdrawable account. The monthly amount is a guide; missing it does not automatically remove eligibility. Monthly progress uses UTC calendar months in v0.1; displayed event dates use the browser's timezone.

## Circle charter

The creator becomes the initial steward and explicitly accepts the charter. Invitees must accept it before joining. The creation form sets a monthly guide, reserve goal, per-request cap, quorum, approval threshold, voting duration, and member cap (3–50).

Charters are immutable in v0.1, enforced by a database trigger. This is a deliberate bounded implementation of the requirement that rules cannot change during a request. A future charter-amendment workflow needs community approval, effective dates, and explicit member acceptance; it is not hidden in an admin settings screen.

## Roles and privacy

| Action | Member | Steward |
| --- | --- | --- |
| View circle, members, fund, public summaries and outcomes | Yes | Yes |
| Contribute, submit a request, cast an eligible vote | Yes | Yes |
| Finalize a completed vote | Yes | Yes |
| View own private request details | Yes | Yes |
| View other applicants’ private request details | No | Yes |
| Invite or appoint a steward | No | Yes |
| Record a reserved payout | No | Yes, except own payout |
| Record a linked ledger reversal | No | Yes |
| Override a vote or silently edit ledger history | No | No |

Circle access requires active membership on every HTTP route. Ordinary members see de-identified fund movements for other members. Individual ballots are not exposed to other members; aggregate tallies are visible. Pseudonymous applicants remain pseudonymous in their comments. Small groups can still infer identities from context; the app does not promise anonymity.

Private text is returned only to the applicant and current stewards. The client does not merely hide it with CSS. Attachments are outside scope; private text clarification provides the v0.1 workflow without file-storage complexity.

## Assistance and decisions

1. At least three active members are required to submit a request.
2. Each applicant may have only one request in `voting`, `approved`, or `unfunded` state at a time.
3. The amount must be a positive integer number of rupiah, no greater than the circle’s cap.
4. Submission fixes the amount, summary, private text, rule values, deadline, and eligible roster. The roster contains active members other than the applicant.
5. Each eligible member has one ballot: `yes`, `no`, or `abstain`. A member may update that ballot while voting is open.
6. Required quorum is `ceil(eligible_count × quorum_pct / 100)`. All three ballot types count toward quorum.
7. Approval requires at least one yes/no ballot and `yes × 100 >= approval_pct × (yes + no)`. Abstentions do not enter the approval denominator. All-abstain votes cannot approve assistance.
8. Finalization is an explicit member action. It is permitted after the deadline or once every eligible voter has cast a ballot. Reaching quorum alone does not permit premature closure.
9. With no quorum, the result is `expired`. With quorum but no sufficient support, it is `rejected`.
10. A passing vote becomes `approved` only if funds can be reserved. Otherwise it becomes `unfunded`. A steward can retry funding when resources become available; the vote is preserved.
11. Any active member may finalize; only a steward may fund or record a payout. A steward cannot record their own payout.
12. No scheduler silently closes ballots. The interface shows when finalization is available; refresh to see changes made in other sessions.

An original rejected or expired request can have one reconsideration, creating a linked request with a fresh vote. The original record stays intact. An appeal cannot itself be appealed in v0.1. Unfunded requests use funding retries or withdrawal instead.

## Accounting

All amounts are integer IDR. The canonical financial record is an append-only cash-movement ledger, not a mutable balance column. This is a cash ledger, not a full general-purpose double-entry accounting system.

Let `B` be the signed sum of ledger entries, `C` the total amount of approved but unpaid requests, and `R` the fixed reserve goal:

```text
balance             = B
committed           = C
protected_reserve   = min(R, max(0, B - C))
available           = max(0, B - C - R)
```

Contributions add positive ledger entries. Approval reserves funds by changing request status; it does not reduce the balance. Payout inserts one negative ledger entry and changes the request to paid within the same transaction. Its reservation then disappears. Consequently payout does not change availability a second time.

When the fund is below its reserve goal, the UI displays only the reserve actually present, and new assistance cannot be funded until the goal is met. A reserve goal does not create money.

All changes acquire `BEGIN IMMEDIATE` before checking state and balances. A second writer must observe the first writer’s committed result. This prevents simultaneous approvals from reserving the same money. Retrying a contribution with the same reference and amount returns the original entry; using the reference with different details fails. Each request can have only one payout entry, protected by both the service and a unique database index.

Corrections are exact reversals linked to original entries. A reversal may happen only once and cannot itself be reversed. It cannot make the balance negative or consume existing reservations and their reserve floor. Reversing a payout closes the request as `reversed`; recording a corrected payout requires a new request and decision. A reversal is an accounting correction, not an ordinary refund entitlement.

## Lifecycle

```mermaid
flowchart TD
  V["Voting"] -->|"Deadline without quorum"| E["Expired"]
  V -->|"Threshold missed"| N["Rejected"]
  V -->|"Vote passes; funds available"| A["Approved and reserved"]
  V -->|"Vote passes; insufficient funds"| U["Unfunded"]
  U -->|"Steward reserves funds"| A
  A -->|"Steward records payout"| P["Paid"]
  P -->|"Linked correction"| R["Reversed"]
  V -->|"Applicant withdraws"| W["Withdrawn"]
  U -->|"Applicant withdraws"| W
  A -->|"Applicant withdraws"| W
```

## Departure and invitation rules

Invitations are single-use random tokens, stored as hashes, valid for seven days. Their URLs use fragments and preview/acceptance send the token in a JSON body, keeping it out of ordinary URL access logs. Anyone possessing an unused token can accept it after signing in; send it privately. The token is not bound to an email address in v0.1.

Leaving withdraws the member’s open requests and releases their reservations. Contributions and historical records remain. Existing votes and the frozen denominator remain; uncast voting rights on open requests are revoked and are not restored by rejoining. Rejoining starts as an ordinary member and does not restore stewardship. A last steward with remaining members must appoint another steward before leaving. If the final member leaves, unused invitations are revoked.

## Simulator

The simulator is a pure calculation with no database writes. It uses fixed monthly amounts, whole-grant funding, a reserve goal, a rounded-up number of missed contributors, and an optional one-month increase in requests. Contributions arrive before requests. Unmet requests do not roll forward. It models neither individual eligibility nor voting, fees, income distributions, returns, fraud, correlations, or probabilities. It illustrates funding capacity; it does not estimate solvency confidence or price insurance.

## Deliberately deferred

Real payments and custody; lending and investments; guaranteed benefits; multi-currency and cross-circle transfers; blockchain settlement; identity verification; recurring payment collection; automatic expiration jobs; email/push delivery; attachments; charter amendment voting; account recovery; reputation scoring; AI decisions; and a generalized actuarial model.
