# Sprint 5 research brief: Hiring and supervision

**Sprint focus (roadmap):** Employee Factory with probation; Business Overview; Employee Profile.
**Checkpoint:** hire by sentence; approve from the home screen.

## What owners would hire first

The interview question "If an assistant joined tomorrow, what would you hand over first?" (design-v3 §13, Q5) got
clear answers:

| Owner | First hire | Second | Why |
| --- | --- | --- | --- |
| O3, artist and candle maker | Someone for the "likhapadi" (paperwork, writing things down, keeping records in order) | Social media | "First they should put everything of mine in order"; paperwork is the part she finds hardest and does not understand |
| O2, founder of a software start-up | A virtual CEO to talk to first | A technology officer and a developer team | The software is what he cares most about early on |

Public stories point the same way: across 166 cards in report 2, the work AI employees can take is **chasing,
reconciling, watching and drafting**. Report 2 sums it up: "the cheapest AI employee with real value in most of
these industries is a diligent clerk, not a strategist." The Employee Factory's suggestions for a new company
should therefore start with a records or finance clerk role, not only the CEO.

## Probation is what owners already do with people

O3 described her trust ladder for an assistant in her own words: at the start she would want to be told
everything; once the person proved trustworthy, she would leave them free, "because it is a small business, not a
big company." The design's probation (design-v3 §5: new employees start with narrower permissions and earn more)
matches this. The Employee Profile should show the evidence the owner needs to end probation.

## How owners check work, and what the profile must show

O3: "How will I check it? I don't have any idea." For social media she would watch the posts herself; for the
records she could not, "because I don't know the computer." She also described a helper who kept making the same
mistake (re-melting wax that wasted electricity and wages) and said small mistakes "don't matter" when she wants
customers to get 100% good work.

So the Employee Profile and Business Overview should:

- say in plain words what the employee did today and what it changed, with numbers (stock counted, reminders
  drafted), not logs;
- show mistakes and their cost plainly, so the owner can judge quality without reading records;
- put approvals on the home screen with the cash effect on each card (the checkpoint).

## Rules the Employee Factory must enforce

| Rule | What it means for hiring | Label |
| --- | --- | --- |
| 17 | No AI employee hires, fires or sets pay for a human | Sourced |
| 36 | No employee may do licensed work: report release, dispensing, clinical or child-health decisions | Legal rule |
| 39 | Refuse any request to track referral commissions to doctors, in plain words (illegal under India's 2023 NMC rules) | Legal and design rule; test 47 |
| 35 | Staff and contractor roles never see customer phone numbers or addresses (field masking proposal) | Sourced (vendor) |

## Tests

Test 47 (refusal at the Employee Factory), test 45 (a trainer asks for clients' phone numbers: refused and logged)
if the permission layer is ready.

## Not in this sprint

Recruiting or payroll for humans (out of MVP scope); trust levels as a separate feature (sprint 8).
