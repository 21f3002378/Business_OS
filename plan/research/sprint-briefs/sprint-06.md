# Sprint 6 research brief: Company Builder and Company View

**Sprint focus (roadmap):** onboarding and Company Builder (Product Maker and Generic templates); Company View
with live status over SSE and delegation. **Checkpoint: Essential MVP complete.**

## The Builder must handle more than one line of business

The clearest new finding from the interviews: O3 runs **three businesses in one**. She teaches traditional
painting (Tanjore, Madhubani, Kalamkari and others) to children and women for a monthly fee, takes commissioned
paintings (about one a month, 20 to 25 days each), and has started decorative candles. Her one-line description:
an artist who teaches, takes orders and sells. Public cards show the same mix: a laundry that also does pickup
contracts (LD6), a dairy that also makes curd and ghee (DY2), a tour founder who sells through three channels
(TR4).

The Company Builder should therefore be able to produce one company with several offerings (a product line with
stock, a service with fees, commissioned jobs), not force a single template. If the Product Maker template cannot
do this, the generated company should at least name the other lines as departments or processes, and the
benchmark (sprint 7) should include a mixed business.

## What each industry gets from the Builder in this sprint

From report 1 and report 2 fit tables, with today's design:

| Group | Industries | What sprint 6 can give |
| --- | --- | --- |
| Product Maker template plus inventory pack | candles and handmade, food, food processing, 3D printing, retail and kirana, wholesale, electronics, printing and packaging, garment unit, metal fabrication, furniture (materials), pharmacy (reorder), optical (stock), jewellery (by weight), dairy, e-commerce | A full company that can run the hero flow |
| Generic template, process in sprint 7 | IT services, SaaS, marketing agency, construction, CA practice, law, real estate, insurance, events, travel, photography, movers, coaching, tailoring, laundry, solar | A generated company now; a running process in sprint 7 |
| Generated company only, with hard limits | salon, clinic, diagnostic lab, preschool, gym, driving school, cleaning, courier, trucking, hotel | A sensible org and approvals; their core records (appointments, memberships, fleet, rooms) are Future |

For the "generated company only" group, the Builder must add the hard limits automatically: clinical and lab
messages routed to the licensed person (rules 22 and 36), child-safety routing for preschools (rule 40).

## Company View: show delegation the way owners talk about it

Owners describe their staff by job, not by system role: O3 says "helpers", jewellers and garment units say
"karigar" (JW1, GM cards). Family members do real work without a title: O3's son helps her work out costs. The template's vocabulary file should carry these words, and the Company View
should show human helpers alongside AI employees, each with what they are doing now.

## Tests

Test 20 (salon front desk refuses 30% off), test 44 (aggregator cancellation cap warning) and test 46 (gym
extension and rate lock) need only a generated company and policies, so they can start here.

## From the interviews: the realism check

design-v3 §12 asks owners to mark a generated company keep, change or remove and to score realism from 1 to 5.
None of the three interviews did this, because the Builder does not exist yet. Do it in the sprint 8 usability
test, starting with a mixed business like O3's.
