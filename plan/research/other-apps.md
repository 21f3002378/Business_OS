# What other apps do: set-up, showing the work, credits

**For:** sprints 9, 12 and 13. **Read on:** 2026-12-14. Everything here is a proposal (D16).
**How sure is it?** Most pages were read through a tool that sums them up, so short quotes can differ a little from the page. The
QuickBooks guide was read page by page. A row that says "not sure" needs a second look before anybody uses it.

## 1. Which questions do other apps ask at the start?

Mohit asked: do other apps have questions ready, and which ones would be better for us?

| App | What it asks | Link |
| --- | --- | --- |
| **QuickBooks** (money, small firms) | Name. "How have you been managing your finances?" with answers like Excel, pen and paper, or "Nothing, I'm just getting started". Industry. Kind of business, with "I'm not sure". Your own role. Who works there, and how many. Which apps you use. Does somebody help with the books? "What do you want to do in QuickBooks?" "What should we do first?" | [Guide for students, 2025](https://digitalasset.intuit.com/render/content/dam/intuit/ic/en_ca/content/Intuit-education-program-ca-qbo-lesson-1-2025.pdf), pages 4 to 9 |
| QuickBooks, newest test | "A short conversation", and "No blank forms" | [Page](https://quickbooks.intuit.com/r/bookkeeping/quickbooks-onboarding/) |
| **Shopify** (shops) | In 2026 one screen only: "What can we help you do? Select all that apply." It can be skipped, and the list of first steps changes with the answer. In 2025 it was several screens | [Candu](https://www.candu.ai/blog/shopify-onboarding-flow) |
| Shopify, 2024 | How far the business is, where you sell, what you sell | [Zapier](https://zapier.com/blog/how-to-use-shopify.md) |
| **Sintra** (AI employees, like ours) | Industry, size of the team, income a month, how customers find you, the ideal customer, the main goal. If you want: "Interview me one question at a time" | [1](https://help.sintra.ai/en/articles/13161738-how-to-get-started-with-sintra), [2](https://help.sintra.ai/en/articles/18436903-what-is-brain-ai-and-how-does-it-work) |
| **Marblism** (AI employees, like ours) | What the business does, which customers, language, tone. Then a small set-up for each AI employee | [Link](https://help.marblism.com/en/articles/17217749-getting-started-with-marblism) |
| Square | Type of business, expected income a year | [Link](https://squareup.com/help/us/en/article/8329-onboard-your-sole-proprietorship-to-square) |
| Notion | One question about the use; in 2026 rather "How can I help you today?" | [Link](https://candu.ai/blog/how-notion-crafts-a-personalized-onboarding-experience-6-lessons-to-guide-new-users) |
| monday | A few short questions, and the first board appears next to them while you answer | [Link](https://www.saasframe.io/flows/monday-user-onboarding) |
| involve.me | Three questions: industry, size, use | [Link](https://involve.me/blog/case-study-how-we-use-an-onboarding-survey-in-a-saas-product) |
| **Vyapar** (India, small shops) | Phone number with a code, kind of business, state. The tax number comes later | [Link](https://vyaparapp.in/blog/electronic-store-management-with-vyapar/) |

**For somebody who has not started yet,** a bank for small firms asks ([BDC](https://www.bdc.ca/en/i-am/newcomer-entrepreneur/what-to-do-before-starting-business)):
is your idea new? How will it earn money: who buys, what do they pay, how do they get it? What do you need: people, time, costs at
the start and each month, and the income of the first year?

**What a specialist for set-ups advises** ([Candu](https://docs.candu.ai/en/articles/8420914-questions-for-your-onboarding-flow)):
one or two questions on a page, easy ones first, cards instead of long lists, always "I'm not sure" and "skip", and show how much is left.

**Not found:** the exact questions of HubSpot and Odoo.

### What this means for us

Almost all of them ask three things that **we do not ask at all**: how far you are, what should be done first, and where you write
things down today. And nobody asks twenty things. The newest ones go the other way: fewer questions, more conversation.

**Our rule:** a question is only allowed if its answer changes the company. What the owner has already said is never asked again.

### Proposal for our questions

First the owner tells everything in own words, as today. Then at most six cards, two on a page, each with "Not sure" and "Skip":

| # | Question | Answers to choose from | What changes |
| --- | --- | --- | --- |
| 1 | **Where are you today?** | I want to start · just started · running for years | "I want to start" leads to a list of first steps, not to a company that pretends to run |
| 2 | **What should we do first?** | Never run out of stock · get my money in · write quotes · see where the money goes · share the work in my team · plan my start | The first work of the AI employees, and what stands on top of Home |
| 3 | **Who works with you, and what does each one do?** | Jobs that fit the business, or own words. And who reports to whom | People stand in the right department. This was missed by Owner 2 |
| 4 | **How do customers reach you?** | They come in · phone · WhatsApp · Instagram · website · marketplace | Where sales and enquiries come from, and which texts are prepared |
| 5 | **Where do you write things down today?** | In my head · paper · Excel · another app | Writing by one sentence, or an import from a table |
| 6 | **How do customers pay?** | Before · in parts · after the work · every month · on credit | How quotes, bills and reminders work |

- The **safety questions** of today (health, children, licence) stay.
- **Asked later, when it first matters:** how much money must always stay in hand, how much an employee may spend, and how long a
  quote is valid.
- **If the owner has not started:** who should buy it, what would they pay, what do you need to begin, and what stops you today?

## 2. How do others show what AI workers do?

| Example | What it shows | What we learn |
| --- | --- | --- |
| [Pixel Agents](https://github.com/martinmunozhr/pixel-agents) | A small office in pixel style; AI workers sit at desks. 3D is only an idea for later. Its makers say that the status is often wrong | Show only what really happened. Our status comes from saved tasks, not from guessing |
| [OfficeAI](https://dykyi-roman.github.io/pages/articles/18.html) | An office seen from above at an angle. A bubble says what somebody does, and colours show the state. The author says that it runs with under 5 % of the processor with 20 workers (not checked by us) | Rooms that look 3D, without real 3D, are enough and light |
| "AI Office" | Real 3D, an early test. The page could not be read | Nobody we found has finished a real 3D office |

**None of the pages we read shows what the AI workers say to each other.** Our employees leave a trace of that in every task, so our office
would show something new.

**Tools that could build it:** Vue Flow, the one named in design-v3, was closed on 17 November 2026. Its
[successor](https://vueflow.dev/whats-new/2026-11-17) `@xyflow/vue` 2.1.0 needs Vue 3.5.27 or newer, and we have 3.5.47. For real 3D:
[TresJS](https://github.com/Tresjs/tres), free. Sprint 9 decides with drafts.

## 3. Credits, and who else does this

| App | How paying works | What we learn |
| --- | --- | --- |
| [Lovable](https://docs.lovable.dev/introduction/credits-and-usage.md) | Credits. At zero the work stops, and goes on after a recharge. Limits for each person, with a warning. Bought credits are valid for 12 months | Exactly Mohit's idea. Warn before zero |
| [Relevance AI](https://relevanceai.com/docs/get-started/plans) | Pays for actions, and for the AI at cost. The counter turns red. Only the admin of the customer buys | One person buys, everybody uses |
| Polsia | About $49 a month and 20 % of the income. Reviews are poor: 1.8 of 5 on [one page](https://toolradar.com/tools/polsia), 2.7 of 5 from six reviews on [another](https://www.superappp.com/blog/polsia-review-2026-is-it-legit-pricing-real-reviews) (not sure, from a summary) | A company of AI workers that promises too much loses trust. Few jobs, done right |
| [Paperclip](https://raw.githubusercontent.com/paperclipai/paperclip/master/README.md) | Free and open. An org chart of AI workers, a budget for each, approvals | The nearest to us. It is made for developers and for work on software. It names no stock, no bills and no customers of a small shop |

### What our AI costs today

Measured on the sample companies with the cheapest Claude model, at about ₹87.5 for a dollar:

| Work | Cost |
| --- | --- |
| A whole restock, from the stock report to the request | about 17 paise |
| A quote | about 6 paise |
| A hire, or a new company | about 5 paise |
| The morning brief | under 2 paise |

A busy owner would cost perhaps ₹20 of AI a month (a guess). The server, backups and messages will cost more than the AI.
**So do not sell tokens, sell finished work:** "a quote costs 5 credits", not "you used 3,400 tokens". An owner understands the first one.

### Rules of the law, to check again before real money

This is not legal advice.

| Subject | What we read |
| --- | --- |
| Credits | If they can only be used in our own app and are never paid out, the central bank's approval [is not needed](https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12156) (closed wallet). Check the newest version |
| Payments | [Razorpay](https://razorpay.com/docs/payments/dashboard/test-live-modes.md) can be tried in a test mode without papers. Real payments need an account that was checked |
| Personal data | India's new rules for data: the main duties start on [13 May 2027](https://www.barandbench.com/view-point/meity-notifies-final-digital-personal-data-protection-rules-2025). We found no exception for start-ups |
| Tax on selling credits | Not read. Ask a chartered accountant before the first real payment |

## 4. Small tools we may need

| For | What | Link |
| --- | --- | --- |
| Sending with WhatsApp | A link `https://wa.me/<number>?text=<text>` opens WhatsApp with the text ready. The person presses send, the app sends nothing | [WhatsApp](https://faq.whatsapp.com/5913398998672934) |
| E-mail | Resend: 3,000 a month and 100 a day are free | [Prices](https://resend.com/pricing) |
