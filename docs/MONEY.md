# Ownership and settlement in v0.6

An agreement starts empty. A new agreement requires new consent. Historical shared gifts retain their original treatment. No migration or renewal gives a member a claim on those funds.

```mermaid
flowchart TD
    A[Pending receipt] -->|Product and settled statement agree| B[Gross less collection fee]
    B -->|Wallet top-up or personal fraction| C[Free owner balance]
    B -->|Agreed collective fraction| D[Owner commitment in one term]
    C -->|Explicit amount| D
    C -->|Gift or private withdrawal| E[Personal reservation]
    D -->|Frozen equal assessment| F[Grant reservation]
    F -->|Exemption or expired unsent grant| D
    D -->|Expiry or applicable exit date| C
    E --> G[One instruction with exact sources]
    F --> G
    G -->|Two approvals| H[Submitted or uncertain]
    H -->|Confirmed| I[Debit exact sources]
    I -->|Simulated wallet delivery| J[Recipient free balance]
    I -->|External payout| K[Funds leave custody]
    K -->|Verified return| L[Credit original owners and classifications]
    H -->|Conclusive failure| M[Clear holds against original sources]
```

## Reading a balance

Every amount is a whole rupiah. A title is a member's recorded claim in an agreement. It says nothing about legal segregation at a provider. Each confirmed net receipt credits the named owner. A general wallet top-up leaves the entire amount free. The combined agreement deposit uses the accepted percentage and records the individual commitment in the same transaction.

```text
net = max(0, gross − evidenced collection charges)
personal = floor(net × accepted personal percentage / 100)
committed = net − personal
```

A shared agreement commits the full net receipt. A personal agreement keeps it free. In an 80% personal hybrid agreement Rp1,001 net leaves Rp800 free and commits Rp201. A refund recomputes the split at the remaining net principal and posts only the difference, preserving rounding across partial refunds. A retained charge exceeding remaining principal creates a separate discrepancy. Where funds have already been spent, moved or reserved, suspend affected spending and investigate a shortfall. Never finance it from another owner.

`ownership_entries` records the event, source receipt or transfer, owner, term, cash delta and change in committed amount. Fixed entries feed `ownership_totals` in the same SQLite transaction. A pure commitment or release has zero cash delta. A commitment across agreements first moves the same owner's free funds in paired equal and opposite entries, preferring the target period and then earliest term end and immutable term ID. The former term retains a history of the movement. No free balance moves on a vote. Gifts and withdrawals use free funds in the selected period.

| Quantity | Calculation |
| --- | --- |
| Owner total in this period | Sum of the owner's cash deltas. Includes held amounts. |
| Committed | Sum of the owner's commitment deltas. Includes reserved grants. |
| Personally available | Owner total less committed and outstanding personal allocations. |
| Commitment available to assess | Committed less outstanding grant allocations, subject to the circle reserve. |
| Circle remaining | Sum of current committed amounts, including holds and any protected reserve. |
| Circle available | Remaining commitments less all outstanding grant allocations and the reserve floor, bounded below by zero. |
| In flight | Submitted or uncertain allocations. This is a subset of held money. |

For a solvent owner, free personal funds, available commitments, unsent reservations and in-flight amounts sum to the owner's total. Settled bank payments leave custody. A simulated tracked-wallet payment debits its original owners and credits the recipient's free balance once. That receipt does not replenish collective capacity. Pending deposits have zero spending power. The verified receipt amount, fee and net remain visible on the owner's paginated funding view.

## Policy 6 reservations

The applicant contributes zero compulsory aid. At verification `fair.plan` uses the active funding list separately from the electorate. A confirmed balance is necessary for a positive share. With N funders, requested collective component G, usable pool P and remaining recipient allowance H, use the smallest of the following whole-rupiah capacities. An empty roster, no eligible voters or an unqualified request cannot create a grant.

- G divided by N, P divided by N, H divided by N and remaining pilot outgoing capacity after personal use divided by N, each rounded down.
- Every funder's confirmed available commitment, accepted per-request maximum, unused rolling and term budget and the pilot deduction ceiling.

The ordinary limit is 0, one quarter, one half or all of the agreed ceiling at the accepted qualifying thresholds. An approved emergency permits at most the greater of that limit and the first tier, less prior usage and subject to the reviewer's maximum. Pending usage equals all live grant allocations for the same term and beneficiary. Settled usage equals posted grant debits less verified returns. Revalidation includes the current reservation once. A later receipt or higher tier never enlarges a frozen assessment.

A single writer records N equal allocations and the plan. The beneficiary limit is a check on those allocations. There is no second debit. Count every outstanding assessment in rolling exposure, plus net debits whose original settlement falls within the accepted window. A return stays in the original settlement cohort. Keep owner spending, gifts, grant and any unmet need separate. An owner can replace a tentative voluntary pledge with zero. Only a fresh authorization may commit wallet money.

## Policy 6 payment and exit boundaries

| State | Accounting and authority |
| --- | --- |
| Reserved or approved | Keep exact tentative sources. An exemption, approved funding pause or cutoff releases affected assessments only. Exit or participation restriction also releases tentative gifts. Recompute the gap without increasing another share. |
| Offered | Check minimum, coverage, verified destination, independent decision and remaining allowance. Bind the complete source list and destination to the offer. Decline or unconfirmed expiry releases safely unsent money. A replacement keeps the first deadline. |
| Finalized or queued | Preserve exact sources when a funder leaves. An exiting recipient stops a demonstrably unsent order. Require the verifier and two different eligible approvers, all separate from the beneficiary. |
| Source preparation or uncertain | Verify child releases before any local release. After the durable parent claim, use original-reference readback only. No local timeout credits a balance. |
| Settled | Each paid share leaves pending usage and enters settled usage once. Departing recipients retain their grant. Restore only documented source returns. |
| Owner settlement | At closure transfer unencumbered commitment to the same owner's free balance. Use separate withdrawal capacity, verified destination and two current signatures or the scoped fallback. Without authority or destination keep the claim. |

For Rp100,000 committed with Rp20,000 spent and Rp10,000 finalized, Rp80,000 remains attributable. Release Rp70,000 and account for the Rp10,000 separately. Failure confirmed against all sources releases that Rp10,000. Payment consumes it once. No deduction follows from a missed future contribution. See [examples](DECISIONS_V0_6.md) and [state tables](USER_GUIDE.md).

## Policy 5 opening, reserving and paying

- Independent verification freezes the funding roster, including the applicant. Divide the grant by the number of eligible participants. In ascending immutable user ID order, give the first remainder-many participants one more rupiah. Record each ordinal, baseline and actual proposed deduction. Cap the proposal at the owner's available commitment and the remaining spendable pool above the reserve in that same order. No later member, departure, ballot or additional deposit reprices the assessment.
- A reserved grant uses only that person's commitment. Negative and missing ballots have no direct financial effect. A positive share can be exempted once per contract, except on one's own request. The allowance remains reserved until conclusive cancellation or settlement. A return leaves it spent. If a payment fails before any aid is paid, restore the allowance only within its original eligible period.
- A member can pledge a separate voluntary amount, including zero, from their personal balance. A second instruction replaces their previous pledge only if the entire replacement is affordable and within target. The applicant finalizes after the decision and opt-out window, while funding is open and the minimum is met. A stale amount or destination requires review.
- Two current stewards other than the beneficiary sign the digest of the environment, account, agreement and policy, transfer, recipient, request, IDR, exact allocations, destination type and version, sponsor and allowance. Authentication changes, lost authority, an unreviewed destination or a safety hold can stop dispatch. Recipient cancellation is possible only before submission. SQLite serializes checks and reservations. SQL constraints preserve immutable terms, instructions and financial history.
- For ten commitments of Rp100,000, a Rp200,000 assessment assigns Rp20,000 to each. A full payment leaves Rp80,000 each. If one other member opts out, payment of Rp180,000 includes Rp20,000 from the recipient and Rp160,000 from others. The exempt owner keeps Rp100,000. Nine commitments of Rp80,000 remain. With a Rp200,000 minimum, wait for a separately authorized Rp20,000 gift or expire the request.
- An ordinary departure ends social access. An approved early release or expiry unlocks the unused amount into that owner's personal balance. Previously assessed obligations remain exact. A payment review can block dispatch through its deadline. An expired unsent order releases its sources. A submitted instruction retains only its own sources until the operator obtains conclusive evidence. The member sees the held amount and review role, with escalation due within 24 hours of claim. After conclusive failure release the cleared remainder. A verified post-expiry return restores free money. No hardship statement is needed to establish a claim. Withdrawal still requires a reviewed destination and two signatures. Unsent withdrawal instructions expire after 72 hours.

## Provider effects and reconciliation across active policies

The zero-fee local simulation settles atomically at the second signature. In the disconnected provider, `payment_orders` and `term_intents` identify the durable parent. Each allocation has a stable child reference and immutable digest. The worker records an attempt before each child operation. It checks each result by reference and submits the parent only after securing all the sources and rechecking authority. A lost child reply permits lookup only. If a source fails, separately verify each accepted hold's release before treating the batch as failed. A missing or contradictory response retains the affected holds. The parent dispatch marker precedes the payout. A crash after this marker permits only original-reference lookup, even if it happened before the transport actually sent anything. No timeout can establish failure.

For an external payout, verify product, source capture and the settled statement before posting. A reviewed return needs separate settled evidence and two current eligible signatures. Allocate a partial return proportionally to each remaining unreversed source. Assign residual rupiah by descending fractional remainder with ties ordered by owner ID then source kind. A full return restores exactly the original sources. Never infer a cash return from a product status alone.

The platform sponsor has a separate journal. Its starting balance is zero. A positive payout allowance requires a verified sponsor credit. The fixture can publish an explicit `fund_sponsor` statement. It must pass independent read-back before use. The fixture's immediate cap and delayed billing allowance sum to the order cap. Actual charges, including evidenced VAT, debit only this budget. Release unused immediate allowance on settlement. Keep the unbilled part through final matching invoice allocation and independent approvals. Unexpected charges are recorded and flagged. Unsupported tax or fee evidence requires investigation.

At a common cutoff with all movements settled, matched and booked exactly once, verify both identities.

```text
provider cash = sum(provider gross − fees) + verified sponsor deposits
              = founding cash + period balances + sponsor balance
period balances = member titles + historical donation balances + unresolved signed fee adjustments
```

Each period's statement net is adjusted for paired title transfers and sponsor-paid charges. The fixture independently reconstructs each member's total across agreements from confirmed receipts and captured sources. Reconciliation also checks journal projections. Documented statement items awaiting local correction explain timing differences and still require review. A mismatch or stale or incomplete comparison blocks outgoing dispatch while incoming evidence can continue. The disconnected account is in memory. It models a separately available provider during recovery and supplies no assurance about a real bank. See [provider controls](PROVIDER.md), [migration and recovery](MIGRATIONS.md) and [incidents](INCIDENTS.md).
