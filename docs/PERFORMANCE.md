# Local performance evidence for v0.5

Historical data only. Policy 6 adds checks across participants, due months, live reviews and payment authorities. Some views take a writer lock to enforce deadlines. No v0.6 throughput or latency conclusion follows from these older measurements. Benchmark the intended term lengths and catch-up backlog separately before any capacity decision.

Measured on 17 December 2026 with CPython 3.15.2 and SQLite 3.54.1 on Apple arm64 macOS 13.4 with eight logical CPUs. Run from the project root in a development shell with no deployment environment settings.

```sh
.venv/bin/python scripts/benchmark_terms.py
.venv/bin/python scripts/benchmark.py
```

Both scripts create temporary databases and measure direct Python service calls. Each mixed burst runs 120 operations across eight threads. Each class has 20 samples. The reported p95 is the lower order statistic. Internet, HTTPS, browser rendering, real custody, identity checks, independent audits and human approval time are outside these numbers.

## Ten-person agreement

[Raw agreement timings, memory and invariant checks](term_benchmark.json) cover the selected shared pilot in simulation with a single circle and finite exposure limits. A third steward is appointed by ballot. All ten members accept a fixed 30-day term. With each member committing Rp100,000, a verified Rp200,000 grant reserves Rp20,000 per member. Four of nine voters say yes, one says no and four do not vote. One of those four requests an exemption. Another member tops up Rp20,000 in free funds and uses it to cover the gap.

The burst alternates agreement, request, money and dashboard views with 20 pledge replacements and 20 retries of the same reserved exemption. Setup and settlement are separate. After the seven-day vote and two-day opt-out window the applicant finalizes, two stewards approve and one payment completes. At expiry the exempt owner gets Rp100,000 back and each of the other nine gets Rp80,000. The additional gift was a separate debit. The script checks those amounts and exactly one paid order, one gift and one spent allowance.

| Population and mode | Pledge p95 ms | Opt-out retry p95 ms | Agreement p95 ms | Requests p95 ms | Funds p95 ms | Mixed ops/s | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 · simulation | 101.896 | 103.952 | 4.202 | 5.089 | 30.267 | 636.22 | 68.91 |
| 10 · simulation with checkpoints | 228.318 | 222.303 | 3.553 | 4.239 | 31.230 | 415.69 | 88.41 |
| 100 · fixture | 100.037 | 100.162 | 3.444 | 5.499 | 32.507 | 589.80 | 89.31 |
| 1,000 · fixture | 50.126 | 107.097 | 3.072 | 6.015 | 34.735 | 501.37 | 92.41 |
| 10,000 · fixture | 32.576 | 168.532 | 3.604 | 4.510 | 30.408 | 595.05 | 118.25 |

In the larger runs the active agreement remains ten members. Each person in the wider synthetic population has three additional historical payments spread among circles of 25. Those runs use the standard exposure preset and a disconnected provider fixture. They check eleven collections, ten payment sources, one payout and matched statements before and after payment. Each payment includes finalization, both signatures, fixture settlement and the worker. The separate full account comparisons are outside that payment timer.

| Population and mode | Verify and reserve ms | Finalize through settlement ms | Expire and release ms |
| --- | ---: | ---: | ---: |
| 10 · simulation | 4.947 | 12.417 | 4.148 |
| 10 · simulation with checkpoints | 9.675 | 26.386 | 8.549 |
| 100 · fixture | 4.918 | 92.566 | 3.798 |
| 1,000 · fixture | 5.000 | 114.882 | 3.886 |
| 10,000 · fixture | 5.664 | 328.277 | 4.432 |

These last three timers each have a single observation per row. The fixture reads its synthetic statement history to check source balances. Its timings cannot predict a partner API's response time.

## Single writer and recovery storage

With synchronous encrypted checkpoints in a separate local directory the pilot wrote 63 image and acknowledgement pairs from cohort setup through closure, totaling 6,218,264 bytes for a database ending at 1,576,960 bytes. That is about 99 kB per changed transaction for this short, compressible synthetic history. A full image is persisted on each changed write. Growth depends on data size and compression, and remote replication would add latency. Do not extrapolate this average as a cost per user. At this scale mixed throughput fell from 636 to 416 operations per second and the p95 pledge replacement time more than doubled. Frequent housekeeping writes also cost storage. The checkpoint directory here shares the host's failure domain. Real off-host retention, independent administration, disk exhaustion alerts, pruning boundaries and restoration time need deployed evidence.

Only the ten-member simulation has a checkpointed sample. The 10,000-person agreement fixture ended at 43,814,912 database bytes with synchronous checkpointing off. It does not establish that high-frequency image creation is practical at that size. Monitor page count times page size against the 128 MiB protected image limit before taking on funds. Stop admissions and expand or migrate the tested recovery mechanism well before that bound. SQLite serializes spending authority, regardless of the number of threads. Prefer a single supervised worker and monitor writer wait, queue age and reconciliation lag before adding concurrency. The process memory number is a cumulative peak including fixture setup. Thread scheduling can change the relative results on a repeat run.

## Founding fund regression

The original workload is retained for the founding fund. Compare [schema 3](benchmark_results.json), [schema 4](legacy_benchmark_v4.json) and [schema 5](legacy_benchmark_v5.json). All sizes completed with zero unexpected errors in the latest run. The deliberate zero-wait lock probes encountered 2, 3 and 2 conflicts respectively out of 20 probes at each size. Each run verified the single recorded payout, remaining cash, released reservation, inbox, cross-circle access and restored movement history.

| People | v4 dashboard p95 ms | v5 dashboard p95 ms | v4 payment request p95 ms | v5 payment request p95 ms | v5 mixed ops/s | Encrypted backup s | Quarantined restore s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 23.129 | 28.508 | 21.241 | 24.661 | 855.55 | 0.017 | 0.017 |
| 1,000 | 24.045 | 30.731 | 19.181 | 5.369 | 838.17 | 0.052 | 0.066 |
| 10,000 | 23.394 | 29.346 | 21.806 | 26.245 | 1,131.59 | 0.426 | 0.607 |

At 1,000 people the observed dashboard p95 rose 6.686 ms. The short samples cannot isolate a cause. The 10,000-person restore used a 41,103,360-byte source and ended in quarantine. Reconstructing later history, reconciling evidence and obtaining independent reviews require additional work. See the [migration guide](MIGRATIONS.md) and [operating costs](COST_AND_SCALING.md).
