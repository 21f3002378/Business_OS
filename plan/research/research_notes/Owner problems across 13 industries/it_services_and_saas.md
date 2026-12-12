# IT services firms and SaaS product companies: real operator stories as workflow cards

Scope note: every card below comes from one page that was opened and read in this session. No story is merged with another. Personal names are left out; businesses are described by type, size and country. Quotes are verbatim from the page as extracted, under 25 words, at most two per card.

How the sources held up (this matters for the report writer):
- Reddit (www and old.reddit.com) could not be reached by the fetch or search tools in this session. Indie Hackers posts returned HTTP 403, and so did a ChannelE2E billing article, a Medium SaaS hiring story and a YourStory interview. None of those are used. So the evidence leans on Starter Story interviews, MSP-vendor blogs that carry first-person owner accounts (GiantRocketship, NinjaOne, Syncro), founder blogs and dev.to.
- Several cards predate 2020 or describe events from before 2020. Each one carries a **[pre-2020]** flag.
- Starter Story and vendor-blog profiles are self-reported and partly promotional. Where the figures could not be checked, the card says so.

---

## Q1. Which recurring operational episodes go wrong: what started each, who did each step, how was it handed over, and what did it cost?

### Takeaway
In IT services the episodes that repeat are getting paid: late payers, break-fix clients who pay 30 to 90 days late, unpaid offboarding hours and unpaid out-of-scope work. Next come bad-fit clients who eat the owner's time, then bench and hiring swings. In SaaS they are support load that drives churn and founder burnout, fragile reliability, failed card payments (involuntary churn), and (in India) the plumbing for collecting recurring payments. In nearly every story the owner personally spots the problem, decides what to do, and writes the new rule.

### Cited Findings

#### IT SERVICES CARDS (8)

**Card IT-1: Offboarding a departed client eats unpaid hours**
- **Source:** [GiantRocketship blog, "Defend Yourself from Abusive MSP Client Offboardings"](https://giantrocketship.com/blog/defend-yourself-from-abusive-msp-client-offboardings). First-person MSP owner blog post, 31 March 2025.
- **Business:** Managed service provider. Size and country are not stated.
- **Trigger:** The client leaves for another IT firm, and the MSP has to hand over the environment.
- **Steps:** (1) The MSP hands over credentials, environment documentation and an overview, and holds a handoff meeting. (2) The incoming MSP asks for repeated further meetings and wants to be "spoon-fed". (3) The client expects the outgoing MSP to keep helping as "good customer service". (4) After "a few too many unpaid hours", the owner steps in and sets firm boundaries.
- **Information and tools used:** Password records, environment documentation, the MSP agreement, RMM agents, monitoring software, custom scripts, backup data, and offboarding logs and confirmation emails.
- **Decision points and limits (rules the owner set afterwards):** Offboarding duties are defined in the contract. Post-handoff help is billed hourly and paid upfront. Handover meetings are capped at 1 to 2 hours. Only client-specific documentation is shared; internal SOPs and scripts stay with the MSP as its intellectual property. Proprietary tools are removed on handoff day. Offboarding waits until outstanding balances are paid. Backups are deleted after a set period unless the client prepays for longer retention. Every offboarding activity is logged.
- **What went wrong and its cost:** Unbilled engineer and owner hours. The page gives no figure for hours or money.
- **Recurring routines:** None stated beyond logging each offboarding.
- **Owner's own words:** "Your setup is your intellectual property."

**Card IT-2: Grading clients A to D and firing the worst ones**
- **Source:** [NinjaOne blog, "MSP growth: firing bad customers"](https://www.ninjaone.com/blog/msp-growth-firing-bad-customers/). Vendor blog written in the third person, with the owner quoted directly. Last updated 4 November 2025.
- **Business:** MSP that grew from one owner plus one part-timer to 8 full-time and 1 part-time staff over about 5.5 years. The country is not stated; the company domain suggests the UK, but this is unconfirmed.
- **Trigger:** A long-term client disputes a call-out charge he had agreed to in writing and refuses to pay. Another client, months behind on payment, calls at 10 p.m. for emergency help after a relative changed systems the MSP had set up.
- **Steps:** (1) The owner grades every client A to D with a matrix from a business coach, covering profitability, payment behaviour and relationship health. (2) He tries to move clients up a grade: price rises, itemised invoices, face-to-face meetings, and payment moved to direct debit or standing order. (3) He fires the worst clients one at a time over several months, worst first, mostly by polite email and once by phone, and promises handover documentation. The owner makes every one of these decisions and carries them out himself.
- **Information and tools used:** The grading matrix, signed call-out agreements, itemised invoices, and direct debit or standing orders.
- **Decision points and limits:** Only the owner grades and fires clients. RMM tooling is not given free to clients who won't pay for it. Clients must use ticketing and pay on time.
- **What went wrong and its cost:** Dropping the clients removed about 25% of revenue. Those clients had used about 40% of the owner's time. The owner called the short-term financial hit frightening.
- **Recurring routines:** Clients are regraded regularly; effort goes into A and B clients and persistent D clients are exited.
- **Owner's own words:** "My only regret is not doing it sooner." / "The way that you do anything is the way that you do everything."

**Card IT-3: Break-fix clients pay 30, 60 or 90 days late, so the owner moves to prepaid managed services [pre-2020 episode]**
- **Source:** [NinjaOne blog, "3 Major Breakthroughs Every Growth-Focused MSP Owner Experiences"](https://www.ninjaone.com/blog/how-to-grow-msp-3-breakthrough-moments). First-person account by a former MSP owner, updated 22 August 2025. The events date from around the 2008 recession up to the business's sale in 2015.
- **Business:** MSP that grew from a part-time break-fix side business to about $1M ARR, specialising in law firms. Headcount and country are not stated.
- **Trigger:** More than half the revenue was break-fix work billed monthly. Clients paid 30, 60 or 90 days later, or only after service was withheld, and payment slowed further in the 2008 recession.
- **Steps:** (1) The owner spends a lot of time chasing invoices himself. (2) He builds a managed-services pricing calculator and a managed services agreement. (3) He tells clients that managed services, paid upfront, is the only way forward; a few get prepaid block-hours agreements instead. (4) He lets go of clients who refuse. (5) He hires technicians, then a dedicated salesperson who shadows him at networking events and closings. (6) He adds auto-renewal terms and annual price increases.
- **Information and tools used:** The pricing calculator and the managed services agreement template.
- **Decision points and limits:** Payment upfront became a condition of service. The owner chose which clients could have block hours instead.
- **What went wrong and its cost:** About 15% of clients were lost when they refused the switch. Before the switch, owner time went into collections and cash flow suffered.
- **Recurring routines:** Ran the firm as if it would be sold. Took his first real holiday in 7 years, about two years after the switch.
- **Owner's own words:** "The biggest issue I ran into was cash flow."

**Card IT-4: A friendly client with a slow finance team pays 40 days late (India)**
- **Source:** [Founder blog, "What I Changed About My Webflow Invoicing After a Client Paid 40 Days Late in 2026"](https://www.pravinkumar.co/blog/webflow-late-payment-invoicing-lesson-2026). First-person post, 28 May 2026.
- **Business:** One-person web development (Webflow) practice in Bengaluru, India.
- **Trigger:** At project end he sent a single invoice for the full amount on net-15 terms. The client was happy with the site, but its finance team had a slow approval process and the invoice was not a priority for them.
- **Steps:** (1) The owner delivers and invoices once at the end. (2) He notices only when the payment is already weeks overdue. (3) He chases by follow-up email. (4) He pays bills from his own pocket while waiting. (5) The client pays 40 days after the due date. (6) He rebuilds his invoicing process.
- **Information and tools used:** Email follow-ups. Afterwards he adopted Zoho Books (with automatic reminders) and Razorpay.
- **Decision points and limits (new rules):** A meaningful deposit before work starts. Milestone billing. A late fee in every contract. An invoice sent the moment each milestone is hit. Payment terms walked through on the first client call. A cash buffer of about two months of costs. Registration as a micro enterprise so he can cite the 45-day MSMED rule (Section 43B(h)). A move towards retainers.
- **What went wrong and its cost:** No amount is given. Cash for tools, taxes and his own salary was at risk, and he lost focus to stress.
- **Recurring routines:** He reviews outstanding invoices every Monday.
- **Owner's own words:** "I had no deposit, no milestone payments, and no late fee in the contract." / "A friendly client with a slow finance team still pays slow."

**Card IT-5: Winning first clients with discounts, and hiring remote when local hiring fails (India)**
- **Source:** [Starter Story, MTechZilla interview](https://www.starterstory.com/stories/mtechzilla). Founder-written profile. No date is shown; the company started in February 2021 and the text covers its first two years.
- **Business:** Bootstrapped software development agency headquartered in Satara, Maharashtra, India. It is fully remote, serves clients in Europe and the USA, and has 15 to 25 staff (the page gives both figures).
- **Trigger:** Founding during COVID's slow market, plus a shortage of skilled local developers.
- **Steps:** (1) The founder moves his existing contacts to the new portfolio. (2) To win early clients he offers discounts and promotions. (3) For each lead he personally writes a pitch with a phased plan and milestone timeline. (4) Delivery runs on Kanban while requirements are still fluid, then switches to sprints once they are clear. (5) The founder sends monthly client feedback forms. (6) Local hiring fails, so he switches to remote hiring; applications arrive by email.
- **Information and tools used:** Jira for tasks, Confluence for requirements and docs, GitHub, Google Workspace. HubSpot, Stripe and Zapier appear in the page's tool list but are not described in the text.
- **Decision points and limits:** The founder owns pitching, pricing and discounts. Later he says he puts quality ahead of discounts to keep clients, and avoids paid ads.
- **What went wrong and its cost:** Early revenue was lowered by discounts (no amount given). Hiring was slowed by the local talent gap.
- **Recurring routines:** Monthly client feedback forms. The founder covers management, finance and sales himself.
- **Owner's own words:** "it was difficult to convince clients to work with us, and we often had to offer discounts and promotions to onboard them." / "Initially, I tried to hire locally, but I struggled to find the caliber of candidates that we needed."

**Card IT-6: An overworked agency fires two clients and stops giving free quotes [pre-2020: 2019]**
- **Source:** [Starter Story, software agency for non-technical founders](https://www.starterstory.com/stories/how-i-started-a-69k-month-software-agency-after-a-failed-product-launch). Interview, 2 December 2019. The page notes the agency was acquired in 2022.
- **Business:** Software development agency in Charleston, SC, USA, with about 8 people (6 full-time) and remote staff in Canada and Ecuador. Revenue was about $400K in 2018 at about 15% margin.
- **Trigger:** The team was overworked in early 2019. Separately, an early quote was badly underestimated.
- **Steps:** (1) The founder stops coding and moves to business work full-time because sales were lagging. (2) The agency fires two clients to recover capacity. (3) Free quotes are replaced by a paid $3,500 "Roadmapping Session" that every client must do before a project. (4) Referral sales stay with the founder.
- **Information and tools used:** Trello for projects. Airtable as CRM and content calendar. Google Sheets for the financial dashboard and project planning. The agency's own contract product for client contracts.
- **Decision points and limits:** No project starts without the paid roadmapping session. The founder decides which clients to drop.
- **What went wrong and its cost:** Underpriced early work and team overwork led to two clients being dropped. Sales depend on one person.
- **Recurring routines:** The founder networks online and in person to generate referrals, and oversees content and newsletters.
- **Owner's own words:** "Free quotes are a waste of time" / "If I get hit by a bus tomorrow though, that won't help the business."

**Card IT-7: Losing the second-largest client swells the bench from 15–20 to over 50 [pre-2020: 2017]**
- **Source:** [Projectworks blog, "The threat of staff layoffs, and getting yelled at by the board"](https://www.projectworks.com/blog/the-threat-of-staff-layoffs). A CEO's first-person account, page updated 21 February 2026. The events took place in 2017.
- **Business:** Consulting and services firm (the page frames it as consulting) with staff mostly in Ann Arbor, Michigan, USA. Total headcount is not stated, but the bench alone reached 50 to nearly 100.
- **Trigger:** The firm lost its second-largest client while other clients shrank their teams, and not enough new work was sold.
- **Steps:** (1) The bench of non-billable staff grows from a normal 15–20 to over 50, sometimes close to 100. (2) The board, alarmed, pushes for 50 to 100 layoffs. (3) The CEO argues against cuts, citing the risk of top talent leaving and damage to the firm's reputation as an employer. (4) He builds a week-by-week financial projection of pending proposals and at-risk engagements, plus a forecast of cash levels. (5) He hires three senior people with client networks. (6) Staff focus on reducing project and proposal risk. (7) The board reviews progress every one to two weeks.
- **Information and tools used:** The week-by-week projection, the cash-level forecast, and risk tracking for proposals and engagements.
- **Decision points and limits:** Layoffs needed board-level sign-off, and the CEO had to win the argument against them with numbers.
- **What went wrong and its cost:** Monthly cash burn from the idle bench, survivable only because of earlier cash reserves. Within a few quarters the bench was absorbed into billable work and five years of quarterly growth followed.
- **Recurring routines:** Board review calls every one to two weeks during the crisis.
- **Owner's own words:** "Revenue fixes all problems." / "Call out the elephant in the room."

**Card IT-8: Hiring and onboarding an MSP's first technicians**
- **Source:** [Syncro blog, "MSPs, Here's How to Hire Your First Technician"](https://syncrosecure.com/?p=19086). Written by an MSP-software co-founder who draws on his own MSP experience and quotes another MSP owner, 15 November 2022.
- **Business:** Small MSPs. The author's own MSP size and country are not stated.
- **Trigger:** The owner is maxed out on billable intake. The author suggests hiring at about 20 to 30 hours of intake a week, or roughly $100K to $125K of labour revenue.
- **Steps:** (1) The owner writes down processes that were previously only in his head. (2) He defines the role before making an offer. (3) New technicians start on low-liability hourly customers, not VIP accounts. (4) The owner sets written service expectations, for example contacting the client within a set time after a new ticket. (5) Once technicians take over the work, the owner moves to marketing, sales and larger projects (as the other quoted owner did).
- **Information and tools used:** Written process documentation and ticket response expectations. No specific PSA is named.
- **Decision points and limits:** The owner decides which clients a new technician may touch.
- **What went wrong and its cost:** The author's third technician hire alienated two customers at their first site visits. No cost is given.
- **Recurring routines:** Not stated.
- **Owner's own words:** "I always wanted my technicians to cut their teeth on a few low-liability hourly customers first" / "The belief that you need to be able to fully cover the technician's salary from Day 1 is a critical mistake"

Supporting IT-services evidence that was not turned into a card:
- A 4-person MSP in Cleveland, Ohio, USA (founded 2018) cut its engineers from five to three because growth was not linear. Half its early clients came over when the owner's former employer closed. The owner notes the RMM and ticketing tools already have AI features. — [SuperOps Bugle profile, April 2025](https://superops.com/magazine/mike-mazzola-mazzolatech)
- A 52-person software agency in Jaipur, India (founded 2011) said it took 4 to 6 months to convert its first big lead and about 2 years before many customers arrived. It names cost control and transparent delivery dates and costs as core rules. — [Starter Story, 28 October 2022](https://www.starterstory.com/stories/semidot-infotech)

#### SAAS PRODUCT COMPANY CARDS (8)

**Card SaaS-1: Two founders, no hires: hosting outages, support while travelling, burnout, sale [events pre-2020; article 2021]**
- **Source:** [The Bootstrapped Founder blog, "The Creeping Nature of Stress for a SaaS Founder"](https://thebootstrappedfounder.com/the-creeping-nature-of-stress-for-a-saas-founder/). Founder's first-person essay, 18 August 2021. The business was sold in 2019.
- **Business:** EdTech productivity SaaS run by two co-founders with no employees. It used a German hosting provider; the business's country is not stated.
- **Trigger:** The small hosting provider had hour-long outages, one of almost 24 hours, and daily failures for weeks. Separately, the third-party teaching platforms the product integrated with changed their interfaces without warning, which broke the browser extension.
- **Steps:** (1) The founders could see nothing of the provider's failures. (2) With a friend's help they moved the backend to Google Cloud in a few hours. (3) They emailed customers to apologise; almost all stayed. (4) Every first-time support question became a knowledge-base article. (5) The founder scraped the platforms' update servers and ran continuous automated tests to catch breakage early. (6) Both founders fixed problems and told customers about fixes at the same time.
- **Information and tools used:** Knowledge base, Google Cloud, automated tests, and the Chrome and Firefox add-on stores (fixes waited on store auto-updates).
- **Decision points and limits:** The founder repeatedly turned down his co-founder's advice to hire help.
- **What went wrong and its cost:** Severe burnout about 1.5 years after launch. Lasting anxiety about notifications. Stress was a main reason for selling the business.
- **Recurring routines:** In hindsight he recommends step-by-step checklists, automating repetitive tasks, and treating overwhelm as a signal to delegate.
- **Owner's own words:** "My biggest mistake was not hiring anyone to help" / "Not being able to do anything about this was extremely upsetting."

**Card SaaS-2: Confused new users swamp live chat and churn runs at about 25% [pre-2020: 2019]**
- **Source:** [Starter Story, subscription checkout and affiliate platform](https://www.starterstory.com/stories/bootstrapping-to-1m-arr-by-building-something-i-needed). Interview, 23 June 2019.
- **Business:** B2B SaaS (shopping cart and affiliate management for subscription sellers) in Indianapolis, USA, with 2 founders and 15 staff (8 of them developers). Over $1M ARR.
- **Trigger:** New vendors did not know where to start, and churn was about 25%. Live-chat agents were flooded with questions the knowledge base already answered.
- **Steps:** (1) The company adds three support staff. (2) It publishes quick-start guides with screenshots. (3) It runs a 14-day trial "bootcamp" of one training email a day. (4) Users are steered to knowledge-base articles before live chat. (5) It plans in-app onboarding with three steps to "first value", no card required for the trial, and emails to users who drop off. (6) It redesigns the UI from survey results and three years of feedback.
- **Information and tools used:** Freshdesk (help desk), Intercom (live chat and in-app messages), Jira, Hubstaff (time tracking), Stripe and PayPal.
- **Decision points and limits:** The founder keeps infrastructure stability first and ranks feature requests by impact. Price increases for existing vendors are planned with grandfathering.
- **What went wrong and its cost:** Churn fell to about 17% against a 3% goal. Trial-to-paid conversion was about 40% against a 60% goal.
- **Recurring routines:** Not described.
- **Owner's own words:** "Instead of going right to our live chat agent, which was bogging down our support resources"

**Card SaaS-3: Fast growth forces the first two hires (support and development) and a stop on new features**
- **Source:** [Starter Story, social-media scheduling SaaS, "I Grew My SaaS From $17K to $143K MRR in 4 Months"](https://www.starterstory.com/stories/i-grew-my-saas-from-17k-to-143k-mrr-in-4-months). Interview, 30 July 2026. Figures are self-reported, and the page is internally inconsistent (it shows both $17K and $21K as the earlier MRR).
- **Business:** Social-media scheduling SaaS with a founder plus 2 hires and 4,271 subscribers. Country not stated.
- **Trigger:** A pivot to "agentic" posting, where users post through AI agents, drove rapid growth. That brought support load and reliability problems.
- **Steps:** (1) The founder hires one support person and one developer. (2) The founder stops building new features to fix existing bugs. (3) The founder keeps marketing (articles on X and paid influencer reposts).
- **Information and tools used:** Stripe checkout and revenue dashboard, X, and AI-agent marketplaces.
- **Decision points and limits:** Agent-driven purchases still need a human to finish the Stripe checkout. The founder pays $60 to $350 per influencer repost.
- **What went wrong and its cost:** Churn had been 26 to 28% and is reported at 13.7% after the pivot.
- **Recurring routines:** The founder watches trending topics on X, writes articles, and contacts high-engagement accounts.
- **Owner's own words:** "I hired two people one for support and one for development" / "You need to make your app super reliable"

**Card SaaS-4: Solo founder to 280+ staff: founder invoices, prices and hires slowly (India/UK)**
- **Source:** [Starter Story, multi-product bootstrapped SaaS](https://www.starterstory.com/stories/kovai-co). Interview. No date is shown; it mentions $10M ARR in 2021 and a product launched in 2022.
- **Business:** Bootstrapped B2B SaaS with offices in London, UK and Coimbatore, India. Solo and part-time in 2011, first employee after about 30 customers, five people up to about 150 customers, 280+ staff now.
- **Trigger:** Early growth with no outside funding. Later, customers of the flagship product churned as they moved to the cloud.
- **Steps:** (1) The founder runs early demos, sets pricing and issues the first invoice himself in QuickBooks. (2) Part-timers come before the first full-time hire. (3) The team works from the founder's living room with no rent. (4) Development, sales development, support and customer success are run from India; leadership and outbound sales for Europe from the UK. (5) A cloud product is launched ahead of churn, and a customer-success product follows later.
- **Information and tools used:** Freshdesk (tickets and chat), Pipedrive (CRM), QuickBooks (invoicing), Microsoft Teams, Mixpanel and Segment.
- **Decision points and limits:** Hire slowly and cautiously. No leader gets more than 6 to 8 direct reports. Avoid depending on any single critical employee.
- **What went wrong and its cost:** Churn from the shift to cloud (not quantified). He warns about the cost of wrong hires.
- **Recurring routines:** In the early years the founder woke at 4 a.m. to work on the product before office hours. Leaders visit the India centre about quarterly.
- **Owner's own words:** "Be responsive to your customers at every stage of growth." / "only build something you can sell"

**Card SaaS-5: Indian rules block recurring global card collection, so founders route payments through a US entity [pre-2020: 2016–2019]**
- **Source:** [Starter Story, email marketing SaaS from India](https://www.starterstory.com/email-marketing-india). Interview, 16 December 2019.
- **Business:** Bootstrapped email-marketing SaaS in Bengaluru, India, with 3 founders and 7 staff at about $23K MRR.
- **Trigger:** RBI rules made recurring global payments hard to collect from India, and few global payment firms had Indian arms.
- **Steps:** (1) They launch on Product Hunt in November 2016 before they can take payments. (2) After 10 to 12 cold emails they get into Stripe Atlas, which sets up a Delaware C-corp and a US bank account. (3) Payment collection goes live in January 2017. (4) Support and customer success run through chat, email and phone.
- **Information and tools used:** Stripe, Intercom, Slack, Airtable, Heap, Zoom and Calendly.
- **Decision points and limits:** Not described.
- **What went wrong and its cost:** About two months with no way to collect revenue after launch.
- **Recurring routines:** The founder emphasises daily reflection and small continuous improvements.
- **Owner's own words:** "We have bootstrapped the business and have remained profitable for our entire journey."

**Card SaaS-6: Failed card payments: a solo developer builds a dunning sequence on top of Stripe's retries (unverified, commercial signals)**
- **Source:** [dev.to, "How we recovered 47% of failed Stripe payments without hiring a CSM"](https://dev.to/toolkitonline/how-we-recovered-47-of-failed-stripe-payments-without-hiring-a-csm-3ehj). First-person practitioner post dated 3 May, year not shown (probably 2026). The author's profile lists churn-related products, and the figures are the author's own, unaudited.
- **Business:** An independent developer running five or six small SaaS products. Location given as "EU". No MRR is stated.
- **Trigger:** The `invoice.payment_failed` webhook logs show failures on about 3 to 5% of active subscriptions. Stripe's Smart Retries recover only about 38%.
- **Steps:** (1) The developer logs the webhook events. (2) He keeps Smart Retries (4 tries over 8 days) and turns on the card network account updater. (3) He adds three dunning emails, at 60 minutes, 3 days and 7 days after a failure. (4) He adds an alert two weeks before a card expires, sent by a weekly job. (5) Customers are sent to Stripe's hosted portal to update cards.
- **Information and tools used:** Stripe webhooks, Smart Retries, the account updater and the Customer Portal.
- **Decision points and limits:** He warns that aggressive dunning can itself cause cancellations.
- **What went wrong and its cost:** He claims about 9% of MRR leaves each month on default settings; the post does not reconcile this with its 3 to 5% failure rate. Recovery rose to 47 to 52%. About 25 to 30% of customers who got an expiry alert updated their card before it failed.
- **Recurring routines:** The weekly expiry-alert job.
- **Owner's own words:** "The default configuration is the one where 9% of your MRR walks out the door every month."

**Card SaaS-7: High-touch onboarding where staff migrate customer data by hand**
- **Source:** [Starter Story breakdown, scheduling SaaS for cleaning businesses](https://www.starterstory.com/zenmaid-breakdown). Starter Story analysis, 28 February 2025.
- **Business:** Bootstrapped vertical B2B SaaS with 2 founders, about $200K a month and about $2.6M ARR. Plans start at $49 a month with a 14-day trial. Country not stated.
- **Trigger:** Switching software is a barrier for small cleaning businesses.
- **Steps:** (1) Before launch, the CEO cold-emails and calls cleaning companies found on Yelp and collects about 20 pre-commitments. (2) The team manually moves each new customer's data into the system as concierge onboarding. (3) Industry partners help grow from about 100 to 150 customers. (4) The company later shifts from outbound sales to SEO and content.
- **Information and tools used:** Not detailed (Slack is listed).
- **Decision points and limits:** The CEO owns sales, partnerships and product decisions driven by customer feedback.
- **What went wrong and its cost:** Not described. The card shows the onboarding workload rather than a failure.
- **Recurring routines:** Not described.
- **Owner's own words:** None clearly attributed. Page text: "They manually moved customer data into their system".

**Card SaaS-8: Solo Shopify-app founder drops the free plan and raises prices (India-linked)**
- **Source:** [Starter Story, Shopify app SaaS](https://www.starterstory.com/stories/speedy-squirrel-meticulously-engineered-shopify-apps). Interview, 13 December 2024.
- **Business:** Solo founder (previously at startups in Bangalore, India; current location not stated). A Shopify shipping and carrier app making about $11K a month, started in 2023.
- **Trigger:** A free launch period.
- **Steps:** (1) The founder builds the app and maintains it alone. (2) He removes the free plan after three months. (3) He raises prices; no figures are given. (4) He relies on the Shopify App Store as his main channel.
- **Information and tools used:** Shopify Partner account, carrier integrations (USPS, FedEx, Australia Post) and unnamed server and database tools.
- **Decision points and limits:** Pricing is the founder's alone.
- **What went wrong and its cost:** Not described.
- **Recurring routines:** Not described.
- **Owner's own words:** "We pride ourselves in providing an easy to use, easy to setup app with top notch customer support."

### Inferences

**IT services: the 5 most common problems (from the cards above)**

| # | Problem | Seen in | Who handles it today | Could go to an AI employee (my judgement) | Must stay with the owner (my judgement) |
|---|---|---|---|---|---|
| 1 | Late or unpaid invoices and cash-flow gaps | IT-3, IT-4, IT-2, IT-1 | The owner personally, by email or phone | Raise invoices at each milestone, send reminders on a schedule (the Monday ageing review), check deposits are in, draft late-fee and MSMED 45-day notices, report ageing weekly | Pausing work or service, waiving or enforcing late fees, legal steps, payment-plan deals |
| 2 | Bad-fit clients who eat time without paying for it | IT-2, IT-6, IT-3 | The owner (grades, raises prices, fires) | Compute time per client against revenue, payment behaviour and ticket counts; propose an A to D grade; draft polite exit emails and handover packs | Deciding to fire a client or raise its price |
| 3 | Unbilled work: out-of-scope requests, unpaid offboarding, free quotes | IT-1, IT-6, IT-5 | Owner or engineers absorb it informally | Flag tickets or tasks outside the contract, log offboarding hours, quote change requests at the contract rate, enforce meeting caps | Approving any free or discounted work, and any discount to win a client |
| 4 | Bench and capacity swings after losing a client | IT-7, plus the 5-to-3 engineer cut at a small US MSP | CEO and board, using a weekly projection | Keep the weekly pipeline and bench projection and cash forecast, and alert when bench passes a threshold | Layoffs, senior hires, staying the course |
| 5 | Hiring and onboarding (talent gaps, a bad early hire) | IT-5, IT-8, IT-3 | Owner | Post roles, screen candidates, prepare tool accounts, keep onboarding checklists, route new hires to low-risk clients | The hiring decision and salary; which clients a new hire may touch |

**SaaS: the 5 most common problems**

| # | Problem | Seen in | Who handles it today | Could go to an AI employee (my judgement) | Must stay with the owner (my judgement) |
|---|---|---|---|---|---|
| 1 | Support overload, including repeat questions from confused new users | SaaS-1, SaaS-2, SaaS-3 | Founders, then the first support hire | First-line answers from the knowledge base, turning new questions into articles, sending onboarding emails, triage | Refunds and credits above a set limit, angry or key-account escalations |
| 2 | Churn (early-life confusion, product-market shifts) | SaaS-2, SaaS-3, SaaS-4 | Founder or support | Track churn and cohorts, run drop-off emails, ask why customers cancelled | Product direction and changes to pricing or packaging |
| 3 | Reliability and outages that drive tickets and founder stress | SaaS-1, SaaS-3 | Founders (on call by default) | Watch monitoring, draft status and apology messages, catch integration breakage | Infrastructure migration and spend decisions |
| 4 | Failed payments and getting paid (dunning; India's recurring-payment rules) | SaaS-6, SaaS-5 | Founder or developer | Respond to failed-payment events, send dunning and card-expiry emails, reconcile Stripe or Razorpay against the books | The payment-gateway and legal-entity setup; write-offs |
| 5 | When to hire the first support or ops person (and founder burnout) | SaaS-1, SaaS-3, SaaS-4 | Founder | Measure support hours and load and flag when a hiring threshold is crossed, draft job descriptions | The hiring decision and budget |

- The common thread: owners first act alone, and only write a rule after something hurts. Examples: a deposit and milestones after a 40-day delay (IT-4), meeting caps after unpaid hours (IT-1), paid scoping after a bad quote (IT-6), payment upfront after cash-flow pain (IT-3). These "after the incident" rules are natural seed policies for BusinessOS approval templates. (Inference.)

### Gaps
- No usable Reddit (r/msp, r/SaaS, r/sysadmin) or Indie Hackers material, because the tools were blocked. The task named these as key sources, so owner-voice evidence on failed payments, refunds and chargebacks is thin.
- No firsthand story was found from an Indian IT outsourcing firm about bench time, a client delaying payment to a 10 to 100 person shop, or GST and TDS reconciliation. The only Indian payment-delay story is a solo practice (IT-4).
- No firsthand SaaS story covers renewals or annual-contract negotiations, refund disputes or chargebacks.
- Several of the best stories describe events before 2020 (IT-3, IT-6, IT-7, SaaS-2, SaaS-5).

---

## Q2. Which tools and records do they use?

### Takeaway
Small firms run on a thin, mixed stack: a project tracker (Jira, Trello), a help desk (Freshdesk, Intercom), a payments and billing tool (Stripe, or Razorpay plus Zoho Books in India), accounting (QuickBooks), and spreadsheets for finance dashboards and forecasts. MSPs add RMM and PSA ticketing, and rely on documentation and the contract as key records.

### Cited Findings
- Software agency: Trello, Airtable as CRM, Google Sheets as financial dashboard and for project planning, its own contract tool. — [Starter Story agency](https://www.starterstory.com/stories/how-i-started-a-69k-month-software-agency-after-a-failed-product-launch)
- Indian agency: Jira for tasks, Confluence for requirements and documentation, GitHub, Google Workspace. — [Starter Story MTechZilla](https://www.starterstory.com/stories/mtechzilla)
- Indian solo web practice adopted Zoho Books (automatic reminders) and Razorpay after a late payment. — [Founder blog](https://www.pravinkumar.co/blog/webflow-late-payment-invoicing-lesson-2026)
- MSP offboarding records: passwords, environment documentation, the agreement, RMM agents, monitoring, scripts, backups, offboarding logs and confirmation emails. — [GiantRocketship](https://giantrocketship.com/blog/defend-yourself-from-abusive-msp-client-offboardings)
- MSP client control: grading matrix, signed call-out agreements, itemised invoices, direct debit and standing orders. — [NinjaOne](https://www.ninjaone.com/blog/msp-growth-firing-bad-customers/)
- Small MSP: the RMM and ticketing system already include AI features. — [SuperOps profile](https://superops.com/magazine/mike-mazzola-mazzolatech)
- Consulting firm in a bench crisis: week-by-week financial projection, cash-level forecast, tracking of proposal and engagement risk. — [Projectworks](https://www.projectworks.com/blog/the-threat-of-staff-layoffs)
- SaaS: Freshdesk, Intercom, Jira, Hubstaff, Stripe, PayPal. — [Starter Story](https://www.starterstory.com/stories/bootstrapping-to-1m-arr-by-building-something-i-needed). Freshdesk, Pipedrive, QuickBooks, Teams, Mixpanel, Segment, 60+ tools in all. — [Starter Story Kovai.co](https://www.starterstory.com/stories/kovai-co). Stripe (through a Stripe Atlas US entity), Intercom, Slack, Airtable. — [Starter Story SendX](https://www.starterstory.com/email-marketing-india)
- SaaS billing operations: Stripe webhooks, Smart Retries, the account updater, the Customer Portal. — [dev.to](https://dev.to/toolkitonline/how-we-recovered-47-of-failed-stripe-payments-without-hiring-a-csm-3ehj)

### Inferences
- BusinessOS connectors with the most leverage for these two industries are probably: a ticketing or project tool, Stripe and Razorpay, Zoho Books or QuickBooks or Tally, a help desk, and a sheet-style forecast. Contracts and SOWs act as the policy source for scope and offboarding rules. (Inference.)

### Gaps
- None of the opened pages mentioned WhatsApp or Tally, or named a specific PSA (ConnectWise or HaloPSA). Their use by Indian small IT firms is plausible but unevidenced here.

---

## Q3. Where do owners set limits or insist on approving?

### Takeaway
The limits owners actually stated are about money in and client commitments: deposits, milestones and late fees; payment upfront; paid scoping; hourly billing outside the contract; meeting caps; who may touch VIP clients. Approval stays with the owner, or with the board in the bench case, for firing clients, layoffs, hiring and pricing or discounts.

### Cited Findings
- Offboarding waits until balances are paid. Post-termination help is paid upfront and hourly. Handover meetings are capped at 1 to 2 hours. — [GiantRocketship](https://giantrocketship.com/blog/defend-yourself-from-abusive-msp-client-offboardings)
- Deposit before work, milestone billing, late fee in every contract, terms explained on the first call, cash buffer of about two months. — [Founder blog, India](https://www.pravinkumar.co/blog/webflow-late-payment-invoicing-lesson-2026)
- Payment upfront became a condition of service. The owner chose which clients got block hours instead. — [NinjaOne](https://www.ninjaone.com/blog/how-to-grow-msp-3-breakthrough-moments)
- A paid $3,500 roadmapping session before any project; no free quotes. — [Starter Story agency](https://www.starterstory.com/stories/how-i-started-a-69k-month-software-agency-after-a-failed-product-launch)
- The owner alone grades and fires clients. No free RMM tooling for clients who won't pay. — [NinjaOne](https://www.ninjaone.com/blog/msp-growth-firing-bad-customers/)
- New technicians start on low-liability hourly customers, not VIPs. — [Syncro](https://syncrosecure.com/?p=19086)
- Layoffs of 50 to 100 people needed board agreement; the CEO won the case with a weekly projection. — [Projectworks](https://www.projectworks.com/blog/the-threat-of-staff-layoffs)
- SaaS: hire slowly; no more than 6 to 8 direct reports. — [Kovai.co](https://www.starterstory.com/stories/kovai-co). The founder ranks feature requests by impact, keeps stability first, and grandfathers existing customers in price rises. — [Starter Story](https://www.starterstory.com/stories/bootstrapping-to-1m-arr-by-building-something-i-needed). Agent-initiated purchases still need a human to finish checkout. — [Postiz](https://www.starterstory.com/stories/i-grew-my-saas-from-17k-to-143k-mrr-in-4-months)

### Inferences
- These are candidate default approval policies (my judgement, not stated as numeric limits by the sources):
  - Any discount, free work or waived fee goes to the owner.
  - Pausing service or starting collections goes to the owner.
  - Firing a client or raising its price goes to the owner.
  - Any hire, and any headcount reduction, goes to the owner.
  - Refunds or credits above a threshold go to the owner.
- No source gave a rupee or dollar spending limit for staff or managers. Spend thresholds will have to come from the owner interviews.

### Gaps
- No source showed refund approval limits, procurement or software-spend approval, or discount bands for sales staff.

---

## Q4. What daily, weekly and monthly routines does the owner do without fail?

### Takeaway
The routines sources mentioned are few but concrete. Weekly: a receivables review, and expiry and dunning jobs. Monthly: client feedback forms, and sharing financials with staff. During a crisis, weekly cash and pipeline projections with board calls every one to two weeks. Regular regrading of clients. Founder daily blocks of product work. Most interviews do not describe a routine at all.

### Cited Findings
- He reviews outstanding invoices every Monday. — [Founder blog, India](https://www.pravinkumar.co/blog/webflow-late-payment-invoicing-lesson-2026)
- Monthly client feedback forms. — [MTechZilla](https://www.starterstory.com/stories/mtechzilla)
- Clients are regraded regularly and persistent D clients are exited. — [NinjaOne](https://www.ninjaone.com/blog/msp-growth-firing-bad-customers/)
- Week-by-week financial projection, with board reviews every one to two weeks during the bench crisis. — [Projectworks](https://www.projectworks.com/blog/the-threat-of-staff-layoffs)
- A software consultancy shared its headline financials with all staff every month. — [Test Double, 2 April 2023](https://testdouble.com/insights/never-staff-to-the-peak). The same article advises not hiring full-time staff to match peak demand.
- 4 a.m. product work before office hours (early years); quarterly leadership visits to the India centre. — [Kovai.co](https://www.starterstory.com/stories/kovai-co)
- A weekly job sends card-expiry alerts. — [dev.to](https://dev.to/toolkitonline/how-we-recovered-47-of-failed-stripe-payments-without-hiring-a-csm-3ehj)
- The founder networks for referrals (agency), or watches X trends and writes articles (SaaS). — [Agency](https://www.starterstory.com/stories/how-i-started-a-69k-month-software-agency-after-a-failed-product-launch); [Postiz](https://www.starterstory.com/stories/i-grew-my-saas-from-17k-to-143k-mrr-in-4-months)

### Inferences
- A BusinessOS "owner rhythm" for these industries could reasonably include the following (my judgement):
  - A weekly AR ageing review, with the AI finance manager preparing it.
  - A weekly bench and pipeline check.
  - A monthly client health grade and feedback round-up.
  - A monthly churn and failed-payment report for SaaS.

### Gaps
- No firsthand source described a full daily or weekly owner schedule for an MSP or an Indian IT services firm. Owner interviews should probe this directly.
