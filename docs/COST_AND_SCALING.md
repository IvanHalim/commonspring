# Estimated monthly operating cost

Run `.venv/bin/python scripts/cost_model.py` with [the editable inputs](cost_inputs.json). All IDR values below are hypothetical planning assumptions. No partner has quoted these prices or approved the modeled flow. The output is a resource budget and creates no charge in the application.

| Active people | Collections | Payouts | Source checks | Provider IDR | Platform hours | Steward hours | Independent review hours | Total IDR |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 8 | 2 | 20 | 888,000 | 3.24 | 1.05 | 0.09 | 5,129,420 |
| 100 | 80 | 10 | 212 | 1,416,804 | 4.93 | 5.26 | 0.43 | 6,109,449 |
| 1,000 | 800 | 96 | 2,031 | 14,099,442 | 21.71 | 50.48 | 4.14 | 23,864,762 |
| 10,000 | 8,000 | 960 | 20,304 | 140,993,088 | 291.52 | 504.80 | 41.40 | 213,100,257 |

The ten-person scenario assumes one shared circle. Larger examples assume 1.2 seats per person, 25 seats per circle, 25% personal, 35% hybrid and the remaining 40% shared. Source estimates include equal assessments in collective agreements and self-funding plus three donors in personal and hybrid agreements. Half as many additional applications as paid cases still require verification, notices, deadlines and records. Each renewing seat has at most one allowance per collective term. The model assumes 20% exercise their allowance over twelve months.

## What changes the estimate

- Each active agreement account costs an assumed Rp1,000 per month. Each collection costs Rp9,000. Each successful payout costs the greater of 1% or Rp2,500. Each source authorization costs Rp200. Collections, parent payments and refunds each incur Rp4,000 processing. The hypothetical minimum is USD50 per month after the first month at Rp16,000 per USD. Apply 11% illustrative tax with decimal ceiling to whole rupiah. Signed terms and actual tax evidence are required.
- The disconnected fixture secures individual sources before one external parent. There is no verified rail for an internal sweep or a set of independent external transfers. No free movement or price comparison is assumed. Replace these estimates when the partner supplies the billed unit, minimums, retained fees, returns and failure charges. The sponsor must fund real exposure separately.
- The model budgets another Rp1,500,000 for independent custody per month. Replace this placeholder with the actual custody, safeguarding, exit and insolvency arrangement. Two payment approvals, independent disputes, appeals, urgent reviews and oversight add time even if a volunteer receives no salary. Source exceptions add an estimated 1% of source checks to the transport exceptions. The pilot estimate includes 0.36 exception cases per month.
- Estimate Rp100,000 per platform hour and Rp50,000 per steward or independent reviewer hour. Include 25 minutes per exception, four minutes per signature, Rp24 million annual assessment provision, a 3% monthly chance of an illustrative Rp5 million incident, and paid external dispute handling. These are budgeting examples. Actual staffing and incident frequencies are unknown.
- The server allowance uses USD6 per host unit. Capacity units are cost thresholds. Separate SQLite primaries cannot arbitrate a common balance. One database writer serializes reservations. Check service tails and queue age before increasing load. See [measured runs](PERFORMANCE.md).
- Allow Rp20 per notice above the monthly quota and separately budget callbacks, audit logs, monitoring, off-host storage and six backup copies. The 24-month retained-data estimates are 13.06, 135.35, 1,315.38 and 13,152.24 MiB respectively. Even the 100-person estimate exceeds the 128 MiB protected image limit. Disable expansion before approaching that boundary.
- Checkpoint storage is a sensitivity input. A planning day at one compressed MiB per modeled write costs 1, 1, 2 and 13 GiB rounded up respectively. A day is an estimate for the storage calculation only. Keep every file from the oldest required recovery point. Increase the estimate for actual retention, image size, periodic worker writes, off-site replication and independent receipts. The full-image design scales with database size times write count. It is suitable for a small rehearsal only.

Use a separate input file and `--inputs` to vary rates and volumes. The operating total per ten-member seat is roughly Rp512,942 per month, driven by fixed oversight, custody and the illustrative minimum. This scenario requires subsidy even before obtaining binding quotes.
