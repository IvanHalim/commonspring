# Commonspring v0.3 implementation status

## Starting point and stages

The local v0.2 tree passed 89 backend tests and 11 Chromium browser scenarios before v0.3 edits. Its six-account synthetic demo held Rp4,400,000, including Rp950,000 reserved and Rp1,000,000 protected. All runs use separate temporary databases. The v0.2 source archive remains available.

| Stage | Acceptance items from the release brief | Evidence to collect |
| --- | --- | --- |
| Preserve v1/v2 history and isolate environments | 1–2 | Populated upgrades, source labels, rejected mode changes |
| Implement provider commands, callbacks and reconciliation | 3–8, 14 | Authenticated transport construction, fixture failures, duplicates, balance differences, restore |
| Protect privileged accounts, govern changes and record participation | 9–13 | Authentication and role transitions, frozen ballots, UTC periods and confidential case access |
| Exercise the application and package it | 15–16 | Browser workflows and installation from the extracted source archive |
| Measure demand, costs and manual work | 17–19 | Local mixed-load measurements and reproducible monthly estimates |
| Assess readiness | All | Source-backed custody record, ASVS self-assessment, external evidence register |

Xendit development-key, business-account and callback credentials were absent during baseline inspection. Only documented API calls with explicit test-mode credentials are permitted. Actual sandbox checks and external agreements have separate evidence requirements.


## Implemented and exercised

All five local stages are implemented. Schema 3, test-provider adapters and immutable environment isolation run against disposable files. Historical simulation sources remain readable. Executed evidence by acceptance item appears in the verification report. Browser, workload, security and custody evidence are distinct deliverables.

- The financial core, recovery, governance and account tests pass in the local suite. The actual provider sandbox awaits secure credentials and callback access.
- The three workload scenarios, indexed-query comparison, protected restore drill and configurable monthly estimates are complete. The base model is Rp17,596,911 per month before unpriced external items.
- The assessment enumerates all 345 ASVS 5.0.0 rows. No independent assessor or live custodian is appointed.
- The release is packaged from an explicit manifest with its locked offline installer wheels for CPython 3.15 on Apple Silicon. Final extraction and startup evidence is in [the verification report](VERIFICATION.md). Remaining external tasks and prospective responsible roles are listed in [readiness](docs/READINESS.md).
