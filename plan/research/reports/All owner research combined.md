# All owner research combined

**Period:** December 2026 (interviews and public research, 2026-12-12 and 2026-12-13).
**Covers:** 99 public owner stories from 13 industries, 166 more from 30 industries, and 3 live interviews.
**For:** planning the remaining sprints. It is input, not requirements (decision D16).

## The short version

1. **Owners fight the same fifteen problems in almost every industry.** The most widespread are losing staff (28 of
   43 industries), late payment (26) and demand spikes (25). "The owner is the system", where the business lives in
   one person's head, appears in nearly all 43.
2. **Owners keep the same decisions everywhere:** price, credit, discounts, refunds, suppliers, people, legal steps
   and public statements. Where a licence, a child, a patient or someone else's money is involved, they also keep
   professional judgement, custody and money held for customers.
3. **The work AI employees can take is mostly clerical:** chasing, reconciling, watching and drafting. In most of
   these industries, nobody does this work well today, and losses follow.
4. **Approval rules come from losses.** Owners act alone until something hurts, then write a rule. The two public
   reports turn those rules into 48 proposed defaults and 55 scenario tests. Only one owner anywhere named a rupee
   limit for staff, and she doubted it against her income.
5. **The design's core holds.** The hero flow (detect low stock, price the restock, check cash, ask the owner) is
   what owners in candles, food, 3D printing and electronics already do by hand. The research changes priorities
   inside sprints, not the plan.

## The evidence

| Source | What it is | Strength |
| --- | --- | --- |
| [13 industries report](Owner%20problems%20across%2013%20industries.md) | 99 public stories; problems 1 to 11, rules 1 to 24, tests 1 to 22 | Medium; about 20 self-reported profiles, 15 vendor-written |
| [30 more industries report](Owner%20problems%20across%2030%20more%20industries.md) | 166 public stories; problems 12 to 15, rules 25 to 48, tests 23 to 55 | Weaker; about 55 to 60 cards in owners' own words, the rest press, courts, associations and vendors |
| [Industry by industry](Industry%20by%20industry.md) | All 43 industries in one table each group, with problems, first AI job and fit | Derived from the two reports |
| [Interview cards](../interviews/owner-interviews.md) | 3 interviews (O1 to O3) and the first assumption table | One strong (O3, a running business close to the candle scenario), two weak |
| [Sprint briefs](../sprint-briefs/README.md) | What each sprint should take from the research | Derived |

How it was collected, and what is missing, is in [About the research](About%20the%20research.md).

## The fifteen problems, ranked

Counts are industries, out of 43, added from the two reports' tables. Problems 12 to 15 were only looked for in
the second round (30 industries), so their counts are out of 30.

| # | Problem | Industries | What an AI employee can do | What the owner keeps |
| --- | --- | --- | --- | --- |
| 7 | The owner is the system: the business lives in one head | Nearly all 43 | CEO's daily brief; playbooks that capture the owner's steps | Setting the decision levels and limits |
| 8 | Losing staff; one key person holds too much | 28 | Flag staffing risk and customers tied to one person; never hire | All hiring, firing and pay |
| 1 | Late, partial or withheld payment | 26 | Invoice on time; weekly ageing; payout checks; reminder drafts | Credit limits, pausing work, write-offs, legal steps |
| 10 | Demand spikes and backlogs | 25 | Forecast from last year's peak; capacity cap and waitlist | Cut-off dates, exceptions for regulars |
| 9 | Disputes, refunds, difficult clients | 23 | Claim card with evidence; a remedy inside the written policy | Cash compensation, dropping a client |
| 11 | Paperwork and compliance deadlines | 22 | Renewal and deadline tasks; register checks | Filing, signing, dealing with inspectors |
| 2 | Free work, scope creep, discount leakage | 21 | Price extras from the rate card; change-order drafts | Every discount and waiver |
| 4 | Input price jumps | 21 | Price history; re-check open orders; propose a price change | Every customer-facing price |
| 5 | Cash tied up in stock, waste or fixed costs | 19 | Stock ageing; days of cover; payback on each purchase | Bulk buys, equipment, leases |
| 6 | A platform controls cash, ranking or price | 18 | Check payouts and deductions; watch platform limits | Appeals, ads, leaving a platform |
| 3 | One missing input stops the work | 16 | Reorder points; buildable quantity; backup supplier list | New main supplier, redesigns |
| 13 | Outside gatekeepers set capacity and change rules overnight | 14 of 30 | Stage age per application; a log of which open work a new rule affects | Regulators, promises to customers about timing |
| 12 | Customer advances spent before they are earned | 12 of 30 | Keep the money separate in the ledger and show it on every approval | Refund, credit note or adjustment |
| 14 | Missing records lose claims, licences and commissions | 10 of 30 | Dated order slips, intake notes, claim packs | Replies, settlements |
| 15 | Trusted people hold assets with no second check | 10 of 30 | Independent reconciliation; flag when one person holds and records | Who gets custody |

Two of these bend in some industries: where prices are set by a regulator or a platform (pharmacy, courier,
insurance), the owner can't raise prices, only accept, refuse or exit; and "one missing input" is sometimes a
government queue, not a late supplier.

## What the interviews added

| Finding | From | Effect on the plan |
| --- | --- | --- |
| The candle maker reorders wax when 5 kg is left, and never checks cash first | O3 | The reorder point is a real parameter; the cash check is where BusinessOS adds something new |
| Full payment before work, after customers who paid half bargained later | O3 | A default for made-to-order products; ledger must handle advances |
| Report everything at first, then leave it free once trusted | O3 | Supports probation and trust levels (sprints 5 and 8) |
| First hire would be paperwork, then social media | O3 | The Employee Factory should suggest a records role early, not only a CEO |
| Can't use a computer; Hindi speaker; records are on paper | O3, O1 | Voice, Hindi and plain summaries are core for owners like her |
| Three lines of work in one business: classes, commissions, candles | O3 | Company Builder must handle mixed businesses |
| Anything touching production must be tested first | O2 (founder) | Supports idempotent, tested jobs in the engine |

## Rules and tests: where they go

**Approval rules (48 proposed).** Money and credit: 1, 3, 5 to 7, 14, 16, 25 to 27, 45, 47. Buying and stock: 8 to
12, 19, 20, 28 to 30, 34, 46. Platforms and ads: 15, 31, 42. Service scope and quotes: 2, 4, 13, 33, 41, 44. People and
safety: 17, 35, 36, 40. Legal, filing and records: 18, 23, 24, 32, 37 to 39, 43, 48. Clinics and no-shows: 21, 22.
Each rule's label (Sourced, Inference, Legal rule, Design rule) is in its report.

**Scenario tests (55 written).**

| Sprint | Tests |
| --- | --- |
| 3 | 1, 13; 36 if time allows |
| 4 | 2 to 12, 14 to 16, 23 to 27, 29, 30, 31, 33, 37 to 40, 55 |
| 5 | 47 (45 if the permission layer is ready) |
| 6 | 20, 44, 46 |
| 7 | 17 to 19, 28, 32, 34, 35, 41 to 43, 51 to 54 |
| 9 | 21, 22, 45, 48 to 50 |

**Proposals that need a decision** before any code (D16; sprint 4 unless noted):

1. An "act and report" approval level between allow and approve.
2. Limits that can be quantities, not only money.
3. Separation of duties: the person who holds an asset can't approve its count.
4. Money held for customers kept out of "cash left" (the ledger category belongs in **sprint 2**).
5. A rule change re-checks open work, not only new work.
6. Contact details hidden from staff and contractor roles (sprint 5 or 8).
7. Finance shows a new limit against monthly income when the owner sets it (from O3; sprint 4 or 5).

## What we still don't know

1. Real rupee limits for staff spending, refunds, discounts and credit. One owner gave two figures; none of the 265
   public stories gave any.
2. How owners close the day: cash, UPI, cash on delivery, khata.
3. What would have to be imported: Tally, Vyapar, notebooks, WhatsApp.
4. Whether owners would let an AI employee message customers, and which messages.
5. First-hand accounts from Indian chemists, truck owners, CAs, distributors, clinics and repair shops.

The sprint 8 usability test should start with question 1. One conversation with a CA who serves many small
clients would answer questions 2 and 3 for dozens of businesses.
