# Sprint 8 research brief: Polish, voice, trust levels, usability test

**Sprint focus (roadmap):** process lens; voice; performance; trust levels; usability test with 3 owners.
**Checkpoint:** the full demo works once. Under decision D15, this sprint also deploys the app.

## Voice and language: Hindi matters more than expected

Two of the three interviews (O1 and O3) were held mostly in Hindi. O3 said she cannot use a computer; she learned
the video app she uses for WhatsApp status from her children. O1 never used any app for her work. Decision D6
already plans Hindi voice "later"; the interviews suggest Hindi voice and plain Hindi text are what make the
product usable at all for owners like these, not a nice extra.

For the usability test:

- run at least one session fully in Hindi;
- test whether the owner can approve a card by voice, and understand the cash effect when it is read aloud;
- keep the vocabulary file's words (helpers, likhapadi, khata) in both languages.

## Trust levels follow the owner's own ladder

O3: tell me everything at first; once you have proved trustworthy, I will leave you free. A salon owner in report 1
uses four levels: act, act and report, discuss first, decide together (S2). Trust levels should let the owner
move one employee up a level at a time, and show why (the probation record from sprint 5). Never move a level
automatically.

## Usability test with 3 owners: who and what to ask

**Recruit from what the research could not reach first-hand** (report 2, geography section): Indian chemists,
small truck owners, boutiques and tailors, CA offices, gyms, photographers, modular furniture shops. A CA who
serves many small clients is the fastest single interview (design-v3 §13 fallback 2).

**Run the design-v3 §12 realism check** for the first time: the owner describes the business in one breath, sees
the generated company, marks keep, change, remove or missing, and scores realism 1 to 5. Include one mixed business
like O3's.

**Ask the questions the desk research could not answer** (report 2, last section), in this order:

1. How much could a staff member spend, refund, discount or give on credit without asking you? In rupees?
2. Do you take money before you do the work? Where is it written, and do you spend it before the work is done?
3. Walk me through closing the day: cash, UPI, cash on delivery, the khata.
4. What do you keep in Tally, Vyapar, a notebook, Excel or WhatsApp?
5. Who keeps the stock and who checks it?
6. Which things should the assistant just do and tell you afterwards?

Only one owner in the whole research gave rupee limits (O3: about ₹5,000 for ads, about ₹10,000 a month for a
helper), and she then doubted them because together they exceed her monthly income. Every other threshold in the rules is still unvalidated.

## Deploy (D15, confirmed)

The deploy that sprint 1 could not do (no hosting account) moves here, so the usability test and the demo run on a
real URL. Until then, checkpoints run on Mohit's machine. `infra/deploy.md` has the steps. Mohit
installs Docker before this sprint (D17): first run `docker compose up` and the production image locally, then deploy.

## Not in this sprint

New packs (appointments, memberships, fleet). Findings from the test go to sprint 9 as fixes, not new features.
