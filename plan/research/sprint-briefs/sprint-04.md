# Sprint 4 research brief: Coordination and control

**Sprint focus (roadmap):** delegation and resume; approvals and policies; Procurement and Finance; Restock
playbook; CEO consolidation. **Checkpoint: the hero flow works through the API.**

**Why research matters here.** This is the sprint the research speaks to most. Across 265 public stories and
3 interviews, owners kept the same decisions for themselves: price, credit, discounts, refunds, suppliers,
people, legal steps and public statements. When they delegated, they did it through a rule written after a
loss. Report 1's conclusion: **approval policies are the product, not a feature.**

## Keep the hero flow; it matches what owners do by hand

Low stock → Procurement prices the restock → Finance checks cash → CEO consolidates → the owner approves. Candle,
food, 3D-printing and electronics owners did exactly this sequence by hand (report 1). O3's own routine is the
first two steps ("I note in my diary that the wax is running out ... I order more").

## Default approval rules to ship in the candle template

All are proposals. "Sourced" means an owner stated or practised it; "Inference" needs an owner to confirm it.
Amounts are onboarding questions, never invented.

| Rule | Proposed default | Label |
| --- | --- | --- |
| 1 | Any discount, free work or waived fee: approve | Sourced |
| 5 | New customer credit or a higher credit limit: approve | Sourced |
| 6 | Dispatching to a customer with an unpaid balance: approve | Inference |
| 9 | Unit price above 2x the standard cost: approve | Inference |
| 11 | Seasonal bulk buys above an owner-set quantity cap: approve | Sourced |
| 14 | Any customer-facing price change: approve | Sourced |
| 15, 31 | Paid promotion, ad plan or platform opt-in: approve; the AI never opts in; an unapproved platform deduction is flagged the same day | Sourced |
| 16, 25 | Refunds inside the written policy: allow and report; outside it, or any credit note: approve | Inference / Sourced |
| 17 | Hiring, firing, pay: owner only | Sourced |
| 24 | Any message to an outside party: the AI drafts, the owner sends (MVP scope) | Design rule |
| 27 | Any payment that pushes cash below money held for customers: approve, showing unearned money on the card | Inference |
| 28 | Orders past a daily capacity cap: waitlist new customers; approve for regulars | Sourced |
| 29 | Open fixed-price orders whose margin at today's input price falls below the floor: re-check weekly; re-quote needs approval | Sourced (decision) |

Full lists: report 1 rules 1 to 24, report 2 rules 25 to 48.

## Five proposals for this board and `decisions.md`

The current `policies` row (applies to, tool or risk level, allow / approve / deny, limit amount) cannot express
several rules owners needed. Decide each one at sprint 4 planning; do not build them silently.

1. **An "act and report" level** between allow and approve: the employee acts, then tells the owner in the daily
   brief. Evidence: a salon's four-level authority ladder (S2); O3 wants the assistant to report everything at
   first and be left free once trusted; rule 43 candidates (routine reminders, deadline alerts).
2. **Quantity limits**, not only money: "never more than 6 kg a day" (FP3), the packaging cap of 1,000 units (H5).
3. **Separation of duties:** the member who holds an asset may not approve its reconciliation (JW2: a trusted
   manager who held the stock and kept the accounts took 280 g of gold over six months).
4. **Money held for customers excluded from "cash left"** on every approval card (needs the sprint 2 ledger
   category).
5. **A rule change re-checks open commitments**, not only new ones (DS1, EC4, CO3: owners caught out by a rule
   someone else changed).

Field-level masking of customer contact details for staff roles (rule 35) is a sixth proposal; it fits sprint 5
or 8 better.

## Scenario tests that can run this sprint

Candle and product tests: **2, 3, 4** (candle), 5 to 8 (food), 9 and 10 (retail), 11 and 12 (wholesale), 14 to 16
(electronics, 3D printing), **23 to 26** (food processing, printing, metal fabrication), 29 and 30 (e-commerce),
33 (hotel payouts on imported data), 37 and 38 (transport money), **39 and 40** (jewellery by weight, a cheap
generality test), 55 (dairy capacity). Test 31 (coaching fees) checks the money-held rule on the ledger.

## From the interviews

- **O3 (artist and candle maker):** after customers who paid half bargained later, she made a rule: full payment
  first, then the work. Asked what she would allow, she named about ₹5,000 for advertising and up to about ₹10,000 a
  month for a helper, then said that together this is more than she earns in a month (₹10,000 to ₹15,000), so she
  would want someone cheaper. These are the only rupee figures any owner has given in the whole research. Treat
  them as examples, not defaults, and copy the lesson: **Finance should show a spending limit against monthly
  income when the owner sets it.**
- **O2 (founder):** "Without asking I would not let them take a drastic decision", for example moving the whole
  business to a new tech stack he does not understand yet. On spending he would ask the CEO, who would decide
  with the CFO: a case for the CEO consolidating money questions instead of every employee asking the owner.

## Not in this sprint

Trust levels as a feature (sprint 8, Simplified); real sending of messages or money (Future); appointments,
memberships and fleet packs (Future).
