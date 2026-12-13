# Semiconductor and electronics: how small and mid-size firms run day to day (workflow cards)

Scope: fabless chip startups, a small OSAT (packaging/test) firm, EMS / PCB-assembly firms and small electronics manufacturers that buy through distributors. Every card below is built from one public page (two in some cases) that was opened and read. Private individuals are not named. Executives appear only by role. Quotes are under 25 words, with at most two per card. They were pulled through a page-fetch tool, so check the wording against the page before publishing.

Pages tried but **not** opened, and so not used: a Crowd Supply Precursor update from March 2022 (HTTP 403), Hackster's article on the Efabless / Tiny Tapeout shutdown (403), Tom's Hardware on the Efabless shutdown (body truncated), and the VyperCore founder post-mortem on Substack (no body text returned).

---

## Objective: 8 real stories written as workflow cards

### Takeaway
Across all eight stories, one problem keeps coming back: **a single cheap or scarce input (one chip, one oscillator, one package line, one packaging step) blocks a whole product.** Owners respond with rationing, allocation, consignment, redesign, or paying broker prices. In fabless and OSAT firms, time and cash run out first, because revenue waits on foundry, packaging and customer qualification cycles that last months to years.

### Cited Findings

#### Card 1: Pololu, rationing parts in the 2021–2022 shortage (small US electronics manufacturer)
- **Source:** Company blog, operations update by the president, 12 Nov 2021 ([Pololu blog 915](https://www.pololu.com/blog/915)); follow-up 15 Oct 2022 ([Pololu blog 931](https://www.pololu.com/blog/931)). Background in IEEE Spectrum, 9 Aug 2021 ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- **Business:** Designs and builds its own electronics (motor drivers, sensors, robot parts) in-house with SMT lines. Small/mid-size, USA. The page gives no headcount. It tracks "thousands of unique components" and millions of pieces ([Pololu 915](https://www.pololu.com/blog/915)).
- **Trigger:** Usual buffers of a year or more of critical parts ran out. Example: a small MOSFET used for about 10 years at roughly 35,000 pieces a year had its last delivery in mid-2020. By late 2021 the remaining stock covered about two months, and new orders showed ship dates well into 2022 ([Pololu 915](https://www.pololu.com/blog/915)). By Oct 2022, a key chip ordered in late 2020 had shipped nothing since a partial delivery in March 2021, and new order confirmations showed ship dates in late 2024 ([Pololu 931](https://www.pololu.com/blog/931)).
- **Steps (who, hand-offs):**
  1. The owner / president tracks inventory and talks to suppliers and authorized distributors ([Pololu 915](https://www.pololu.com/blog/915)).
  2. Management adds "rationing" designations to the product status list. Rationed items are automatically excluded from sales and promotions, and volume discounts are cut first ([Pololu 915](https://www.pololu.com/blog/915)).
  3. Production planning switches to smaller runs (from Q2 2021) to keep components flexible, even though each run carries the same setup cost ([Pololu 915](https://www.pololu.com/blog/915)).
  4. Pricing is set by product: a $5 high-volume product got a price rise while a $100 product held its price ([Pololu 915](https://www.pololu.com/blog/915)).
  5. Customer support handles large-quantity requests by hand, for example a customer who wants 50 units when 29 are in stock ([Pololu 915](https://www.pololu.com/blog/915)).
  6. Inventory policy in 2022: finished-goods stock is deliberately cut so scarce parts go only into products that will sell immediately ([Pololu 931](https://www.pololu.com/blog/931)).
- **Information and tools used:** A public product status list with rationing flags ([Pololu 915](https://www.pololu.com/blog/915)). A website "supply outlook" that shows estimated buildable quantities and refreshes several times a day, but ignores parts on order ([Pololu 931](https://www.pololu.com/blog/931)). The page does not name an ERP or MRP system.
- **Decision points and limits:** Buy electronics **only from major authorized distributors**, never brokers, to avoid counterfeits ([Pololu 915](https://www.pololu.com/blog/915)). Which products to build, which to put on rationing, and which to discount for the holiday sale ([Pololu 915](https://www.pololu.com/blog/915)).
- **What went wrong and its cost:** Long-used parts rose 10–20% in most cases, and several rose 50% or more. One part went from $0.12 in bulk to as much as $1 in small catalog quantities. Freight rose sharply, and some shipments were lost in the US ([Pololu 915](https://www.pololu.com/blog/915)). Total inventory hit an all-time high, but the wrong parts were missing ([Pololu 915](https://www.pololu.com/blog/915)). Smaller runs lowered efficiency, and checking which products to build took more planning effort, because a wrong build can block unrelated products ([Pololu 915](https://www.pololu.com/blog/915)). Equipment for its own facility was also delayed: more than 50 air conditioners on order since early 2022, and a nitrogen-generation system with a lead time of 6 to 12 months ([Pololu 931](https://www.pololu.com/blog/931)).
- **Recurring routines:** Ongoing supplier follow-up and inventory tracking; the supply outlook recomputed several times a day ([Pololu 931](https://www.pololu.com/blog/931)). Periodic public "operations update" posts to customers ([Pololu 915](https://www.pololu.com/blog/915)).
- **Owner's own words:** "It's a scary time to be an electronics manufacturer." / "I apologize to our customers who are frustrated by our worsening response times" ([Pololu 915](https://www.pololu.com/blog/915)).

#### Card 2: Precursor (bunnie studios / Sutajio Ko-Usagi), a $0.68 oscillator blocks $170k of orders
- **Source:** Founder's blog post "Fixing a Tiny Corner of the Supply Chain," 2021 ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Business:** A very small hardware company that sells an open-hardware secure mobile device ($565) through crowdfunding and has it built by a contract factory (SMT run). Based in Singapore and the US.
- **Trigger:** In January 2021 the company ordered a SiTime MEMS oscillator (12 MHz, $0.68) with a quoted lead time of about 30 weeks. On **12 Aug 2021** the distributor cancelled the whole order, saying the machine used to set the chips' frequency was broken or unavailable ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Steps (who, hand-offs):**
  1. The founder checks substitutes. No equivalent MEMS part exists. A quartz swap would cut standby from about 50 hours to about 40, and changing the oscillator would trigger EMC recertification costing several thousand dollars and weeks of delay ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
  2. He asks the manufacturer for direct stock. The factory MOQ is 18,000 pieces (about $12,000), more than 9x the need ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
  3. He buys white-market stock at up to $1.05 each, still about 300 short, and rejects gray-market offers at $5–6 ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
  4. Second distributor: the order could not be found or cancelled, and the ship date slipped from 10–12 weeks to December and then to "contact us." Third distributor: a 500-unit order was put on an **export-compliance hold citing ITAR**, with no reply to follow-ups ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
  5. Digi-Key explains that it programs blanks on site and needs a custom quote; its custom department does not answer. A Digi-Key staff member then finds a database misconfiguration in about 5 minutes. Three days later the part and three other SKUs can be ordered, and 300 units reach the factory about a week later, in time for SMT at the end of November ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Information and tools used:** Distributor web catalogs and order systems, manufacturer contact, broker quotes, and the contract factory's SMT schedule ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Decision points and limits:** The founder decided to refuse gray-market parts at 5–8x the price, to refuse an MOQ 9x his need, and not to redesign (because of the recertification cost). Reselling extra oscillators through Crowd Supply was considered as a fallback but not done ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **What went wrong and its cost:** 300 missing parts, worth under $200, blocked about **$170,000 of orders** ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)). Separately, press coverage of an earlier update reported the FPGA lead time going from 24 to about 50 weeks, which pushed out shipping ([Liliputing, Mar 2021](https://liliputing.com/2021/03/precusor-open-mobile-hardware-device-delayed-latest-casualty-of-the-chip-shortage.html)). That item comes from a search snippet only; the page was not opened.
- **Recurring routines:** Repeated follow-ups with distributors; production locked to a fixed SMT slot at the factory ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Owner's own words:** "for want of a $0.68 crystal, a $565 product would not be shipped" ([bunniestudios.com](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).

#### Card 3: SparkFun and Adafruit, redesigning and resequencing launches (US maker-electronics manufacturers)
- **Source:** Trade magazine article with named staff, IEEE Spectrum, 9 Aug 2021 ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- **Business:** Small to mid-size US firms that design and assemble electronics boards in-house and sell them online. The article gives no sizes.
- **Trigger:** Microcontrollers and ASICs became unavailable, with some lead times running into 2023. SparkFun had been hit by shortages for about 18 months ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- **Steps (who, hand-offs):**
  1. **SparkFun supply chain manager's team** reworks current and in-development products around available parts. Product timelines are pushed and launches resequenced to match supply ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
  2. **SparkFun purchasing/sourcing** works with distributors, suppliers **and part brokers** ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
  3. **Process change:** purchasing and sourcing are brought into the design process earlier, so engineers choose parts that can be bought ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
  4. **Adafruit's founder/CEO** has boards about to launch redesigned around different chipsets and delays some items. A weekly show helps customers find substitute parts ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
  5. **Arduino:** Product Management and R&D take part availability and standardization into account, and some designs are changed to ease supply-chain stress ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- **Information and tools used:** Distributor stock checks and broker quotes ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)). No ERP or PLM is named.
- **Decision points and limits:** Whether to pay broker prices, whether to redesign or delay a launch, and which products to build with scarce parts ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- **What went wrong and its cost:** Lead times rose from 6–8 weeks to 36+ weeks. About 30,000 parts across five distributors sold out overnight. One IC went from $10 to $30 and then to $350 within a week, with a 50+ week lead time. A few products could not be built in time ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- **Recurring routines:** Adafruit's weekly "The Great Search" show on substitute parts ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- **Owner's own words:** Adafruit founder: "We've had to scramble to redesign a few boards." / SparkFun engineering manager: "A [US] $10 IC went to $30, then jumped to $350 in less than a week." ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).

#### Card 4: Particle, allocating module supply by contract (US IoT hardware vendor)
- **Source:** Company blog to customers, 7 Apr 2021 ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- **Business:** An IoT platform company that sells connectivity modules built by contract manufacturers to device makers. USA; size not given beyond "75+ years of combined supply chain and manufacturing experience" in the team ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- **Trigger:** Semiconductor lead times jumped, and one IC reached 52 weeks from its manufacturer ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- **Steps (who, hand-offs):**
  1. **Supply chain / operations** runs a **weekly review** of raw-material status, build capacity and ability to meet current and new demand ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
  2. **Allocation rule:** inventory on hand is allocated **by contractual commitment** ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
  3. **Sales / customer success managers** advise customers to compare their build plans and forecasts for the rest of 2021 against their material orders, and to place larger orders early, because vendors fill orders first in, first out ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
  4. **Sourcing partners** look for other component channels ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- **Information and tools used:** Customer forecasts and build plans, open purchase orders, and contracts ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- **Decision points and limits:** Allocation priority follows contracts, which means customers with commitments are served first ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)). The post says nothing about pricing changes, MOQ or NCNR terms.
- **What went wrong and its cost:** Key semiconductor lead times went from at most 12–16 weeks to at least 28–32 weeks. No dollar cost is given ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- **Recurring routines:** Weekly material / capacity / demand review, a lightweight S&OP-style meeting ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- **Owner's own words:** "We have sufficient inventory available now that we will allocate based on contractual commitments." ([Particle blog](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).

#### Card 5: Emerald EMS, brokers, consignment and stranded inventory (EMS provider)
- **Source:** Trade-press interview with the VP of supply chain logistics and the VP of sales and marketing, I-Connect007 SMT007, 19 Sep 2022 ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
- **Business:** An EMS (contract PCB assembly) provider with an NPI centre and several sites. Size and country are not stated in the article.
- **Trigger:** The shortage left the company buying parts that may never become a shippable product, because one missing part blocks the whole kit ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
- **Steps (who, hand-offs):**
  1. **Supply chain VP / site buyers** buy from franchised distributors first. Non-franchise buying is limited to **3–4 vetted, audited suppliers**, and brokers are used only when needed ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
  2. **Supply chain** asks customers to carry high-value parts through **consignment** ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
  3. **Sales VP** onboards new customers and values customers that "pipeline" (pre-buy) long-lead parts ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
  4. **Site teams** manage supplier relationships ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
- **Information and tools used:** Customer forecasts, which are more visible now but of uncertain accuracy, and supplier lead-time quotes. A 52-week quote can turn into a 15-week order ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)). No ERP is named.
- **Decision points and limits:** Approved-vendor list for non-franchise sources. A policy of not buying large volumes that one blocked part could strand. Customers pay for high-value inventory ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
- **What went wrong and its cost:** Broker pricing at times reached **50x normal**. A 10,000-unit need might arrive as a single 3,000-unit reel. "Millions of dollars" of parts were exposed ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
- **Industry context (not this company):** Components are typically 70–90% of an EMS firm's cost to produce. Customers own the designs and decide build volumes, yet EMS firms usually buy the parts. Shortage risk gets pushed back to customers for "risk sign-off and financial support," and excess material ties up floor space and cash ([I-Connect007, IPC column, 21 Mar 2023](https://iconnect007.com/article/135661/five-issues-troubling-ems-companies/135664/smt)).
- **Recurring routines:** The article does not describe a formal meeting cadence.
- **Owner's own words:** "Brokers are springing up out of the woodwork with unbelievable pricing" / "we don't want to bring in millions of dollars in parts if one part keeps us from shipping" (supply chain VP) ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).

#### Card 6: Mindgrove Technologies, from tape-out to packaging to first revenue (Indian fabless startup)
- **Source:** Interview with the co-founder and CEO, Outlook Business, 26 Sep 2026 ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
- **Business:** A fabless SoC / microcontroller startup in India (vision, signal processing, security). Headcount and funding are not stated; it is raising money and waiting for ISM 2.0 details ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
- **Trigger:** The prototype chip came back in 2024, and the production version still needed "one to two more months of fixes" after several revisions ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
- **Steps (who, hand-offs):**
  1. **Design team:** design and revisions. The CEO's estimates are 6–8 months for a small chip and up to 2 years for a large one ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
  2. **Foundry (TSMC):** about 3+ months of manufacturing. The company plans to move later to the Tata fab, which is still under construction ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
  3. **OSAT / ATMP:** packaging takes weeks to months and sometimes up to a year, because OSAT backlogs mean waiting for a line slot. Packaging can introduce thermal and electrical problems ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
  4. **Commercial team:** setting up distribution and inventory so customers get reliable delivery dates and prices ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
  5. **CEO:** fundraising, reading government policy (ISM 2.0), and setting the revenue deadline ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
- **Information and tools used:** Foundry and OSAT schedules, plus government scheme details. EDA and PLM tools are not named ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
- **Decision points and limits:** Which foundry to use (TSMC now, a domestic fab later), when the production version is "done," the date for first revenue (end of 2026), and how much to invest depending on subsidies ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
- **What went wrong and its cost:** Concept to market takes about 1–2 years for a small MCU and 5–6 years for a complex chip, with no revenue until then. Other pressures are memory shortages linked to AI demand and raw materials and chemicals hit by war ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)). No cash figure is disclosed.
- **Recurring routines:** Not described.
- **Owner's own words:** "Packaging and testing is the hardest of the lot." / "I said I want to have revenue this year, so it's this year." ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).

#### Card 7: Cerebras in its early days, a packaging yield problem burning about $8M a month (US fabless startup, around 2016–2019)
- **Source:** Retrospective news feature quoting the CEO, TechCrunch, 16 May 2026 ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)). Caveat: Cerebras is now a large public company. The card covers only its venture-funded pre-revenue phase, and it was a well-funded startup even then.
- **Business:** A fabless AI-chip startup founded in 2015 by five co-founders, with wafers made at TSMC. USA ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- **Trigger:** The wafer-scale chip could be made, but **packaging** it (attaching it to a board, delivering power, cooling, moving data in and out) failed again and again. Trial and error destroyed many chips ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- **Steps (who, hand-offs):**
  1. The **engineering / founding team** analyses each failure and iterates on cooling and data movement ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
  2. **Engineering builds custom equipment**: a machine that drives 40 screws at once to secure the wafer without cracking it ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
  3. The **CEO reports to the board every few weeks** on failures and further spending ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
  4. The first packaged chip ran in July 2019 ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- **Information and tools used:** Failure analysis of destroyed parts. The article names no tools ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- **Decision points and limits:** Board review of continued spending every few weeks. Separately, an acquisition discussion with OpenAI around 2017 fell through ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- **What went wrong and its cost:** About **$8M a month** burn, and nearly **$200M spent on one technical problem** before revenue ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- **Recurring routines:** Board updates every few weeks ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- **Owner's own words:** "We were spending about $8 million a month," (CEO) ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).

#### Card 8: Suchi Semicon, a small OSAT ramping through customer qualification (India)
- **Source:** Trade-press interview with a director, DIGITIMES, 29 Dec 2025 ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)); business-press profile quoting the founder/chairman, Business Today, 8 May 2026 ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).
- **Business:** An outsourced semiconductor assembly and test (OSAT) firm in Surat, Gujarat, that grew out of a textile family business. About 100 engineers now, with plans for about 1,200. About Rs 120 crore invested so far. It packages about 150,000 chips a day on its pilot line ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).
- **Trigger:** Turning a pilot line into paid volume needs each customer to qualify the packages, and automotive work also needs certification ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)).
- **Steps (who, hand-offs):**
  1. **Operations** run the SOIC line (processing wafers since Dec 2024) at low-volume manufacturing plus qualification lots ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)).
  2. **Sales / customer quality** ship qualification samples. The first batch went to a US customer, QFN samples were due early 2026, and power-package samples in April for industrial and automotive customers ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12); [Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).
  3. **Quality** works toward IATF 16949 (target H1 2026) and awaits a European audit firm's certification before scaling commercial packaging ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12); [Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).
  4. The **founder / chairman** places equipment orders (about Rs 50 crore with suppliers in Japan, Singapore and Malaysia) and handles subsidy claims under ISM / Gujarat schemes. The CEO runs day-to-day operations ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).
  5. **Partnerships:** an MoU with ROHM, which supplies wafers for Suchi to package ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).
- **Information and tools used:** Qualification lots, customer audits and certification files ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)). No MES or ERP is named.
- **Decision points and limits:** Capital equipment orders. Spending before approval qualified only for a 20% Gujarat incentive, while the approved Rs 868 crore phase qualifies for 50% central plus 20% state support ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)). Pricing is set to match Southeast Asian OSATs; China remains cheaper ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)).
- **What went wrong and its cost:** QFN qualification takes about 12–18 months and contracts follow over 36–60 months, so volume is likely in 2027–2028. Recurring problems are material shortages, equipment problems, a shortage of engineers who can repair equipment, and untrained staff ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)). Equipment ordered 3 months earlier was still in transit ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)). The figures are company claims and have not been verified independently.
- **Recurring routines:** Customer audit schedules drive early line use ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)). No internal cadence is described.
- **Owner's own words:** "Our SOIC line is currently running at LVM - Low Volume Manufacturing and some qualification lots," (director) ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)) / "I had placed the order 3 months back and I am expecting them to arrive in May or early June," (founder) ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).

### Inferences
- Cards 1–5 are all versions of one scenario: shortage, then allocation, then a choice between broker, redesign, rationing or delay. Cards 6–8 are a different scenario: a long, sequential gated pipeline (design, foundry, packaging, qualification, revenue) with cash burning throughout.
- The approval-worthy money decisions are rarely the large routine purchases. They are the **exceptions**: broker buys at 5–50x price, MOQs many times the need, redesigns that trigger recertification, and capital equipment.

### Gaps
- No card covers a **component distributor's** own operations from the inside. Distributors appear only as counterparties (Cards 1, 2, 4).
- No 2020+ first-hand story of a **quality escape / customer return (RMA)** or a counterfeit part reaching production at a small firm was found and opened. Sources about counterfeits were general advice pieces.
- The only **export-control** episode found is the ITAR hold on a distributor order (Card 2). No small-firm story about EAR / entity-list compliance was opened.
- No small fabless **post-mortem** could be opened (VyperCore page empty; Efabless / Tiny Tapeout coverage blocked).
- No Indian **EMS** shop story (YourStory / Inc42) was found. The search surfaced only advice articles (e.g., an ELCINA-linked piece on 30–45 day lead times plus customs and inventory-carrying cost for MSMEs, [Electronics For You](https://www.electronicsforu.com/technology-trends/sourcing-hints-that-start-ups-and-msmes-cant-afford-to-neglect), which was not opened).
- Job descriptions for planners and quality engineers were not researched, because the tool budget ran out.

---

## Key question 1: What recurring episodes go wrong, who does each step, and what does it cost?

### Takeaway
The recurring episodes are: one blocking part; lead times jumping 3–10x; MOQs far above need; broker price spikes; customers' forecasts not matching lead times; stranded excess inventory; and, for chip firms, packaging and qualification stretching time to revenue while cash burns.

### Cited Findings
- **Lead-time blowouts:** 6–8 weeks became 36+ weeks ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)); 12–16 weeks became 28–32 weeks, and one IC hit 52 weeks ([Particle](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)); order confirmations showed late-2024 ship dates as of Oct 2022 ([Pololu 931](https://www.pololu.com/blog/931)).
- **Single blocking part:** $200 of oscillators blocked $170k of orders ([bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)). An EMS refuses to buy millions in parts that one missing part could strand ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)). High total inventory but the wrong parts ([Pololu 915](https://www.pololu.com/blog/915)).
- **MOQ:** a factory-direct MOQ of 18,000 pieces (about $12k) against a need of under 2,000 ([bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Broker prices:** up to 50x normal ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)); $10 to $350 in a week ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)); gray-market offers at $5–6 for a $0.68 part ([bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Order cancellation by the supplier side:** a distributor cancelled a 30-week order after 7 months ([bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Export compliance hold:** an ITAR hold on a commodity oscillator order, with no reply from the distributor ([bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- **Forecast mismatch:** forecasts are more visible but of uncertain accuracy, and quoted lead times diverge from actual ones (52 weeks quoted, 15 weeks delivered) ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
- **Packaging yield / cash burn:** about $8M a month, nearly $200M on a packaging problem before revenue ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)). OSAT backlogs can delay packaging by up to a year ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr)).
- **Qualification delay (OSAT side):** QFN qualification takes 12–18 months and contracts follow over 36–60 months ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)).
- **Margin squeeze:** part prices rose 10–50%+, freight rose, and the firm repriced selectively ([Pololu 915](https://www.pololu.com/blog/915)). EMS gross margins are in the high single digits at large firms, and smaller firms are limited by working capital ([I-Connect007 IPC column](https://iconnect007.com/article/135661/five-issues-troubling-ems-companies/135664/smt)).

### Inferences
- **Hand-offs** follow a repeated pattern: buyer or supply chain lead finds the shortage, then engineering judges substitutes or redesign, then the owner or VP approves an exception (broker, MOQ, redesign), then sales tells customers and reallocates. Small firms often collapse all four roles into the founder (Card 2).

### Gaps
- No source quantified inventory write-offs in dollars at a small firm.
- No story covered customer forecast cuts *after* the shortage, when 2023 excess inventory had to be cancelled. This is likely a real episode, but it was not found in opened sources.

---

## Key question 2: Which tools and records do they use?

### Takeaway
The opened stories rarely name their systems. The visible records are distributor portals and catalogs, customer forecasts, build plans and open POs, contracts that set allocation, product status / rationing lists, a computed "buildable quantity" view, qualification lots and audit and certification files.

### Cited Findings
- A web "supply outlook" showing buildable quantity, refreshed several times a day and ignoring on-order parts ([Pololu 931](https://www.pololu.com/blog/931)). A product status list with rationing flags that automatically excludes items from promotions ([Pololu 915](https://www.pololu.com/blog/915)).
- Customer build plans and forecasts compared with material orders, plus contracts as the basis for allocation ([Particle](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- Distributor web catalogs and order systems. A distributor database misconfiguration hid a part that was actually orderable ([bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- An approved list of 3–4 vetted, audited non-franchise suppliers ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)).
- Qualification lots, IATF 16949 work and third-party audit certification ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12); [Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).

### Inferences
- A BusinessOS for this sector needs, at minimum, these records: BOM with approved alternates, an approved-vendor list split into franchised and vetted non-franchise, open POs with promised dates and cancellation status, customer forecasts and contracts with allocation priority, a "clear-to-build" calculation, and quality / qualification records (lots, audits, certificates).

### Gaps
- None of the opened sources names a specific ERP, MRP, PLM or MES product.

---

## Key question 3: Where do owners or executives set limits or insist on approving?

### Takeaway
Owners step in on **sourcing exceptions** (brokers, gray market, MOQs far above need), **redesigns** (because they trigger recertification), **allocation rules** (who gets scarce stock), **pricing and discount changes**, **capital equipment orders**, and **continued burn** at board level.

### Cited Findings
- A standing rule to use authorized distributors only, with no brokers ([Pololu 915](https://www.pololu.com/blog/915)). A vetted non-franchise list, with brokers only when needed ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)). SparkFun did use brokers ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- The founder refused gray-market prices and a 9x MOQ, and decided against a redesign because EMC recertification costs several thousand dollars and weeks ([bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
- Allocation by contractual commitment ([Particle](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- Customer financial sign-off: high-value parts consigned by customers ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt)); risk pushed to customers for "risk sign-off and financial support" ([IPC column](https://iconnect007.com/article/135661/five-issues-troubling-ems-companies/135664/smt)).
- Pricing set per product, with discounts removed on rationed items ([Pololu 915](https://www.pololu.com/blog/915)).
- The CEO reported spending and failures to the board every few weeks ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- The founder placed equipment orders, and the timing of spending relative to scheme approval changed the subsidy rate (20% vs 50% + 20%) ([Business Today](https://www.businesstoday.in/amp/technology/story/from-textiles-to-chips-suchi-semicon-targets-3-million-packaged-chips-daily-after-ism-approval-530459-2026-05-08)).

### Inferences
- **Draft approval rules for BusinessOS (our judgement):**
  - Any non-franchised purchase needs owner approval.
  - Any unit price above a multiple of the standard cost (for example 2x) needs owner approval.
  - Any order where the MOQ exceeds a multiple of the 12-month need needs owner approval.
  - Any NCNR commitment needs owner approval.
  - Any BOM change that forces recertification needs owner approval.
  - Any wafer start, mask set or OSAT slot booking needs owner approval.
  - Any capex needs owner approval.
  - Allocation-rule changes need owner approval.
  - Customer-funded consignment or pre-buy agreements need owner approval.

### Gaps
- No opened source gave explicit dollar thresholds, wafer-start approval rules or customer credit-limit practice.

---

## Key question 4: What daily, weekly and monthly routines run without fail?

### Takeaway
The routines that are documented are a weekly material / capacity / demand review, a clear-to-build calculation refreshed several times a day, continuous supplier chasing, board updates every few weeks during the pre-revenue burn, and customer audit / qualification schedules at the OSAT.

### Cited Findings
- Weekly review of raw materials, build capacity and demand ([Particle](https://www.particle.io/blog/how-we-are-supporting-our-customers-through-the-global-silicon-shortage/)).
- Buildable-quantity outlook refreshed several times a day ([Pololu 931](https://www.pololu.com/blog/931)). Periodic public operations updates ([Pololu 915](https://www.pololu.com/blog/915)).
- Weekly customer-facing show on substitute parts ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage)).
- Board update every few weeks ([TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month)).
- Customer audit schedules drive early utilization ([DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)).

### Inferences
- A formal monthly S&OP meeting, a yield review and supplier scorecards are standard practice in this sector, but **none of the opened sources described them**. Treat them as hypotheses to check, not findings.

### Gaps
- No source described a yield-review cadence at a small OSAT or fabless firm, or a monthly S&OP meeting at a small EMS.

---

## Summary: the 5 most common problems, who handles them today, and what to hand to AI

### Takeaway
Compared with a simple product business, semiconductor and electronics firms differ in five ways:
- A product needs **hundreds of inputs to all be present at once**, so one $0.68 part can stop $170k of shipments.
- **Lead times are longer than forecast horizons**, at 30–52+ weeks and sometimes years.
- **Supply-side terms are rigid**: MOQs, NCNR terms, distributor cancellations and export holds.
- A **design change carries a regulatory cost**, because it can trigger recertification or requalification.
- Chip firms face **multi-year, gated time-to-revenue** (foundry, then OSAT, then qualification) with heavy burn.

### Cited Findings (problem, then who handles it today, with evidence)
1. **Shortage of a blocking component / allocation.** Handled today by the supply chain manager or buyer and the owner ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage); [Pololu 915](https://www.pololu.com/blog/915); [bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
2. **Broker / gray-market buying and counterfeit risk.** Handled today by the supply chain VP under an approved-vendor policy set by the owner ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt); [Pololu 915](https://www.pololu.com/blog/915)).
3. **Excess / stranded inventory and working capital** (parts bought for kits that cannot complete; customers asked to consign). Handled today by the supply chain VP, sales and the customer ([I-Connect007](https://iconnect007.com/article/133422/finding-some-breathing-room-in-parts-supply/133425/smt); [IPC column](https://iconnect007.com/article/135661/five-issues-troubling-ems-companies/135664/smt)).
4. **Redesign for availability versus recertification cost.** Handled today by engineering with purchasing, with the founder deciding ([IEEE Spectrum](https://spectrum.ieee.org/maker-manufacturers-squeezed-chip-shortage); [bunnie](https://www.bunniestudios.com/blog/2021/fixing-a-tiny-corner-of-the-supply-chain/)).
5. **Long, gated time to revenue (foundry, packaging / OSAT slot, qualification) and cash burn.** Handled today by the CEO, the board and quality / customer-qualification staff ([Outlook Business](https://www.outlookbusiness.com/deeptech/packaging-testing-key-challenges-for-indias-fabless-semiconductor-firms-mindgrove-technologies-ceo-shashwath-tr); [TechCrunch](https://techcrunch.com/2026/05/16/60b-ai-chip-darling-cerebras-almost-died-early-on-burning-8m-a-month); [DIGITIMES](https://www.digitimes.com/news/a20251229VL209.html?chid=12)).

### Inferences (OUR JUDGEMENT: what an AI employee could do versus what stays with the owner)
1. **Shortages / allocation.**
   - *AI procurement and inventory managers:* recompute clear-to-build several times a day (as Pololu does), chase distributors, scan authorized stock across distributors, flag single-point blockers, and draft rationing lists and customer notices.
   - *Owner:* sets the allocation rule (contract-first versus first-come) and decides which products to sacrifice.
2. **Broker buying.**
   - *AI procurement:* collects quotes, computes the price multiple against standard cost, and checks the counterparty against the approved-vendor list.
   - *Owner (hard limit):* approves any non-franchised buy or price above a threshold multiple. The AI must never be able to buy from brokers on its own.
3. **Excess inventory / working capital.**
   - *AI finance and inventory managers:* value at-risk and stranded parts by kit, propose consignment or pre-buy requests to customers, and track NCNR exposure.
   - *Owner:* signs customer liability agreements, NCNR commitments and write-offs.
4. **Redesign versus wait.**
   - *AI engineering / quality assistant:* finds alternates, estimates recertification cost and delay, and drafts the ECO.
   - *Owner plus a human engineer:* approve any ECO that changes form, fit, function or certification.
5. **Time to revenue / burn.**
   - *AI finance / CEO assistant:* runway model, milestone tracker (tape-out, OSAT slot, qualification lots, audits) and board-update drafts.
   - *Owner / board:* tape-out and mask go/no-go, wafer starts, OSAT slot commitments, capex, fundraising, and the timing of subsidy applications.
- **Scenario seeds for testing BusinessOS:**
  - A distributor cancels a 30-week PO after 7 months.
  - The factory offers an MOQ 9x the need.
  - A broker quotes 50x.
  - An ITAR / export hold lands on a commodity part.
  - A customer forecast says 10k units and the supplier ships one 3k reel.
  - A qualification lot fails and pushes revenue out by 6+ months.
  - Capital equipment is still in transit after 3 months.

### Gaps
- The split between AI employee and owner is judgement only. No source describes AI use in these firms.
- Quality escapes / RMAs, yield reviews and export-control screening (EAR / entity lists) are under-evidenced in this set and need further sourcing before they become role templates.
