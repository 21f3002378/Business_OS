# What the server costs (looked up on 2026-12-15)

**For:** Mohit. Nothing is ordered before he says yes (D92, [sprint 15](sprints/sprint-15.md)). Prices are in US dollars, without tax, as the
web showed them today; the web pages of the services disagree in places, so **check the live page once before you pay**. The numbers
for our memory and CPU are my estimates from the code, not measured: sprint 15 measures them in the first day and corrects this page.

## Our app needs five parts

| Part | What it does | My estimate |
| --- | --- | --- |
| web | the pages and the API (gunicorn, 2 processes) | about 0.4 GB memory |
| worker | the AI employees' work (celery, 2 at a time) | about 0.35 GB |
| beat | the clock, once a minute (exactly one) | about 0.1 GB |
| PostgreSQL | all records | about 0.3 GB, 1 to 5 GB disk |
| Redis | queues and counters | about 0.06 GB |
| backup (a minute each night) | copies the database to a second place | almost nothing |

Together about **1.2 GB of memory** and a quarter of one CPU on average.

## Three ways to host it

| | Railway (my recommendation) | Render | Hetzner (one small server) |
| --- | --- | --- | --- |
| How it is billed | $5 a month plan, which includes $5 of use; use above that is added. Memory about **$10 per GB a month**, CPU about **$20 per vCPU a month**, disk $0.15 per GB, traffic out $0.05 per GB | Each service has its own price: a small web service **$7**, the same for a worker, so web + worker + beat = $21. Postgres from about **$6 to $19**, Key Value (Redis) from about **$10** | One virtual server, about **€5.5 to €6 a month** with an address (CX23, 2 CPU, 4 GB). Price rose in June 2026; one source says it is sometimes not for sale |
| Our app, per month | **about $18** (memory $12 + CPU $5 + disk $1). Between $15 and $25 depending on the real memory | **about $37 to $50** | **about $7** |
| Work for us | Least: `deploy.md` is written for it, a click to go back to the last version | Little, but dearer | **Most:** we install Docker, SSL, updates and backups ourselves, and keep the server safe |
| Why / why not | Cheap enough, fastest to start, the plan and the image fit | Dearer for five parts | The cheapest, but a personal server of Mohit's to look after, in the weeks that matter most |

**Until 28 February (about 6 weeks online):** Railway about **$27**, Render about $60 to $75, Hetzner about $10.

## The AI costs (separate from the server)

The server has its **own Claude key with its own monthly limit** (my proposal: **$20**). Prices per million tokens, from Anthropic's price list:

| Model | Input | Output | Cached input | Use |
| --- | --- | --- | --- | --- |
| Claude Haiku 5.5 (`claude-haiku-5-5`) | $0.10 | $0.50 | $0.01 | the daily work today (D56) |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | $2 | $10 | $0.10 | a middle choice for employees who plan |
| Claude Opus 5.5 (`claude-opus-5-5`) | $4 | $20 | $0.20 | the strongest one we would offer (D112) |
| Claude Fable 5.2 (`claude-fable-5-2`) | $8 | $40 | $0.20 | not planned |

A message to Aditi costs about 10 to 20 paise with Haiku (measured in sprint 10). Sonnet is 20 times dearer per token, Opus 40 times.
So a model for each employee (D112, sprint 16) must show its price before the owner picks it.

## Other small costs

| What | Price | Needed |
| --- | --- | --- |
| Cloudflare R2, the second place for copies | free up to 10 GB | yes (sprint 15) |
| UptimeRobot, the e-mail to you when the app is down | free | yes |
| An own address with a name (for example `businessos.in`) | about $12 a year | no, only if you want it |
| Real e-mails sent by the app | needs an own address, from about $0 to $20 a month for sending | no (the app sends nothing) |

## Total for the competition, my best estimate

| Item | Until 28 February |
| --- | --- |
| Railway | about $27 |
| Claude for the two owners (limit) | up to $20 |
| Everything else | $0 |
| **Together** | **about $47, and never more than about $60** with the limit |

## Sources

Railway: [pricing plans](https://docs.railway.com/reference/pricing/plans), [how Railway prices](https://www.withorb.com/pricing-atlas/railway). One page lists much higher rates for a beta kind of server; I took the standard rates. Render: [pricing](https://render.com/pricing), [a 2026 summary](https://www.activepieces.com/blog/render-pricing-2026-free-tier-workers-total-cost.md); the numbers for Postgres differ between pages. Hetzner: [price adjustment](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/), [Better Stack review](https://betterstack.com/community/guides/web-servers/hetzner-cloud-review/). Claude prices: Anthropic's model list as cached on 2026-11-03.
