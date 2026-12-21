# Mohit's own try: a video editing company (2026-12-17, after review 3)

Mohit signed up as a new owner, chose **no sample**, and described a **video editing company** (clients send raw footage; the company edits it to their wish). This is what he saw, in his order, and what it means. Nothing is built from this yet: the next group is planned from it (see also [vision.md](../vision.md) and the [role atlas](../research/company-roles-agent-plugin-atlas.md)).

## What he saw

1. **Onboarding questions did not fit.** One asked "do you make what you sell (production)?". A video editor sells a service. Work on a file (a video) is still a service, so the question should read as service, not production.
2. **The office had only three AI employees:** Aditi (CEO), Kabir (Sales), Rohan (Finance), plus the people he added by hand. No reception, no editing, no delivery, no analyst agent that does real work.
3. **Aditi did not know the company.** Her first answers were the help refusal ("I could not answer this in a way I can be sure of"). Cause: the AI is not allowed for a real company until the owner presses *Allow* under Control, This company (D68). He found it only after several tries. Even after Allow she said "I do not know what your company is about" although the description was given at sign-up. **The CEO must always start with the company's own description.**
4. **"Add a video editing agent" ended in "nobody can do this yet".** There is no post for editing video, and none for a reception. When he described the flow in words, she offered an Analyst (AI) and, for reception and "editing department", plain **people** posts with free names.
5. **He found no way to add a role from the office.** He wants a visual way (see below).

## What he wants (his words, put in order)

- **A left panel in the office with every kind of post** (a catalog): drag a post onto a room, take a tile out, move or merge it. A **chart** (org chart) view of it, not only the drawing.
- **Plug-in agents:** scroll the catalog of all agents the platform offers, pick one with the mouse, drop it where it belongs, like a plug-in.
- **A research agent:** asked by the CEO, it looks for what roles a kind of business needs (here: video editing), and gives the report to **HR**, who proposes the people; the **CEO approves**; HR sets the roles up.
- **A reception (intake) agent and a portal:** the client opens a page (or API) and says "I want this video edited"; the receptionist asks the missing details, collects the order (and the money), and passes the files on to a **file-preparing agent**, then to the **editing** agent.
- **The flow he described:** reception (orders in a queue, money collected) -> order details saved in the database -> videos to editing -> editing done -> delivery department (the client collects the video) -> customer support for follow-up -> data to the CEO and to an **Analyst** who also finds the right prices.
- **Sales** sets the price the client pays and answers to the CEO; **Marketing** brings clients to the reception; **Finance** tracks every transaction; **Analyst** talks directly to the CEO.
- A video editing company is **fully virtual**: nothing physical to fetch.

## What it tells us for the next plan

| Finding | Meaning |
| --- | --- |
| Only a few real AI post templates exist | Build the posts one by one, each to perfection (Mohit: "they cannot fail in their jobs"). Order from the atlas, wave 1 to 3, with the video company's needs first: **Reception/Intake, Order desk (database), File preparer, Video editor, Delivery, Support, Analyst, HR, Researcher** |
| Business kind "services" has no sensible production question | Ask the production question only for businesses that make goods |
| CEO does not know the company | The company description and kind go into the CEO's facts from day one |
| Allow-the-AI is hidden | Ask once at sign-up, in plain words, with the price in credits (D68 stays: nothing is sent without the owner's yes) |
| No visual way to add posts | A catalog panel, drag and drop, an org chart (draft first, as in D90) |
| Free-named "people" posts | A post made by the owner from a form (role file) is already in the backlog as C1; this try is its first real case |

## Open questions for Mohit (for the planning session)

1. Should the reception be one agent that talks to the client on a **public portal** page (new: a page without a login), or first only inside the app, typed by the owner for the client?
2. Real video editing by an AI is not possible with text models alone. First version: the editing agent **prepares the brief, the cut list and the subtitles**, and a **person** edits the video (the worker page of the atlas)? Or a tool that edits (extra cost, extra work)?
3. Money collected at reception: only **written down** by the owner, as now (no real payment, D81)?
