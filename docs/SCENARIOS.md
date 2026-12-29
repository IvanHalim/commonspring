# Five-member exposure comparison

Run `.venv/bin/python scripts/five_members.py` to reproduce [the eight results](five_members.json) on disposable databases. Each row starts the same one-year agreement and uses the application services, monthly receipts of Rp100,000, Rp500,000 budgets, a Rp400,000 ceiling and a Rp100,000 accepted minimum. A is the underlying recipient in each branch. Four others can each pay up to Rp100,000. The control changes only the tier returned in the isolated comparison process to the largest request, making that constraint nonbinding. The emergency reviewer authorizes up to Rp400,000 in both runs. There is no application switch for this control.

Every request is Rp400,000. Amounts below are whole IDR. The funded amount is also peak beneficiary usage. Each cost is per funder. Reviews show initial payment reviews plus private missed-duty referrals.

| Scenario | Tier rule | Funded | Settled | Unmet | Each cost | Hours to payment | Reviews |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Ordinary, month 1 | Control | 400,000 | 400,000 | 0 | 100,000 | 216 | 1 + 0 |
| Ordinary, month 1 | Applied | 0 | 0 | 400,000 | 0 | Blocked | 0 + 0 |
| Legitimate emergency, month 1 | Control | 400,000 | 400,000 | 0 | 100,000 | 216 | 1 + 0 |
| Legitimate emergency, month 1 | Applied | 100,000 | 100,000 | 300,000 | 25,000 | 216 | 1 + 0 |
| Honest departure, month 3 | Control | 400,000 | 400,000 | 0 | 100,000 | 216 | 1 + 0 |
| Honest departure, month 3 | Applied | 100,000 | 100,000 | 300,000 | 25,000 | 216 | 1 + 0 |
| Unexplained missed due, month 3 | Control | 400,000 | 400,000 | 0 | 100,000 | 216 | 1 + 1 |
| Unexplained missed due, month 3 | Applied | 100,000 | 100,000 | 300,000 | 25,000 | 216 | 1 + 1 |

The clock advances through the ordinary seven-day vote and two-day opt-out, with immediate human actions and no expedited windows selected. This measures contractual delay only. The rule blocks one genuine request entirely and leaves three others partially met. The control blocks none. The Rp300,000 difference on each paid branch is reduced exposure. None of the requests is known to be fraudulent. There were zero adverse findings and zero mistaken flags against the stipulated labels. Only the missed-duty branches expect a referral. A referral is a request to examine evidence.

A's gross deposits and unused owner balance both equal Rp100,000 at month one or Rp300,000 at month three. A financed zero aid to others. In this experiment alone, net collective benefit equals settled aid received less actual settled shares for others, adjusted for verified returns. It therefore equals the settled column. Exit or administrative closure frees the Rp300,000 wallet balance without paying it externally. The amount never enters aid, debt or a ranking.

[Full worked examples](DECISIONS_V0_6.md) · [Executable checks](ACCEPTANCE_V0_6.md)

## Historical arrangement simulator

Reproduce [the JSON](scenarios.json) with `.venv/bin/python scripts/scenarios.py --seed 42`. Each row uses the same applicant, vote schedule, available principal and willingness draws as the other arrangements in its group. These are constructed examples. They estimate neither member behaviour nor provider performance.

| Shared scenario | Requested IDR | Paid IDR | Sponsor fees | Held past term | Released from the commitment |
| --- | ---: | ---: | ---: | ---: | ---: |
| Four requests in three months | 340,002 | 298,002 | 8,000 | 0 | 701,998 |
| Forty in twelve months | 1,060,038 | 960,000 | 74,000 | 0 | 40,000 |
| Unequal deposits and late join | 420,006 | 247,776 | 12,000 | 0 | 752,224 |
| Low turnout and reviewed exit | 420,006 | 0 | 0 | 0 | 1,000,000 |
| Overlap and payment failures | 500,010 | 277,776 | 16,000 | 12,000 | 685,224 |

One exemption can cover 25% of four requests or 2.5% of forty. In the first two schedules, two members exempt themselves on the urgent request, one tries again on a concurrent expense, and another waits for the large grant. The overlapping scenario keeps Rp25,000 with the same owner in a different contract. The uncertain request retains its own reserved allowance and exact sources. No simulated extra fee comes from member money.

The model calls the service's integer allocation, turnout decision and timeline functions. It groups simultaneous openings before releasing rejected shares. Each group has ten owners and a separate hypothetical Rp100,000 fee sponsor. The model charges Rp2,000 per settled parent. IDs in the member arrays are stable fictional indexes. Remaining claims exclude unresolved holds. Paid plus released and other personal balances plus holds equals initial principal. Review minutes, participation, approvals, early exits, partner failures and sponsor prices are assumptions. Full database and failure tests exercise the transaction engine separately.
