# Agreement authority and confidentiality

All powers require a current session and the applicable circle, agreement or private record. A server-side proof of MFA lasts five minutes. Runtime guards recheck the session when a write acquires its lock. The tabulated scope covers v0.5. The older charter retains its own separate ledger and permissions below.

| Actor | Authorized action | Limitation |
| --- | --- | --- |
| Current member | Compare, accept and access the agreed version | Admission leaves existing assessments and ballots unchanged. |
| Owner | Choose a top-up, committed amount or gift. Review personal balances and release records | A shared deposit is member-attributed. Hybrid deposits follow the agreed split. Collective decisions cannot reach uncommitted funds. |
| Applicant | Submit private evidence, target, useful minimum and funding deadline | Cannot verify, vote, exempt their own assigned share or approve their own payout. |
| Voter | Revise a private ballot until the recorded close | Nonresponse and abstention are distinct. No ballot alone changes an assessment. |
| Assessed member | Use one personal opt-out with recent MFA during the published window on an eligible positive assessment | Only their own assignment changes. The allowance belongs to that particular contract. Personal-only agreements issue none. |
| Verifier | Independent participating steward checks private evidence and may recuse | Verification cannot authorize payment. |
| Payment steward | Review and sign the bound immutable payout under MFA | Two independent eligible signers. Conflicting role, destination or credential changes invalidate pending authority. |
| Reviewer | Independently assigned ordinary volunteer handles a scoped case and any evidence-backed hold | Conflicts, recusal and a different appeal reviewer apply. A disputed vote requires the correction process. |
| Former or suspended member | Access their own settlement interests, complaint history and applicable evidence | No general operational access. Departure alone cannot defeat accepted commitments. A reviewed early exit is separate. |
| Operator | Inspect aggregate health, compare statements, pause and independently review restoration | No spending authority through this role. Cannot bypass a protected stop or sole-sign a recovery. |
| Recovery custodian | Conduct an independent identity check and provide one recovery fragment | Two distinct custodians, existing password, expiring fragments and session invalidation required. |

Members see aggregate participation and shortfalls, their own assessment and their own allowance. Other members' balances, named ballots and exemption choices stay outside public projections. Small circles can infer some behavior. The originating member and eligible reviewers have separate permissions over private support evidence. Complaint respondents receive only authorized material.

## Original charter permissions

All application views require a signed-in account except the sign-in/registration surface, static assets, API schema, health and synthetic demo metadata. A provider callback uses its own server credential. A valid invitation grants preview of that circle’s terms. Operational circle pages require active membership.

| Surface or operation | Permitted accounts | Field or action boundary |
| --- | --- | --- |
| Circle, directory, feed, announcements and ledger CSV | Active member of that circle | Other members’ ledger names and correction reasons are masked for ordinary members. General profiles expose no email, hardship or case history. |
| Edit profile | Profile owner | Optional fields stay private until deliberately shared with active peers. |
| Personal agreement download | Active circle member, or former member for personally accepted versions | Only the viewer’s acceptance times are included. Invite preview contains terms only. |
| Contribute, request, finalize | Active member | Integer limits, one open request and fixed decision rules apply. |
| Cast ballot | Active member on the original, unrevoked roster | One ballot per voter. The applicant is excluded. |
| Private assistance details or clarification | Applicant or current active steward | Public discussion masks a pseudonymous applicant. Linked cases confer no extra access to the request. |
| Invite, reserve after an unfunded vote, send reminder, announce | Active steward | Reserving a previously unfunded request requires fresh MFA. Voting outcomes remain fixed. |
| Steward appointment, removal, replacement and amendments | Active accepting member proposes, frozen non-conflicted members vote | Candidate and successor cannot vote. Two thirds of the fixed electorate and at least two yes votes required. Private appeals remain available. |
| Propose, approve and execute | Two active accepting stewards eligible for the same exact action | Either signer executes. Assistance applicants cannot authorize their own payout or its reversal. |
| Create feed post or comment | Active accepting member | Chronological circle-only content. Only stewards may publish announcements. |
| Edit, delete, mark help status, thank | Author controls visible content. Other active members may thank. | A hidden parent also hides its comments. Fulfillment is self-reported. |
| File a case | Any current, former or suspended member of that circle | Former members have a personal channel, limited own-record references and a way to name a respondent using a previously shared circle-specific case contact reference. No directory access. |
| Read case, respond, export, appeal | Filing and responding parties | Shared allegation, shared outcome and timeline, plus own confidential material. Confidential filing and link identifiers are withheld from respondents. |
| Hear case, classify urgency, decide and complete remedy | Automatically assigned active enrolled ordinary member | Excludes parties, record participants and known conflicts. Review authority grants no fund privileges. |
| Challenge or recuse | Either party may challenge. A reviewer may recuse. | A challenge pauses the merits decision. A separately assigned checker sees only the conflict submission and routing metadata. |
| Hear appeal | An independently assigned eligible reviewer | All initial merits decision makers excluded. Absence of an eligible reviewer/checker produces an unresolved state. |
| Hide content or restrict access | Assigned independent reviewer completing a reasoned conduct remedy | A case report cannot directly hide content or suspend a member. The responding party retains an appeal channel. |

The authenticated self endpoint includes the account’s own login identifier. A pending financial proposal is visible only to active stewards. Case notices carry no allegation preview. A correction or reconsideration task conveys only a neutral reference to the appropriate operational recipients. The database operator can access all records on disk.

## Account and test-provider permissions

| Operation | App authority | Outside boundary |
| --- | --- | --- |
| MFA or password change, factor recovery, session revocation | Account holder with current password and applicable MFA or unused recovery code | No email reset or operator-selected password. Recovery expires sessions and pending authority. |
| Save and review test destination | Owner with step-up proposes. A distinct eligible steward with step-up reviews. | Sensitive details use a protected POST and encrypted storage. A changed version expires unsent approvals. |
| Submit a test payout | Two eligible MFA stewards excluding the applicant. Worker checks digest, current eligibility, reservation, policy, fee allowance and reconciliation hold. | Provider dashboard, API key owner and recovery administrators require separately enforced controls. |
| Source confirmation or correction | Verified account API and statement evidence. Linked corrections and fee allocation require two eligible MFA stewards per affected circle. | Receipt authentication and a bookkeeping note cannot establish a bank reversal. |
| Statement review, pause and resume | Locally designated operator with MFA. Separate investigators and reviewers for material resolution and resumption. | Operator membership grants no steward role. The local worker can compare records without authorizing spending. |
| Monthly history, obligation, hardship | Individual sees their own private cross-circle credit and amounts. Current circle steward reviews pending adjustments for their circle. | No global score on a directory or profile. |
| Private external escalation preferences | Filer and eligible assigned independent reviewer. Only filer can record consent for their own evidence. | No external access, established handler agreement or automated disclosure. |
| Host and backups | Operating-system administrator controls processes, environment, database and keys. | Can bypass app controls; external segregation, oversight and independent monitoring remain open. |
