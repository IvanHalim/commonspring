# Authorization matrix for accepted periods

All roles are scoped to the agreement and its circle. A member may hold more than one role. Every action still checks conflicts, current authority and state. A fresh authenticator proof lasts five minutes. The app checks it again inside sensitive writes.

| Role | Shared | Personal | Hybrid |
| --- | --- | --- | --- |
| Active circle member | Review, accept, invite through existing charter rules and use one ordinary governance vote | Same | Same |
| Participating owner | Contribute a non-refundable gift | Deposit and reserve own available funds. Approve own use or voluntary gift with step-up | Same for the personal share only |
| Requester | Provide a summary and private evidence, seek grant, never vote on own request | Choose own amount including zero and minimum. Only the owner can use their balance | Authorize own share separately from the grant. Accept partial support in advance |
| Donor | No individually retained balance | Choose a pledge or zero. Change it up to applicant finalization | Same personal permission. No access to other donors' balances |
| Eligible voter | One revisable, private ballot on the exact proposal | No spending ballot | Vote on grant only |
| Committed holder | With step-up, exercise within the provisional window after a valid no | No blocking power | Same, limited to shared grant |
| Evidence verifier | Participating steward other than applicant reviews synthetic statements and urgency with step-up, or recuses | Same, including private withdrawals | Same |
| Payment steward | Two eligible current stewards other than the beneficiary bind and authorize the same order with step-up | Same. No authority to create another person's pledge | Same. Both check the combined amount and destination |
| Independent case reviewer | Enrolled ordinary volunteer, assigned without applicant, parties, recorded participants or conflicted voters. Step-up for linked decisions, holds and corrections | Same | Same |
| Former or suspended | No voting, vetoes or general evidence. Keep own cases and records. No refund | Original owner retains personal attribution. Exit or term end permits settlement without a support story | Same, limited to personal funds |
| Operator | Reconcile, review provider findings and pause. No award mint, grant override or authority to spend by operator status | Same | Same |

Base circle membership alone confers no period balance. Late acceptance never adds to an existing voter snapshot. A donor and payment steward may overlap if not the beneficiary. Case assignment excludes recorded sources, signers, applicant, evidence actors and voters. Assigned reviewers must stay independent and recuse if an unrecorded conflict exists. The app cannot establish whether two accounts are controlled by the same person. A former or suspended party can read their own evidence and continue a private review. A suspension alone does not release money or tokens.

---

# Permission matrix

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

## v0.3 permissions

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
