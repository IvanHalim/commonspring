# Costs and scaling · 14 December 2026

## Monthly planning model

Run `.venv/bin/python scripts/cost_model.py` from the project directory. To vary an assumption, copy [the JSON inputs](cost_inputs.json), edit a value in the chosen scenario and pass `--inputs /path/to/copy.json`. Run `.venv/bin/python -m unittest tests.test_cost_v4 tests.test_operations_v3 -q` for formula and sensitivity checks. The money columns are estimated IDR per month. Distinct people can occupy multiple seats. Principal, spending authority and charges to members remain separate from the cost budget. No pilot, purchase, outside notification or payment is implied.

At 1,000 active people, **Rp19,780,271** is the illustrative monthly subtotal before unpriced items. The same model with `agreement_fraction` set to zero reproduces the older Rp17,596,911 baseline. The increase is Rp2,183,360. The v0.4 scenario adds Rp94,760 for notification traffic and overhead, Rp1,635,000 for staff and circle work valued at the assumed rates, and Rp453,600 for the additional contingency for outside review. At 1,100 people the overhead portion alone increases by another Rp29,060.

| Scenario | Active / circles | Gross contributions | Provider allowance | Hosting, backups, logs, notices | Platform / steward / reviewer hours | Occasional costs | Monthly total | Per person / circle | Extra 100 people / new circles |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | --- | --- |
| Low | 100 / 5 | 5,440,000 | 1,258,740 | 194,000 | 4.05 / 5.26 / 0.43 | 2,218,250 | 4,360,052 | 43,601 / 872,010 | 1,716,053 / 5 |
| Base | 1,000 / 48 | 54,400,000 | 12,538,561 | 380,760 | 13.25 / 50.48 / 4.14 | 2,805,200 | 19,780,271 | 19,780 / 412,089 | 1,745,112 / 5 |
| High | 10,000 / 480 | 544,000,000 | 125,385,601 | 3,474,181 | 206.92 / 504.80 / 41.40 | 8,702,000 | 185,563,449 | 18,556 / 386,591 | 1,847,363 / 5 |

### Assumptions and limits

The baseline assumes 1.2 seats per active person and 25 seats per circle. Per month, 0.8 successful collections per active person, two paid requests per circle, 92% success per attempt and a 1% refund rate. The collection mix is 30% Rp10,000, 50% Rp50,000 and 20% Rp200,000. Each modeled payout is Rp500,000. At the base size, Rp48 million in outgoing principal exceeds the month's incoming money after the modeled fees. This is a workload stress example and would require an eligible opening balance or subsidy to clear. The software enforces actual source availability.

Provider allowances retain the original hypothetical arithmetic for comparison. Allow Rp9,000 per successful collection plus Rp4,000 processing, the greater of 1% or Rp2,500 per payout plus processing, and Rp4,000 processing per refund with the original charge retained. After the first billed month, assume a USD50 floor in a month with charges, Rp16,000/USD and 11% tax on modeled fees. Floating-point ceiling in this planning script can add a rupiah. The application itself uses integer IDR postings. The allowance for payout fees is a hypothetical platform cost. Current period transfers require a zero-fee path. Validate actual prices, tax, invoicing, permitted use and coverage separately. [Provider readiness](PROVIDER.md)

One host capacity unit is budgeted at USD6/month. Units rise in steps with reads, writes or peak concurrency. Independent copies of a SQLite database cannot provide a shared source of truth. Model 24 months of working data and six backup copies at Rp3,000 per billed GiB. Logging, monitoring and notification allowances are estimates. The high scenario removes both free quotas. The application writes local notifications. A priced delivery allowance anticipates a possible future external service. No such delivery is verified.

Platform time is valued at Rp100,000/hour, steward and independent reviewer time at Rp50,000/hour each. The model reserves Rp24 million/year for review plus an expected monthly incident cost of 3% × Rp5 million. The external case assumption is 15% × Rp700,000 per dispute. No outside arrangement is in place. Custody, licensing, identity checks, insurance, tax advice, staffing coverage and partner-specific additions remain unpriced. Neither operating costs nor these contingencies are automatically taken from a circle.

### Period-specific work

The default uses new agreements for all modeled activity. Use `agreement_fraction` to compare occupancy. The example assumes 40% shared, 25% personal and 35% hybrid. Payment and seat proportions use the same illustrative mix. A personal application uses the applicant's money and three donor sources. A hybrid application adds a shared grant. Each hybrid deposit or refund needs two ownership entries and a hybrid payment needs five in this scenario. All sources still fund one transfer per successful request.

The base scenario has 144 applications for 96 payments. An average of 1.4 synthetic evidence statements per request at 1,600 bytes, six minutes of verification and ten additional minutes on 8% urgent referrals produce 202 statements and 16.32 steward hours. A further 3% of applications generate private disputes. Of these, 15% proceed to an appeal. Each independent review round takes 50 minutes, in addition to existing oversight and circle response time. This adds 4.14 volunteer hours valued at Rp207,000. Setting the reviewer rate to zero retains those hours.

With twelve-month renewal cycles, 40% veto opt-in among arrangements permitting it and 20% commitment among eligible seats, the model predicts six new exclusive reservations per month at base size. Deadline work includes one check per case, eligible grant window and expiring period. The estimate counts indexed deadline jobs and excludes empty polls. Communication covers two evidence reviewers, one circle summary, two gift updates per donor, one renewal notice per seat, eligible holders and private dispute participants.

| Additional work per month | Low | Base | High |
| --- | ---: | ---: | ---: |
| Ownership entries / source allocations | 141 / 48 | 1,394 / 454 | 13,932 / 4,536 |
| Evidence records / bytes | 21 / 33,600 | 202 / 323,200 | 2,016 / 3,225,600 |
| Veto reservations / deadline jobs | 1 / 20 | 6 / 192 | 60 / 1,912 |
| Local notices / total extra logical writes | 494 / 1,058 | 4,738 / 10,206 | 47,374 / 102,013 |
| Extra disputes / appeal rounds | 0.45 / 0.067 | 4.32 / 0.648 | 43.20 / 6.48 |
| Estimated retained MiB including baseline, 24 months | 71.97 | 706.84 | 7,066.61 |

Logical write allowances include two per ownership posting, three per allocation, one per evidence statement, four per application, six per review round, three per renewing seat and three per commitment, plus deadlines and notifications. Each write and callback is approximated as 1,400 retained bytes plus the evidence payload. Updates may reuse pages, indexes and encryption add overhead, and local notices can expire sooner. This is a planning proxy. **The base and high 24-month estimates exceed the current 128 MiB encrypted snapshot limit.** Measure real retention and implement a tested larger recovery path before relying on this size. See [v0.4 measured workload](PERFORMANCE.md) separately.

| Base-case sensitivity | Monthly IDR | Provider / gross | Platform hours | Reviewer hours | Capacity units |
| --- | ---: | ---: | ---: | ---: | ---: |
| Default mix | 19,780,271 | 23.05% | 13.25 | 4.14 | 1 |
| Only Rp10,000 contributions | 19,780,271 | 156.73% | 13.25 | 4.14 | 1 |
| 4% transaction exceptions | 20,794,854 | 23.05% | 23.39 | 4.14 | 1 |
| 10% application disputes | 22,750,371 | 23.05% | 19.97 | 13.80 | 1 |
| No free log and notice quotas | 19,881,941 | 23.05% | 13.25 | 4.14 | 1 |
| Peak concurrency 60 | 19,972,271 | 23.05% | 13.25 | 4.14 | 3 |

## Historical v0.3 local measurements · 11 December 2026

The prior run used `.venv/bin/python scripts/benchmark.py`. Each scale uses a fresh fixture database, a disconnected provider, groups of 25, one additional five-member workflow circle and three historical contributions per person across three periods. Seed amounts alternate Rp1, Rp50,000 and Rp1,000,000. The setup stream bulk-loads deterministic historical evidence. The measured burst uses normal service methods for shared-circle reads, private credits, new payments, worker claims, duplicate callbacks and nonwaiting write-lock probes. Eight threads issue 120 mixed operations. Reconciliation, settlement and encrypted backup/restore follow. The run checks one payout, exact balance/reservations, no lost callbacks, rejected cross-circle access and restored history. Large-scale seed identities do not authenticate individually. The run measures a short single-process service burst. Sustained multi-user HTTP load remains untested. Authenticated UI paths are tested separately.

Machine reported macOS 13.4, arm64, eight logical CPUs, Python 3.15.2, SQLite 3.54.1, local filesystem, WAL and 15-second database busy timeout. CPU is process CPU seconds from mixed start through comparison and recovery. Memory is cumulative process high-water RSS including the in-memory fixture. Lock probes have zero wait by design and their busy observations are counted separately from request errors. Historical pages precede the timed incremental scan. [Raw measured results and operation-specific p50/p95](benchmark_results.json)

| Members / historic payments | Mixed throughput (ops/s) | Dashboard p50 / p95 ms | Payment-request p50 / p95 ms | Errors / busy probes of 20 | CPU seconds / peak MiB | DB MiB | Incremental scan seconds / pages | Calls / pending | Restore seconds |
| --- | ---: | --- | --- | --- | --- | ---: | --- | --- | ---: |
| 100 / 300 | 436.85 | 4.354 / 16.553 | 2.083 / 98.479 | 0 / 7 | 0.396 / 63.77 | 1.14 | 0.014 / 2 | 27 / 20 | 0.01 |
| 1,000 / 3,000 | 382.27 | 4.086 / 16.258 | 2.935 / 24.953 | 0 / 4 | 0.553 / 88.86 | 4.40 | 0.076 / 11 | 36 / 20 | 0.053 |
| 10,000 / 30,000 | 421.68 | 4.861 / 17.294 | 3.268 / 50.9 | 0 / 8 | 2.629 / 286.28 | 37.80 | 1.303 / 101 | 126 / 20 | 0.56 |

At 30,000 historical contributions a per-member/month sum had p95 1.151 ms in a forced table scan and 0.002 ms with the deployed member/month/circle index on identical rows. Circle dashboard totals are maintained when entries post. Financial authorization recalculates from source rows. The three runs completed in 0.739 s, 1.377 s, 11.652 s. The 20 intentionally unpaid checkout requests per run remain visible. The inbox drains and no additional payout occurs.

Provisional initial target at 1,000 active people with eight local workers called for dashboard p95 under 100 ms, payment request p95 under 250 ms, zero lost or extra principal movements, zero unexpected request errors and the incremental fixture comparison under two seconds. This run met those local targets. A provisional planning ceiling is Rp20 million/month at the stated base assumptions. The model falls below it before unpriced partner and compliance additions. These targets are neither approved budgets nor service guarantees.

## Operations and capacity checks

| Work | Normal frequency / person responsible | Planning basis or observed limit |
| --- | --- | --- |
| Register a circle, invite, consent, contribute, request, ballot and inspect status | Members / circle as needed | Self-service. No platform intervention on a routine fixture payment. |
| Verify payout destination and sign grant | Two eligible stewards per payout, plus review on a changed destination | Budget includes four minutes per signature and per-circle administration. Actual identity and destination checks need measurement. |
| Post events, recover timeouts, expire notices, compare statements | Worker every five seconds, hourly overlapping and weekly full comparison | Provider test rates and settlement lag remain unknown. Once a receipt is accepted it is retained under load. |
| Investigate differences, billing allocation and controlled resumption | Platform operators per exception and two independent reviewers for resolution | Base assumes 1.5% of attempts require 25 minutes, plus fixed oversight. Monitor interventions per attempted transfer and per circle. Daily fee allocations may require more than the normal allowance. |
| Hardship, member disputes, procedural appeals and external routing | Circle stewards and independent reviewers per case with platform support on exceptions | Baseline 0.04 disputes/circle/month plus the application-linked disputes above, 90 steward and 40 staff minutes per case. The model allows 15% for external handling. Actual route is unassigned. |
| Backup, drill, security review and incidents | Operator hourly backups, quarterly rehearsals, annual review and incident response | Measure off-host restore, key access, freshness alerts and time to authorize resumption separately. |

The base case models 14.61 platform transaction exceptions per 974 attempts across 48 circles. Check actual minutes, missed/duplicate callbacks, true membership overlap, third-party costs and subsidy payer before changing assumptions. Escalate database design if write waiting breaches the measured latency target at representative sustained demand. Add workers only if the backlog grows with spare writer/provider capacity. Change hosting once storage, memory, time-to-reconcile or tested restore limits approach their operating ceilings. The encrypted snapshot tool currently caps plaintext at 128 MiB. The daily fee importer bounds a debit to 200 originating payments. Neither the 10,000-person scenario nor a free allowance establishes a supported live capacity.
