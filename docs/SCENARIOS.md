# Synthetic comparison · seed 42

Run `.venv/bin/python scripts/scenarios.py --seed 42` to reproduce [the complete schedule and outcomes](scenarios.json). In the demo, select **Agreements → Compare scenarios**. A seed reuses the same donor draws across all policies. Each run starts with Rp4,160,000 across eight synthetic accounts and nine needs totaling Rp3,000,000. All transfers use whole IDR. The first three members receive support in the order recorded in the distribution array.

The first applicant is a newcomer on an approved pause with no deposit. A second member deposits Rp10,000. Other deposits range up to Rp1 million. The schedule includes a popular emergency, overlooked transport, a later month of rent, a routine expense, a vote missing quorum, a rejected grant, a missing reviewer, an uncertain payout and a last-day need. The same applicant can receive help again. A pause does not reduce eligibility.

| Scenario | Shared | Shared with vetoes | Personal | Hybrid | Hybrid with vetoes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Generous | 1,900,000 | 1,100,000 | 2,300,000 | 2,280,000 | 2,120,000 |
| Low participation | 1,900,000 | 1,900,000 | 700,000 | 1,008,000 | 1,008,000 |
| Repeated obstruction | 1,900,000 | 200,000 | 1,980,000 | 2,128,000 | 1,608,000 |

These totals are paid amounts in rupiah. The JSON also separates own, gift and grant amounts, share fulfilled, unused money including protected reserves, funds held in uncertainty, distribution, outcomes, volunteer minutes and median decision and payment eligibility times. No-quorum and rejection counts refer only to grant components. The uncertain transfer remains reserved and contributes nothing to paid support. An unavailable reviewer prevents approval. On the last day, a grant lacks time for a vote. Personal funding may still fit.

Each accepted minimum is half the target. The example hybrid uses 80% personal and 20% shared. Donors offer up to Rp180,000. The assumed probabilities of offering are 85%, 15% and 65% by scenario, multiplied by 0.18 for the overlooked need. The requester offers at most half the non-grant share from their available balance. The shared reserve is up to Rp100,000. Twelve extra review minutes are assigned to each veto and 25 to uncertain payment. No fees are modeled.

Three sustained participants commit only in enabled runs. The first approval attracts two simultaneous attempts in the generous and obstruction schedules. Exactly one succeeds. The repeated-obstruction assumption spends two more rights on other grants. In the generous shared example two holders retain unused rights at renewal. Recommitment stays zero. The one-hour blocking, 24-hour voting and six-hour gift collection times are illustrative. The simulator runs arithmetic scenarios, while transaction races and isolation are exercised on disk by the backend tests. No output is a member score, a fairness test or evidence about real users.
