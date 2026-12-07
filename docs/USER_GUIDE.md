# A hands-on walkthrough

## 1. See the whole fund

Start with `python run.py --demo`, open the local URL, and select **Maya · Steward** on the login screen. Overview separates current balance, reserved assistance, protected reserve, and available funds. Compare those values with the Ledger page.

Select **Contribute**, record Rp100,000, and verify that both balance and available funds rise by the same amount. The entry appears in the ledger and your monthly contribution progress. These are simulated entries, not payment instructions.

## 2. Complete a decision

Open the request **Supporting a family through recovery**. Maya and Nadia have already voted yes. The other eligible voters are Ben and Sari; Arif is the applicant and cannot vote.

Sign out, select **Ben**, open the request, and vote. Repeat as **Sari**. Once all four ballots exist, **Finalize decision** becomes available. Any active member can finalize; no administrator can change the threshold. With sufficient support and funds, the request becomes **Funds reserved**.

Sign back in as Maya. Open that request and select **Record simulated payout**. The current balance drops by the request amount, the commitment disappears, and availability does not decrease again.

You can also pay the already-reserved rent request as Maya. Nadia cannot record her own payout even though she is a steward.

## 3. Compare member and steward views

Sign in as **Ben** in the seeded demo. The health request’s private clarification is absent. Its applicant appears as **Circle member** unless the applicant chooses to share a name. Members cannot record payouts, reverse ledger entries, or appoint stewards.

The applicant and current stewards can post private clarification. Other members can participate in the circle-visible discussion. Avoid putting sensitive information into a public summary or public comment.

## 4. Try an unfunded outcome

Create requests that individually fit the request cap but together exceed the available fund. Have members approve them. Finalize each. The system reserves available money for the first eligible request that is finalized. A later passing request becomes **Awaiting funds** rather than creating a negative balance.

Contribute additional simulated funds, sign in as a steward, and choose **Try reserving funds** on the unfunded request. The existing vote is retained. v0.1 does not implement a need-ranking or fair-allocation algorithm across competing requests; this is an explicit future governance question.

## 5. Review or correct a decision

Sari’s original equipment request starts as **Not approved**. Sign in as Sari and use **Request reconsideration** to submit a clarified request. It receives a new voting roster and fresh ballots; the original remains visible. Only one reconsideration is available.

A steward can use **Reverse entry** on the Ledger page for an incorrectly recorded simulated transaction. Give a reason. The original entry remains, and a linked reversal appears. A correction that would consume reserved funds is blocked. Reversing a payout closes its request rather than reopening it for another payment.

## 6. Start your own circle

Register a new local account and choose **Create a circle**. Read the rules carefully; the charter is fixed for this version. Open **Our circle → Invite a member**. Share the invitation only with the intended recipient. Each invitation works once and expires after seven days.

Use separate browser profiles/incognito windows to explore multiple members. Cookies are shared across tabs in the same browser profile, so signing out in one tab signs out that profile. At least three active members are needed for a request. A second steward is useful so the initial steward can receive assistance or eventually leave.

## 7. Explore capacity

Open **Simulator**. Set membership, contributions, starting funds, reserve goal, missed contribution percentage, and recurring requests. Add a shared shock in a chosen month. Run the scenario and inspect both the chart and exact monthly table.

Watch **unmet requests**, not just the ending balance. A fund can retain a protected reserve while failing to meet many needs. These scenarios illustrate the chosen assumptions and are not estimates of real-world probabilities.

## Refresh and reminders

Use the circular-arrow **Refresh circle** button to load changes from another session. Notifications are in-app only. Stewards can send one contribution reminder per circle per 24 hours; no emails or external messages are sent.

## Continue safely

Use `scripts/backup.py` before changing a database you want to keep. Run the automated tests after changing any fund or voting rules. Use [CODEX_HANDOFF.md](../CODEX_HANDOFF.md) to continue development in Codex.
