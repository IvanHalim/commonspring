# Commonspring v0.6 implementation report

30 December 2026 · Local synthetic release · Schema 6

## What happens when the recipient leaves?

In the one-year example, A deposits Rp100,000 in each of three full months. The four other members can fund the whole Rp400,000 request under their Rp500,000 exposure budgets. Their accepted beneficiary rule currently allows A Rp100,000. With a Rp100,000 minimum, reviewed evidence, sufficient votes, valid consent and two eligible signatures, the circle spends Rp100,000. Each funder pays Rp25,000. The remaining need is Rp300,000.

A can leave immediately after payment. A's separate Rp300,000 in unused deposits returns to the owner's free balance at settlement. The grant remains settled. Leaving before the next due instant cancels the future expectation. Disappearing instead leaves the next actual due date in force. A missed deposit leads to private notices, one independent referral at day 14 and eventual closure at day 44 if unresolved. No one else inherits the missed deposit. A missing destination leaves a recoverable owner claim.

The [paired service runs](docs/SCENARIOS.md) show the cost of this protection. In the identical month-one ordinary branch the new rule blocks a legitimate request that could otherwise be funded. An independently authorized emergency can draw Rp100,000 early. The difference in exposure provides no evidence of deception. The [decision record](docs/DECISIONS_V0_6.md) includes the lower-budget case, later tiers and all unequal-balance examples.

## Engineering changes

| Boundary | Implementation | What was preserved |
| --- | --- | --- |
| Contract | Explicit policy 6, budget acceptance and individual changes in terms and participation. Separate scheduled adjustments and funding pauses. | Original founding gifts and signed policy 5 text, ballots, exits and orders |
| Reservation | fair.plan calculates private capacity and a public preview. fair.reserve writes the snapshot, electorate and exact owner allocations in one writer transaction. | Existing ownership ledger, protected reserve, tighter pilot checks and one personal exemption |
| Decision | Full frozen electorate, request-specific conflicts, external assignments, separate appeals, logged evidence and bounded holds. | Existing case, notification, steward and founding vote systems |
| Consent | An exact versioned offer after the vote and opt-out window. The recipient can decline or confirm before the earlier deadline. A changed plan needs a fresh response. | The application and vote never supply payout consent |
| Dispatch | Recheck instructions at each signature, worker selection and atomic parent claim. Reconcile a possible send under its original identity. | Immutable order, confirmed source debits, sponsor charges, idempotency and verified proportional returns |
| Departure | Server cutoff, ordinary notice or expedited review, itemized statement, fallback signatures for established owner claims. | Finalized obligations survive funder exit. Uncontested funds release even if other amounts remain unresolved |
| Reliability | Closed calendar months, source corrections, scoped episodes, delivery evidence, human decision and linked reversal. | One global recognition credit per contributing UTC month. No reliability score, automatic finding or debt |
| Delivery | Responsive member, steward and external case views. Local synthetic outbox and worker. | Private ballots, personal details and unrelated case evidence stay outside shared summaries |

## Baseline and migration

The starting checkout matched the December baseline at `dfea18a0ccf579f6652a573d1e735c02d59412ea`. The first [legacy reproduction](tests/test_five_legacy.py) used the original requester-inclusive assessments. The policy 5 control charged all five people Rp80,000 each on a Rp400,000 payment and released Rp220,000 to the recipient after agreed termination. The new-policy comparison separately isolates the beneficiary rule. Changing both policies at once would conflate two effects.

[Schema 6](docs/MIGRATIONS.md) adds explicit forward migrations. A synthetic original-release fixture preserves a paid order, a partially signed instruction and an open vote through an interrupted upgrade and retry. Both unfinished actions then complete under policy 5. The prior [Markdown](docs/Commonspring_v0.5_Software_Requirements_Specification.md) and [Word](docs/Commonspring_v0.5_Software_Requirements_Specification.docx) specifications remain intact. The revised [Markdown](docs/Commonspring_v0.6_Software_Requirements_Specification.md) and [Word](docs/Commonspring_v0.6_Software_Requirements_Specification.docx) specifications cover policy 6.

## Design choices and open work

- The browser proposes policy 6. A legacy API client omitting the version still proposes policy 5. No historical participant receives new authority by upgrade. The original v0.5 ZIP remains separate.
- The application treats the requesting member as the verified underlying beneficiary even when the destination differs. Humans must check the real relationship. Cross-account identity matching, concealed coordination and false invoices cannot be resolved by these fixtures.
- Collective policy 6 offers use a simulated bank destination. Personal money and the older simulated wallet path retain their separate rules. Membership closure, free owner funds and external payment are three distinct states.
- The default review threshold is 10% with a 30-day repeat window. Members can agree to earlier review or longer repeat scrutiny. One year of current findings is the default admission lookback. Findings have no score or monetary effect. The [permissions guide](docs/PERMISSIONS.md) covers access and retention limits.
- Local staffing uses five distinct synthetic appointments. Separate logins cannot establish real independence. Small groups can infer choices, large coalitions can collude, and even a validly paid recipient can leave with a positive benefit.
- Some policy 6 reads run deadline checks under the SQLite writer lock. The worker recomputes receipt allocation and participation history for monthly agreements. Scale, off-host restoration, operator coverage, real notification delivery, dormant-fund treatment, identity, custody, legal review and production controls require separate evidence.

[Member guide](docs/USER_GUIDE.md) · [Acceptance matrix](docs/ACCEPTANCE_V0_6.md) · [Verification](VERIFICATION.md) · [Readiness](docs/READINESS.md) · [Handoff](CODEX_HANDOFF.md)
