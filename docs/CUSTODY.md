# v0.4 ownership and custody review · 14 December 2026

**No live custody or payment authority.** Personal and hybrid attribution is an internal test ledger. There is no evidence that individual balances are safeguarded, segregated or recoverable. A record of acceptance does not establish enforceability.

Bank Indonesia's [PBI 10/2025](https://www.bi.go.id/id/publikasi/peraturan/Pages/PBI_102025.aspx) and [PADG 32/2025](https://www.bi.go.id/id/publikasi/peraturan/pages/padg_322025.aspx) address payment activities including account administration and access to sources of funds. Have qualified Indonesian counsel and a proposed licensed partner map the actual entity, flow and member rights to the applicable framework before any real operation. No classification or license determination was made here.

The [Indonesian provider terms](https://www.xendit.co/id/syarat-dan-ketentuan/) and [payout integration guide](https://docs.xendit.co/docs/integration-payouts) were reviewed as public documents. The guide describes an API integration. No written confirmation was obtained for pooling unrelated people's funds, long holding periods, voluntary transfers to other members or exit claims. Obtain explicit authorization for each arrangement and exact fee/refund allocation before considering it. Identify the account holder, beneficial interests, bank and payment roles, insolvency treatment, settlement timelines, complaint handling and independently enforced approvals. A test merchant balance cannot answer those questions.

The shared-only comparison below is historical. See [period accounting](MONEY.md) for the new split, withdrawal and gift flows.

---

# Custody decision record · Indonesia, IDR · 11 December 2026

**Decision.** Build and measure single-business Xendit test integration. Defer any selection of a live account holder, custodian or licensed intermediary until qualified Indonesian counsel, the proposed entity and the provider have confirmed the arrangement in writing. No agreement or external appointment has been made for this project.

| Status | Question | Decision or available evidence |
| --- | --- | --- |
| Proposed | Intended flow and purpose | A member contributes to a circle’s shared pool. The member has agreed participation and voting rights. A grant requires a passing vote, available funds and two independent app approvals. No entitlement to repayment, interest, individual withdrawal or a guaranteed grant is offered. |
| Supported by public documentation | Candidate institution and product | Xendit’s Indonesian terms describe the service provider and the client relationship. The API offers collections, a merchant balance, reporting and bank payouts. The public terms and API describe payment services. A ring-fenced member trust or escrow right would require its own evidence. [Indonesian terms](https://www.xendit.co/id/syarat-dan-ketentuan/) · [Provider balance API](https://github.com/xendit/xendit-python/blob/master/docs/BalanceApi.md) |
| Unresolved | Institution actually holding cash, account title and beneficiary | No merchant, bank or partner account is open for Commonspring. Obtain the contracting entity’s legal name, underlying bank/product, account title, beneficial interest in unused funds, creditor/insolvency treatment, withdrawal rights and member disclosures. No named founder is assumed to hold title. |
| Proposed | Separation | A future accountable Indonesian entity or qualified partner would maintain a dedicated operating arrangement for community money and a separate operating-expense account. The app’s per-circle allocation is bookkeeping. Legal segregation between circles, from the platform or on insolvency requires documents and enforceable controls. |
| Unresolved | Permitted use | Obtain **written** approval for third-party contributions, pooled balances across circles, the dwell time, discretionary grants to individuals, access by stewards, fees, balance limits and closure. Ordinary merchant API access settles none of these questions. [Provider pricing and eligibility](https://www.xendit.co/en/pricing/) |
| Supported by public documentation | Indonesian payment framework | Bank Indonesia publishes the payment industry framework and implementing requirements. Map the entity’s actual activities to the applicable PJP/partner permissions with counsel and the proposed partner. [PBI 10/2025](https://www.bi.go.id/id/publikasi/peraturan/Pages/PBI_102025.aspx) · [PADG 32/2025](https://www.bi.go.id/id/publikasi/peraturan/pages/padg_322025.aspx) · [BI licensing](https://www.bi.go.id/id/fungsi-utama/sistem-pembayaran/perizinan/default.aspx) |
| Unresolved | Compliance and privacy | Confirm onboarding, beneficial owners, beneficiary checks, AML/CFT responsibilities, lawful processing, transfers, notices, retention, incident duties and data subject rights for this design. No real identity documents are requested. [Indonesia Personal Data Protection Law 27/2022](https://peraturan.bpk.go.id/Details/229798/uu-no-27-tahun-2022) |
| Proposed | Fees, refunds and shortfalls | Record exact gross and attributable costs. Investigate lump-sum debits using invoice line evidence. Freeze affected outgoing commands on unexplained differences. A negative allocation remains visible. A new contribution, fee allocation or sponsor subsidy requires its own evidence and authority. |
| Unresolved | Consumer complaints | Maintain private internal review and consent-based escalation. Assess recipient, jurisdiction, scope, response commitment, evidence limits and access terms before naming an operational route. LAPS SJK describes eligibility associated with financial-services disputes. No confirmed route covers these circles. [LAPS SJK FAQ](https://www.lapssjk.id/page/faq) |

## Money flow and authority

```mermaid
flowchart LR
    M[Member] -->|Test payment link| P[Xendit test business]
    P -->|Verified product status| W[Local durable worker]
    P -->|Independent transaction pages and cash| R[Reconciliation]
    W -->|Settled principal and fee| L[Circle allocation]
    L -->|Reserve after eligible roster vote| A[Two MFA stewards approve a versioned destination]
    A -->|One durable payout command| P
    P -->|Test bank payout| B[Synthetic beneficiary]
    R -->|Evidence and scoped outgoing holds| L
```

**Proposed app controls.** The applicant requests assistance and supplies a versioned destination. An independent steward inspects the destination. Two distinct active stewards, excluding the applicant, authorize the payout. The worker owns submission and only queries an uncertain transfer. Members can withdraw a request before submission. Once sent, it holds its reservation until provider evidence resolves the transfer. There is no post-submission cancellation control in the app.

**Unresolved external authority.** A dashboard owner, API key holder, bank signatory, provider-support recovery process or infrastructure administrator might bypass both app signatures. A single person could also control two accounts. Before a pilot, establish provider-enforced maker/checker authority on every rail, deny unilateral withdrawals, restrict key creation and credential recovery, inventory dashboard administrators, rehearse removal, export independent statements and name backup signatories. Obtain evidence of the provider’s own enforcement, including emergency or support-assisted resets. The app cannot revoke provider access.

**Proposed continuity.** If a steward disappears, the member roster can propose removal or replacement. Preserve frozen requests and holds through deadlock. If no valid roster or signatories remain, keep disbursements paused. A documented successor entity or administrator would inventory liabilities and pending transfers, reconcile to partner records, communicate privately and administer unspent balances under the governing agreements. Spent grants have no promised recovery. Verify partner-failure, insolvency, bankruptcy, deceased signatory, closure and long-unclaimed-balance procedures with the actual parties.

Public sources above were consulted 11 December 2026. Status “confirmed by agreement” applies to zero assertions.
