# BusinessOS Master Atlas: Industries, Company Roles, AI Agent Plugins & Human-in-the-Loop Blueprint

This research blueprint maps **every major department and job role across real-world companies**, categorizes whether each job lives on a **PC/Digital Desk** or requires **Physical Fieldwork**, scores **how hard it is to build as an AI Agent plugin**, explains **how each agent works under the hood**, and shows **how human workers plug seamlessly into the loop** for physical tasks.

---

## 1. The Core Architecture Principle: "Digital Desk Spine + Physical Human Plug-Ins"

Your realization is spot-on: **AI agents can only operate inside a digital desk** (APIs, databases, browsers, documents, emails, chat, code, and spreadsheets). Every company—regardless of industry—splits into two layers:

1. **The Universal Digital Spine (75–95% AI-Automatable):** Leadership, Finance & Bookkeeping, Sales Ops, Marketing, Support Triage, Tech/IT, HR Ops, and Compliance tracking.
2. **The Physical / Human Edge (Human Plug-Ins):** Warehousing, delivery, on-site repairs, clinical care, live high-trust negotiations, statutory legal/tax sign-offs.

```mermaid
flowchart LR
    Owner["Owner / Founder"] --> CEO["CEO Agent (Planner & Delegator)"]
    subgraph DigitalSpine["AI Digital Desk Spine (Plugins)"]
        CEO --> Fin["Finance & Accounting Pod"]
        CEO --> Sales["Sales & Marketing Pod"]
        CEO --> Ops["Inventory & Procurement Pod"]
        CEO --> Tech["Tech & Tool Builder Pod"]
        CEO --> Sup["Support & HR Ops Pod"]
    end
    subgraph HumanBridge["Human Real-World Plug-In Loop"]
        Ops -->|"1. Mobile Task Card"| Field["Human Worker (Warehouse / Driver / Technician)"]
        Field -->|"2. Photo / GPS / OTP / Form Proof"| Verify["AI Verification & Ledger Update"]
        Verify --> Fin
        Verify --> Sup
    end
```

---

## 2. Industry Landscape: Digital Desk vs. Fieldwork & Collaborating Pods

Different businesses require completely different plugin combinations. Below is a comparison across **8 core industries**, plus how much of their total workload sits on a PC vs. in the physical field.

```mermaid
xychart-beta
    title "Estimated Digital-Desk Work (%) by Industry"
    x-axis ["SaaS & IT", "Digital Agency", "B2B Accounting/Legal", "E-Commerce D2C", "Logistics & Fleet", "Retail & F&B", "Healthcare Clinic", "Construction & Field"]
    y-axis "Digital Desk Share (%)" 0 --> 100
    bar [98, 92, 90, 68, 55, 42, 40, 35]
```

### Industry Comparison & Collaborating Agent Matrix

| Industry | Digital Desk vs. Fieldwork | Core AI Plugin Pack | Mandatory Human Plug-Ins | Collaborating Agent Chain Example | Overall Build Fit for BusinessOS |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. SaaS / Software & IT Firm** | **98% Digital** / 2% Field | CEO, PM, Scrum, App Builder, QA/Reviewer, DevOps, Tier-1 Support, SDR, FP&A | Enterprise sales closer, hardware/office IT (if any), statutory CA | `Support Agent` flags bug -> `PM Agent` specs fix -> `App Builder` patches -> `QA Agent` verifies -> `Support` replies to user | **Tier 1 (Best Beachhead)** |
| **2. Digital Marketing / Creative Agency** | **92% Digital** / 8% Field | CEO, Account Strategist, Copywriter, Social Manager, Ads Analyst, Bookkeeper, AR | Creative Director (taste sign-off), live video/photo shoot crew | `Ads Analyst` spots fatigue -> `Copywriter` drafts 3 hooks -> `Owner/Director` approves -> `Social/Ads` publishes & bills | **Tier 1 (Best Beachhead)** |
| **3. B2B Consulting / Accounting / Legal Practice** | **90% Digital** / 10% Field | CEO, Intake Qualifier, Document Extractor, Contract/Compliance Tracker, Bookkeeper, AR | Licensed CA / CPA / Attorney (legal sign-off), client relationship partner | `Intake` collects docs -> `Extractor` parses PDFs -> `Analyst` prepares schedules -> `Human CA` reviews & files | **Tier 1 (High Willingness to Pay)** |
| **4. E-Commerce / D2C Brand** (e.g., Coffee, Apparel) | **68% Digital** / 32% Field | CEO, Inventory Planner, Procurement, Support Agent, Ads/Growth, Bookkeeper, Content | Warehouse picker/packer, quality checker, 3PL/delivery rider | `Inventory` detects <5 days stock -> `Procurement` drafts PO -> `Finance` checks cash floor -> `Owner` approves -> `Warehouse Human` logs receipt | **Tier 2 (Strong Hybrid Fit)** |
| **5. Logistics, Freight & Fleet Ops** | **55% Digital** / 45% Field | CEO, Dispatch Planner, Exception Monitor, POD Doc Extractor, Freight Billing & AR | Truck drivers, fleet mechanics, loading dock supervisors | `Dispatch` assigns route -> `Driver` uploads POD photo -> `Doc Extractor` parses bill -> `Billing` sends invoice | **Tier 2 (Needs Mobile Driver Bridge)** |
| **6. Retail Store / Restaurant / Cloud Kitchen** | **42% Digital** / 58% Field | CEO, POS Sync/Bookkeeper, Inventory & Reorder, Vendor AP, Review Responder, Roster/HR | Chefs/baristas, cashiers, store cleaners, delivery staff | `POS Sync` sees ingredient burn -> `Inventory` alerts -> `Procurement` orders -> `Kitchen Human` marks delivery received | **Tier 3 (Low Tech Tolerance, Thin Margins)** |
| **7. Healthcare Clinic / Diagnostic Lab** | **40% Digital** / 60% Field | Appointment Triage, Intake Forms, Lab Summary Prep, Insurance/Billing, Follow-up Reminders | Doctors, nurses, lab phlebotomists, pharmacists | `Triage` books slot -> `Human Doctor` consults -> `Summary Agent` formats care plan -> `Billing` claims & `Follow-up` reminds | **Tier 3 (Heavy Regulation / HIPAA / Liability)** |
| **8. Construction / Real Estate / Field Services** | **35% Digital** / 65% Field | Lead Qualifier, BOQ Estimator, Material Procurement, Subcontractor AP, Milestone Billing | Site engineers, masons/technicians, safety inspectors | `Estimator` prices job -> `Procurement` schedules cement -> `Site Human` uploads geo-photo -> `Finance` triggers milestone invoice | **Tier 3 (Very High Field Dependency)** |

---

## 3. Master Catalog of All Company Roles, Sub-Tasks & Plugin Specs

Legend for **Environment** and **Agent Build Hardness**:
- **Environment:**
  - `Digital Desk`: 100% software, API, browser, email, docs, DB.
  - `Hybrid`: AI does 60–85% prep/tracking on PC; Human executes physical/judgment step.
  - `Field / Physical`: Must happen in the real world; AI only schedules, guides, and verifies proof.
- **Hardness:**
  - `Easy`: Single-domain structured prompt + DB/form tools + predictable validation.
  - `Medium`: Multi-step tool calls, external OAuth (Email/CRM/Stripe), state tracking, edge-case handling.
  - `Hard`: Complex reasoning, code/browser sandboxes, multi-agent orchestration, or high financial/legal risk.
  - `Human-Only`: Cannot be done by software alone; plug in a human via `/my-work` or mobile check-in.

---

### A. Executive & Analytics Department
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **CEO / Chief of Staff** | `Digital Desk` | `Hard` | Translates owner goals into org structure; decomposes projects into department tasks; resolves cross-dept bottlenecks; writes daily executive brief; gates high-risk actions via HITL approvals. | **Model:** Strong tier. **Tools:** Org Builder, Task Dispatcher, Message Bus, Company RAG, Approval Queue. **RBAC:** Read-all across company. **Circuit Breaker:** Max 8 delegation hops; must pause for Owner confirmation before hiring, spending, or external sends. |
| **Business / Data Analyst** | `Digital Desk` | `Medium` | Answers ad-hoc metrics questions; runs cohort/margin/retention queries; builds weekly KPI summaries; flags sudden drops in cash, orders, or conversion. | **Model:** Standard/Strong for SQL generation. **Tools:** Read-only SQL/metrics views (never raw PII tables unless permitted), Chart generator, CSV exporter. **Trigger:** Weekly cron + on-demand from CEO. |

### B. Finance & Accounting Department
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **Bookkeeper / Expense Clerk** | `Digital Desk` | `Easy`–`Medium` | Parses receipts/invoices (OCR); categorizes expenses (rent, wages, COGS, SaaS); matches bank statement lines; flags duplicate bills; maintains double-entry ledger. | **Model:** Fast tier + OCR/Vision. **Tools:** Receipt parser, Ledger write API (draft/save with Undo), Category ruleset. **Guardrail:** Never executes bank transfers; flags unknown vendors > threshold. |
| **AR / Collections Specialist** | `Digital Desk` | `Easy` | Tracks unpaid invoices & aging buckets (`7d`, `15d`, `30d+`); drafts polite WhatsApp/email reminders; records partial payments; escalates chronic defaulters. | **Model:** Fast tier. **Tools:** Invoice DB, WhatsApp/Email draft + send (behind `Ask me` or threshold rule). **Guardrail:** Strict tone template; stops reminders immediately once payment is logged. |
| **AP & Payroll Prep Clerk** | `Digital Desk` | `Medium` | Performs 3-way match (PO vs. Goods Receipt vs. Vendor Bill); calculates staff attendance/overtime deductions; queues payout batches for human bank sign-off. | **Model:** Standard tier. **Tools:** PO/GRN/Bill DB, Attendance DB, Bank payout export file (CSV/NEFT batch). **Guardrail:** **Zero direct bank transfer capability**—human owner always authorizes bank OTP. |
| **FP&A / Fractional CFO** | `Digital Desk` | `Hard` | 13-week cashflow forecasting; runway & burn-rate modeling; enforces minimum cash floor before approving POs; unit-economics & SKU profitability audits. | **Model:** Strong tier. **Tools:** Financial statements API, Scenario calculator, Budget alert hook. **Trigger:** Triggered automatically on large POs (`> 10%` of cash buffer) + monthly close. |
| **Statutory CA / Tax Signatory** | `Hybrid` / `Human` | `Human-Only` (Sign-off) | AI preps GST/VAT/TDS/tax schedules & reconciles books; **Human CA** audits compliance, applies digital signature, and files on government portals. | **Human Plug-In:** Exported ZIP/JSON audit pack + checklist task assigned to external CA role with restricted read-only `/money` access. |

### C. Sales & Revenue Department
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **Lead Researcher / SDR** | `Digital Desk` | `Medium` | Researches target accounts (ICP match); enriches emails/LinkedIn/company context; writes personalized outreach & 3-step follow-ups; logs replies in CRM. | **Model:** Fast/Standard. **Tools:** Web search/enrichment API, CRM write, Email sender with daily rate limit (e.g., max 30/day). **Guardrail:** Anti-spam cap, mandatory unsubscribe footer, HITL on first campaign batch. |
| **Inbound Quote / Estimator** | `Digital Desk` | `Medium` | Reads incoming WhatsApp/email/web inquiries; extracts scope/quantities; checks pricing tables & stock availability; drafts itemized quote PDF for approval. | **Model:** Standard. **Tools:** Pricing catalog DB, Stock API, PDF Quote generator. **Guardrail:** Cannot apply discounts beyond `X%` without Owner/CEO approval. |
| **Account Executive (Closer)** | `Hybrid` | `Hard` (Human Lead) | AI preps meeting brief, objection battlecards, call transcript notes, and contract redlines; **Human** leads live trust-building demos and final price negotiation. | **Human Plug-In:** AI attaches pre-call dossier to `/my-work`; human uploads call recording/notes; AI updates CRM stage & triggers onboarding. |
| **Field Sales / Retail Merchandiser** | `Field / Physical` | `Human-Only` | Visits physical shops, checks shelf placement, collects physical cheques/orders, builds local dealer relationships. | **Human Plug-In:** Mobile route list, geo-tagged check-in, voice-to-ledger note ("Collected ₹15,000 cheque from Sharma Stores") parsed by AI into CRM/Money. |

### D. Marketing & Growth Department
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **Content & SEO Writer** | `Digital Desk` | `Easy`–`Medium` | Keyword clustering; writes blog posts, landing page copy, product descriptions, email newsletters; enforces brand style guide from `Files`. | **Model:** Standard/Strong. **Tools:** Brand voice RAG, Web search, CMS/Notion draft API. **Guardrail:** Fact-check citations; no unverifiable medical/financial claims. |
| **Social Media & Community Manager** | `Digital Desk` | `Easy`–`Medium` | Schedules posts across LinkedIn/X/Instagram; drafts replies to comments/DMs; flags viral complaints to Support; tracks engagement. | **Model:** Fast/Standard. **Tools:** Social scheduling API, Comment feed, Image generator plugin. **Guardrail:** Public posting & crisis replies gated by HITL approval until probation ends. |
| **Performance Ads Analyst** | `Digital Desk` | `Medium`–`Hard` | Pulls daily Meta/Google Ads spend, CPC, CPA, ROAS; spots fatigued creatives; recommends budget shifts or pausing losing ad sets. | **Model:** Standard. **Tools:** Ads Manager read API + gated pause/budget API. **Guardrail:** Hard daily spend ceiling; cannot increase budget >15% without Owner click. |
| **Creative / Video Shoot Producer** | `Hybrid` | `Human` (Shoots) | AI scripts reels, generates variations/captions/thumbnails; **Human** shoots physical product video, approves aesthetic taste. | **Human Plug-In:** AI creates shot-list task -> Human uploads raw clips -> AI edits/captions & schedules. |

### E. Customer Support & Success Department
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **Tier-1 Support & Triage** | `Digital Desk` | `Easy`–`Medium` | Reads tickets/WhatsApp/emails; answers FAQs from verified `Files`/KB; looks up order/shipment status; tags urgency; routes bugs to Tech or refunds to Finance. | **Model:** Fast. **Tools:** Knowledge Base RAG, Order/Ticket DB (read-only), Reply draft/send. **Guardrail:** Never guesses policies not in enabled docs; auto-escalates angry sentiment or refund > ₹X. |
| **Customer Success / Retention** | `Digital Desk` | `Medium` | Sends onboarding check-ins; monitors usage drop/inactivity; nudges renewals; collects NPS/testimonials; alerts Owner on churn risk. | **Model:** Standard. **Tools:** Usage telemetry view, Email/WhatsApp, CRM health score. |
| **High-Touch Escalation Specialist** | `Hybrid` | `Human` (Sensitive) | Handles furious VIPs, legal threats, complex custom refunds, or empathetic phone calls after AI summarizes the entire ticket timeline. | **Human Plug-In:** AI hands off 5-bullet case summary + suggested compensation cap -> Human calls customer -> logs outcome. |

### F. Operations, Inventory & Supply Chain (Product Businesses)
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **Inventory & Demand Planner** | `Digital Desk` | `Medium` | Tracks stock levels, burn rate (`days of stock left`), reorder points, batch expiry, and dead-stock alerts; triggers Procurement when cover < threshold. | **Model:** Fast/Standard. **Tools:** Stock movement DB, Sales velocity view, Event trigger (`stock.low`). |
| **Procurement & Vendor Manager** | `Digital Desk` | `Medium` | Sends RFQs to vendors; compares quotes & lead times; checks cash floor with Finance; drafts Purchase Orders; chases late supplier deliveries. | **Model:** Standard. **Tools:** Vendor list, PO generator, Email/WhatsApp, Finance cash-check hook. **Guardrail:** PO issuance requires Owner/CFO approval above threshold. |
| **Warehouse Picker / Packer / QC** | `Field / Physical` | `Human-Only` | Counts physical stock, inspects incoming boxes for damage, packs orders, prints shipping labels, hands parcels to courier. | **Human Plug-In:** Pick-list queue on `/my-work`, barcode/count input, damaged-goods photo upload -> triggers stock ledger & vendor claim. |
| **Delivery Driver / Field Tech** | `Field / Physical` | `Human-Only` | Transports goods, installs equipment, repairs hardware on-site, collects COD/signatures. | **Human Plug-In:** Stop-by-stop route card, OTP/photo Proof of Delivery -> automatically marks order delivered & triggers invoice. |

### G. Technology, Product & Engineering Department
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **Product Manager (PM)** | `Digital Desk` | `Medium` | Collects user feedback & support escalations; writes PRDs, acceptance criteria, and prioritized backlogs; coordinates launches with Marketing/Support. | **Model:** Strong. **Tools:** Feedback/Ticket reader, Backlog DB, Spec doc writer. **RBAC:** No direct access to payroll or bank ledgers. |
| **Scrum / Delivery Coordinator** | `Digital Desk` | `Easy` | Tracks open/blocked tasks; pings devs/humans for updates; writes daily morning status lists & release notes. | **Model:** Fast. **Tools:** Task board API, Team chat bus. |
| **App / Tool Builder (Full-Stack)** | `Digital Desk` | `Hard` | Builds custom internal tools, declarative micro-apps, DB tables, webhooks, and workflow automations requested by the Owner/CEO inside a sandbox. | **Model:** Strong. **Tools:** Sandboxed Schema/UI/Workflow Builder, Git/Sandbox runner, API connector builder. **RBAC:** Zero access to production customer PII or finance tables during build. |
| **QA Tester & Code Reviewer** | `Digital Desk` | `Hard` | Reviews diffs for RBAC/security flaws; generates test cases; runs automated browser/API regression tests; blocks broken builds from shipping. | **Model:** Strong. **Tools:** Test runner, Headless browser sandbox, Security checklist linter. **Guardrail:** Mandatory gate before any internal tool goes live. |
| **DevOps / SRE Monitor** | `Digital Desk` | `Hard` | Watches server health, error spikes (500s), latency, disk/DB backups; diagnoses root causes; proposes hotfix/rollback. | **Model:** Standard/Strong. **Tools:** Logs/Metrics read API, Alert bus. **Guardrail:** Production restarts/migrations require Human/Owner approval. |
| **On-Site IT / Hardware Tech** | `Field / Physical` | `Human-Only` | Installs physical routers, POS machines, printers, laptops, biometric scanners. | **Human Plug-In:** Asset setup checklist + serial-number photo upload. |

### H. People, HR, Legal & Admin
| Role / Plugin | Env | Hardness | Exact Jobs & Sub-Tasks Performed | How to Build the AI Agent Plugin |
| :--- | :--- | :--- | :--- | :--- |
| **Recruiter / Candidate Screener** | `Digital Desk` | `Medium` | Drafts JDs; screens resumes against structured rubric; sends screening questionnaires; schedules human interviews. | **Model:** Standard. **Tools:** ATS/Applicant list, PDF parser, Calendar booking link. **Guardrail:** Transparent rubric scoring (avoid biased black-box rejections); human makes hire decisions. |
| **HR Ops & Attendance Admin** | `Digital Desk` | `Easy` | Tracks attendance/leaves (`Present`, `Half day`, `Absent`, `On leave`); answers policy questions from HR handbook; prepares offer/onboarding checklists. | **Model:** Fast. **Tools:** Attendance DB, HR Docs RAG, Onboarding task templates. **RBAC:** Strict isolation—only HR/CEO/Owner see salary/disciplinary records. |
| **Contract & Compliance Tracker** | `Digital Desk` | `Medium` | Extracts clauses, renewal dates, SLA penalties, and notice periods from vendor/client PDFs; alerts before auto-renewals. | **Model:** Standard/Strong. **Tools:** PDF extractor, Obligation calendar, Alert reminders. |
| **Legal Counsel / HR Mediator** | `Hybrid` / `Human` | `Human-Only` | Negotiates high-liability legal terms, handles employee disputes/terminations, signs binding contracts. | **Human Plug-In:** AI delivers redlined risk summary -> Human lawyer/owner signs off. |

---

## 4. How Agents & Humans Actually Collaborate (Sample End-to-End Workflows)

To make sure nothing falls between cracks, BusinessOS should model **event-driven handoffs** rather than isolated cron jobs:

```mermaid
sequenceDiagram
    participant Cust as Customer
    participant Sup as Support Agent (AI)
    participant Inv as Inventory Agent (AI)
    participant Proc as Procurement Agent (AI)
    participant Fin as Finance CFO Agent (AI)
    participant Own as Owner (HITL)
    participant Wh as Warehouse Human

    Cust->>Sup: Asks for 50 units urgently
    Sup->>Inv: Check stock & delivery timeline
    Inv-->>Sup: Only 12 units left (4 days cover)
    Inv->>Proc: Event stock.low -> Draft PO for 100 units
    Proc->>Fin: Check against ₹50,000 cash floor
    Fin-->>Proc: Cash OK (₹2,07,100 available)
    Proc->>Own: Approval Card (Send PO ₹24,000 to Apex?)
    Own-->>Proc: Clicks Approve
    Proc->>Wh: Mobile Task Card (Receive 100 units & upload photo)
    Wh-->>Inv: Marks 100 units received + photo proof
    Inv-->>Sup: Stock replenished -> Notify customer
```

---

## 5. Additional Crucial Research: Market, Monetization, Compliance & Build Priority

### 1. Best Go-To-Market Wedge (Do NOT Target Every Industry Equally on Day 1)
- **Launch Target (90%+ Digital):** Target **Solo Agencies, SaaS/IT Freelance Studios, D2C Online Sellers, and Accounting/Consulting Micro-Firms** first.
  - *Why:* They already live on laptops, have existing digital tools (Gmail, WhatsApp, Shopify, Stripe/Razorpay, GitHub, Sheets), have high token-to-value ROI, and require minimal custom hardware/field logistics.
- **Phase 2 Expansion (Hybrid Field):** Add **Construction, Clinics, Retail, and Fleet** once your mobile `/my-work` Human-Bridge (photo proof, GPS check-in, voice-to-ledger in Hindi/English) is rock-solid.

### 2. Business Model & Unit Economics for *You* (The Platform Maker)
If users run polling agents naively, your API bill will exceed their subscription. Protect your margins with:
1. **3-Tier Pricing Structure:**
   - **Starter (\$19–\$29/mo or ₹1,499/mo):** Includes base digital office + BYOK (Bring Your Own API Key) or small starter credit pool. Zero API risk for you.
   - **Growth (\$79–\$149/mo):** Managed credits included + External Integrations (WhatsApp/Gmail/Shopify/GitHub) + 10 active AI roles + usage top-up packs (30–50% markup over raw token cost).
   - **Agency / Multi-Company (\$299+/mo):** Manage multiple client companies under one login + white-label / custom plugins.
2. **Smart Model Routing (The 80/20 Cost Rule):**
   - Route **80% of tasks** (classification, OCR, attendance, morning lists, basic RAG, cron checks) to **Fast/Light models** (`~$0.0002–$0.0007` per call as seen in your logs).
   - Route **20% of tasks** (CEO multi-dept planning, SQL/code generation, complex contract review) to **Strong models**.
   - Enforce **hard per-task turn caps (e.g., max 6–10 turns)** and **daily company spend limits** that auto-pause loops.

### 3. Mandatory Legal, Security & Compliance Guardrails
- **Hard-Refuse Toxic/Regulated Data (PCI-DSS / DPDP / GDPR):** Never let agents store raw credit card numbers, CVVs, bank passwords, PINs, or Aadhaar/SSN numbers in `/lists` or unencrypted prompts (this is why Step 12 hard-refusal is critical).
- **Non-Repudiation & Auditability:** Every external email, WhatsApp, invoice, or PO must record *which agent* drafted it, *which prompt/file* triggered it, *which human* approved it, and *how many tokens* it cost.
- **Professional Liability Shield:** Include clear disclaimers and structural locks so AI agents **never** file taxes, issue medical diagnoses, sign binding legal contracts, or initiate bank payouts autonomously.

### 4. Recommended Plugin Build Order (Top 12 Plugins = 80% of Business Value)

| Priority | Plugin Pack | Why Build First |
| :--- | :--- | :--- |
| **Wave 1 (Universal Core)** | 1. **CEO Architect**, 2. **Bookkeeper/Expense**, 3. **AR/Collections**, 4. **FP&A Cash Guard**, 5. **Tier-1 Support (KB + WhatsApp/Email)**, 6. **Data Analyst** | Works for literally *every* paying business on Day 1. |
| **Wave 2 (Growth & Tech)** | 7. **Inbound Quote Estimator**, 8. **SDR / Lead Follow-up**, 9. **Content & Social Manager**, 10. **PM + App/Workflow Builder + QA Reviewer** | Unlocks revenue generation and custom internal tool creation. |
| **Wave 3 (Hybrid Operations)** | 11. **Inventory & Procurement Pod**, 12. **Human Field-Bridge (Mobile `/my-work` + Proof Verifier)** | Unlocks D2C e-commerce, wholesale, retail, and field-service companies. |
