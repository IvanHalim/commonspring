# Cost and scaling · 11 December 2026

## Monthly planning model

Run `python3 scripts/cost_model.py`. Copy `docs/cost_inputs.json` and pass `--inputs /path/to/copy.json` to vary assumptions. Units are Indonesian rupiah per calendar month. Denominators are distinct active people and estimated active circles. With 1.2 memberships per active person and 25 seats per circle, overlapping membership increases steward and notification work without double counting people. Gross contributions and grant principal are separate from cost. No revenue or automatic member charge is assumed.

The base example models 0.8 successful collections per active member, two paid grants per circle, 92% success and a 1% refund rate. The contribution mix is 30% Rp10,000, 50% Rp50,000 and 20% Rp200,000. Each modeled grant is Rp500,000. Reads, writes, 24 months of history, peak concurrency, callback retries, notices, disputes, exception probabilities, taxes and monthly minimum are all configurable. Traffic attempts count toward workload; only the modeled successful transactions incur the selected local processing charges.

| Scenario | Active / circles | Gross contributions | Provider | Infrastructure, backups, logs, notices | Staff / steward hours | Occasional costs | Monthly total | Per active / circle | Provider / gross | Extra 100 people / new circles |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | --- | ---: | --- |
| low | 100 / 5 | 5,440,000 | 1,258,740 | 194,000 | 3.75 / 2.88 | 2,171,000 | 4,142,490 | 41,425 / 828,498 | 23.14% | 1,498,490 / 5 |
| base | 1,000 / 48 | 54,400,000 | 12,538,561 | 286,000 | 10.37 / 27.68 | 2,351,600 | 17,596,911 | 17,597 / 366,602 | 23.05% | 1,517,690 / 5 |
| high | 10,000 / 480 | 544,000,000 | 125,385,601 | 2,376,479 | 178.12 / 276.8 | 4,166,000 | 163,579,747 | 16,358 / 340,791 | 23.05% | 1,619,938 / 5 |

Provider estimate = successful VA collections × (Rp9,000 method + Rp4,000 processing), plus payouts × (greater of 1% or Rp2,500 + Rp4,000 processing), plus successful refunds × Rp4,000. A refund retains its original method fee. After an active, invoiced first month, take the greater of accrued fees or USD50 equivalent. No billed activity produces no minimum in this model. Apply the scenario tax assumption once. Fees may be deducted daily in aggregate and finalized on billing. Validate tax base, rail, volume tiers, minimum-eligible fees, exceptional charges and commercial terms. The source quotes prices separately from the 11% effective fee tax and Rp16,000/USD **model assumptions**. [Xendit pricing](https://www.xendit.co/en/pricing/) · [Fee rules](https://docs.xendit.co/docs/transaction-fees)

Hosting uses USD6 per planning unit as an illustrative basic Droplet price. The SQLite application can share one host across circles. The calculation’s units step up for modeled reads, writes or concurrency. They represent capacity expenditure, not a prescription to run simultaneous independent SQLite copies. Storage includes six backup-copy equivalents and a minimum billed unit. Logs and notifications step above free allowances; high scenario removes both allowances. Actual hosting location, traffic charges, storage, backups, monitoring and notification arrangements are unconfirmed. Model values for those categories are procurement allowances. [DigitalOcean basic Droplet pricing, consulted 11 December 2026](https://www.digitalocean.com/pricing/droplets)

Staff time is valued at Rp100,000/hour and steward time at Rp50,000/hour. Budget Rp24 million/year for security/compliance review, a 3% monthly probability of a Rp5 million incident and Rp700,000 per externally handled case. These are provisional reserves. Unknown licensing, identity verification, custody, insurance, tax advice, dispute-body eligibility and partner-specific charges are **unpriced additions**. The totals are illustrative subtotals pending quotes. Platform or sponsor bears operating expenses in this model. The app displays actual allocated test transaction fees separately. Any future fee payer or subsidy requires explicit agreement.

| Base-case sensitivity, same 1,000 members | Monthly IDR | Provider / gross | Staff hours | Infrastructure units |
| --- | ---: | ---: | ---: | ---: |
| Base | 17,596,911 | 23.05% | 10.37 | 1 |
| All contributions Rp10,000 | 17,596,911 | 156.73% | 10.37 | 1 |
| 4% exception rate | 18,611,494 | 23.05% | 20.51 | 1 |
| Free log and notice quotas expire | 17,698,559 | 23.05% | 10.37 | 1 |
| Peak concurrency 60 | 17,788,911 | 23.05% | 10.37 | 3 |

From 1,000 to 1,100 people the modeled infrastructure/notification subtotal grows Rp19,200. Total costs grow Rp1,517,690. Small software overhead inside a capacity band does not remove provider fees or human work.

## Measured local workload

Run `.venv/bin/python scripts/benchmark.py`. Each scale uses a fresh fixture database, a disconnected provider, groups of 25, one additional five-member workflow circle and three historical contributions per person across three periods. Seed amounts alternate Rp1, Rp50,000 and Rp1,000,000. The setup stream bulk-loads deterministic historical evidence. The measured burst uses normal service methods for shared-circle reads, private credits, new payments, worker claims, duplicate callbacks and nonwaiting write-lock probes. Eight threads issue 120 mixed operations. Reconciliation, settlement and encrypted backup/restore follow. The run checks one payout, exact balance/reservations, no lost callbacks, rejected cross-circle access and restored history. Large-scale seed identities do not authenticate individually. This is a short single-process service benchmark, not a multi-user HTTP endurance test. Authenticated UI paths are tested separately.

Machine reported macOS 13.4, arm64, eight logical CPUs, Python 3.15.2, SQLite 3.54.1, local filesystem, WAL and 15-second database busy timeout. CPU is process CPU seconds from mixed start through comparison and recovery. Memory is cumulative process high-water RSS including the in-memory fixture. Lock probes have zero wait by design and their busy observations are counted separately from request errors. Historical pages precede the timed incremental scan. [Raw measured results and operation-specific p50/p95](benchmark_results.json)

| Members / historic payments | Mixed throughput (ops/s) | Dashboard p50 / p95 ms | Payment-request p50 / p95 ms | Errors / busy probes of 20 | CPU seconds / peak MiB | DB MiB | Incremental scan seconds / pages | Calls / pending | Restore seconds |
| --- | ---: | --- | --- | --- | --- | ---: | --- | --- | ---: |
| 100 / 300 | 436.85 | 4.354 / 16.553 | 2.083 / 98.479 | 0 / 7 | 0.396 / 63.77 | 1.14 | 0.014 / 2 | 27 / 20 | 0.01 |
| 1,000 / 3,000 | 382.27 | 4.086 / 16.258 | 2.935 / 24.953 | 0 / 4 | 0.553 / 88.86 | 4.40 | 0.076 / 11 | 36 / 20 | 0.053 |
| 10,000 / 30,000 | 421.68 | 4.861 / 17.294 | 3.268 / 50.9 | 0 / 8 | 2.629 / 286.28 | 37.80 | 1.303 / 101 | 126 / 20 | 0.56 |

At 30,000 historical contributions a per-member/month sum had p95 1.151 ms in a forced table scan and 0.002 ms with the deployed member/month/circle index on identical rows. Circle dashboard totals are maintained when entries post; financial authorization recalculates from source rows. The three runs completed in 0.739 s, 1.377 s, 11.652 s. The 20 intentionally unpaid checkout requests per run remain visible; the inbox drains and no additional payout occurs.

Provisional initial target at 1,000 active people with eight local workers: dashboard p95 under 100 ms, payment request p95 under 250 ms, zero lost or extra principal movements, zero unexpected request errors and the incremental fixture comparison under two seconds. This run met those local targets. A provisional planning ceiling is Rp20 million/month at the stated base assumptions. The model falls below it before unpriced partner and compliance additions. These targets are neither approved budgets nor service guarantees.

## Work inventory and v0.4 measurement

| Work | Normal frequency / person responsible | Planning basis or observed limit |
| --- | --- | --- |
| Register a circle, invite, consent, contribute, request, ballot and inspect status | Members / circle as needed | Self-service. No platform intervention on a routine fixture payment. |
| Verify payout destination and sign grant | Two eligible stewards per payout, plus review on a changed destination | Budget includes four minutes per signature and per-circle administration. Actual identity and destination checks need measurement. |
| Post events, recover timeouts, expire notices, compare statements | Worker every five seconds, hourly overlapping and weekly full comparison | Provider test rates and settlement lag remain unknown. Once a receipt is accepted it is retained under load. |
| Investigate differences, billing allocation and controlled resumption | Platform operators per exception; two independent reviewers for resolution | Base assumes 1.5% of attempts require 25 minutes, plus fixed oversight. Monitor interventions per attempted transfer and per circle; daily fee allocations may require more than the normal allowance. |
| Hardship, member disputes, procedural appeals and external routing | Circle stewards and independent reviewers per case; platform supports exceptions | Base 0.04 disputes/circle/month, 90 steward and 40 staff minutes per case; 15% provisioned for external handling. Actual route is unassigned. |
| Backup, drill, security review and incidents | Operator hourly backups, quarterly rehearsals, annual review and incident response | Measure off-host restore, key access, freshness alerts and time to authorize resumption separately. |

The base case models 14.61 platform transaction exceptions per 974 attempts across 48 circles. Check actual minutes, missed/duplicate callbacks, true membership overlap, third-party costs and subsidy payer before changing assumptions. Escalate database design if write waiting breaches the measured latency target at representative sustained demand. Add workers only if the backlog grows with spare writer/provider capacity. Change hosting once storage, memory, time-to-reconcile or tested restore limits approach their operating ceilings. The encrypted snapshot tool currently caps plaintext at 128 MiB; the daily fee importer bounds a debit to 200 originating payments. Neither the 10,000-person scenario nor a free allowance establishes a supported live capacity.
