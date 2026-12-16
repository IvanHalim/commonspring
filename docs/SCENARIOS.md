# Synthetic agreement comparison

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
