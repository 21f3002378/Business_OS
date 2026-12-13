# Owner interviews: workflow cards and assumption table

**Interviews:** 3, recorded on 2026-12-12 (S1-16, design-v3 §13). **Cards written:** 2026-12-13.

**Privacy.** The recordings and transcripts stay on Mohit's laptop and never go into this repository (decision
D16). Owners appear as O1, O2 and O3, with no names, places or family relations. Transcription ran locally with an
open-source speech model. Hindi was transcribed in Hindi; quotes below are the agent's English translation.

**How strong this evidence is**

| Owner | Who | Language | Weight |
| --- | --- | --- | --- |
| O1 | Retired home tailor; stitched clothes for neighbours about 20 to 25 years ago, for one or two years | Hindi | Weak: a past side activity, recalled |
| O2 | The founder of BusinessOS, interviewing himself; no business running yet | English | Weak: a founder's view of his own product, not an owner's routine |
| O3 | Artist who teaches painting, takes commissioned paintings and has started a decorative candle line; two helpers | Hindi and English | Strong: a running small business, close to the candle scenario |

Only O3 is a running business. design-v3 §13 asks for 3 to 5 conversations with owners; two more with running
businesses (ideally a trader and a service firm) would make the assumption table much firmer.

## O3: artist with three lines of work (classes, commissions, candles)

| Field | What the owner described |
| --- | --- |
| **Business** | Teaches traditional painting (Tanjore, Madhubani, Kalamkari, relief art) to children and women for a monthly fee (18 years); takes commissioned paintings (2 to 4 years; about one order a month, each taking 20 to 25 days, sometimes 1 to 2 months); makes decorative, art-based candles (new; some sold around Diwali). Income about ₹10,000 to ₹15,000 a month; 2 to 4 customers a month |
| **Trigger** | A contact sees her WhatsApp status and asks for a painting, a class or a candle; or stock runs low |
| **Steps and who** | Order noted in a paper diary with a promised date (O3) → she aims to finish in half the promised time → helpers knead clay, make cones, wash brushes, prepare boards and paint the base coats; O3 does the shading and finishing → sale through contacts |
| **Information and tools** | Diary for orders; a notebook for stock; WhatsApp status (works best), Instagram and YouTube (little benefit); a video app her children taught her; no billing software, no Tally, no accountant; her son helps work out costs |
| **Stock** | Reorders wax when about 5 kg is left; buys from the local market, or Amazon when the market is out. Stock built up to meet customer requests has not sold yet, so money sits in it |
| **Decision points and limits** | Full payment before work starts, after customers who paid half bargained later. Would give a helper or assistant up to about ₹10,000 a month and up to about ₹5,000 for advertising, "less is best". She then noted that together this is more than she earns, so she wants someone cheaper |
| **What went wrong** | Half-payers bargained over the rest. Repeat students pay fees on the 10th or 15th instead of the 1st to 5th, and she is unsure whether the fault is hers or the parents'. A helper ignored her instructions, so wax had to be re-melted again and again, wasting electricity and wages. Helpers slow down or take leave when work piles up, and work better when she works beside them |
| **Recurring routines** | Orders written down as they come; stock checked when material is nearly finished; monthly fees |
| **Hardest part** | Paperwork (likhapadi): "this I find very difficult, and I can't understand it"; also managing the helpers |
| **First thing to hand over** | Paperwork first: "put everything of mine in order". Then social media |
| **Never without asking** | At first, tell me everything: what you did, what has run out, what you are posting. "Then a time will come when you are trustworthy, and I will leave it free" |
| **How she'd check** | For social media she would look herself. For records: "I don't have any idea ... I don't know the computer" |
| **One breath** | "I am an artist. I do customised work, I teach, and I sell" |

**What becomes what (design-v3 §13)**

| From the card | Becomes |
| --- | --- |
| Reorder at about 5 kg of wax | A candle archetype parameter (weight-based reorder point) and scenario test data |
| Full payment before work | A default policy for made-to-order products: no production before full payment, unless the owner approves |
| Half-payment bargaining | Scenario test: an order with a 50% advance and the balance unpaid at delivery |
| Helpers' tasks | Human task view (sprint 7): tasks for people who won't use an app |
| Trust ladder | Probation and trust levels (sprints 5 and 8): "report everything" first, then fewer reports |
| Budget above income | Finance check: show a hiring or advertising plan against monthly income before it is approved |
| Three lines of business | Company Builder must handle a mixed business (sprint 6) |
| Hindi, no computer | Hindi voice and plain summaries (sprint 8) |

## O1: home tailor, about 20 to 25 years ago

| Field | What the owner described |
| --- | --- |
| **Business** | Stitched blouses and children's clothes at home for women nearby, 2 to 4 garments a week, for one or two years; had learned stitching and embroidery earlier |
| **Trigger** | Neighbours brought cloth |
| **Steps and who** | She did everything alone. Thread and needles from a nearby shop. Worked 2 to 3 hours a day, between sending the children to school and their return |
| **Money** | The sewing machine cost about ₹300; the work roughly paid for it |
| **Decision points** | Never gave the machine to anyone; a relative did repairs |
| **What went wrong** | Her eyesight weakened and she could no longer thread the needle; then the family moved and she stopped. She could not find anyone to help: nobody nearby knew how to run a machine |
| **Advice to someone starting** | "Start by talking with love and taking less money, so people come to you. Then do good work." If the work isn't good, the shop closes. A tailor nearby had to close and now sells vegetables |

**What it adds:** the "owner is the system" problem in its simplest form: one person's eyes and hours are the
business. Too small and too long ago to set defaults.

## O2: the founder's self-interview

| Field | What he described |
| --- | --- |
| **Business** | BusinessOS itself, not yet running: software (a subscription or credits) that lets people run a business with AI employees. He expects to be its first customer |
| **Why** | Friends and family with business ideas dropped them because they couldn't find the right people, and didn't write their ideas down. Small shops can't hire an analyst; hiring people means background checks and training |
| **Who it is for** | Owners who don't know technology: a small shop in an Indian village, an older owner who can't adapt quickly |
| **First hire** | A virtual CEO to talk to; then a technology officer and a developer team |
| **Never without asking** | Drastic changes, for example moving everything to a tech stack he doesn't understand yet; anything pushed to production or any SQL query, unless it has been tested thoroughly first |
| **Spending** | "I actually don't know"; would ask the CEO, who decides with the CFO |
| **Earlier experience with agents** | An agent he built for a 25-question web task did not understand what he wanted; he ended up writing the code himself |
| **Security** | Would hire an AI security employee to check for misuse and attacks |

**What it adds:** requirements for the engine (tested, idempotent changes) and a vision statement for the pitch.
It is not evidence about how owners work, so it does not count towards validating assumptions about owners.

## Assumption table (first version)

"Confirmed" means O3 described it without being prompted with it, or two owners agree. Public research
(reports 1 and 2) is shown separately, because it is secondary evidence.

| # | Assumption in the design | Interviews | Public research | Status |
| --- | --- | --- | --- | --- |
| A1 | Owners keep stock, orders and money in their head, a diary or WhatsApp, not software | O3: diary and notebook, no billing software | WhatsApp in about 17 cards; Tally only on a vendor page | **Confirmed** (1 owner) |
| A2 | Restock is the right hero flow: detect, price, check cash, ask the owner | O3 reorders at 5 kg left, buys from market or Amazon; never checks cash | Candle, food, electronics cards follow the same steps | **Partly confirmed**: the cash check is missing today |
| A3 | Owners will name a spending limit when asked | O3 gave two figures, then doubted them against her income; O2 "don't know" | No owner in 265 cards gives one | **Unclear**: ask in onboarding, and show the figure against income |
| A4 | Owners want approval before actions, then less of it as trust grows | O3's own words; O2 wants to approve big changes | Salon authority ladder (S2) | **Confirmed** (1 owner) |
| A5 | The first useful AI employee is a CEO | O2 only | Report 2: a clerk, not a strategist | **Unclear**: O3's first hire is paperwork |
| A6 | Owners can read dashboards and type | O3 can't use a computer; both Hindi speakers | Not covered | **Wrong for some owners**: plan for voice and Hindi |
| A7 | One company has one line of business | O3 runs three | LD6, DY2, TR4 are mixed | **Wrong for some owners** |
| A8 | Customers pay part now and part later | O3 had trouble with exactly this, and now takes full payment | RT3, W4, khata cards | **Confirmed** as a problem |
| A9 | Owners can judge an AI employee's work from its records | O3 cannot check records herself | Not covered | **Wrong for some owners**: the profile must explain work in plain words |

Update this table after the next interview, and record any requirement change in `decisions.md` (design-v3 §13).
