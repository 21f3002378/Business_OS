# Sprint 3 research brief: Engine

**Sprint focus (roadmap):** tick, dispatcher, Celery queues, workers, atomic claim, retries, reconciler;
model gateway with one adapter; runtime and tools; Inventory Manager. **Checkpoint:** Inventory Manager's
report is correct; a job delivered twice runs once.

**Why research matters here.** The engine is mostly technical, but two things in it carry owner value from the
first day: **schedule triggers** (dated obligations are problems 11 and 13) and the **Inventory Manager**
(problem 3, one missing input stops the work).

## What the Inventory Manager should report

| Report line | Evidence | Scenario test |
| --- | --- | --- |
| Items at or below their reorder point (usage per week × lead time + buffer) | H2 (wax 20 lb/week, 2-week lead time, reorder near 60 lb); O3 reorders at about 5 kg left | Test 1 |
| A slow mover at low stock creates **no** task | H2 | Test 1 |
| Buildable quantity per product, naming the **single blocking input** | SE1, SE2 (300 oscillators blocked $170,000 of orders) | Test 13 |
| Days of cover per item, against a rule such as "7-day average × 90 days" | EC5 (a seller rebuilt with that rule after losing stock) | — |
| After a short delivery, which open orders are now at risk | MF2 (100 tonnes ordered, 60 delivered) | Test 25 (sprint 4) |
| Stock ageing, and later expiry against the return window | W1, PH4 | Test 27 (needs lot fields) |

Owners do this today from memory or a notebook (O3: "when it's about to run out, when 5 kg is left, I order
more"). The report should use the owner's words for items and units (the template's vocabulary file).

## Schedule triggers worth having from the start

Dated obligations caused real losses in the research. The trigger engine should handle at least:

| Trigger shape | Evidence |
| --- | --- |
| Fixed day of month (GST on the 11th and 20th; internal cut-off on the 7th) | CA1, CA2 |
| Lead-time alerts before a deadline (renewal in N days; second alert closer in) | IN5, PS3, test 36 (e-way bill: alert, then a second alert at 2 hours) |
| A "stage age" alert when something has waited too long | SO1, SO4 (solar approvals stuck past limits) |
| Weekly routines owners named (next-day load check, Monday stock check) | PR5, report 1 card set |

Creating the task is enough in this sprint; the playbooks that act on them come in sprint 4.

## Engine safety, from the interviews

The founder's self-interview (O2) gave two hard rules for any agent that changes real things:

- "If a code is pushed into production, or some SQL query is going to be run by the agent, it should be very
  very tested earlier." That supports the design's idempotent jobs and the "a job delivered twice runs once"
  checkpoint: a retried job must never apply a change twice.
- An earlier agent he built "was not able to understand what I was actually wanting" and kept trying. Tools
  should fail plainly, and the runtime should stop after a bounded number of retries rather than loop.

## Model provider (decision D3)

D3 must be settled before this sprint starts, with a key in `.env` (S1-17). The research does not change the
design: the gateway makes the choice reversible. It does suggest that most employee work is routine (chasing,
reconciling, watching, drafting; report 2), so a cheaper tier can serve most tasks and a stronger one the CEO's
consolidation (design-v3 §7, tiers).

## Tests to write this sprint

Tests 1 and 13 (report 1), plus the trigger tests above. Test 36 (truck e-way bill) needs only a trigger and a
task, so it can run here as a generality check if time allows.

## Not in this sprint

Approvals, policies and the Restock playbook (sprint 4). Messages to outside parties stay drafts in every sprint
of the MVP (design-v3 §1).
