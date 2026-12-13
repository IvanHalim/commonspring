# Agreement money and settlement

Each period starts with zero assets. Its accepted version fixes ownership and reserve rules. An old charter and the new period can coexist. A payment must use the intended agreement. Depositing in the original charter still makes a shared gift. Ending an agreement or renewing it cannot convert that gift into a personal claim.

## Money movement

```mermaid
flowchart TB
    A[Pending receipt] --> B{Confirmed?}
    B -->|No| C[Unavailable]
    B -->|Yes| D[Gross less evidenced collection fee]
    D --> E[Personal part for that owner]
    D --> F[Shared remainder for that period]
    E --> G[Self withdrawal or exit settlement]
    E --> H[Voluntary gift]
    F --> I[Protected reserve]
    F --> J[Reserved shared grant]
    G --> K[Reserved sources]
    H --> K
    J --> K
    K -->|Safe cancellation| L[Return each reservation to its source]
    K --> M[One finalized payout]
    M --> N[Submitted or uncertain]
    N -->|Confirmed| O[Debit each source once]
    O -->|Verified return| P[Credit original sources]
```

A pending deposit has no spending power. A confirmed simulation deposit posts immediately. A provider receipt needs verified product status and matching settled statement evidence. A callback by itself does neither. Gross principal counts toward accepted obligations, dated by the confirmed payment instant. Any reviewed refund reduces remaining principal for that date. All financial history stays in its bound simulation or provider database. A disputed earning record is handled by the [term procedures](TERMS.md).

For gross receipt G, identified collection fee F and accepted personal percentage P, the split uses whole rupiah.

```text
net = max(0, G − F)
personal = floor(net × P / 100)
shared = net − personal
```

Shared aid uses P = 0. Personal balances use P = 100. Hybrid requires a choice from 1 through 99. At the illustrative 80%, Rp1,001 net becomes Rp800 personal and Rp201 shared. Any fee in excess of principal creates a visible shortfall and a block. A partial refund applies the original split to the smaller remaining net principal. The journal posts only the difference, avoiding repeated rounding deductions. A retained fee after a full refund remains an unresolved discrepancy.

## Available and committed funds

| Source | Available amount | Who can reserve |
| --- | --- | --- |
| Personal | Confirmed net personal allocations plus linked corrections less completed gifts, withdrawals and outstanding reservations | The owner, in that period |
| Shared | Shared net allocations plus linked corrections less completed grants, outstanding reservations and the agreed reserve floor | A passing ballot within the grant rules |
| Exit | Same calculation as personal, including existing reservations | The exiting owner or an owner in a closed period |

For example, after a Rp1,000,000 personal deposit, a paid Rp300,000 gift and a paid Rp200,000 withdrawal, Rp500,000 is available. Reserving a new Rp200,000 gift leaves Rp300,000 available. A beneficiary can receive more than their lifetime deposits. A disbursed payment goes to their destination and creates no second balance.

The append-only ownership entries identify the originating receipt or order, financial event, source, period and amount. The period identifies the circle and version. Indexed totals update in the same transaction. An allocation retains its owner, purpose, age and amount through reservation, finalization and disbursement. Released allocations stay in history. Active reservations count once, including when a payment is uncertain. Reserving a grant cannot consume the protected floor. SQLite serializes commands under an immediate write lock and also checks target and source sufficiency at insertion.

## From pledge to payment

1. An applicant reserves their chosen personal amount when submitting. A verified public request can take voluntary gifts, including a choice of zero. A private self-withdrawal has no gift channel. A donor may change or release their entire pledge up to the applicant's funding finalization. An unaffordable replacement rolls back, preserving the old amount. A retry with the same reference replays the first result. The service never silently trims a pledge.
2. While a shared component is pending, its exact amount is set aside in the request target. A successful ballot also reserves its shared cash. A veto releases the shared reservation. The personal part can continue only if the accepted partial conditions permit it. Evidence, the funding deadline, any hold and the final shared decision remain binding.
3. The applicant confirms the displayed total and destination version. Any change before confirmation requires a fresh review. A payment order binds the exact source reservations, beneficiary, environment, agreement, destination, amount, IDR and fee allowance. Only the applicant can cancel a finalized order, before submission and without an outstanding safety hold. This releases the sources and closes that request. A changed payment requires new authorization.
4. Two current stewards other than the recipient independently sign the immutable order with recent authenticator proof. Changing a signer’s credentials or rotating stewardship invalidates pending authority. An independent steward must check the current provider destination. Simulation uses one fixed synthetic destination per recipient. A stale order needs cancellation and fresh instructions.
5. Simulation completes with the second signature. A provider order enters the durable intent queue. The worker locks the order and rechecks eligibility, amount, source reservations, signatures, destination, applicable decision, deadlines, reconciliation and holds at claim time. The claim commits before transport. A missing acknowledgement leaves the order uncertain. Lookup uses the same external reference without a second POST. The source reservations remain until confirmed settlement or a verified terminal failure. A partial provider return restores each original source in proportion to its unreversed share. Remaining whole rupiah go to the largest fractional remainders, with ties ordered by source key. A full return restores exactly the original classification.
6. At exit, unfinalized gifts by the departing donor are released. Unsubmitted assistance orders must be claimed before the accepted funding deadline and term end. Deadline processing releases expired orders. Submitted and uncertain payments may settle afterward. Unspent personal money can be settled to the owner without a hardship request, community vote or veto. Settlement still needs a current destination, two independent stewards and security checks. Shared residual funds remain ring-fenced in the old period. There is no automatic carryover, distribution to donors or fallback signer.

## Reconciliation, fees and recovery

For a complete snapshot with no timing differences, the provider's settled cash is the sum of legacy net cash and every period's confirmed personal and shared balances, adjusted for any explicitly identified unresolved charges. Personal and shared balances each include both free and reserved money. The shared balance also includes the protected amount. Do not add a payout liability or a pending deposit to that same posted cash. While a provider outcome is unresolved, retain the source reservation and investigate any difference rather than guessing which owner lost money.

The reconciliation worker compares provider rows and cash, then compares each affected period's posted provider net with its ownership total. A shortfall blocks allocation and payment from that period. Material findings also block provider dispatch. Unallocated charges appear separately and cannot be paid from another owner or the reserve. A linked correction needs the original matching movement, independently verified external evidence and two current authorizations. The simulation has no arbitrary return or edit endpoint.

The v0.4 terms allow verified incoming collection charges and **zero-fee payouts**. The disconnected provider exercises collection, submission, lookup, settlement, failed acknowledgements and reviewed returns. The existing Xendit test configuration reserves an extra allowance for delayed fees. Agreement payouts with that allowance are unavailable under these terms. Legacy v0.3 fees still use their existing controls. A separately billed debit against a v0.4 source requires investigation. No pooled-custody entitlement, fee coverage or external sandbox success is inferred.

Recovery uses the protected snapshot procedure in [operations](OPERATIONS.md). Restored agreement commands and dispatch stay paused. Provider reconciliation alone cannot reconstruct changes to a gift, review or veto after a snapshot. Keep the authoritative newer database and protected event evidence. Do not use an old snapshot as a replacement writable history.
