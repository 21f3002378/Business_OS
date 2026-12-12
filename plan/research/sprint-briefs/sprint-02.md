# Sprint 2 research brief: Data

**Sprint focus (roadmap):** contacts, ledger, inventory pack; Scenario Kit stages 1 to 3 with the candle
scenario. **Checkpoint:** simulated sales; stock and cash reconcile.

**Why research matters here.** Sprint 2 fixes the shape of money and stock records. Five of the fifteen
problems in the research are ledger or inventory problems, and several later rules need a field that only
exists if this sprint adds it. Adding a column now is cheap; adding it after sprint 4 means a migration and
reworked tests.

## What the research asks of the data model

| # | Need | Evidence | Where it lands | Status |
| --- | --- | --- | --- | --- |
| 1 | **Money held for customers** is not the owner's cash yet: advances, prepaid fees, scheme instalments, deposits. The ledger needs a category or entry kind for it, so a later "cash left" excludes it. | Problem 12 in 12 of 30 industries (CO1, JW4, GY6, TR1, DY4); O3 takes full payment before work | Ledger entry kind or category (`customer_advance` / earned later) | Proposal for this board; rule 27 and test 31 use it in sprint 4 |
| 2 | **Partial payments and credit balances per customer** (khata). Payer and buyer may differ. | RT3, RT6, W4; O3's half-payment customers who bargain later | Ledger entries linked to a contact and a sales order; balance is derived | Needed for tests 10 and 12 (sprint 4) |
| 3 | **Commitments**: a purchase order creates a commitment, not spend. | design-v3 §4; H1, W5 | Ledger entry kind `commitment` (already in the design) | In the design |
| 4 | **Supplier price history**: every received price kept, so a jump can be detected. | Problem 4 in 21 industries (F7 eggs +192%, PR2 kraft three rises in four weeks) | Inventory pack `Supplier price` rows, never overwritten | In the design; make it a history, not a single price |
| 5 | **Quantities in any unit, including grams and kg** | JW1, JW2 (gold by weight); O3 reorders wax when 5 kg is left | Decimal quantity plus unit (already a convention) | In the design; add a weight-unit test |
| 6 | **Lot and expiry fields** on stock | W (near-expiry ageing), PH4 (pharmacy returns window) | Pack extension via `attributes` first | Proposal; not needed for candles |
| 7 | **Recipe lines** (bill of materials) | H2 (wax per candle), SE1 (one missing part blocks a product), FP (spice mixes) | Inventory pack `Recipe line` | In the design |
| 8 | **Imported platform payouts and deductions** as their own entries, so they can be checked against orders | H8 (Etsy reserve), F5, EC3 (₹1.98 lakh ad deduction), HO5 | Ledger entries with `data_origin = imported` and a platform reference in `attributes` | Data shape now; the check is sprint 4 |
| 9 | **Contact tags and limits**: regular customer, credit limit, approved backup supplier | TL2 (exceptions for regulars), RT6 (who gets khata), F2 (backup supplier) | Contact `attributes` defined by the template | Template fields; rules use them in sprint 4 |

## Candle archetype (Scenario Kit stage 1)

The candle archetype should be written from these cards, not invented:

- **Demand:** steady small orders most of the year; December about 4x the summer average (H1). A viral post
  can make a backlog (P6, H6).
- **Supply:** wax, wicks, fragrance, jars and packaging; wax bought in bulk; a packaging minimum order the owner
  capped at 1,000 units (H5). Wax usage about 20 lb a week for a bestseller, with a 2-week lead time (H2).
- **Owner 3 (interview):** a small artist-run candle line next to painting classes and commissioned paintings;
  two helpers; reorders wax when about 5 kg is left; buys from the local market, or Amazon when the market is
  out; takes full payment before starting work, after customers who paid half bargained later; marketing
  through WhatsApp status, with Instagram and YouTube doing less.
- **Payments:** marketplace payouts can be held for weeks (H8); customers who pay half (O3, W4).
- **Common problems to seed:** a price jump on one input, a supplier out of stock, a held payout, a customer
  who pays late, a seasonal spike.

## Simulation events worth generating (stage 3)

Each event below is later used by a scenario test, so the simulator should be able to produce it:

| Event | Used by |
| --- | --- |
| Stock of a bestseller input falls below its reorder point | Test 1 (sprint 3) |
| A supplier's unit price jumps by a set percentage | Tests 6 and 24 (sprint 4) |
| The main supplier is paused while a purchase order is open | Test 5 |
| A marketplace holds most payouts for N days | Test 4 |
| A customer pays half and orders again | Test 12 |
| Seasonal demand (December peak) | Test 2 |
| An advance is received for work not yet done | Test 31 |

## Checks for the checkpoint

- Stock level equals the sum of stock movements, and cash equals the sum of ledger entries, after any number of
  simulated days (design-v3 §4).
- Money held for customers, if added, is reported separately from cash and still reconciles.
- Weights in grams and kg add up without rounding errors.

## Not in this sprint

Approval rules, policies and limits (sprint 4); platform feeds (Future); appointments, memberships, fleet and
calendar records (Future). Leave room for them, but do not build them.

## Open questions only owners can answer

- Do owners record advances anywhere, and do they spend them before the work is done? (Report 2, question 2)
- How is the day closed: cash, UPI, khata? (Report 2, question 3)
- Tally, Vyapar, a notebook or WhatsApp: what would an import need to read? (Report 2, question 4). O3 uses a
  paper diary for orders and a notebook for stock.
