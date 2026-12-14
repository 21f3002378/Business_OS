# Sprint 15: Online, with real owners (draft)

**Status:** draft of 2026-12-14. The goal and the place in the plan are agreed (D92), the details below are not. When sprints 14 and 15 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** must. **Size:** about 48 hours. **Ready by, at the latest:** Wednesday, 20 January.
**Goal:** the app is on the internet, and two owners use it for their real business.
**Checkpoint:** Owner 1 writes down a real day, and Owner 2 makes a real quote, each on their own device, without us in the room.

**The time is agreed** (D92, changes D77). But **it costs money every month,** about $5 to $15 (a guess). Mohit sees the real prices when sprints 14 and
15 are planned, and nothing is ordered before a yes to them. Between the two sprints Mohit opens the account and pastes the keys, about 30 minutes.

## What you will see at the end

1. An address that everybody can open, and a login for each owner, made in your control room.
2. The app on the home screen of a phone, with a **notice when something waits** for the owner.
3. **"What happens with my data"** in plain words, all own data as a file, and "delete everything".
4. Goods, stock, sellers and prices **from a table,** and one button to undo an import.
5. **"Report a problem"** on every page. It lands in your control room.
6. A message to you when the app does not answer.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S15-01 | Plan | Mohit's answers, the real prices, and a yes to them | Nothing is ordered before | 1 |
| S15-02 | Infra | **The server:** web, worker, beat, database, Redis, as in [deploy.md](../../infra/deploy.md). A second Claude key with its own limit | The health page says ok three times. Only Mohit pastes the keys. The limits are the ones Mohit named | 6 |
| S15-03 | Infra | **Copies every night on the server,** and a safe way to bring in a new version and to go back | A copy is put back on a second place. A new version loses no work that is running | 5 |
| S15-04 | Infra | **Watching:** errors are collected without the texts of the owners, and Mohit gets a message when the app is down | Both tried once on purpose | 4 |
| S15-05 | Full stack | **Data of the owner:** the text about it, everything as a file, delete everything | The file opens in Excel. After deleting, a test finds nothing of this owner any more, except what the law wants us to keep. `conventions.md` names this one exception from "records are never deleted" | 7 |
| S15-06 | Full stack | **Import** of goods, stock, sellers and prices, and undoing an import | It shows everything before saving, as today with customers (tests) | 7 |
| S15-07 | Full stack | **Home screen and notice** | Tried on an Android phone and on an iPhone. The notice names no amounts. Approving still happens in the app | 6 |
| S15-08 | Full stack | **Speaking and listening in a real company,** after its owner agreed to it | It says where the sound goes, also on an iPhone, where it is Apple | 2 |
| S15-09 | Full stack | **"Report a problem"** | Page, time and text arrive; no records of the business | 2 |
| S15-10 | Review | Everything once on real phones | A list of what was repaired | 2 |
| S15-11 | Review | **The first day with each owner:** 45 minutes together, one page of help, then alone. A short look every day in the first week | Each owner writes something down on four days of the first week | 5 |
| S15-12 | Review | Report | CI green | 1 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **Which limits does the server get?** | Mohit decides. My proposal comes with the numbers from sprint 13 and 14 |
| **An own address with a name?** | Only if Mohit wants it, it costs extra each year. The free address of the server is enough for the owners |
| **May the AI read the real records of the two owners?** | Each owner decides in the app (D68). Everything important also works without |
| **Speaking in real companies?** | Until now only in samples (D80). Owner 1 needs it. Yes, after the owner agreed, in the same way as for the AI |
| **E-mails for a lost password?** | That needs an own address with a name. Until then Mohit makes the link in the control room |
| **Docker on the laptop first?** | Not needed. CI builds and starts the same image on every push, and the laptop has little memory |

## Builds on

`infra/deploy.md`, the job "Production image" in CI, the import of customers and bills (`services/importing.py`), the agreement for the AI
(`services/agreement.py`).

## Cut first

The notice on the phone, then the import of prices. **Never cut:** copies every night, the page about the data, deleting.

## Not in it

Open sign-up for everybody: new owners come by invitation, until we know that it holds. Real payments. An app from an app store.
