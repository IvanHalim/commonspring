# ASVS 5.0.0 requirement matrix

Developer self-assessment, updated 17 December 2026. The catalogue contains 345 identifiers, including 70 Level 1, 183 Level 2 and 92 Level 3 rows. All levels are inventoried so stronger financial and privileged requirements stay visible. The level column describes OWASP’s requirement. No overall verification level is claimed. Requirement identifiers and section labels are attributed to the OWASP ASVS project, CC BY-SA 4.0. Read each normative requirement in the pinned catalogue. [Published release](https://github.com/OWASP/ASVS/releases/tag/v5.0.0_release) · [Original English catalogue](https://github.com/OWASP/ASVS/releases/download/v5.0.0_release/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv)

“Local evidence” records the specifically observed implementation or test result. “Partial” means the listed evidence is relevant but the complete requirement has not been established. “Open” identifies a known missing control or external proof. Owners are proposed role functions. Named owners are unassigned. Test names refer to the supplied tests and verification report. [Verification](../VERIFICATION.md) · [Independent brief](ASSESSOR_BRIEF.md)

Catalogue SHA-256 `6124dba176dc563f66363a11ae0c47f9b86b8a4a84c66a793670bd196ed86cd5`.

## v0.5 assessment additions

These supplements identify changed control surfaces for the existing requirement inventory. Evidence applies only to synthetic developer tests. Unchanged rows retain their earlier scope. Every area below needs independent verification.

| Requirement family | Added checks and evidence | Still open |
| --- | --- | --- |
| 2.2–2.4, business rules | `test_collective`, `test_money`, `test_finance_v5` and `test_recovery_v5` cover fixed assessments, allowance exclusivity, source reservations, independent signatures, sponsor coverage, late or missing results and lost-primary recovery. | Partner-enforced authority, external statement formats, staff independence and capacity limits under real load. |
| 6.4, 7.2–7.4, factor and session handling | `test_operations_v5` exercises dual identity approvals, single-use fragments, revoked sessions and stale enrollment at login. | Evidence for real identity checks, secure fragment handover, monitoring, phishing resistance and lost-password handling. |
| 8.2–8.4, authorization | `test_cases`, `test_release_api` and `test_operations_v5` exercise private evidence and case projections, scoped exports, permission checks, operator isolation and separate resumption. | Cross-user review of every API and export with current and former members, signers and substitute roles. |
| 11.2–11.4, 14.2, storage and privacy | `test_operations_v5` and `test_recovery_v5` exercise protected case text, key rings, snapshot rotation, receipt verification and tampered history refusal. | Legacy plaintext, full-disk controls, independent key custody, retention, deletion, external witnessing and disaster testing. |
| 12, 13, 16, deployment and monitoring | `test_operations_v5.HTTPSRehearsal` checks private host, origin, secure cookies, role configuration and closed registration. Worker age and emergency controls have separate checks. | Actual TLS, process isolation, alert delivery, log retention, supervision, independent dependencies review and failover. |

## V1 · Encoding and Sanitization

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-1.1.1 | 2 | Applicable · Encoding and Sanitization Architecture | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.1.2 | 2 | Applicable · Encoding and Sanitization Architecture | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.2.1 | 1 | Applicable · Injection Prevention | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.2.2 | 1 | Applicable · Injection Prevention | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.2.3 | 1 | Applicable · Injection Prevention | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.2.4 | 1 | Applicable · Injection Prevention | Bound placeholders in circle, case and money queries. No client-selected SQL identifier. test_api, test_release_api, browser_smoke | Local evidence | Developer | Independent confirmation and deployment review. |
| v5.0.0-1.2.5 | 1 | Applicable · Injection Prevention | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.2.6 | 2 | No LDAP. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.2.7 | 2 | No XPath. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.2.8 | 2 | No TeX processor. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.2.9 | 2 | Applicable · Injection Prevention | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.2.10 | 3 | Applicable · Injection Prevention | CSV escapes formula-like user strings and masks other members. test_api, test_release_api, browser_smoke | Local evidence | Developer | Independent confirmation and deployment review. |
| v5.0.0-1.3.1 | 1 | No rich HTML editor. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.3.2 | 1 | Applicable · Sanitization | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.3.3 | 2 | Applicable · Sanitization | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.3.4 | 2 | No user SVG upload. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.3.5 | 2 | No user templates. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.3.6 | 2 | Applicable · Sanitization | Provider does not accept caller-selected host or redirect targets. test_api, test_release_api, browser_smoke | Local evidence | Developer | Independent confirmation and deployment review. |
| v5.0.0-1.3.7 | 2 | Applicable · Sanitization | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.3.8 | 2 | No JNDI. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.3.9 | 2 | No memcache. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.3.10 | 2 | Applicable · Sanitization | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.3.11 | 2 | No SMTP sending. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.3.12 | 3 | Applicable · Sanitization | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.4.1 | 2 | Applicable · Memory, String, and Unmanaged Code | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.4.2 | 2 | Applicable · Memory, String, and Unmanaged Code | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.4.3 | 2 | Applicable · Memory, String, and Unmanaged Code | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.5.1 | 1 | No XML input parser. | Source and route inventory | Outside scope | Developer | Reassess if this facility is introduced. |
| v5.0.0-1.5.2 | 2 | Applicable · Safe Deserialization | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |
| v5.0.0-1.5.3 | 3 | Applicable · Safe Deserialization | Typed JSON, bound SQL, escaped HTML and CSV. test_api, test_release_api, browser_smoke | Partial | Developer | Trace all input-to-output contexts including imports. |

## V2 · Validation and Business Logic

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-2.1.1 | 1 | Applicable · Validation and Business Logic Documentation | Payments/authority and SQLite transactions. test_payments_v3, test_operations_v3, test_fund | Partial | Financial engineering | Inspect each transition and real provider evidence. |
| v5.0.0-2.1.2 | 2 | Applicable · Validation and Business Logic Documentation | Payments/authority and SQLite transactions. test_payments_v3, test_operations_v3, test_fund | Partial | Financial engineering | Inspect each transition and real provider evidence. |
| v5.0.0-2.1.3 | 2 | Applicable · Validation and Business Logic Documentation | Payments/authority and SQLite transactions. test_payments_v3, test_operations_v3, test_fund | Partial | Financial engineering | Inspect each transition and real provider evidence. |
| v5.0.0-2.2.1 | 1 | Applicable · Input Validation | Payments/authority and SQLite transactions. test_payments_v3, test_operations_v3, test_fund | Partial | Financial engineering | Inspect each transition and real provider evidence. |
| v5.0.0-2.2.2 | 1 | Applicable · Input Validation | HTTP model validation and service-layer rechecks. test_payments_v3, test_operations_v3, test_fund | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-2.2.3 | 2 | Applicable · Input Validation | Account, gross, currency, destination and principal-link checks. test_payments_v3, test_operations_v3, test_fund | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-2.3.1 | 1 | Applicable · Business Logic Security | Request, roster, signers, state and settlement order enforced. test_payments_v3, test_operations_v3, test_fund | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-2.3.2 | 2 | Applicable · Business Logic Security | Payments/authority and SQLite transactions. test_payments_v3, test_operations_v3, test_fund | Partial | Financial engineering | Inspect each transition and real provider evidence. |
| v5.0.0-2.3.3 | 2 | Applicable · Business Logic Security | Atomic writes plus durable external command boundary. test_payments_v3, test_operations_v3, test_fund | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-2.3.4 | 2 | Applicable · Business Logic Security | Concurrent payout workers exercise serialized claims and held reservations. test_payments_v3, test_operations_v3, test_fund | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-2.3.5 | 3 | Applicable · Business Logic Security | Two independent app signers for payout and correction. test_payments_v3, test_operations_v3, test_fund | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-2.4.1 | 2 | Applicable · Anti-automation | Payments/authority and SQLite transactions. test_payments_v3, test_operations_v3, test_fund | Partial | Financial engineering | Inspect each transition and real provider evidence. |
| v5.0.0-2.4.2 | 3 | Applicable · Anti-automation | Payments/authority and SQLite transactions. test_payments_v3, test_operations_v3, test_fund | Partial | Financial engineering | Inspect each transition and real provider evidence. |

## V3 · Web Frontend Security

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-3.1.1 | 3 | Applicable · Web Frontend Security Documentation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.2.1 | 1 | Applicable · Unintended Content Interpretation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.2.2 | 1 | Applicable · Unintended Content Interpretation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.2.3 | 3 | Applicable · Unintended Content Interpretation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.3.1 | 1 | Applicable · Cookie Setup | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Open | Web engineering | Loopback defaults to HTTP. Secure cookie requires explicit HTTPS configuration. |
| v5.0.0-3.3.2 | 2 | Applicable · Cookie Setup | Strict SameSite session set at login. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.3.3 | 2 | Applicable · Cookie Setup | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Open | Web engineering | Cookie has no __Host- prefix. |
| v5.0.0-3.3.4 | 2 | Applicable · Cookie Setup | Session uses HttpOnly. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.3.5 | 3 | Applicable · Cookie Setup | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.4.1 | 1 | Applicable · Browser Security Mechanism Headers | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Open | Web engineering | No authorized HTTPS deployment or HSTS policy. |
| v5.0.0-3.4.2 | 1 | Applicable · Browser Security Mechanism Headers | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.4.3 | 2 | Applicable · Browser Security Mechanism Headers | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.4.4 | 2 | Applicable · Browser Security Mechanism Headers | nosniff response middleware. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.4.5 | 2 | Applicable · Browser Security Mechanism Headers | No-referrer response middleware. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.4.6 | 2 | Applicable · Browser Security Mechanism Headers | CSP frame-ancestors none and X-Frame-Options DENY. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.4.7 | 3 | Applicable · Browser Security Mechanism Headers | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Open | Web engineering | No CSP reporting collector. |
| v5.0.0-3.4.8 | 3 | Applicable · Browser Security Mechanism Headers | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.5.1 | 1 | Applicable · Browser Origin Separation | Session-bound CSRF and same-origin change checks. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.5.2 | 1 | CSRF uses explicit session-bound token. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-3.5.3 | 1 | Applicable · Browser Origin Separation | Financial state changes use POST, protected reads are scoped. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.5.4 | 2 | Applicable · Browser Origin Separation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.5.5 | 2 | No postMessage protocol. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-3.5.6 | 3 | Applicable · Browser Origin Separation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.5.7 | 3 | Applicable · Browser Origin Separation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.5.8 | 3 | Applicable · Browser Origin Separation | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.6.1 | 3 | Applicable · External Resource Integrity | Bundled first-party CSS and JavaScript with self-only CSP. test_api, browser_smoke, browser_finance | Local evidence | Web engineering | Independent confirmation and deployment review. |
| v5.0.0-3.7.1 | 2 | Applicable · Other Browser Security Considerations | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.7.2 | 2 | Applicable · Other Browser Security Considerations | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.7.3 | 3 | Applicable · Other Browser Security Considerations | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |
| v5.0.0-3.7.4 | 3 | Applicable · Other Browser Security Considerations | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Open | Web engineering | No production domain or preload registration. |
| v5.0.0-3.7.5 | 3 | Applicable · Other Browser Security Considerations | Same-origin UI and response middleware. test_api, browser_smoke, browser_finance | Partial | Web engineering | Repeat on an authorized HTTPS deployment and additional browsers. |

## V4 · API and Web Service

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-4.1.1 | 1 | Applicable · Generic Web Service Security | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.1.2 | 2 | Applicable · Generic Web Service Security | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.1.3 | 2 | Applicable · Generic Web Service Security | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.1.4 | 3 | Applicable · Generic Web Service Security | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.1.5 | 3 | Applicable · Generic Web Service Security | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Open | Web engineering | Provider callback uses shared-token verification and authenticated read-back; no provider per-message signature. |
| v5.0.0-4.2.1 | 2 | Applicable · HTTP Message Structure Validation | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.2.2 | 3 | Applicable · HTTP Message Structure Validation | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.2.3 | 3 | Applicable · HTTP Message Structure Validation | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.2.4 | 3 | Applicable · HTTP Message Structure Validation | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.2.5 | 3 | Applicable · HTTP Message Structure Validation | FastAPI routing, host allowlist and JSON/body checks. test_api, test_release_api | Partial | Web engineering | Verify framing across the actual HTTP termination chain. |
| v5.0.0-4.3.1 | 2 | No GraphQL API. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-4.3.2 | 2 | No GraphQL API. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-4.4.1 | 1 | No WebSocket endpoint. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-4.4.2 | 2 | No WebSocket endpoint. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-4.4.3 | 2 | No WebSocket endpoint. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-4.4.4 | 2 | No WebSocket endpoint. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |

## V5 · File Handling

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-5.1.1 | 2 | No member file-upload facility. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.2.1 | 1 | No HTTP file or archive uploads. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.2.2 | 1 | No HTTP file or archive uploads. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.2.3 | 2 | No HTTP file or archive uploads. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.2.4 | 3 | No HTTP file or archive uploads. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.2.5 | 3 | No HTTP file or archive uploads. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.2.6 | 3 | No HTTP file or archive uploads. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.3.1 | 1 | No storage or download of member-uploaded files. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.3.2 | 1 | No storage or download of member-uploaded files. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.3.3 | 3 | No storage or download of member-uploaded files. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |
| v5.0.0-5.4.1 | 2 | Applicable · File Download | Scoped generated exports and exclusive local backup targets. test_release_api, test_payments_v3 | Partial | Web engineering | Inspect artifact naming, MIME and access controls for every export. |
| v5.0.0-5.4.2 | 2 | Applicable · File Download | Scoped generated exports and exclusive local backup targets. test_release_api, test_payments_v3 | Partial | Web engineering | Inspect artifact naming, MIME and access controls for every export. |
| v5.0.0-5.4.3 | 2 | No files from external uploaders are served. | Source and route inventory | Outside scope | Web engineering | Reassess if this facility is introduced. |

## V6 · Authentication

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-6.1.1 | 1 | Applicable · Authentication Documentation | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.1.2 | 2 | Applicable · Authentication Documentation | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.1.3 | 2 | Applicable · Authentication Documentation | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.2.1 | 1 | Applicable · Password Security | Registration and replacement require at least 12 characters. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.2.2 | 1 | Applicable · Password Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.2.3 | 1 | Applicable · Password Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.2.4 | 1 | Applicable · Password Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Open | Account security | No local common-password blocklist. |
| v5.0.0-6.2.5 | 1 | Applicable · Password Security | No character-class composition rules. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.2.6 | 1 | Applicable · Password Security | Password fields masked, including step-up. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.2.7 | 1 | Applicable · Password Security | Password-manager autocomplete supported and paste enabled. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.2.8 | 1 | Applicable · Password Security | Password models preserve whitespace and verify raw input. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.2.9 | 2 | Applicable · Password Security | Up to 128 characters accepted. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.2.10 | 2 | Applicable · Password Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.2.11 | 2 | Applicable · Password Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Open | Account security | No context-specific password denylist. |
| v5.0.0-6.2.12 | 2 | Applicable · Password Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Open | Account security | No breached-password corpus check. |
| v5.0.0-6.3.1 | 1 | Applicable · General Authentication Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.3.2 | 1 | Applicable · General Authentication Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.3.3 | 2 | Applicable · General Authentication Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.3.4 | 2 | Applicable · General Authentication Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.3.5 | 3 | Applicable · General Authentication Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Open | Account security | No external suspicious-login alert channel. |
| v5.0.0-6.3.6 | 3 | Applicable · General Authentication Security | Email serves as a login identifier only. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.3.7 | 3 | Applicable · General Authentication Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.3.8 | 3 | Applicable · General Authentication Security | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.4.1 | 1 | Applicable · Authentication Factor Lifecycle and Recovery | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.4.2 | 1 | Applicable · Authentication Factor Lifecycle and Recovery | No password hints or knowledge questions. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.4.3 | 2 | Applicable · Authentication Factor Lifecycle and Recovery | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Open | Account security | Lost passwords have no verified reset route. |
| v5.0.0-6.4.4 | 2 | Applicable · Authentication Factor Lifecycle and Recovery | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.4.5 | 3 | Applicable · Authentication Factor Lifecycle and Recovery | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.4.6 | 3 | Applicable · Authentication Factor Lifecycle and Recovery | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Open | Account security | Operators cannot issue password resets. |
| v5.0.0-6.5.1 | 2 | Applicable · General Multi-factor authentication requirements | Serialized TOTP replay counter; recovery consumes one-use codes. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.5.2 | 2 | Applicable · General Multi-factor authentication requirements | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.5.3 | 2 | Applicable · General Multi-factor authentication requirements | OS-generated factor seed and random recovery codes. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.5.4 | 2 | Applicable · General Multi-factor authentication requirements | Recovery codes contain 128 bits of random input. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.5.5 | 2 | Applicable · General Multi-factor authentication requirements | Thirty-second TOTP step, narrow clock window, replay detection. test_account_governance_v3, browser_smoke | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-6.5.6 | 3 | Applicable · General Multi-factor authentication requirements | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.5.7 | 3 | No biometric authenticator. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.5.8 | 3 | Applicable · General Multi-factor authentication requirements | PBKDF2, encrypted TOTP, recovery codes, account challenges. test_account_governance_v3, browser_smoke | Partial | Account security | Review enrollment, credential changes and recovery with independent assessors. |
| v5.0.0-6.6.1 | 2 | No out-of-band SMS, email or push challenges. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.6.2 | 2 | No out-of-band SMS, email or push challenges. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.6.3 | 2 | No out-of-band SMS, email or push challenges. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.6.4 | 3 | No out-of-band SMS, email or push challenges. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.7.1 | 3 | No public-key challenge authenticator. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.7.2 | 3 | No public-key challenge authenticator. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.8.1 | 2 | No external identity provider. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.8.2 | 2 | No external identity provider. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.8.3 | 2 | No external identity provider. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-6.8.4 | 2 | No external identity provider. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |

## V7 · Session Management

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-7.1.1 | 2 | Applicable · Session Management Documentation | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.1.2 | 2 | Applicable · Session Management Documentation | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.1.3 | 2 | Applicable · Session Management Documentation | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.2.1 | 1 | Applicable · Fundamental Session Management Security | Session identity validated by server-side database lookup. test_api, test_account_governance_v3 | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-7.2.2 | 1 | Applicable · Fundamental Session Management Security | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.2.3 | 1 | Applicable · Fundamental Session Management Security | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.2.4 | 1 | Applicable · Fundamental Session Management Security | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.3.1 | 2 | Applicable · Session Timeout | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Open | Account security | Absolute 12-hour expiry; no separate inactivity timeout. |
| v5.0.0-7.3.2 | 2 | Applicable · Session Timeout | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.4.1 | 1 | Applicable · Session Termination | Sign-out/revocation invalidates tokens in persistent storage. test_api, test_account_governance_v3 | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-7.4.2 | 1 | Applicable · Session Termination | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.4.3 | 2 | Applicable · Session Termination | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.4.4 | 2 | Applicable · Session Termination | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.4.5 | 2 | Applicable · Session Termination | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Open | Account security | No operator session termination console for every user. |
| v5.0.0-7.5.1 | 2 | Applicable · Defenses Against Session Abuse | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.5.2 | 2 | Applicable · Defenses Against Session Abuse | Opaque session, CSRF, expiry and five-minute proof. test_api, test_account_governance_v3 | Partial | Account security | Evaluate parallel session transitions and deployed cookie behavior. |
| v5.0.0-7.5.3 | 3 | Applicable · Defenses Against Session Abuse | Five-minute MFA step-up for payout, destination and operations. test_api, test_account_governance_v3 | Local evidence | Account security | Independent confirmation and deployment review. |
| v5.0.0-7.6.1 | 2 | No federated authentication. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |
| v5.0.0-7.6.2 | 2 | No federated authentication. | Source and route inventory | Outside scope | Account security | Reassess if this facility is introduced. |

## V8 · Authorization

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-8.1.1 | 1 | Applicable · Authorization Documentation | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |
| v5.0.0-8.1.2 | 2 | Applicable · Authorization Documentation | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |
| v5.0.0-8.1.3 | 3 | Applicable · Authorization Documentation | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |
| v5.0.0-8.1.4 | 3 | Applicable · Authorization Documentation | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |
| v5.0.0-8.2.1 | 1 | Applicable · General Authorization Design | Distinct role checks for display, signing, enactment and operations. test_authority, test_cases, test_payments_v3, browser_finance | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-8.2.2 | 1 | Applicable · General Authorization Design | Circle ownership and participating-case checks enforced. test_authority, test_cases, test_payments_v3, browser_finance | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-8.2.3 | 2 | Applicable · General Authorization Design | Private allegations, named votes and destination fields use role-specific views. test_authority, test_cases, test_payments_v3, browser_finance | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-8.2.4 | 3 | Applicable · General Authorization Design | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |
| v5.0.0-8.3.1 | 1 | Applicable · Operation Level Authorization | Financial and case rules enforced server-side. test_authority, test_cases, test_payments_v3, browser_finance | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-8.3.2 | 3 | Applicable · Operation Level Authorization | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |
| v5.0.0-8.3.3 | 3 | Applicable · Operation Level Authorization | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |
| v5.0.0-8.4.1 | 2 | Applicable · Other Authorization Considerations | Scoped transactions and separate immutable financial databases. test_authority, test_cases, test_payments_v3, browser_finance | Local evidence | Financial engineering | Independent confirmation and deployment review. |
| v5.0.0-8.4.2 | 3 | Applicable · Other Authorization Considerations | Membership, scoped reviewers, operator allowlist and dual approval. test_authority, test_cases, test_payments_v3, browser_finance | Partial | Financial engineering | Verify field-level controls and external access administration. |

## V9 · Self-contained Tokens

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-9.1.1 | 1 | Local session identifiers are opaque. No self-contained identity tokens. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-9.1.2 | 1 | Local session identifiers are opaque. No self-contained identity tokens. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-9.1.3 | 1 | Local session identifiers are opaque. No self-contained identity tokens. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-9.2.1 | 1 | Local session identifiers are opaque. No self-contained identity tokens. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-9.2.2 | 2 | Local session identifiers are opaque. No self-contained identity tokens. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-9.2.3 | 2 | Local session identifiers are opaque. No self-contained identity tokens. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-9.2.4 | 2 | Local session identifiers are opaque. No self-contained identity tokens. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |

## V10 · OAuth and OIDC

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-10.1.1 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.1.2 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.2.1 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.2.2 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.2.3 | 3 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.3.1 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.3.2 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.3.3 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.3.4 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.3.5 | 3 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.1 | 1 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.2 | 1 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.3 | 1 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.4 | 1 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.5 | 1 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.6 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.7 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.8 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.9 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.10 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.11 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.12 | 3 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.13 | 3 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.14 | 3 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.15 | 3 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.4.16 | 3 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.5.1 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.5.2 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.5.3 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.5.4 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.5.5 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.6.1 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.6.2 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.7.1 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.7.2 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-10.7.3 | 2 | No OAuth/OIDC clients, servers or token grants. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |

## V11 · Cryptography

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-11.1.1 | 2 | Applicable · Cryptographic Inventory and Documentation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.1.2 | 2 | Applicable · Cryptographic Inventory and Documentation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.1.3 | 3 | Applicable · Cryptographic Inventory and Documentation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.1.4 | 3 | Applicable · Cryptographic Inventory and Documentation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.2.1 | 2 | Applicable · Secure Cryptography Implementation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.2.2 | 2 | Applicable · Secure Cryptography Implementation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.2.3 | 2 | Applicable · Secure Cryptography Implementation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.2.4 | 3 | Applicable · Secure Cryptography Implementation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.2.5 | 3 | Applicable · Secure Cryptography Implementation | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.3.1 | 1 | Applicable · Encryption Algorithms | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.3.2 | 1 | Applicable · Encryption Algorithms | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.3.3 | 2 | Applicable · Encryption Algorithms | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.3.4 | 3 | Applicable · Encryption Algorithms | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.3.5 | 3 | Applicable · Encryption Algorithms | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.4.1 | 1 | Applicable · Hashing and Hash-based Functions | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.4.2 | 2 | Applicable · Hashing and Hash-based Functions | Salted PBKDF2-SHA256 with 600,000 iterations. test_account_governance_v3, test_payments_v3 | Local evidence | Security engineering | Independent confirmation and deployment review. |
| v5.0.0-11.4.3 | 2 | Applicable · Hashing and Hash-based Functions | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.4.4 | 2 | Applicable · Hashing and Hash-based Functions | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.5.1 | 2 | Applicable · Random Values | secrets and UUID4 supply opaque tokens and identifiers. test_account_governance_v3, test_payments_v3 | Local evidence | Security engineering | Independent confirmation and deployment review. |
| v5.0.0-11.5.2 | 3 | Applicable · Random Values | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.6.1 | 2 | Applicable · Public Key Cryptography | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.6.2 | 3 | Applicable · Public Key Cryptography | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |
| v5.0.0-11.7.1 | 3 | Applicable · In-Use Data Cryptography | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Open | Security engineering | No in-use memory encryption guarantee. |
| v5.0.0-11.7.2 | 3 | Applicable · In-Use Data Cryptography | Fernet, PBKDF2, cryptography TOTP, OS random, TLS library. test_account_governance_v3, test_payments_v3 | Partial | Security engineering | Inspect key lifecycle, primitive configuration and independent cryptographic assurance. |

## V12 · Secure Communication

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-12.1.1 | 1 | Applicable · General TLS Security Guidance | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.1.2 | 2 | Applicable · General TLS Security Guidance | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.1.3 | 2 | No client-certificate identity path. | Source and route inventory | Outside scope | Infrastructure | Reassess if this facility is introduced. |
| v5.0.0-12.1.4 | 3 | Applicable · General TLS Security Guidance | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.1.5 | 3 | Applicable · General TLS Security Guidance | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.2.1 | 1 | Applicable · HTTPS Communication with External Facing Services | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.2.2 | 1 | Applicable · HTTPS Communication with External Facing Services | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.3.1 | 2 | Applicable · General Service to Service Communication Security | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.3.2 | 2 | Applicable · General Service to Service Communication Security | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.3.3 | 2 | Applicable · General Service to Service Communication Security | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |
| v5.0.0-12.3.4 | 2 | App and local worker share a filesystem database. No internal certificate authority. | Source and route inventory | Outside scope | Infrastructure | Reassess if this facility is introduced. |
| v5.0.0-12.3.5 | 3 | Applicable · General Service to Service Communication Security | Python HTTPS client, fixed provider origin, no redirect. provider.py inspected, test_test_only_wire_contract | Partial | Infrastructure | Verify certificates, protocol configuration and a deployed transport path. |

## V13 · Configuration

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-13.1.1 | 2 | Applicable · Configuration Documentation | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.1.2 | 3 | Applicable · Configuration Documentation | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.1.3 | 3 | Applicable · Configuration Documentation | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.1.4 | 3 | Applicable · Configuration Documentation | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.2.1 | 2 | Applicable · Backend Communication Configuration | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.2.2 | 2 | Applicable · Backend Communication Configuration | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.2.3 | 2 | Applicable · Backend Communication Configuration | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.2.4 | 2 | Applicable · Backend Communication Configuration | Xendit host fixed server-side and no redirects. test_migration, test_test_only_wire_contract, verify_release | Local evidence | Infrastructure | Independent confirmation and deployment review. |
| v5.0.0-13.2.5 | 2 | Applicable · Backend Communication Configuration | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.2.6 | 3 | Applicable · Backend Communication Configuration | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.3.1 | 2 | Applicable · Secret Management | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Open | Infrastructure | External secret supply supported; managed vault and custody unestablished. |
| v5.0.0-13.3.2 | 2 | Applicable · Secret Management | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.3.3 | 3 | Applicable · Secret Management | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Open | Infrastructure | No HSM integration. |
| v5.0.0-13.3.4 | 3 | Applicable · Secret Management | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.4.1 | 1 | Applicable · Unintended Information Leakage | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.4.2 | 2 | Applicable · Unintended Information Leakage | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.4.3 | 2 | Applicable · Unintended Information Leakage | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.4.4 | 2 | Applicable · Unintended Information Leakage | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.4.5 | 2 | Applicable · Unintended Information Leakage | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.4.6 | 3 | Applicable · Unintended Information Leakage | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |
| v5.0.0-13.4.7 | 3 | Applicable · Unintended Information Leakage | Argparse and environment-based config, explicit release manifest. test_migration, test_test_only_wire_contract, verify_release | Partial | Infrastructure | Assess real host, vault policy, proxy and operational secrets access. |

## V14 · Data Protection

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-14.1.1 | 2 | Applicable · Data Protection Documentation | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.1.2 | 2 | Applicable · Data Protection Documentation | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.2.1 | 1 | Applicable · General Data Protection | Sensitive destinations, secrets and private reasons stay in bodies or headers. test_cases, test_release_api, test_account_governance_v3 | Local evidence | Privacy lead | Independent confirmation and deployment review. |
| v5.0.0-14.2.2 | 2 | Applicable · General Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.2.3 | 2 | Applicable · General Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.2.4 | 2 | Applicable · General Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.2.5 | 3 | Applicable · General Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.2.6 | 3 | Applicable · General Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.2.7 | 3 | Applicable · General Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Open | Privacy lead | Disposable notice lifetimes implemented; legal retention for cases and principal unresolved. |
| v5.0.0-14.2.8 | 3 | Applicable · General Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.3.1 | 1 | Applicable · Client-side Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |
| v5.0.0-14.3.2 | 2 | Applicable · Client-side Data Protection | Authenticated API and private exports receive no-store. test_cases, test_release_api, test_account_governance_v3 | Local evidence | Privacy lead | Independent confirmation and deployment review. |
| v5.0.0-14.3.3 | 2 | Applicable · Client-side Data Protection | Role-specific views, protected fields, no-store, encrypted snapshot. test_cases, test_release_api, test_account_governance_v3 | Partial | Privacy lead | Approve disclosure, disposal and retention with authorized owners. |

## V15 · Secure Coding and Architecture

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-15.1.1 | 1 | Applicable · Secure Coding and Architecture Documentation | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.1.2 | 2 | Applicable · Secure Coding and Architecture Documentation | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.1.3 | 2 | Applicable · Secure Coding and Architecture Documentation | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.1.4 | 3 | Applicable · Secure Coding and Architecture Documentation | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.1.5 | 3 | Applicable · Secure Coding and Architecture Documentation | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.2.1 | 1 | Applicable · Security Architecture and Dependencies | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.2.2 | 2 | Applicable · Security Architecture and Dependencies | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.2.3 | 2 | Applicable · Security Architecture and Dependencies | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.2.4 | 3 | Applicable · Security Architecture and Dependencies | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.2.5 | 3 | Applicable · Security Architecture and Dependencies | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.3.1 | 1 | Applicable · Defensive Coding | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.3.2 | 2 | Applicable · Defensive Coding | Outbound API refuses redirects and restricts host. pip check, test_operations_v3, benchmark | Local evidence | Engineering | Independent confirmation and deployment review. |
| v5.0.0-15.3.3 | 2 | Applicable · Defensive Coding | Typed inputs reject extra fields on sensitive commands. pip check, test_operations_v3, benchmark | Local evidence | Engineering | Independent confirmation and deployment review. |
| v5.0.0-15.3.4 | 2 | Applicable · Defensive Coding | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.3.5 | 2 | Applicable · Defensive Coding | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.3.6 | 2 | Applicable · Defensive Coding | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.3.7 | 2 | Applicable · Defensive Coding | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.4.1 | 3 | Applicable · Safe Concurrency | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.4.2 | 3 | Applicable · Safe Concurrency | Signatures, membership, versions and balance revalidated during claim. pip check, test_operations_v3, benchmark | Local evidence | Engineering | Independent confirmation and deployment review. |
| v5.0.0-15.4.3 | 3 | Applicable · Safe Concurrency | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |
| v5.0.0-15.4.4 | 3 | Applicable · Safe Concurrency | Pinned dependencies, bounded worker, SQLite transactions. pip check, test_operations_v3, benchmark | Partial | Engineering | Review dependencies, concurrency and workload limits independently. |

## V16 · Security Logging and Error Handling

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-16.1.1 | 2 | Applicable · Security Logging Documentation | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.2.1 | 2 | Applicable · General Logging | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.2.2 | 2 | Applicable · General Logging | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.2.3 | 2 | Applicable · General Logging | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.2.4 | 2 | Applicable · General Logging | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.2.5 | 2 | Applicable · General Logging | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.3.1 | 2 | Applicable · Security Events | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Open | Operations | No complete exported authentication-event history. |
| v5.0.0-16.3.2 | 2 | Applicable · Security Events | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Open | Operations | No centralized log of all denied authorizations. |
| v5.0.0-16.3.3 | 2 | Applicable · Security Events | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.3.4 | 2 | Applicable · Security Events | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.4.1 | 2 | Applicable · Log Protection | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.4.2 | 2 | Applicable · Log Protection | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.4.3 | 2 | Applicable · Log Protection | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Open | Operations | No separate tamper-evident monitoring service. |
| v5.0.0-16.5.1 | 2 | Applicable · Error Handling | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.5.2 | 2 | Applicable · Error Handling | Network failure preserves command state and reserves. test_api, test_cases, test_payments_v3 | Local evidence | Operations | Independent confirmation and deployment review. |
| v5.0.0-16.5.3 | 2 | Applicable · Error Handling | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |
| v5.0.0-16.5.4 | 3 | Applicable · Error Handling | Local audit tables, inbox references and redacted errors. test_api, test_cases, test_payments_v3 | Partial | Operations | Test separate log protection, monitoring, time sync and alert coverage. |

## V17 · WebRTC

| Versioned ID | Level | Scope / applicability | Implementation and verification | Result | Owner | Remaining evidence |
| --- | --- | --- | --- | --- | --- | --- |
| v5.0.0-17.1.1 | 2 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.1.2 | 3 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.1 | 2 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.2 | 2 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.3 | 2 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.4 | 2 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.5 | 3 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.6 | 3 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.7 | 3 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.2.8 | 3 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.3.1 | 2 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |
| v5.0.0-17.3.2 | 2 | No WebRTC, TURN, media or signaling endpoints. | Source and route inventory | Outside scope | Engineering | Reassess if this facility is introduced. |

Assessment counts · 179 partial, 46 local evidence, 99 outside scope, 21 open.
