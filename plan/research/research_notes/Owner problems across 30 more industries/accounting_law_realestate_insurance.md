# Owner problems: accounting/tax, law, real estate brokerage, insurance/advisory (workflow cards CA / LW / RE / IN)

Research note scope and honesty flags (read first):
- Researched 12 Dec 2026. India first, with US/UK where the workflow is different. Every card names its country.
- **Source labels used on cards:** [press] news report; [owner] the owner or operator in their own words; [observer] a journalist, student or academic quoting or describing operators; [vendor] written by a software or platform seller; [insurer] written by a professional-liability insurer's risk staff; [trade body] written by a professional association; [pre-2020] published before 2020; [snippet] seen only in a search-result extract because the page itself could not be opened (403/503). Treat [snippet] items as leads to check, not as confirmed facts.
- **First-person owner accounts with full step detail were scarce.** Most step-by-step workflow material online is vendor content. Where a card leans on vendor or insurer material, it says so. No interview or quote here is invented. Where no owner quote exists, the card says "none found".
- **Reddit was not tried.** The shared web-search budget ran out partway through, so the last planned searches did not run: Indian advocate fee-recovery cases, US agency producer non-piracy disputes, Mumbai rental-broker WhatsApp press. Inman, Business Standard (2012 broker piece and 2024 broker-influencer piece), Minnesota Lawyer and Rough Notes all returned 403/503.

---

## What concrete workflows do these practices run? (workflow cards)

### Takeaway
The four trades share one pattern. A fixed outside deadline (GST 11th/20th, tax-audit date, hearing date, policy renewal date, developer payout terms) arrives while clients and counterparties are late or informal: data sent late, oral brokerage deals, unsigned declinations. The owner keeps the risky decisions: what to sign or file, whether to extend, which juniors get which briefs, whether to drop a client. A missed or undocumented step costs real money: a broker's 2% claim thrown out, an E&O claim over a deductible typed wrong on a certificate, penalties and lost carry-forward losses.

### Cited Findings

#### CA1 — Monthly GST return crunch (India, Bengaluru plus generic CA-firm calendar)
- **Sources:** academic case study of Girish G R & Associates, Bengaluru, written by a student researcher and a professor at CMS Business School, Dec 2025 [observer] — [Zenodo](https://zenodo.org/records/17810423). TaxGuru "How CA firms manage multi-client accounting and GST", 2 Dec 2026, tagged #AD and promoting Munim [vendor] — [TaxGuru](https://taxguru.in/goods-and-service-tax/ca-firms-manage-accounting-gst-compliance-multiple-clients.html). Taxscan, 13 Jan 2025 [press] — [Taxscan](https://www.taxscan.in/pain-of-gst-due-date-extension-around-holidays-the-untold-story-of-cas-and-tax-practitioners/478530).
- **Trigger:** each month's GSTR-1 date (11th) and GSTR-3B date (20th).
- **Steps and who does each:** (1) the client sends sales and purchase registers, credit/debit notes, RCM entries, import bills of entry and bank statements. (2) Firm staff close the client's books and reconcile the bank by the 7th. (3) Staff match sales against e-invoice data and the GSTR-1 draft by the 10th. (4) GSTR-1 is filed by the 11th, with GSTR-1A for corrections. (5) Staff reconcile purchases against IMS and GSTR-2B (available on the 14th) and finish IMS actions by the 18th. (6) GSTR-3B is filed and tax paid by the 20th. (7) At month-end, staff check GST intimations and returns near the three-year filing limit. The vendor page does not say who reviews or signs off. — [TaxGuru (vendor)](https://taxguru.in/goods-and-service-tax/ca-firms-manage-accounting-gst-compliance-multiple-clients.html)
- **Tools:** Tally Prime (through a connector), Excel/CSV/JSON imports, GST portal, IMS, GSTR-2B. Munim is the vendor's own product. — [TaxGuru (vendor)](https://taxguru.in/goods-and-service-tax/ca-firms-manage-accounting-gst-compliance-multiple-clients.html)
- **What went wrong:** the case study blames "delayed client data submissions, incomplete invoices, manual reconciliation" and portal glitches near the due date. It says 60-70% of the filing workload piles up in the last five days of the cycle (the measurement method is not given). The results are long hours and a higher risk of error. No money cost is stated. — [Zenodo](https://zenodo.org/records/17810423)
- **Portal failure:** the GST portal went down on 10 Jan 2025 and professionals worked through the weekend so clients would not pay late fees. Taxscan calls deadline extensions "a double-edged sword": they "pile on additional work" for CAs. — [Taxscan](https://www.taxscan.in/pain-of-gst-due-date-extension-around-holidays-the-untold-story-of-cas-and-tax-practitioners/478530). The GSTR-3B portal crashed on 20 Apr 2026 and GSTN acknowledged filing difficulties. — [Taxscan](https://www.taxscan.in/top-stories/govt-considering-to-extend-gstr-3b-deadline-gstn-says-it-regrets-technical-glitches-1445172)
- **Fixes recommended:** staggered client scheduling, checklist-driven reviews, an early data-submission policy. — [Zenodo](https://zenodo.org/records/17810423)
- **Recurring routine:** monthly, 11th / 14th / 18th / 20th.
- **Owner quote:** none found. The case study quotes no partner.

#### CA2 — Tax-audit and ITR season under portal and utility delays (India)
- **Source:** Business Today, 24 Sep 2025 [press] — [Business Today](https://www.businesstoday.in/personal-finance/tax/story/tax-audit-deadline-extension-requested-amid-income-tax-portal-glitches-495532-2025-09-24)
- **Trigger:** the annual tax audit report (TAR) date and the ITR date for audit cases (AY 2025-26).
- **Steps and who:** the CA prepares and reconciles the audit reports (Forms 3CA-CD, 3CB-CD, 10B, 10BB) and files them on the income-tax portal. When the window is too short, CA associations step in. The Karnataka State CA Association wrote to the PMO and the Jalandhar CA Association to the Finance Ministry. CA Hardik Kakadiya (CAAS president) asked for TAR to move to 30 Nov 2025 and audit-case ITRs to 31 Dec 2025. The Tax Bar Association filed a PIL in the Rajasthan High Court, which on an interim basis directed CBDT to extend the TAR date (the article gives both Oct 30 and Oct 31). — [Business Today](https://www.businesstoday.in/personal-finance/tax/story/tax-audit-deadline-extension-requested-amid-income-tax-portal-glitches-495532-2025-09-24)
- **What went wrong:** the audit-report forms were released only in mid-August. The portal had login failures, downtime, e-verification and upload errors, payment discrepancies and AIS download problems. Support was automated helpline replies. A Chandigarh association separately cited AIS vs Form 26AS mismatches [snippet] — [CAalley](https://www.caalley.com/news-updates/indian-news/extend-itr-and-tax-audit-deadlines-due-to-tax-portal-glitch-data-mismatch-in-ais-and-form-26as-new-icai-format-says-cctax).
- **Cost:** the PIL says the failures "unfairly expose taxpayers to penalties, interest liabilities, and loss of carry-forward of certain losses." — [Business Today](https://www.businesstoday.in/personal-finance/tax/story/tax-audit-deadline-extension-requested-amid-income-tax-portal-glitches-495532-2025-09-24)
- **Decision point the owner keeps:** the CA signs and uploads the audit report. Whether to file on time on a shaky portal or wait for an extension is the CA's call.
- **Recurring routine:** annual. TAR around 30 Sep, audit-case ITR around 31 Oct, in the same weeks as monthly GST.
- **Owner quote:** none found from an individual CA. The quote above is from the PIL.

#### CA3 — Sole proprietor: one person owns acceptance, review, billing and recovery (India)
- **Sources:** CA Harsh Arora, "Why CA firms and sole proprietors are increasingly moving towards collaboration", *The Chartered Accountant* (ICAI journal), May 2026 [owner/practitioner, ICAI publication] — [ICAI CA Journal](https://cajournal.icai.org/article-details/why-ca-firms-and-sole-proprietors-are-increasingly-moving-towards-collaboration). CA Amresh Vashisht, TaxGuru, 25 Aug 2026 [owner/practitioner opinion] — [TaxGuru](https://taxguru.in/corporate-law/ca-firms-peanut-earnings-trap-growth-roadmap.html)
- **Trigger:** taking on a client, quoting a fee, collecting it.
- **Steps and who:** client acceptance, review, billing, recovery, technical decisions and crisis handling usually sit with one proprietor. Proprietor time goes to "collecting, correcting and reconciling client data". Staff often lack "independent organisational memory". — [TaxGuru](https://taxguru.in/corporate-law/ca-firms-peanut-earnings-trap-growth-roadmap.html)
- **Decision points and limits:** fees are low and standardised, "a fee that bears little relationship to the responsibility assumed", and competition is mostly on fee cuts. Review meetings are often free, "an informal conversation for which no fee is charged". Advice "cannot be silently added to a low-priced filing engagement" (scope creep). Vashisht says firms should track "recovery cycle" and "write-offs". — [TaxGuru](https://taxguru.in/corporate-law/ca-firms-peanut-earnings-trap-growth-roadmap.html)
- **What went wrong:** "Delayed or disputed fee recoveries", "Limited bargaining power even with mid-sized businesses", "Pressure from clients to compromise on compliance". — [ICAI CA Journal](https://cajournal.icai.org/article-details/why-ca-firms-and-sole-proprietors-are-increasingly-moving-towards-collaboration)
- **Recovery options:** a secondary legal blog says a CA may exercise a lien over client papers for unpaid fees, citing ICAI Code of Ethics s.240.4F (not checked against the Code) — [iPleaders](https://blog.ipleaders.in/can-ca-sue-client-non-payment-fees/)
- **Owner quote:** "payment certainty often determines prioritization of work" (CA Harsh Arora, on small-town practice) — [ICAI CA Journal](https://cajournal.icai.org/article-details/why-ca-firms-and-sole-proprietors-are-increasingly-moving-towards-collaboration)

#### CA4 — Articles/staff crunch and turnover (India) — partial card
- **Sources:** ICAI presentation by CA Nilesh Vikamsey (WIRC) [trade body; snippet — PDF not opened] — [WIRC-ICAI PDF](https://old.wirc-icai.org/images/material/Future-Ready-CA-NileshV.pdf). Taxscan on articleship stipends [press] — [Taxscan](https://www.taxscan.in/ca-articleship-stipend-should-be-increased-for-icai-students/131574). ICAI draft stipend amendment 2026 [press] — [CAclubindia](https://www.caclubindia.com/news/icai-proposes-higher-stipend-for-ca-articleship-students-under-draft-amendment-regulations-2026-26641.asp)
- **Findings:** the deck lists "Staff/ Articles crunch" among problems in CA offices and says 81% of member firms have fewer than 10 staff [snippet]. Students have complained about stipends since Oct 2018 and say the rates had not changed in 30-35 years. — [Taxscan](https://www.taxscan.in/ca-articleship-stipend-should-be-increased-for-icai-students/131574). ICAI's 2026 draft proposes higher minimum stipends tied to city population, taking effect only after final notification. — [CAclubindia](https://www.caclubindia.com/news/icai-proposes-higher-stipend-for-ca-articleship-students-under-draft-amendment-regulations-2026-26641.asp)
- **What went wrong:** a vendor page says client context is lost when article clerks or staff leave [vendor; snippet] — [Deeper Designs](https://www.deeperdesigns.in/for/ca-firms)
- **Owner quote:** none found.

#### CA5 — Late documents, unresponsive clients, unpaid work in progress (US)
- **Sources:** Journal of Accountancy, "How to deal with last-minute clients", Sep 2019 [pre-2020; press quoting owners] — [JofA 2019](https://www.journalofaccountancy.com/issues/2019/sep/dealing-with-last-minute-clients.html). JofA Feb 2022 by CNA risk director [insurer] — [JofA 2022](https://www.journalofaccountancy.com/issues/2022/feb/unresponsive-clients-professional-liability-risk/). JofA Aug 2026 by CNA [insurer] — [JofA 2026](https://www.journalofaccountancy.com/issues/2026/aug/right-sizing-risk-management). JofA Mar 2020 by an academic [observer] — [JofA 2020](https://www.journalofaccountancy.com/issues/2020/mar/tax-busy-season-new-client-strategies.html)
- **Trigger:** the tax-season filing deadline (April 15 in the US).
- **Steps and who:**
  - Partner L. Quinn Hart (Strothman and Company, Louisville) sends earlier reminders listing the documents needed, uses drag-and-drop upload that shows what is outstanding, and phones business clients in mid-March if they have not scheduled their work, to decide whether to extend.
  - Ryan Hagan (Altruic Advisors) gives clients item-by-item checklists. His staff scan internal records for lagging accounts. Extra work from chasing documents is billed under the engagement letter.
  - Some firms set a cutoff at least four weeks before the deadline, after which returns are extended automatically. — [JofA 2019](https://www.journalofaccountancy.com/issues/2019/sep/dealing-with-last-minute-clients.html)
- **Decision points and limits:**
  - Do not file an extension for a client who has not responded without their written permission. The CPA risks an IRC s.7216 penalty of up to $1,000 and/or up to one year in prison per violation.
  - Document the client's decision on return positions in writing (email is enough).
  - The engagement letter sets the document due date and extra fees for incomplete books. — [JofA 2022](https://www.journalofaccountancy.com/issues/2022/feb/unresponsive-clients-professional-liability-risk/)
  - If invoices go unpaid, "the CPA should pause services and call the client to find out why", then confirm the payment plan by email. "Aggressive collections often result in counterclaims for malpractice." — [JofA 2026](https://www.journalofaccountancy.com/issues/2026/aug/right-sizing-risk-management)
  - Busy-season prospects: require substantial prepayment, a signed engagement letter and a mostly completed questionnaire first. "Resolve now to resist giving free advice." — [JofA 2020](https://www.journalofaccountancy.com/issues/2020/mar/tax-busy-season-new-client-strategies.html)
- **What went wrong:** a newly married couple's joint-filing position was taken without their input. The wife's student-loan forgiveness was later denied and a claim followed. — [JofA 2022](https://www.journalofaccountancy.com/issues/2022/feb/unresponsive-clients-professional-liability-risk/)
- **Owner quotes:** "We actually got a lot of information sooner" (L. Quinn Hart). "If there's additional accounting work, you're going to get dinged for that" (Ryan Hagan). "We'll try to get it out, but no guarantee" (Paul Grummett, Kline & Company, on last-minute clients). — [JofA 2019](https://www.journalofaccountancy.com/issues/2019/sep/dealing-with-last-minute-clients.html)

#### LW1 — Senior's chamber: how briefs, fees and juniors are split (India: Delhi, Mumbai, Kolkata)
- **Sources:** Bar & Bench series "What do senior lawyers pay their junior advocates?": Delhi, 13 Jan 2023 — [B&B Delhi](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-i-delhi-lawyers); Mumbai, 20 Jan 2023 — [B&B Mumbai](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-ii-mumbai-lawyers); Kolkata, 6 Mar 2023 — [B&B Kolkata](https://www.barandbench.com/columns/what-do-senior-lawyers-pay-their-junior-advocates-in-kolkata) [press quoting owners]
- **Trigger:** a new brief comes into the chamber.
- **Steps and who:**
  - The senior gives each new matter to one junior, who is then briefed by the solicitor directly ("devilling" on the Calcutta Original Side). — [B&B Kolkata](https://www.barandbench.com/columns/what-do-senior-lawyers-pay-their-junior-advocates-in-kolkata)
  - On the Appellate Side, Senior Advocate Milon Mukherjee's **clerks negotiate fees with clients**. Juniors get 15% of what he charges plus a monthly sum of at least ₹20,000. — [B&B Kolkata](https://www.barandbench.com/columns/what-do-senior-lawyers-pay-their-junior-advocates-in-kolkata)
  - In Mumbai, fees go from the attorney's (solicitor's) office to the senior. Juniors may take their own matters. — [B&B Mumbai](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-ii-mumbai-lawyers)
  - In Delhi, Vikas Pahwa's juniors get a fixed sum for living costs, and "They are allowed to raise bills in some cases." — [B&B Delhi](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-i-delhi-lawyers)
- **Decision points the senior keeps:** whether to pass on briefs, whether juniors may bill separately or take their own cases, and whether and how much to pay. — [B&B Mumbai](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-ii-mumbai-lawyers)
- **Training and turnover:** Venkatesh Dhond puts the "gestation period" before a junior earns at about five years. Sudeshna Hazra left practice for a corporate job when her pay stagnated. — [B&B Mumbai](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-ii-mumbai-lawyers); [B&B Kolkata](https://www.barandbench.com/columns/what-do-senior-lawyers-pay-their-junior-advocates-in-kolkata)
- **Owner quotes:** "I may pass on briefs and may even give stipends. However, this is a pupillage system." (Ravi Kadam). "Juniors are not servants, they are associates." (Rafique Dada) — [B&B Mumbai](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-ii-mumbai-lawyers)

#### LW2 — Junior advocate's day-to-day and why juniors leave (India)
- **Source:** Bar & Bench opinion column by a final-year law student, 12 Aug 2025 [observer; pay figures not verified] — [B&B](https://www.barandbench.com/columns/young-lawyers-glorified-slaves)
- **Steps and who:** juniors handle case briefs, court filings, travel and photocopying, "fetching files and making endless copies". They attend hearings and watch from the benches, and some argue a first contested bail hearing.
- **Limits:** juniors are often expected to be "available 24/7" with no travel reimbursement and about 12-hour days. When the stipend is paid depends on "a senior's cash flow or goodwill". "Juniors can be dismissed overnight."
- **Pay (author's figures):** metro first-year juniors ₹10,000-15,000 a month; district courts ₹5,000-8,000, with no contract.
- **Owner quote:** none. The writer is not an owner.

#### LW3 — Starting independent practice, the hearing-date routine, client intake (India)
- **Sources:** SuperLawyer interview with Nitish Bagri, founder of NBA Legal Consultants (Rajasthan), 6 Dec 2024 [owner] — [SuperLawyer](https://superlawyer.in/from-humble-beginnings-to-independent-practice-a-litigators-reflection-on-hard-work-mentorship-and-the-road-to-success-nitish-bagri-founder-managing-partner-at-nba-legal-consultan). Advocate-diary and cause-list practice guides [vendor] — [Digital Lawyer Diary](https://digitallawyerdiary.com/blog/how-to-manage-advocate-diary); [Nowlez](https://www.nowlez.com/blog/cause-list-apps-india-advocates); [IndiaCaseStatus](https://indiacasestatus.com/blog/how-lawyers-track-multiple-court-cases)
- **Trigger:** the next day's cause list, or an urgent matter (e.g., a writ for admission with stay).
- **Steps and who:**
  - Bagri started his own chambers in 2015 after working under seniors. In his early years he argued, appeared, drafted and dealt with clients himself.
  - He describes his senior calling him back to chambers late at night to prepare an urgent admission-with-stay matter.
  - Rajasthan courts sit 8 AM-1 PM in summer ("Morning Courts"). — [SuperLawyer](https://superlawyer.in/from-humble-beginnings-to-independent-practice-a-litigators-reflection-on-hard-work-mentorship-and-the-road-to-success-nitish-bagri-founder-managing-partner-at-nba-legal-consultan)
  - The vendor guides recommend a nightly check (around 6:30 PM) of the next day's cause list including supplementary lists, a check that the listing still holds after bench changes, a diary shared with the junior or clerk so next dates match, and a fee ledger with receipt numbers [vendor]. — [Nowlez](https://www.nowlez.com/blog/cause-list-apps-india-advocates); [Digital Lawyer Diary](https://digitallawyerdiary.com/blog/how-to-manage-advocate-diary); [IndiaCaseStatus](https://indiacasestatus.com/blog/how-lawyers-track-multiple-court-cases)
- **What went wrong:** clients doubt a lawyer with two or three years' experience, especially in property, service or criminal matters. Clients overrate their cases, so a frank assessment is the owner's job. "burnout is common in our profession". — [SuperLawyer](https://superlawyer.in/from-humble-beginnings-to-independent-practice-a-litigators-reflection-on-hard-work-mentorship-and-the-road-to-success-nitish-bagri-founder-managing-partner-at-nba-legal-consultan)
- **Fee setting:** he raises it only as a question, with no method given.
- **Recurring routine:** daily cause list; hearing dates; seasonal court timings.
- **Owner quotes:** "the first thing is how would you get clients?" and "How would you justify your fees when you are getting the work?" (Nitish Bagri) — [SuperLawyer](https://superlawyer.in/from-humble-beginnings-to-independent-practice-a-litigators-reflection-on-hard-work-mentorship-and-the-road-to-success-nitish-bagri-founder-managing-partner-at-nba-legal-consultan)

#### LW4 — Solo and small-firm fee collection and continuity (US / Canada / UK) — partial card, mostly [snippet]
- **Findings:**
  - An ABA Journal piece warns that "if you get too aggressive about collecting, very often the response is a lawsuit against you for negligence" [snippet] — [ABA Journal](https://www.abajournal.com/magazine/article/when_letting_a_bill_go_unpaid_can_be_good_for_business)
  - An Ontario sole practitioner (CBA PracticeLink) advises taking a big enough retainer up front "so that you're not chasing clients for money" [snippet] — [CBA](https://cba.org/resources/cba-practicelink/collecting-unpaid-accounts/)
  - Above the Law (2011) contrasts small-firm collection trouble with Biglaw [pre-2020; snippet] — [ATL](https://abovethelaw.com/2011/09/size-matters-show-me-the-money/)
  - UK: the SRA's starter pack names the death or serious illness of a sole practitioner, and gaps in indemnity insurance, as key risks. It says a lack of succession and exit planning threatens viability [regulator; snippet] — [SRA](https://www.sra.org.uk/solicitors/guidance/ethics-guidance/sole-practitioners-and-small-firms-regulatory-starter-pack/). The Law Society publishes a compliance calendar for small firms. — [Law Society](https://lawsociety.org.uk/topics/small-firms/resources-for-sole-practitioners)
- **Owner quote:** none verified. The quotes above come from search snippets of pages that could not be opened.

#### RE1 — Broker introduces buyers, deal closes through someone else, 2% claim rejected (India, Mumbai)
- **Source:** Free Press Journal, 30 May 2026, reporting a MahaRERA order of 22 May 2026 (Premji Anandji Rambhia v Arkade Developers) [press] — [FPJ](https://www.freepressjournal.in/mumbai/maharera-rejects-brokers-claim-for-2-commission-in-santacruz-west-flat-deal-case)
- **Trigger:** a buyer introduced by the broker books a unit.
- **Steps and who:**
  - The broker, a RERA-registered agent for Arkade Aura in Santacruz West, says he took prospects on site visits for about two years.
  - In Sep 2025 he sent buyers Suresh and Kunal Visaria a 4 BHK floor plan and discussed an indicative price.
  - The buyers closed through Shrikant Prasad, who was not a registered agent. The broker says this was done to avoid his 2% brokerage.
  - The developer logged the 17 Sep 2025 site visit with Prasad in its "Member Referral Register". It said the broker "did not register or tag the buyers" within the required window and took no part in negotiations.
- **Information and tools:** floor plan; oral understanding; the developer's referral register and lead-tagging window. The article mentions no written CP agreement and no WhatsApp or email evidence.
- **Decision and limit:** with no written agreement setting a percentage or conditions, and no proof the broker was the "effective and direct cause" of the sale, MahaRERA said it had no power to award brokerage. It dismissed the complaint and left the civil court open.
- **Cost:** the 2% brokerage on a 4 BHK in Santacruz West (the rupee value is not stated), plus the time spent on the complaint.
- **Owner quote:** none from the broker. The order says: "The complainant is mainly relying upon alleged oral understanding, market practice and prior interactions with the purchasers." — [FPJ](https://www.freepressjournal.in/mumbai/maharera-rejects-brokers-claim-for-2-commission-in-santacruz-west-flat-deal-case)

#### RE2 — Commission withheld over a new MahaRERA certificate requirement (India, Mumbai)
- **Source:** Free Press Journal, 26 Apr 2024 [press; agent's own allegations] — [FPJ](https://www.freepressjournal.in/business/jwalamukhi-fatchuka-hai-real-estate-agent-ravi-kewalramani-accuses-chandak-group-of-withholding-commission)
- **Trigger:** the deal completes and the agent claims commission.
- **Steps:** agent Ravi Kewalramani says he helped sell a Chandak Group commercial office in Andheri. After the transaction the developer denied commission "on technical grounds": he did not hold the real estate competency certificate MahaRERA introduced in 2024, which requires a test. He says his "commitments" kept him from getting it. He went public on video and asked MahaRERA to step in. He alleges the developer does this to other brokers to earn interest on the money it holds. No developer response is reported.
- **Recurring routine:** RERA agent registration and the new competency certificate act as a gate on getting paid.
- **Cost:** the full commission (amount not stated).
- **Owner quote:** brokers are "exploited and neglected" (Kewalramani). Video caption: "The Broker is Crushed!" — [FPJ](https://www.freepressjournal.in/business/jwalamukhi-fatchuka-hai-real-estate-agent-ravi-kewalramani-accuses-chandak-group-of-withholding-commission)

#### RE3 — Channel-partner payout timing and lead-ownership fights (India) — mostly [vendor] / [pre-2020]
- **Sources:** Business Standard 2012 [pre-2020; snippet] — [BS 2012](https://www.business-standard.com/article/companies/super-brokerage-firms-pushing-brokers-out-of-business-112060300017_1.html). Business Standard c.2008 [pre-2020; snippet] — [BS 2008](https://www.business-standard.com/article/companies/realtors-double-broker-commission-108102901016_1.html). CRM and CP-software vendor guides [vendor] — [TatvaCRM](https://tatvacrm.com/resources/crm-for-real-estate-india); [Sthan](https://sthan.org/blog/channel-partner-commission-tracking-real-estate-india); [Makanify](https://makanify.com/blog/channel-partner-management-india-builders)
- **Trigger:** a booking by a buyer the channel partner (CP) sourced.
- **Payout terms:** in 2012 builders were "supposed to pay commission to the broker once the buyer makes 35 per cent of the payment", and were delaying [pre-2020; snippet]. One published developer term set out in a vendor guide: commission accrues at booking, becomes payable only after full receipt and registration, then is paid within 45 days [vendor]. A vendor claims CPs wait 60-90 days (unsourced) [vendor].
- **Tracking:** a vendor recommends that brokers record the deal-closed date, commission invoice date, expected payment date and actual payment date. — [TatvaCRM](https://tatvacrm.com/resources/crm-for-real-estate-india)
- **Lead-ownership dispute:** a broker walks a buyer into the sales gallery. Weeks later the buyer enquires again through the developer's Google ad and books, and both sides claim the commission [vendor example]. Leads shared over WhatsApp can leave one buyer called by several brokers, and developers then refuse commission [vendor].
- **Historical:** c.2008 a Mumbai broker said "builders would refuse to pay us any brokerage for selling their flats. Our commissions mainly came from buyers." [pre-2020; snippet] — [BS 2008](https://www.business-standard.com/article/companies/realtors-double-broker-commission-108102901016_1.html)
- **Owner quote:** only the pre-2020 snippet above.

#### RE4 — Signed buyer agreement before any home tour (US, after the NAR settlement)
- **Sources:** Inman, 20 Aug 2024 [press; snippet — 403] — [Inman](https://inman.com/2024/08/20/when-is-a-buyer-contract-required-at-showings-but-not-open-houses). NAR "Written buyer agreements 101" [trade body; snippet] — [NAR](https://www.nar.realtor/the-facts/written-buyer-agreements-101). Zillow touring agreement [vendor; snippet] — [Zillow](https://www.zillow.com/agents/zillow-touring-agreement-nar-settlement)
- **Trigger:** a buyer asks to tour a home.
- **Steps and who:** the agent must have a written agreement with any buyer they are "working with" before that buyer "tours any home". Open houses and ministerial acts with no expectation of pay are excluded. The agreement must state compensation (e.g., $0, flat fee, percent, hourly). The buyer broker cannot receive more than that amount from any source. Zillow and StreetEasy offer 7-day touring-only agreements. ShowingTime shows a pop-up reminder before a showing is booked. — [Inman](https://inman.com/2024/08/20/when-is-a-buyer-contract-required-at-showings-but-not-open-houses); [NAR](https://www.nar.realtor/the-facts/written-buyer-agreements-101); [Zillow](https://www.zillow.com/agents/zillow-touring-agreement-nar-settlement)
- **Decision point:** the compensation figure is negotiated with the buyer and written down before the first tour. Contrast RE1, where India's oral market practice lost the broker his claim.
- **Owner quote:** none found (Inman not readable).

#### RE5 — Rental brokerage leads handled on WhatsApp (India, Noida / Bengaluru) — [vendor: Meta-written]
- **Source:** WhatsApp "Small Business Stories: RentMantra" (Noida, founded 2016) [vendor] — [WhatsApp](https://www.whatsapp.com/stories/business/India/rent-mantra?lang=en). Brongo (Bengaluru broker aggregator) story [vendor; snippet] — [WhatsApp Brongo](https://www.whatsapp.com/stories/business/India/brongo?lang=en)
- **Steps:** they share business information and hours, send property images, pitch services in chat in place of email, and track messages. The page does not say who on the team replies.
- **Claimed results (self-reported):** 10% more customers, 15-20% more sales.
- **Pricing seen on a small broker's WhatsApp channel:** half a percent on resale and half a month's rent on 11-month leases (Navi Mumbai/Nashik; ~117 followers) [snippet] — [WhatsApp channel](https://whatsapp.com/channel/0029VbAJ4aS05MUnYtrYV133)
- **Owner quotes:** "Funds, team coordination, acquiring and managing clients are the main challenges we had" (Shobhit Rajput, RentMantra) — [WhatsApp](https://www.whatsapp.com/stories/business/India/rent-mantra?lang=en). "WhatsApp has a better delivery and response rate. Clients like to stick to known means of communication" (Brongo founder) [snippet] — [WhatsApp Brongo](https://www.whatsapp.com/stories/business/India/brongo?lang=en)

#### IN1 — LIC agent: house visits, paperwork, renewals and claims on commission only (India, Chennai / Thrissur)
- **Source:** The Federal, 2 Nov 2026 [press quoting agents; two agents' names changed] — [The Federal](https://thefederal.com/category/business/squeezed-lic-agents-and-irdais-new-commission-cap-proposal-261574)
- **Trigger:** prospecting for new policies, and servicing existing ones (renewals, claims).
- **Steps and who:**
  - "Natraj" (30+ years) makes dozens of visits to customers' homes to explain policies, then about a dozen more "to get documents in order". He helps with renewals and claims, which he calls "an arduous exercise".
  - "Shobha" sells part-time for 2-3 hours a day at her children's school gate and a temple.
  - An LICAOI official says much of the prospecting, travel and paperwork is unpaid.
- **Limits and money:** no salary; income is commission only. First-year commission fell from 35% to 28% for applicable business in the 2024 restructuring. Natraj now earns ₹300-500 per deposit on deposit schemes.
- **Regulator:** IRDAI's 23 Sep 2026 consultation paper proposes product- and channel-wise commission caps, public disclosure of each agent's payouts, recovery of commission in mis-selling cases, and a minimum qualification raised to Class 12. The LICAOI estimates the qualification change could remove 30-40% of agents.
- **Owner quotes:** "That barely covers my fuel and phone expenses" (Natraj). "Even while inflation is shooting up, my commissions are going to come down" (Shobha). — [The Federal](https://thefederal.com/category/business/squeezed-lic-agents-and-irdais-new-commission-cap-proposal-261574)

#### IN2 — Commission restructuring and the clawback on early surrender (India)
- **Source:** Business Today, 25 Oct 2024 [press; agents' federation letter] — [Business Today](https://www.businesstoday.in/personal-finance/insurance/story/lic-agents-voice-concerns-over-commission-cuts-and-clawback-clause-amid-policy-restructuring-451579-2024-10-25)
- **Trigger:** IRDAI surrender-value norms from 1 Oct 2024. Policyholders who exit after the first-year premium now get a small payout instead of forfeiting everything.
- **What changed:** first-year commission was reportedly cut from 35% to 28%, and agents were split into "high producers" and "low producers". LIC proposed reclaiming an agent's commission if a policy is surrendered soon after the first premium. Agents say it could lead to termination if standards are missed. LIC said the total "remains unchanged". A government reply in Parliament later said LIC had issued no clawback instruction, so reports of its status conflict [snippet] — [Lok Sabha](https://eparlib.sansad.in/bitstream/123456789/3012016/1/AU1801_fgvL7Q.pdf)
- **What the agent cares about:** persistency (whether the policy stays in force) now affects the agent's own pay, so renewal follow-up protects income as well as serving the client.
- **Quotes (the agents' federation, not a single owner):** "The clawback clause is draconian. We oppose it and request the management to scrap it." — [Business Today](https://www.businesstoday.in/personal-finance/insurance/story/lic-agents-voice-concerns-over-commission-cuts-and-clawback-clause-amid-policy-restructuring-451579-2024-10-25)

#### IN3 — Mutual fund distributor / advisor: difficult clients and when to part ways (India)
- **Source:** Cafemutual, 12 Sep 2026 [press quoting owners] — [Cafemutual](https://cafemutual.com/news/business-development/38783-how-top-mfds-handle-difficult-client-relationships)
- **Trigger:** a client is anxious, demands assured returns, or churns against advice.
- **Steps and who:**
  - Trinath Lenka (MD, Wallet4Wealth) first checks whether expectations were ever set, restates the scope of services, and keeps written records.
  - Shifali Satsangee (founder, Funds Vedaa) has her team go back to the Investment Policy Statement agreed at onboarding.
  - Mukund Seshadri (MS Ventures) reviews the facts first. After exits he tightened the firm's CRM and standardised onboarding.
- **Decision the owner keeps:** ending the relationship. Satsangee exits on repeated demands for assured returns, churning against advice, or pressure to compromise on compliance. She gives notice, documents the exit and helps with the ARN transfer.
- **Owner quotes:** "Nine times out of ten, a 'difficult' client is actually an anxious client." (Satsangee). "Documentation protects both the client and the advisor." (Lenka) — [Cafemutual](https://cafemutual.com/news/business-development/38783-how-top-mfds-handle-difficult-client-relationships)

#### IN4 — Distributor service slips: onboarding, debit alerts, redemption timing (India: Mumbai, Pune, Hyderabad)
- **Source:** Cafemutual, 3 Aug 2026 [press quoting owners] — [Cafemutual](https://cafemutual.com/news/business-development/38402-three-things-that-can-piss-your-clients-off)
- **What went wrong:**
  - Kartik Sankaran (Fiscal Fitness, Mumbai): first-time clients were not told their account would be debited or that they would get SMS alerts on unit purchases, which caused anxiety. He warns against criticising a client's fund before understanding why they hold it.
  - Balvir Chawla (Finnovators, Pune): roles and timelines were not set at onboarding. A client expecting redemption in a week got it in two days, nobody flagged it, and they were caught off guard. Loosely worded return expectations erode trust.
  - Sridhaba Mahapatro (Hyderabad, ₹670 crore AUM, HNI/UHNI clients): advice driven by the product rather than the client's needs.
- **Owner quotes:** "Communication needs to be recorded and be clear." (Chawla). "distributors often underestimate how long clients remember bad advice" (Mahapatro) — [Cafemutual](https://cafemutual.com/news/business-development/38402-three-things-that-can-piss-your-clients-off)

#### IN5 — Independent P&C agency renewals: certificates, nonrenewal notices, declined coverage (US)
- **Sources:** Insurance Journal, 21 Nov 2022 [press] — [IJ 2022](https://www.insurancejournal.com/magazines/mag-features/2022/11/21/695619.htm). Insurance Journal, 5 Aug 2024, by agency consultant Chris Burand [observer/consultant] — [IJ 2024](https://www.insurancejournal.com/magazines/mag-features/2024/08/05/786599.htm). IIABA Big "I" Virtual University, 13 Jun 2025 [trade body] — [IIABA](https://www.independentagent.com/vu_resource/five-top-tips-to-prevent-the-most-frequent-errors-omissions-claims-against-insurance-agencies/)
- **Trigger:** a policy renews, or a carrier non-renews.
- **Steps and who:**
  - An agency employee handled a multi-property package renewal alone. The carrier had raised the deductible from $50,000 to $500,000. The employee typed a certificate showing the old $50,000, copied from the prior-year file.
  - A $177,000 property claim exposed the error. The insured expected about $127,000. It became an E&O claim, paid by the agency's E&O carrier because the agency alone was at fault. The cause was no check of the certificate against the renewal terms and nobody to ask while working remotely. — [IJ 2022](https://www.insurancejournal.com/magazines/mag-features/2022/11/21/695619.htm)
  - A carrier non-renewed a homeowner by certified mail that was never delivered, and the agency did not tell the insured. The house burned and both were sued. Courts held that the carrier only had to prove it sent the notice. Burand warns that an agency which usually notifies clients weakens its defence if it skips one. — [IJ 2024](https://www.insurancejournal.com/magazines/mag-features/2024/08/05/786599.htm)
- **Controls and who signs:**
  - Send a declination form for any coverage discussed and rejected. Have the client sign for flood or earthquake.
  - Have clients sign new and renewal applications.
  - Notify the client before renewal and confirm their preferences.
  - Keep a pending-renewals tracking system (the author saw three commercial policies fail to renew).
  - Remind contractor and trucking clients of equipment changes quarterly or every six months.
  - Review every carrier policy for errors. — [IIABA](https://www.independentagent.com/vu_resource/five-top-tips-to-prevent-the-most-frequent-errors-omissions-claims-against-insurance-agencies/)
  - In hard markets, renewals may have to go to 10+ markets instead of about 3. — [IJ 2022](https://www.insurancejournal.com/magazines/mag-features/2022/11/21/695619.htm)
- **Common E&O claim types:** failure to procure coverage, miscommunication, failure to renew, umbrella gaps, data-entry and effective-date errors. — [IIABA](https://www.independentagent.com/vu_resource/five-top-tips-to-prevent-the-most-frequent-errors-omissions-claims-against-insurance-agencies/)
- **Quotes:** "If it's not in the file, it didn't happen." (Nancy Germond, IIABA) — [IIABA](https://www.independentagent.com/vu_resource/five-top-tips-to-prevent-the-most-frequent-errors-omissions-claims-against-insurance-agencies/). A producer quoted by Burand: "That just takes more work and it's not my problem!" Burand: "Don't write lousy clients." — [IJ 2024](https://www.insurancejournal.com/magazines/mag-features/2024/08/05/786599.htm)

### Inferences
- The best AI-employee fit in every trade is **chasing and logging**: sending document checklists to clients before internal cut-offs (CA1, CA5), the nightly cause-list check (LW3), renewal and nonrenewal notices (IN2, IN5), and lead tagging with the developer plus payout follow-up (RE1, RE3). These are the steps owners leave to juniors, staff or no one, and where the cited losses happened.
- **Written records are what get people paid and protect them in every trade.** The broker lost a 2% claim for lack of a written agreement and tagging (RE1); the agency lost on an unchecked certificate (IN5); CPAs are advised to confirm client decisions by email (CA5); MFDs say "Communication needs to be recorded" (IN4). An agent that drafts a confirmation message after each client call and files it is directly useful.
- Approval gates the owner would insist on, drawn from the cards: signing and uploading audit reports and returns (CA2); fee quotes and any free advice (CA3, CA5); filing an extension without the client's written OK (CA5, US law forbids it); which brief goes to which junior and whether juniors may bill (LW1); ending a client relationship (IN3); anything sent to a client on coverage limits or deductibles (IN5); collection escalation, given the malpractice-counterclaim risk (CA5, LW4).
- The recurring calendars are fixed and machine-readable: GST on the 11th/20th, TAR and ITR in Sep/Oct, cause lists daily, LIC premium due dates, US filing on April 15. This supports a deadline-driven agent design.

### Gaps
- No first-person Indian CA owner account (blog, interview or forum post) giving step-by-step GST or ITR document chasing over WhatsApp, or the split between partner, article and clerk, was found and opened. CAclubindia forum threads were not reached.
- Indian law: no owner account of fee recovery from clients, written fee agreements, or court e-filing problems with clerks (the search returned US court pages). The search budget ran out before LiveLaw fee-dispute cases could be searched.
- US/UK small law: owner quotes on collections exist only as [snippet] (ABA Journal, CBA, Above the Law, Minnesota Lawyer 2016 blocked with 403).
- Real estate: no Indian press piece found quoting a working broker on WhatsApp lead handling or rental workflow; the Business Standard 2024 broker-influencer piece returned 403. Inman (US) returned 403, so no US agent quotes.
- Insurance: no US independent-agency owner first-person story on producer departures or non-piracy disputes (search budget exhausted). No Indian general-insurance (motor/health) agent renewal account was found; renewal-cadence advice (90 days ahead; 30/15/7/1 days) appears only on vendor pages — [Insurancedesk](https://insurancedesk.co.in/blog/lic-agent-tips-double-business); [LeadWisp](https://www.leadwisp.com/insurance-renewal-reminder/).
- Unverified items that came up in searches (not used on cards): RERA agent penalty of ₹10,000/day up to 5% of unit cost; TDS on commission (s.194H) cut from 5% to 2% from Oct 2024; Madras HC stipend direction of ₹15,000-20,000 and the BCI stipend suggestion. Check primary sources before use.
- Reddit was not tried.

---

## How do practices track and chase client documents before due dates?

### Takeaway
Firms set an internal cut-off well before the statutory date, send item-level checklists and reminders, and phone stragglers. Even so, 60-70% of GST work lands in the last five days, and portal failures in the same week make it worse.

### Cited Findings
- Internal cut-offs in the monthly GST cycle: books closed by the 7th, GSTR-1 reviewed by the 10th, IMS actions done by the 18th [vendor] — [TaxGuru](https://taxguru.in/goods-and-service-tax/ca-firms-manage-accounting-gst-compliance-multiple-clients.html)
- 60-70% of GSTR-3B workload falls in the final five days; the causes are late client data, incomplete invoices and manual reconciliation — [Zenodo](https://zenodo.org/records/17810423)
- US: earlier reminder schedule, an upload portal showing what is outstanding, mid-March phone calls, and an auto-extension cutoff four weeks before the deadline [pre-2020] — [JofA 2019](https://www.journalofaccountancy.com/issues/2019/sep/dealing-with-last-minute-clients.html)
- Put the document due date in the engagement letter, follow up in writing with a needed-by date, and never extend without the client's written permission [insurer] — [JofA 2022](https://www.journalofaccountancy.com/issues/2022/feb/unresponsive-clients-professional-liability-risk/)
- Advocates: nightly check of the next day's cause list plus supplementary lists, and a diary shared with the clerk or junior [vendor] — [Nowlez](https://www.nowlez.com/blog/cause-list-apps-india-advocates); [Digital Lawyer Diary](https://digitallawyerdiary.com/blog/how-to-manage-advocate-diary)
- Insurance: notify clients before renewal, track pending renewals, diary periodic exposure-change reminders [trade body] — [IIABA](https://www.independentagent.com/vu_resource/five-top-tips-to-prevent-the-most-frequent-errors-omissions-claims-against-insurance-agencies/)

### Inferences
- A "documents due" date set ahead of the statutory date, plus automatic chasing until a checklist is complete, is the shared routine across trades. It can be delegated as long as nothing gets filed without approval.

### Gaps
- No Indian owner's own description of chasing over WhatsApp was found.

---

## Fee collection, unpaid bills, scope creep, free advice

### Takeaway
Small Indian CA practices compete on low, standardised fees and often give advice free. Recovery is slow and payment certainty decides which work gets done first. US guidance is to pause work, call the client, document a payment plan, and avoid aggressive collection that invites malpractice counterclaims.

### Cited Findings
- "Delayed or disputed fee recoveries"; "payment certainty often determines prioritization of work" — [ICAI CA Journal](https://cajournal.icai.org/article-details/why-ca-firms-and-sole-proprietors-are-increasingly-moving-towards-collaboration)
- Review meetings are often unbilled; advice "cannot be silently added to a low-priced filing engagement"; track recovery cycle and write-offs — [TaxGuru](https://taxguru.in/corporate-law/ca-firms-peanut-earnings-trap-growth-roadmap.html)
- Pause services and call; malpractice counterclaims follow aggressive collections; "Long-term clients, and even relatives, sue their CPAs" [insurer] — [JofA 2026](https://www.journalofaccountancy.com/issues/2026/aug/right-sizing-risk-management)
- Prepayment for busy-season prospects; "Resolve now to resist giving free advice" — [JofA 2020](https://www.journalofaccountancy.com/issues/2020/mar/tax-busy-season-new-client-strategies.html)
- Kolkata: a senior's clerks negotiate fees with clients — [B&B Kolkata](https://www.barandbench.com/columns/what-do-senior-lawyers-pay-their-junior-advocates-in-kolkata)
- Retainer up front so "you're not chasing clients for money" [snippet] — [CBA](https://cba.org/resources/cba-practicelink/collecting-unpaid-accounts/)

### Inferences
- An AI employee could draft fee reminders and log the dues ageing. The owner should approve every reminder that is not routine and every write-off, because of the relationship and counterclaim risk.

### Gaps
- No figures for Indian CA or advocate fees per return or matter were found from a reliable source. A junior advocate fee range of ₹3,000-10,000 per district-court appearance appeared only on a blog [snippet], so it was left out.

---

## Lead handling, commission disputes and renewals (real estate, insurance)

### Takeaway
In Indian brokerage, getting paid depends on written CP agreements, tagging the lead with the developer, and holding current RERA credentials. Oral market practice lost a broker a 2% claim, and a missing competency certificate cost another his commission. In insurance, commission is moving toward persistency and clawbacks, so renewal follow-up protects the agent's income.

### Cited Findings
- MahaRERA rejected a 2% claim: no written agreement, the buyers were not tagged, and the broker was not the "effective and direct cause" — [FPJ 2026](https://www.freepressjournal.in/mumbai/maharera-rejects-brokers-claim-for-2-commission-in-santacruz-west-flat-deal-case)
- Commission withheld over the 2024 MahaRERA competency certificate — [FPJ 2024](https://www.freepressjournal.in/business/jwalamukhi-fatchuka-hai-real-estate-agent-ravi-kewalramani-accuses-chandak-group-of-withholding-commission)
- Developer payout terms tied to buyer payment milestones (35% in 2012) [pre-2020; snippet] — [BS 2012](https://www.business-standard.com/article/companies/super-brokerage-firms-pushing-brokers-out-of-business-112060300017_1.html)
- US: a written buyer agreement with stated compensation before any tour [snippet] — [Inman](https://inman.com/2024/08/20/when-is-a-buyer-contract-required-at-showings-but-not-open-houses)
- LIC first-year commission 35% to 28% and the proposed clawback on early surrender — [Business Today](https://www.businesstoday.in/personal-finance/insurance/story/lic-agents-voice-concerns-over-commission-cuts-and-clawback-clause-amid-policy-restructuring-451579-2024-10-25)
- IRDAI 2026 consultation: commission caps, disclosure of agent payouts, mis-selling recovery — [The Federal](https://thefederal.com/category/business/squeezed-lic-agents-and-irdais-new-commission-cap-proposal-261574)
- "Failure to renew" is among the most frequent agency E&O claims — [IIABA](https://www.independentagent.com/vu_resource/five-top-tips-to-prevent-the-most-frequent-errors-omissions-claims-against-insurance-agencies/)

### Inferences
- For a broker, the most valuable things an agent can do are: log every introduction (floor plan sent, site visit, date) with a timestamp, tag the lead with the developer inside its window, and chase payouts against agreed milestones. The owner signs the CP agreement and decides on any dispute or public escalation.

### Gaps
- No primary source on how Indian brokers split commission with co-brokers or sub-agents. No Indian insurance-agent account of a renewal-chasing routine in their own words beyond "arduous".

---

## Staff training, turnover and who signs off

### Takeaway
Indian CA offices are small (a reported 81% have fewer than 10 staff) and short of articles. Stipends are an old grievance. Law chambers run on pupillage: about a five-year "gestation" for juniors, pay and brief allocation at the senior's discretion, and frequent exits. Review and sign-off stay with the proprietor or senior. In US agencies, solo remote staff without a second check caused a costly certificate error.

### Cited Findings
- "Staff/ Articles crunch"; 81% of member firms have fewer than 10 staff [snippet] — [WIRC-ICAI](https://old.wirc-icai.org/images/material/Future-Ready-CA-NileshV.pdf)
- Stipend complaints since 2018; rates unchanged for 30-35 years — [Taxscan](https://www.taxscan.in/ca-articleship-stipend-should-be-increased-for-icai-students/131574)
- Proprietor concentrates review, billing and recovery; staff lack organisational memory — [TaxGuru](https://taxguru.in/corporate-law/ca-firms-peanut-earnings-trap-growth-roadmap.html)
- Five-year gestation period; seniors decide on passing briefs — [B&B Mumbai](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-ii-mumbai-lawyers)
- Juniors dismissed overnight; stipend depends on the senior's cash flow — [B&B 2025](https://www.barandbench.com/columns/young-lawyers-glorified-slaves)
- A remote employee issued a certificate showing a $50k deductible when the policy had $500k, with no one to check it; a $177k claim followed — [IJ 2022](https://www.insurancejournal.com/magazines/mag-features/2022/11/21/695619.htm)

### Inferences
- An AI employee that keeps client context when an article or junior leaves, and runs a second check comparing prior-year and current terms before anything goes out (certificates, returns), addresses failures named in these sources.

### Gaps
- No source describes a formal internal review chain in an Indian CA firm (article prepares, manager reviews, partner signs).

---

## What the owner never delegates

### Takeaway
Across the sources, owners keep: signing and filing statutory reports; fee setting and free-advice decisions; brief allocation and whether juniors may bill; client exits; and coverage advice and declinations.

### Cited Findings
- Client acceptance, review, billing, recovery, technical decisions and crisis management sit with one proprietor — [TaxGuru](https://taxguru.in/corporate-law/ca-firms-peanut-earnings-trap-growth-roadmap.html)
- No extension without the client's written permission; client decisions documented [insurer] — [JofA 2022](https://www.journalofaccountancy.com/issues/2022/feb/unresponsive-clients-professional-liability-risk/)
- Seniors decide whether to pass on briefs, whether juniors may bill, and pay — [B&B Delhi](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-i-delhi-lawyers); [B&B Mumbai](https://www.barandbench.com/columns/how-much-do-seniors-pay-juniors-part-ii-mumbai-lawyers)
- MFD owners decide exits, with notice and ARN-transfer help — [Cafemutual](https://cafemutual.com/news/business-development/38783-how-top-mfds-handle-difficult-client-relationships)
- "no one needs an agent that does not advise on the coverages needed" (Burand) — [IJ 2024](https://www.insurancejournal.com/magazines/mag-features/2024/08/05/786599.htm)
- A frank case assessment for the client is the advocate's own job — [SuperLawyer](https://superlawyer.in/from-humble-beginnings-to-independent-practice-a-litigators-reflection-on-hard-work-mentorship-and-the-road-to-success-nitish-bagri-founder-managing-partner-at-nba-legal-consultan)

### Inferences
- In BusinessOS approval rules, the default should be "agent drafts, owner approves" for anything filed, signed, priced, declined or ended, and "agent sends" only for reminders and status updates.

### Gaps
- No source states explicit written limits (for example "juniors may send X but not Y") in an Indian CA or law office. Limits above are inferred from what owners describe keeping.
