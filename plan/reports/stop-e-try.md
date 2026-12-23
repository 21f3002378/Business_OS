# Stop E: try list (about 45 minutes)

You try the new parts of group 6 on your own company: questions about your numbers, Aditi's weekly look and teams, the social media team, a post
of your own, and versions. **Nothing leaves the app:** the app sends and posts nothing. You copy a text and post it yourself. Only when you allow
the AI does a text go to the AI service to be read (D68).

Each part says what it costs in credits. All parts together cost about **30 credits**. The app shows the price before every paid press.

## Before you start (5 minutes, 0 credits)

1. **Stop the old programs.** Close the windows of the old backend, worker, beat and media worker. The old backend on port 5000 still runs old
   code (it made the 500 errors of sprints 46 and 47). Check that nothing answers on http://127.0.0.1:5000 any more.
2. **Start again,** each in its own window (the commands are in the repo `README.md`, steps 2, 4, 5 and 7):
   - PostgreSQL (it runs as a Windows service) and Redis: open a WSL Ubuntu window and leave it open (`wsl -d Ubuntu`).
   - In `backend`, once: `flask --app wsgi db upgrade` (new tables: the analysis answers and sheets, Aditi's cards, the social plans and posts,
     the versions).
   - The backend: `flask --app wsgi run --debug`.
   - One worker: `celery -A wsgi.celery_app worker -P solo -Q interactive,background -l INFO`.
   - One beat (only one): `celery -A wsgi.celery_app beat -l INFO`.
   - The media worker: `celery -A wsgi.celery_app worker -P solo -Q media -c 1 -n media@%h -l INFO`.
   - The frontend: `npm run dev` in `frontend`, then open http://localhost:5173.
3. **Allow the AI** if you want the real AI: **Control → This company**, the AI part. Without it the AI parts wait and say so.
4. **Start the weekly look:** **Control → Decisions**, press **Start the weekly look** (your company was made before it existed, D281).
5. Look at your credits on **Money**. Add some if you have fewer than 40.

TODO-CHECKPOINT: one line on Nikhil (Post writer): his last exam run gives 19 or 20 of 20 and he is offered as AI, or he stays "for a person"
and the texts of the week's pack wait for a person.

## Numbers (7 minutes, about 6 credits)

1. **Money → Numbers and questions.** If Tara is not there, press **Add Tara**.
2. Ask Tara **three questions of your own business** (2 credits each), for example "Which client brings the most money?". Read the answer, the
   chart, and press **Show as a table**.
3. On one answer press **Download as Excel** (0 credits). Open the file: the table and a chart.
4. Read the price card under **Prices**, if there is one (0 credits to read). Do not press **Change the price** unless you really want it.

## The weekly look and teams (8 minutes, about 3 credits)

1. **Control → Decisions**, the part "From Aditi this week": press **Look now** (about 1 to 2 credits). Wait a minute. Read Aditi's cards: is the
   reason right for your company?
2. **Office**, press **Open catalog**. Drag a team that is not the social media team onto a room (on a phone: press the team, then press the
   room). Read the team card. Close it without pressing **Add these**.
3. In the catalog, ask Vikram "Which teams does a video studio need?" (press **Add Vikram** first if he is not there; 1 credit a question).

## Posts (10 minutes, about 8 credits)

1. **Office → Open catalog.** Drag the **Social media team** onto a room (or press it, then press the room). On its card press **Add these**
   (about 1 credit: Pooja's first-week list). Now the menu has **Posts**.
2. **Posts → Settings:** where you post and how many posts a month, the goal, your hashtags, your contact line. **Save**.
3. **Posts → What Zoya may use:** switch **May be posted** on for two of your finished works (a client's work is never used without this switch).
4. **Posts → Plan:** press **Plan the month** (about 2 to 3 credits). Read the plan and "How Zoya planned". Tick the posts you like, then
   **Use this plan**. If the plan asks the video team for new short clips, they cost a few credits more, like any clip order.
5. **Posts → This week:** press **Make this week's pack**. Each text has **Copy** (Nikhil writes a text for 1 credit). Press **I posted it** on
   one (the app does not post; you do). Try **Download all**.

## Your own post (10 minutes, about 14 credits)

1. **Control → Team**, part "Your own posts": press **Make your own post**. Fill the four parts:
   - **The job:** a title, the department, one line of what it does ("Reports to" is chosen by the app);
   - **What it does:** tick one or two kinds of work, for example sort a message, then write a reply;
   - **What it knows:** up to 10 short lines about your business;
   - **Your examples:** five messages of your own business with the right answer. Use made-up names.
2. Press **Save**. Nothing works yet.
3. Press **Test with my examples** (10 credits, shown first), then **Yes, test it**. About a minute. Read each example's line.
4. 5 of 5 right: press **Add as AI (on probation)**. Fewer: read why, press **Change it**, or **Mark a person**.
5. In the **Office**, open its desk. Under **Give it a message** paste a message, then press **Ask Aditi to give it this** (about 2 credits). Read
   the task card: the sort, the reply with **Copy**, and "Version 1 of your own post".

## Versions (3 minutes, 0 credits)

1. **Control → Workflows**, the quote: press **Make your own version**. Change "Follow up after" from 7 to 5 days. Read "What changes". Press
   **Save as version 2**.
2. Press **History**, then **Go back to version 1**. It makes version 3, the same as version 1.

## What to tell me (2 minutes)

For every part: worked, did not work, or confusing. Which words or cards should change? Is the own-post form easy enough for a beginner? Did
anything cost more credits than it said? Then: **push all branches of group 6 (sprint-44 to sprint-47) and merge sprint-47 into main when CI is
green?**
