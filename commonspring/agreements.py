"""Immutable, readable agreement snapshots, including the original v0.1 charter."""
import json

VERSION = 2
FALLBACK = ("If internal review is unavailable or unsafe, keep the case unresolved. The parties may separately "
            "agree on an independent person or organization outside the circle and decide what to share. "
            "Each party may decline contact or mediation. The app does not appoint or contact anyone.")
SUMMARY = ("Contributions belong to the shared simulated fund and are non-refundable. Assistance depends on a member "
           "vote and available funds. Two eligible stewards authorize spending. Members can leave and bring private "
           "complaints to a separate reviewer, including after departure.")


def current(conn,circle):
    return conn.execute("SELECT MAX(version) FROM agreements WHERE circle_id=?",(circle,)).fetchone()[0]


def document(c, version, mode="simulation"):
    if version==3:
        doc=document(c,2)
        doc["version"]=3
        source={"simulation":"offline simulation","fixture":"disconnected provider fixture","xendit-test":"Xendit test business"}[mode]
        doc["summary"]=f"Shared non-refundable contributions and discretionary grants in the {source}. One member has one vote. Sensitive payments require two distinct eligible stewards and authenticator verification."
        doc["rules"][4]="Stewards reserve after a passing vote. Two eligible MFA stewards authorize an exact grant or linked correction. The applicant cannot authorize their payout."
        doc["rules"][6]="Members can leave. Open requests close except when a submitted transfer still requires verification. Its reservation survives departure. Existing valid ballots remain."
        doc["rules"][7]=f"Up to {c['member_cap']} active members may join. An original rejected or expired request can be reconsidered once with a fresh vote."
        doc["rules"][8]=f"The recorded environment is {source}. A contribution grants no personal withdrawal or guaranteed benefit. No legal custodian or segregated entitlement has been confirmed."
        doc["rules"][9]="Any accepting member can propose another member for appointment, removal or replacement. After one day of notice there are three voting days. Two thirds of the frozen non-conflicted electorate and at least two yes votes are required."
        doc["rules"]+=["Members may amend the future request cap and propose future monthly agreements through the same ballot. New requests retain the accepted policy version. A separate, optional monthly opt-in starts next UTC month. Accepting the request rules alone creates no amount obligation. Members can request a private reduction or pause.",
                       "One UTC contribution month earns one private point for any positive confirmed contribution across circles in this environment. Points never influence assistance, voting, review or stewardship."]
        return doc
    rules = [
        "Contributions become shared, non-refundable funds. Assistance is a non-repayable grant, subject to eligibility, voting, and available funds. There is no guaranteed payout.",
        "Each active member may have one open request. At least three active members are required to submit a request. Late or missed contributions do not automatically remove eligibility.",
        f"The voting roster is fixed when a request is submitted. The applicant is excluded. Quorum requires {c['quorum_pct']}% of eligible members, rounded up. Abstentions count toward quorum; approval requires {c['approval_pct']}% of yes/no votes and at least one yes vote.",
        "Votes can change until the deadline or finalization. A decision can be finalized early only when everyone on the roster has voted. The system never approves a request beyond available funds.",
        "Stewards may invite members, appoint stewards, record approved simulated payouts, and record ledger corrections. They cannot override votes. Another steward must record a steward applicant’s payout.",
        "Private details are visible to the applicant and current stewards. Group summaries, decision totals, and fund movements are visible to circle members.",
        "Members may leave. Their open requests are withdrawn and reservations released. Existing ballots and historical records remain; departures do not change an existing voting denominator. A final steward must appoint a replacement if members remain.",
        f"A rejected or expired original request may be reconsidered once with a fresh vote. Charters are fixed in v0.1. A circle can have at most {c['member_cap']} active members."
    ]
    if version == VERSION:
        rules[4] = ("Stewards invite members and reserve funds after a passing vote. Simulated payouts and linked ledger corrections need two different active stewards who accepted this agreement. Neither may approve their own assistance payout. Execution checks both accounts and the exact proposal again. No steward can override a vote.")
        rules[-1] = (f"A rejected or expired original request may be reconsidered once with a fresh vote. The charter is fixed. Up to {c['member_cap']} active members may join.")
        rules += [
            "The circle holds all contributions together. There is no personal deposit, repayment, exit refund or guaranteed future assistance. All money is simulated. A database owner controls the records. Separate accounts do not establish independent identities or custody.",
            "An accepting steward nominates a consenting member (a member who accepted these terms). Another accepting steward must endorse. At founding, a third accepting member distinct from the nominator and nominee may endorse the second steward. Once two stewards exist the founding exception ends permanently. A roster change invalidates pending spending approvals.",
            "Cases go to a consenting ordinary member assigned automatically. Stewards never appoint a reviewer for a particular case. Parties, linked record participants and challenged reviewers are excluded. A reviewer may recuse. A party’s challenge pauses review. A separate volunteer decides the conflict with reasons. Without an independent checker the case remains unresolved. An appeal requires a different reviewer.",
            "State the allegation that the respondent may see separately from confidential evidence. The parties see shared statements and reasons. The assigned reviewer receives private submissions. A case can document an explanation, initiate reconsideration, track a linked correction, or moderate conduct. Filing has no automatic effect on funds, eligibility or standing.",
            "An impartial conduct decision may hide or restore content or suspend ordinary circle access. Suspended members can respond or appeal in their own cases. Departed members can also file cases. Private case evidence and prior content revisions are retained locally for review. Case submissions stay outside the feed.",
            "The target for a review response is 72 hours, or 24 hours for urgent cases. Suspected financial misuse is always urgent and flagged for priority review. Members must check the app themselves. There is no continuous monitoring.",
            FALLBACK,
            "Feed activity, contributions and appreciation never affect vote weight, assistance, or access. Optional profile details appear to active circle peers only when the account holder shares them."
        ]
    limits = (f"Monthly guide Rp{c['monthly_contribution']:,} · Request cap Rp{c['request_cap']:,} · "
              f"Reserve goal Rp{c['reserve_floor']:,} · Voting window {c['voting_hours']} hours").replace(",", ".")
    return dict(version=version, name=c['name'], purpose=c['description'], limits=limits,
                summary=SUMMARY if version == VERSION else rules[0], rules=rules)


def snapshot(conn, circle, version, mode="simulation"):
    conn.execute("INSERT INTO agreements VALUES (?,?,?)",
                 (circle["id"], version, json.dumps(document(circle, version,mode), ensure_ascii=False)))


def migrate_records(conn):
    for circle in conn.execute("SELECT * FROM circles"):
        snapshot(conn, circle, 1)
        snapshot(conn, circle, VERSION)
        count = conn.execute("SELECT COUNT(*) FROM memberships WHERE circle_id=? AND active=1 AND role='steward'",
                             (circle["id"],)).fetchone()[0]
        conn.execute("INSERT INTO governance VALUES (?,?)", (circle["id"], int(count >= 2)))
    conn.execute("""INSERT INTO acceptances(circle_id,user_id,version,accepted_at)
                    SELECT circle_id,user_id,1,accepted_at FROM memberships""")
    conn.execute("INSERT INTO request_agreements SELECT id,circle_id,1 FROM requests")


def accepted(conn, circle_id, user):
    return bool(conn.execute("SELECT 1 FROM acceptances WHERE circle_id=? AND user_id=? AND version=?",
                             (circle_id, user, current(conn,circle_id))).fetchone())


def record(conn, circle_id, user, now):
    conn.execute("INSERT INTO acceptances(circle_id,user_id,version,accepted_at) VALUES (?,?,?,?)",
                 (circle_id, user, current(conn,circle_id), now))
