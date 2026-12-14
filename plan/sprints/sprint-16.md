# Sprint 16: A page for the business (draft)

**Status:** draft of 2026-12-14. The goal is agreed (D92), the order of 16 to 19 and the details below are not. When sprints 16 to 19 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** should. The order of 16 to 19 is decided after the next demo. **Size:** about 46 hours. **Ready by, at the latest:** Tuesday, 26 January.
**Goal:** customers find the business on a page of its own, ask or order there, and it comes in like any other work.
**Checkpoint:** somebody who does not know us opens the page of a sample agency on a phone and asks for something. Minutes later the quote waits for
the owner. The client opens the link in the answer, reads the quote and says yes.

**Who asked for it:** all three. Owner 1 wants an app and later a website where customers buy. Owner 2 wants a place where clients see their quotes.
Mohit wants employees who build an app for the business, connected with ours.

**Why this way:** AI employees who write software need a safe place to run it, tests and repairs. That is a product of its own. Here **our code makes the
page from a fixed pattern, and the AI only writes the texts.** So it cannot break, and it is real work (D59).

## What you will see at the end

1. **A page for each business that wants one:** name, what it does, offers with prices, pictures, how to reach it. The owner looks at it first and then
   switches it on.
2. **A web writer** as an AI employee: writes the texts from what the company knows, and proposes a change when goods or prices change.
3. **A form:** questions and orders land in the app, as an enquiry or as a sale that the owner confirms.
4. **A link for each quote:** the client reads it, says yes, or asks for a change.
5. **A door for an own website or app,** no matter who built it: sales, clients and questions come in through it.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S16-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 |
| S16-02 | Full stack | **The page from a fixed pattern,** with an address of its own | The owner sees it before anybody else. A test looks at every field: nothing from stock, money or customers gets out. A sample says that it is a sample | 9 |
| S16-03 | Full stack | **Small pictures** | Only real pictures, made smaller, without the place where they were taken; a limit for each company (tests) | 4 |
| S16-04 | Backend | **The web writer** | Nothing is published without a click. No invented prizes, customers or reviews. Prices come from the price list, never from the AI (tests) | 6 |
| S16-05 | Full stack | **Questions and orders from the form** | A limit and a trap for spam. They land as an enquiry or as a sale to confirm. Tricky texts do nothing (tests) | 6 |
| S16-06 | Full stack | **The link for a client** | It cannot be guessed, shows only this quote, and ends with it. "Yes" and "I want a change" do the same as the buttons of the owner (tests) | 7 |
| S16-07 | Backend | **The door:** an address and a key for each company, with one page that explains it and an example | The key can be taken back. Wrong data is refused in plain words. A limit for each hour (tests) | 7 |
| S16-08 | Full stack | How many looked, and how many asked | Nobody is followed, no cookies | 3 |
| S16-09 | Review | Tried on the real address; demo script, report | CI green | 3 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **May something of a company be public?** Until now nothing leaves the app | Yes, but only this page, only after a click by the owner, and it can be switched off at once |
| **Does an order from the page count at once?** | No. The owner confirms it, then stock and money change |
| **Can customers pay on the page?** | No. Real payments come after the competition |
| **Own address with the name of the business?** | Later. First an address under ours |

## Builds on

Enquiries and quotes (`packs/client_work`), sales orders (`packs/inventory/sales.py`), hiring from ready jobs (`hiring_data/`). It needs the open address from
sprint 15.

## Cut first

How many looked, then pictures, then the door.

## Not in it

A page where the owner moves boxes around; a shop with a basket and payment; software written by an AI; chat on the page.
