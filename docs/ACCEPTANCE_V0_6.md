# Policy 6 acceptance matrix

Use the [verification commands](../VERIFICATION.md) with the local clock fixtures. The [decision record](DECISIONS_V0_6.md) gives maximum outlays. The [member guide](USER_GUIDE.md) maps visible states to available actions. Test names below use searchable fragments after `test_`. A row can involve more than one transaction or test.

| Key | Executable file |
| --- | --- |
| F | [Equal shares, votes, offers and budgets](../tests/test_fair_v6.py) |
| P | [Participation, duties and settlement](../tests/test_participation_v6.py) |
| I | [Independent cases, authority and review](../tests/test_independent_v6.py) |
| D | [Disconnected provider](../tests/test_provider_v6.py) |
| B | [Policy 6 browser journeys](../tests/browser_fair.py) |
| L | [Five-person policy 5 control](../tests/test_five_legacy.py), [migration](../tests/test_cutover_v6.py), [historical migration suite](../tests/test_migration.py) |

## Consent, balances and voting

| Rule | Enforcement and persisted evidence | Visible outcome | Tests |
| --- | --- | --- | --- |
| Consent before commitments, empty start, prospective increase | terms.act, participation.accept/change, participation_terms and exposure_acceptances | Agreed IDR budget and fixed terms, no money from consent | P explicit_budget, alternate_schedule · B journey |
| Historical clipping and first five-person departure | money.reserve_grant, policy 5 assessments, allocations and exit review | 212,500 from unequal balances. Original five paid 80,000 each | F legacy_clipping · L five_original |
| High or low applicant balance, four vs five people | fair.plan/reserve, fair_plans snapshot and assessments | Three equal shares give 150,000. Four give 200,000 | F high_balance, low_balance, four_funders |
| Empty applicant, empty funder, no roster, integer floor | support.preview and fair.plan, positive allocations only | Requester exempt. Blocker, remedies, 99,999 and one rupiah gap | F zero_balance, zero_funder, no_funders, odd_rupiah |
| Distinct funding pause, individual opt-out or departure | participation._cut, fair.cutoff, exercises, relief_requests, allocation history | Release own tentative share only. No denominator change, no extra opt-out | F zero_balance, three_exact_shares, confirmation_expires · P funding_pause · B journey |
| Equal limits, rolling window, pilot, reserve, top-up | fair.exposure and limits checks, held allocations and fair_settlements | All open shares count. New money never resets past use | F reserve_rolling, all_pending, term_budget, budget_per_request |
| Partial target, own funds, zero, gift and full minimum | support.open_need, money.pledge/_ready, distinct allocation kinds | Below minimum waits. A withdrawn gift supersedes an offer. No wallet debit by default | F five_full_minimum, hybrid_early, no_collective_gate, restriction_releases · B journey |
| 75% of frozen electorate, silence, opposition, abstention | support.open_vote/close_vote, vote_openings, electorate, need_events | 5 and 6 of 9 fail. 7 pass. Only aggregate results shared | F ten_members · P vote_closes · B mixed |

## Allowance and independent review

| Rule | Enforcement and persisted evidence | Visible outcome | Tests |
| --- | --- | --- | --- |
| Full months 0–9, no advance, no dues, short term, late join | participation.dues/profile, receipts, adjustment and membership dates | 0, 100,000, 200,000, 400,000 tiers and achievable date | P all_tiers, no_schedule |
| Token, pause, correction, partial reduction and late cure | participation._progress, source_contributions, term_adjustments and recognition ledger | Recognition differs from fulfilled months. Recompute allowance on correction | P adjustments_token, pending_cure |
| Ordinary month one, approved, repeated, denied or expired exception | support.open_need, independent.emergency, review_decisions | Early ordinary request blocked. First tier only with valid authorization | F five_after_one · I emergency_denial · B emergency_and_fallback |
| Month three, smaller budget and later tiers | fair.allowance/reserve, owner allocations, usage journal | 4 × 25,000 or 4 × 20,000. After 100,000 spent, 100,000 then 300,000 remain | F five_immediate, five_stay, budget_per_request, five_full_minimum |
| Recipient floor, concurrent 80,000 requests and revisions | fair.usage under writer lock, allocation state and underlying beneficiary | 99,999 leaves 1 and a 300,001 gap. Concurrent 80,000 and 20,000 require separate minimums | F three_funders_cap, simultaneous_applications |
| Opening tenth, repeat within 30 days, related expenses | independent.opened, review_snapshots, review_plans | Review links and capacity frozen privately. Payee changes do not refresh aid | I exact_tenth, stricter_review, repeated_beneficiary · D change_after_confirmation |
| Conflict at verification, ballot, signature or dispatch | independent._conflict, fair.verifier_valid, money._validate, revoked_signatures and invalid_verifications | Replace lost authority. No reduced denominator or conflicted payment | I new_conflict, independent_material, approved_reviewer · D revoked_authority, conflict_before_parent |
| Primary, backup, appeal, membership exclusion and expiring access | independent._eligible/has_access, review_access and case events | Independent review even when all voters involved. Missing staff blocks spending | I appointments, assignment_expiry, all_voters, escalation_logged, former_steward |
| Allegation, new evidence, hold, staffing deadline | independent.tick/bound and fair.tick, fair_blocks, hold_scope | Triage with a fixed earliest deadline. Release safely unsent sources, preserve case | I report_triage, scoped_hold, lost_dispatch, simultaneous_reviewer · F payable_offer |

## Consent to pay and release of sources

| Rule | Enforcement and persisted evidence | Visible outcome | Tests |
| --- | --- | --- | --- |
| Expiry at the exact instant, decline, wrong actor, quiet after consent | fair.offer, money.respond, fair_offers and fair_responses | Only the recipient can accept before expiry. Late worker cannot renew. One release on decline or expiry | F wrong_actor, last_tick, exact_boundary · B journey |
| Superseded funding or destination | fair.instructions/confirmed, source IDs, masked destination and digest | 100,000 becomes 75,000. Fresh consent required under original deadline | F confirmation_expires, five_full_minimum · D change_after_confirmation |
| Exit before or after finalization | participation.leave, fair.cutoff, money._new_order/_cancel, departures and payment_orders | Recipient's unsent order stops. Finalized funder sources survive departure | F recipient_leaves, simultaneous_cutoff, funder_exit · D exit_before_worker |
| Dispatch claim, crash, missing reply, verified failure, partial return and replay | batches.secure/verify, batch_dispatch, source_claims, statement and ownership_entries | Preserve uncertain 100,000. Verified return of 40,000 leaves 60,000 settled. Failure releases once | D crash_after, lost_response, failure_clears · B mixed |
| Rejected request, expedited exit, late review, outstanding claim | participation.leave/_close/_statement, departures and exact allocation states | Exit remains open. Of 100,000 with 20,000 paid and 10,000 held, release 70,000. Resolve 10,000 once | F shorter_window · P expedited_review, finalized_order · D lost_response |
| Last steward, missing destination and exhausted aid limits | money.settle/_approvers, limits, staff and settlement signatures | Closure proceeds. Dormant owner claim and separately authorized withdrawal | P last_steward, unreachable_timeline · F separate_settlement · B emergency_and_fallback |

## Dues, correction, appeal and cutover

| Rule | Enforcement and persisted evidence | Visible outcome | Tests |
| --- | --- | --- | --- |
| Settlement before due, tie, later exit, no future due | participation.dues/_link_grants, fair_settlements and episode_grants | Preserve 300,000 owner funds and 100,000 grant. Only an earlier missed duty survives exit | F five_immediate · P exit_at_exact, exit_after_due, no_future_due |
| Silence, pending evidence, separate overdue months | participation._process, term receipts, missed_episodes | Silence alone has no effect. Pending funds cannot hide a different missed duty | P unknown_deposit, pending_cure, unreachable_timeline |
| Days 1, 7, 14, 30, 44, catch-up and concurrent jobs | participation.tick, episode_notices and notification delivery records | Reminders, restriction and one referral, inactive, closed. A bounce cannot establish fault | P unreachable_timeline, catchup_without, two_grants |
| One incident, relief, correction, appeal and recovery | participation.decide/change, incident_history, case events and current_incidents | Opportunity to respond, human decision and reversal. Explicit restart before closure only | P two_grants, explicit_recovery, same_second · B journey |
| Credible fabrication and limited admission history | cases, review.link, participation.admission, scoped evidence and review access | Investigate separately. Only relevant current outcomes for admission. No automatic penalty | I all_voters, report_triage, former_steward · P scoped_admission · B mixed |
| Preserve prior terms, running vote and signed payment | db.initialize, original snapshots, schema marker and immutable journal | Interrupted cutover rolls back. Retry finishes existing instructions under policy 5 | L rollback_retry, migration suite |

The [controlled comparison](../scripts/five_members.py) separately runs both exposure assumptions for four branches. Existing founding, ledger, permissions, appeal, provider, recovery and browser regression suites remain in the release. These are synthetic checks. Human independence, actual delivery, reviewer judgement and external payment guarantees need separate evidence.
