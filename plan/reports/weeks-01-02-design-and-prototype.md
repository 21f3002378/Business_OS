# Weeks 1 and 2: design and prototype stage report

**Period:** design weeks 1 and 2 of the 12-week plan (design-v3 §14), finished with Mohit's approval of design v3
on 2026-12-11. Research continued into sprint 1 and finished on 2026-12-12.
**Written:** 2026-12-12, at the close of sprint 1.

## Summary

The design stage produced an approved product and technical design (design v3), a roadmap of 10 one-week sprints,
a decision log, wireframes for the three main views, and the coding rules. Coding started on time in week 3
(sprint 1). The owner research that design-v3 planned for weeks 1 and 2 happened later than planned, during
sprint 1, and grew much larger than planned: 265 public owner stories from 43 industries and 3 live interviews.
Two week-1 items are still not done: wireframes reviewed with two owners, and the Scenario Kit archetype files.
Neither blocks sprint 2.

## What the plan asked for, and what happened

| Week | Deliverable (design-v3 §14) | Status | Where |
| --- | --- | --- | --- |
| 1 | 3 interviews and workflow cards | **Done late** (during sprint 1). 3 interviews: a retired home tailor, the founder's self-interview, an artist who runs painting classes, commissioned paintings and a candle line | [research/interviews/owner-interviews.md](../research/interviews/owner-interviews.md) |
| 1 | Wireframes reviewed with 2 owners | **Not done.** The wireframes exist; no owner has seen them. Moved to the sprint 8 usability test | design-v3 §11; the live design document |
| 1 | Candle and service-firm archetypes | **Partly done.** The candle company exists as the `product_maker` template and its sample; the service firm is chosen (marketing agency, D2). The Scenario Kit archetype files are sprint 2 work, now with research to write them from | `backend/templates_data/`; [sprint-briefs/sprint-02.md](../research/sprint-briefs/sprint-02.md) |
| 1 | Assumption table updated | **Done** (first version) | [research/interviews/owner-interviews.md](../research/interviews/owner-interviews.md) |
| 2 | Remaining interviews | Replaced by public-source research (design-v3 §13 fallback 5): 265 stories, 43 industries | [research/](../research/) |
| 2 | Final schema with types and indexes | **Done** | design-v3 §9 |
| 2 | Final Employee Spec, template and pack formats | **Done** | design-v3 §3, §5 |
| 2 | Decision log | **Done**: D1 to D10 at approval; D11 to D16 since | [decisions.md](../decisions.md) |
| 2 | Mohit's approval | **Done**, 2026-12-11 | [README.md](../README.md) |

## The design in brief

**Product.** An owner describes the business in plain words; BusinessOS generates a virtual company with
departments, AI and human employees, an AI CEO, workflows and approval rules. AI employees do real work as tasks,
delegate to each other, and ask the owner before risky actions. The owner sees three views: Business Overview
("what needs me?"), Company View ("who is doing what?") and Employee Profile ("can I trust this employee?").

**Scope.** Essential MVP: the five central capabilities end to end for one product business (the candle maker),
plus company generation for any business, about 142 build hours. Simplified items (a service firm running a
process, voice, trust levels, process lens and others) only after the sprint 6 checkpoint. Out of scope for the
MVP: real money movement and real messages to outside parties; AI employees draft, the owner sends.

**Industry independence.** A universal core (company, members, tasks, contacts, ledger, events, audit) plus
capability packs (code, such as inventory) and templates (JSON configuration). The core never knows the industry.

**Architecture.** Flask 3, SQLAlchemy 2 and PostgreSQL as the source of truth; Celery with Redis carrying only
task ids; a scheduler tick and a reconciler; a model gateway with one live provider and three tiers; Server-Sent
Events for the live Company View; Vue 3 in plain JavaScript with PrimeVue. Decisions D1 to D10 record the reasons.

**Capacity.** 240 hours over 12 weeks: 40 for research and design, 160 for building, 20 for hardening, 20 for the
competition. The danger signs named in the design: the hero flow not working through the API by the end of
sprint 4, or debugging regularly taking more than a third of a week.

## The prototype stage

There was no separate clickable prototype. The design stage used **low-fidelity wireframes** in the live design
document (design-v3 §11): Business Overview with approval cards that show the cash effect, Company View with three
lenses (structure, live work, process), and the Employee Profile drawer with "What I can do" as the trust centre.

The first working prototype is the **sprint 1 app** itself: login, a sample candle company ("Sitara Candles
(sample)"), its org chart with AI and human tags, the employee list and profile drawer, and the four empty
Overview panels. It runs on Mohit's machine at http://localhost:5173. It proves the stack and the structure, not
the AI work; that arrives in sprints 3 to 6.

## What the research changed, and what it did not

The research did **not** change the design's core: the hero flow (detect low stock, price the restock, check cash,
ask the owner) is what owners in candles, food, 3D printing and electronics already do by hand. It **did** change
priorities and add proposals, recorded as input rather than requirements (D16):

- Approval policies are the heart of the product: owners in every industry keep the same decisions, and write
  rules after losses.
- The ledger needs a way to hold **money taken from customers before the work is done**, so "cash left" is honest
  (sprint 2 data, sprint 4 rule).
- The policy model may need four more shapes: "act and report", quantity limits, separation of duties, and a
  re-check of open commitments when a rule changes (sprint 4 proposals).
- Hindi voice and plain language matter more than the design assumed: two of three interviewees spoke Hindi and
  one cannot use a computer (sprint 8).
- One owner runs three businesses in one (classes, commissions, candles), so the Company Builder should handle
  mixed businesses (sprint 6).

## Gaps carried forward

| Gap | Why it matters | Plan |
| --- | --- | --- |
| No owner has reviewed the wireframes or scored a generated company | design-v3 §12 asks for a realism check by real owners | Sprint 8 usability test |
| Only one owner gave rupee limits; no public story did | Every threshold in the approval rules is still a guess | Onboarding asks each owner; the sprint 8 test asks first |
| No interview with a CA, distributor, clinic or repair shop | The public research is thinnest there | Sprint 8 recruitment |
| Model provider not chosen (D3) | Needed before sprint 3 | Mohit, during sprint 2 |
