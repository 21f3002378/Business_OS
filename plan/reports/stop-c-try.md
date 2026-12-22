# Stop C: try list (about 40 minutes)

You try the video team on your own company with your own video. Nothing leaves the app: you send every message yourself.

## Before you start (5 minutes)

1. Stop the old backend, worker and media worker. Start them again: PostgreSQL, Redis (WSL), the backend, one worker, one beat, and the media worker (`-P solo -Q media -c 1 -n media@%h`). Run `flask --app wsgi db upgrade` once (new migrations: video cuts, video reviews).
2. Open your own video company. In the company, say yes to using AI for it (D68). Hire the Video editor (Ishaan) if the page offers him.
3. If a post says "not tested yet", it waits for the measuring of that post. The report says which.

## The try (30 minutes)

1. **Order.** Write a request for a talking-head video in the Receptionist chat or the order form. Say what you want: length, pace, what must stay, what must go.
2. **Your video.** Put in your own talking-head video of 5 to 30 minutes (Files on the order, or `flask --app wsgi media-add`). Wait for "ready to read" (words and parts).
3. **Doubts.** Read the doubts message. Answer it in the box on the order.
4. **The plan.** Open "The cut". Read the plan card. Press Change once and write one sentence. Read the new plan. Press Approve.
5. **The cut.** Watch the preview. Look at the sections, the checks and the captions.
6. **Client view.** Press "Client view" and open it. Walk through it like your client: "Looks good" for some sections, "Change something" for one (a second, a kind, a few words).
7. **Pasted comments.** Paste a made-up WhatsApp message with two or three comments (one with a time such as 2:15). Wait a minute. See the notes with "(pasted)".
8. **Round 2.** Press "Give round 2" and watch the new cut come. Say if the change list was right.
9. **The OK.** Make every section "Looks good", press "Approve all", then "Write down the client's OK". Wait for the final file.
10. **The delivery.** Read the message that comes with the files. Download the SRT, the timeline and the delivery notes. Press "I sent it". See that the bill is made.
11. **Your editor.** Open the timeline (`.otio` or `.edl`) in DaVinci Resolve or Premiere. Does it open, and do the cuts match?

## The three drafts (5 minutes)

Open `plan/drafts/office-panel-a.html`, `-b.html`, `-c.html` in your browser (also on your phone, small and large). Choose one, or say what you take from each. Nothing in the app changes until you choose.

## What to tell me

For every step: worked, did not work, or confusing. Write down what the AI cut that it should not have cut, and what it kept that it should have cut.
