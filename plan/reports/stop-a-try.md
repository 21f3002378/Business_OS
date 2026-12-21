# Stop A: what to try in 30 minutes

Sprints 30 to 33 are built, on the laptop. **Nothing is pushed or merged.** The last branch is `sprint-33`; it contains `sprint-30`, `31` and `32`.

## Before you start (5 minutes)

1. Restart the backend and the Celery worker, so that they run the new code. An old worker does not know the new kinds of work.
2. The database of this laptop is updated already. Anywhere else: `flask --app wsgi db upgrade` in `backend/`.
3. Choose a company that edits videos: your own test company, or describe one to Aditi ("I edit videos for clients, reels and films"). Steps marked **AI** call the real model (a few cents, inside your limits).

## What you can and cannot try as AI

| Post | AI or person | Why |
| --- | --- | --- |
| Receptionist (Meera) | **AI allowed** (since S34-02) | measured again on 2026-12-21: 22 of 22 (was 20 of 22; the bar is 21 of 22) |
| Studio lead (Dev) | **AI allowed** (since S34-02) | cases c03 and c20 corrected (D199), measured again on 2026-12-21: 20 of 20 in all four kinds (the hand-in check was 18 of 20) |
| Delivery manager (Sana) | **AI is allowed** | 20, 20 and 19 of 20 |
| Support agent (Kavya) | **AI is allowed** | 20 and 19 of 20 |

So the chain from the order to the brief needs you (or a person) at two points. If you say yes to my question at the end (two wrong cases), Dev can become AI too.

## The list

| # | Do this | You should see |
| --- | --- | --- |
| 1 | Team page: add the Delivery manager and the Support agent as AI | Both are offered, with their exam result. Receptionist and Studio lead say "for a person" |
| 2 | Clients: write an order as a client would (a few lines in a mix of English and Hindi), and make a quote and say the client said yes | The job exists. Work is given to the editor (a person) |
| 3 | The editor's login: open My work, start, hand in with a link | A brief, the details without any amount, the checklist, a link field |
| 4 | Accept the last piece of the work (as owner) | **Delivery manager**: a message for the client is ready on the enquiry card, "Delivery and changes". **AI** |
| 5 | Copy the message, press "I sent it" | The state is "Sent". Nothing was sent by the app |
| 6 | Press "Paste the client's answer": paste `Looks great, but please make the music calmer` | It is sorted: "It sounds like the client wants changes". The job does not move yet |
| 7 | Press "Give the changes to the editor" | The editor has a new piece "Changes, round 1", with the client's words |
| 8 | Do the round again, and paste a second change wish | Round 2 goes to the editor. A third round asks: free, or an amount for the last bill |
| 9 | Paste `I am not happy, I want my money back` as an answer | "The client sounds unhappy. Please read it yourself." No AI text is written |
| 10 | A delivery that was sent and not answered for 3 days | At 10:00 the Delivery manager writes a reminder for the client; the card shows it. (Hard to try by hand: I checked it in tests with made-up days) |
| 11 | Clients page, **Paste a message from a client**: choose the client, paste `Where is my video?` | The Support agent answers from the job ("going on, 2 of 6 steps done"), with Copy and "I sent it" |
| 12 | Paste `Please give me my money back` | "A refund wish"; "Please read this yourself. The AI wrote no answer." |
| 13 | Paste a question that the records cannot answer (`Do you work on Sundays?`) | "The records do not answer this. Please answer it yourself." The AI makes nothing up |
| 14 | Open the page on your phone (390 px wide) | No sideways scrolling, buttons are easy to press |

## What I could not check

- The chain with a real model from the order to the invoice: I checked each post alone with Claude Haiku 5.5 (exams) and the whole chain with the stand-in model in tests and in the browser.
- The reminder after three days was checked in tests and with a made-up sent day, not by waiting.

## Questions for you

1. Push all branches of group 5 and merge `sprint-33` into `main` when CI is green?
2. The Receptionist is at 20 of 22 and the Studio lead's hand-in check at 18 of 20. May I correct the two wrong cases of the Studio lead (c03 and c20) and measure it once more (about 1.5 cents)? For the Receptionist: what is your choice, more measuring (about 5 cents) or leaving her for a person?
