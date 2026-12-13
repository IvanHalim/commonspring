# Local performance evidence · 14 December 2026

Run both scripts from the project root with the same interpreter. Each uses temporary SQLite WAL files, eight threads, 120 mixed operations per size, three historical payments per synthetic person and a disconnected provider. The machine reported Apple arm64 macOS 13.4, eight logical CPUs, CPython 3.15.2 and SQLite 3.54.1. All measurements below are local service calls. Times exclude browser and internet latency.

## Like-for-like comparison

`.venv/bin/python scripts/benchmark.py` repeats the original shared workflow. [Older baseline](benchmark_results.json) · [Schema 4 run](legacy_benchmark_v4.json)

| Seeded people | Original dashboard p95 ms | Current dashboard p95 ms | Original payment request p95 ms | Current payment request p95 ms | Current operations/s | Current restore s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 16.553 | 23.129 | 98.479 | 21.241 | 1,615.76 | 0.013 |
| 1,000 | 16.258 | 24.045 | 24.953 | 19.181 | 1,181.21 | 0.061 |
| 10,000 | 17.294 | 23.394 | 50.900 | 21.806 | 944.51 | 0.601 |

All three runs completed without unexpected errors. The deliberately nonwaiting writer probes still encounter contention. At 1,000 people the dashboard p95 increased by 7.787 ms. The payment-request p95 fell by 5.772 ms. Thread scheduling and changes to the database transaction layer affect this comparison. The short samples cannot isolate a single cause.

## Period workloads

`.venv/bin/python scripts/benchmark_terms.py` adds a completed year and a hybrid agreement with two commitments to the same five-person workflow circle at each size. It confirms two deposits through the fixture, verifies a need and records a 3–1 ballot. The burst mixes dashboard, agreement, support and balance views with 20 pledge replacements and 20 exercise calls by one eligible no voter. Afterward the independent stewards authorize one payout. The script asserts a single exercise and gift, retained shared cash, correct personal availability, a separate founding fund, two receipts and one transfer. [Raw service timing and memory](term_benchmark.json)

| People | Pledge p95 ms | Exercise and retry p95 ms | Agreement p95 ms | Support p95 ms | Money p95 ms | Mixed operations/s | CPU s | Peak MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 122.727 | 90.928 | 5.592 | 3.725 | 25.333 | 753.92 | 0.292 | 65.56 |
| 1,000 | 68.145 | 67.918 | 4.307 | 3.570 | 23.997 | 810.22 | 0.276 | 69.62 |
| 10,000 | 47.989 | 94.688 | 3.512 | 3.958 | 26.287 | 693.73 | 0.271 | 98.25 |

The service checks indexed due work before taking a write lock for a read view. During overlapping calls, a database instance can retain up to eight idle connections for exclusive reuse. It closes them at the end of the burst. Only SQLite controls write ordering across connections and processes. Pre-change exploratory bursts showed queueing on ordinary views and repeated schema parsing. The retained JSON reflects the measured version using bounded reuse.

Each operation class has just 20 samples per size. The p95 uses the lower order statistic. CPU covers the mixed burst. Peak RSS includes setup and the in-memory provider and is the cumulative process high water mark. Database growth includes ordinary page allocation and indexes. These runs vary historical population while leaving one small active workflow. They establish neither production capacity, latency guarantees nor staffing estimates. SQLite remains a single writer. Use the separate [cost model](COST_AND_SCALING.md) to vary assumed workload and human time.
