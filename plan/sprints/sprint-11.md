# Sprint 11: Write it down

**Status:** planned in detail on 2026-12-14, checked against the code. The goal and the place in the plan are agreed (D92). Mohit answered on 2026-12-15: **yes to every recommendation** (D103).
**Need:** must. **Size:** about 52 hours. **Ready by, at the latest:** Sunday, 27 December.
**Branch:** `sprint-11`, from `sprint-10`.
**Goal:** what happened today is in the app within seconds, so that the numbers are real.
**Checkpoint:** ten sentences of a normal day, spoken or typed, are written down in under five minutes. Nine of ten are right at the first try,
and nothing is saved that the owner has not seen.

**Who asked for it:** Owner 1: "Noting everything down is the basic need." The own app of Owner 1 had forms for all of it and stayed empty,
because it was too many steps. On paper there was only what was spent each day. So this must start with one sentence, not with a form.

## What you will see at the end

1. A box in the talk with Aditi and on Home: **"Bought 5 kg wax for 900 from the wax seller, paid cash."** A card shows what was understood, and what will
   change: "Soy wax: 4 kg, then 9 kg. Cash: ₹12,400, then ₹11,500." One tap saves it.
2. Several things in one sentence: "Wicks 200, tea 50, petrol 300."
3. **At most one question** back: "Which wax, soy or bees?" New goods and new sellers are made on the way.
4. **Undo** next to everything that was written down. The trace stays.
5. For a service firm: **"The client wants 10 percent less"** makes a new version of the quote. In the owner test this had no place.
6. **"Always keep ₹30,000 in hand."** Nobody may order below it without asking.
7. **Send with WhatsApp** under reminders, letters and bills: WhatsApp opens with the text, and you press send yourself.
8. A page with the numbers we had only guessed: a quote is valid for 7 days, remind after 7 days, stock for 30 days. You can change them.

## Questions, with my recommendation

Mohit answered on 2026-12-15: **yes to every recommendation** (D103).

| | Question | Recommendation |
| --- | --- | --- |
| 1 | **Is "Send with WhatsApp" a message that leaves the app?** The rule says that none does | It is not the app that sends, it is the owner in WhatsApp. **So yes, build it. It needs your yes,** because it touches a rule |
| 2 | **Which amount must always stay in hand at the start?** | **None,** until the owner sets one. No owner has given us a number that is true for others |
| 3 | **Does the owner count the cash box in the evening?** | **Not now.** While planning I saw that the app knows only one sum for all money: box, bank and phone payments together. Counting only the box would show a "difference" that is none. First ask Owner 1 how the day is closed, then add the box as a place of its own |
| 4 | **Can Owner 1 look at it for 15 minutes?** | **Yes, if there is time:** one real day, written down in a sample company. If not, it waits for the demo |

## What to cut first

1. The limit for a day (part of S11-08), 2 hours. The amount to keep stays.
2. Counting goods (one kind of S11-02), 1 hour.
3. The page for the guessed numbers (S11-11), 3 hours. Then the new numbers count only for new companies.

**Never cut:** the card before saving, undo, "pressed twice counts once", the check of the records after every test.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **The one question is an empty field on the card,** with the question above it. There is no talk back and forth | One tap instead of another sentence, and nothing has to be remembered between two messages |
| **What really happened is never refused.** No "only 0 left", no "sells at least 10 kg". Goods that the app did not know of are added first, and the card says so: "The app knew of 0. It adds the 3 that you had." | The own app of Owner 1 stayed empty for such reasons. The stock still never goes below zero |
| **The exact sum counts.** "7 pieces for ₹100" stays ₹100 | Today a line is quantity times price, and 7 × ₹14.29 is ₹100.03 |
| **No name given:** the purchase belongs to "Seller without a name", the sale to "Walk-in customer", one of each in a company | Asking for a name each time would be a step too many |
| **Dates:** today, yesterday ("kal"), a weekday, or a date. Never in the future, at most 60 days back | "Kal" means yesterday and tomorrow in Hindi. What is written down has happened |
| **Simple sentences need no AI.** "Wicks 200, tea 50" is read by code | Faster, free, and works when the AI is off |
| **Only the owner writes down.** Staff come later | Amounts are for the owner only (D29). The wish goes into the backlog |

## How it is built

It uses from [sprint 9](sprint-09.md), "What the five sprints share": the one box, Home, and Control with "This company". From [sprint 10](sprint-10.md): the talk and its first call.

### What is saved (S11-03, first step)

Migration `add_written_down`:

| Table | Change |
| --- | --- |
| `written_down` (new, `models/written.py`) | `seq`, `user_id`, `group_id` (from the page, one for each tap), `position`, `kind`, `happened_on`, `sentence` null, `data` JSONB, `refs` JSONB (`[{type, id}]`), `undone_at`, `undone_because`, `undone_by`. Unique: company, `group_id`, `position` |
| `inv_purchase_order_lines`, `inv_sales_order_lines` | `total_minor` null: the exact sum, when it is not quantity times price |
| `inv_stock_movements` | `undoes_id` null, unique, → `inv_stock_movements.id` |
| `policies` | `limit_day_minor` null |

`core/quantities.py` gets `total_of(line)`: the exact sum, else `line_total_minor(...)`. It replaces `line_total_minor` in `orders.CheckedLine.total_minor` and in `reconcile.py` (two places). `orders.Line` gets `total_minor: int | None`; the price for one
unit is then worked out and rounded, only for the price history.

### Kinds of writing (S11-02, S11-03, S11-05)

New registry `core/writing.py`, filled by the core and the packs (`Pack.write_kinds`):

```python
@dataclass(frozen=True)
class WriteKind:
    key: str
    label: str
    fields: type[BaseModel]       # what stands on the card; the same for reading, form and saving
    look: Callable[[Company, Any], Effect]                 # what will change. Saves nothing
    save: Callable[[Company, Any, Actor], list[Ref]]
    undo: Callable[[Company, list[Ref], str, Actor], None]
    pack: str | None = None
```

| Kind | Where | Saved with |
| --- | --- | --- |
| `spent` | `services/writing_money.py` | `ledger.record_expense(category=...)` |
| `came_in` | same | For a bill `receivables.money_came_in`, else `ledger.record_income` (sales, from the owner, other) |
| `bought` | `packs/inventory/writing.py` | `place_purchase_order`, `receive_purchase_order`, and `pay_purchase_order` if it is paid. New: `place_purchase_order(..., really_happened=True)` skips the smallest quantity of the seller. A price is added with `lead_days=0`, because the goods were there at once |
| `made` | same | `make_product`. Without a recipe it is asked: what goes into one piece? Then `set_recipe` |
| `used` | same | `adjust_stock` with the reason in the note (used, wasted, given away) |
| `sold` | same | `create_sales_order`, `deliver_sales_order`, and `receive_order_payment` unless the customer pays later. The channel: shop, Instagram, market, or the one in the sentence |
| `counted` | same | `adjust_stock` with the difference |

- **New things on first mention:** `items.create_item`, `contacts.create_contact`. Before that `core/words.py` gets `looks_like(name, names)`: same words, part of it, or the same sound (`sound_of`). "Wax" next to "Soy wax" and "Bees wax" is then the one question.
- **Missing goods:** `stock.available_on(item, on)` says how many. The difference is added first with `adjust_stock(note="Found while writing down")`. The same for the materials of something that was made.
- A company without the pack `inventory` has only `spent` and `came_in`.

`services/writing.py`: `look(company_id, lines)`, `save(company_id, user_id, group_id, sentence, lines, actor)`, `undo(company_id, written_id, because, actor)`, `list_written(company_id, cursor)`. **Saving is one transaction for the whole sentence, all of it or nothing.** It first
inserts the rows of `written_down` with "on conflict do nothing"; if none was new, the group is there already and is given back. A second tap that comes at the same moment waits there.

`api/writing.py`, blueprint `writing`, owner only:

| Route | What |
| --- | --- |
| `POST /companies/<id>/written-down/look` `{lines}` | For each line: before and after (stock, cash, what is owed), what is new, what is found, what looks like a double. Saves nothing |
| `POST /companies/<id>/written-down` `{group_id, sentence, lines}` | 201, or 200 if it was there already |
| `GET /companies/<id>/written-down?cursor=` | Newest first, also the undone ones |
| `POST /companies/<id>/written-down/<id>/undo` `{because}` | Pressing twice counts once |

`lines` is checked by the `fields` of its kind, however it was made: by the AI, by code or by the form. **Nothing from the AI is saved without passing the card.**

### Undo (S11-06)

The first entry stays visible as "Undone". The reconcile command must agree after every undo.

| What | How |
| --- | --- |
| Money | New `ledger.undo_entry(company_id, entry_id, because, actor)`: status `cancelled` (exists already), with an entry in the audit log. All sums look only at `posted` |
| A purchase | First the payment, then the opposite movement with the same source and the same day, then `cancel_promise`, then the order is `cancelled` |
| A sale | The payment, the opposite movement, the bill, then the order is `cancelled` |
| Something made | The opposite movements of the whole batch, same source |
| Used, counted, found | The opposite movement |

- **Refused with a reason** if the goods were used by now (`stock._check_enough` finds it, also for later days): "3 kg of it are used already. Write down a correction instead." Also if money for a job was already counted as earned.
- `reconcile.py` must accept it: leave out sums of zero in `_Records.moved`, count only `posted` payments in `_payments_fit`, skip a batch that is zero in `_recipes_were_followed`.
- **`insights.usage_per_day` counts only what leaves.** An undone sale would still count as use: leave out movements whose id stands in an `undoes_id`. The same in the insights of sprint 10.

### Reading one sentence (S11-02)

1. **By code,** `services/quick_reading.py`: parts separated by commas, "and", "aur"; each "words, number", with a unit "5 kg wax 900". Numbers through `spoken_numbers.in_digits`. If every part is clear, no AI is asked.
2. **By the AI,** `workforce/writing.py`, inside the task `org.talk` when the first call says `write_down`: one call and one correction. It gets the sentence with hidden names and the names of the goods, and answers for each thing: the kind, the goods from the list or "new", and for
   quantity, amount, unit, seller, day the **words copied from the sentence.** `packs/client_work/reading.py` works the same way and shows how the copy is checked.
3. Code turns the words into numbers. Every amount, number and name must stand in the sentence or in the records. "For 900" is the whole sum, "90 each" the price of one. What is missing stays empty and becomes the question.

The card comes as `details.card` of Aditi's message. She says nothing about the sum in her own words.

### The client wants a change (S11-09)

`leading.prepare_change(company_id, enquiry_id, text, *, actor)`, `POST /companies/<id>/client-work/enquiries/<enquiry_id>/change` `{text, request_id}`. On `EnquiryCard.vue` the button "The client wants a change", while the quote is `sent`, also when it is too old.

- It starts the playbook `quote` with `more={"client_says": text, "instead_of": quote.id}`. `run_quote` then treats the first round like a second one: what was there comes from the saved quote (`quotes.lines_of`, `discount_percent`), `read_change(...)` works out the new lines, and only the steps
  `client` and `draft` are handed out, `draft` without waiting for `read`.
- `QuoteIn` gets `instead_of`. `check_quote` refuses when another quote counts, or when this one was answered in the meantime. `send_quote` already sets the old one to `replaced`. Both stay visible, with the difference from `what_is_different`.
- **A letter never says "we looked at your wish".** `letter.put_together` gets one sentence from code: "You asked for a lower price. You get 10 percent off." or "You asked for a lower price. We cannot lower it this time." `write_words` refuses any other sentence about the price.

### Money that stays, limits, usual numbers, WhatsApp

| Task | How |
| --- | --- |
| S11-08 keep in hand | `Company.settings["keep_in_hand_minor"]`. `finance.CashCheck` gets `keep_minor`, and the word `reserve` between `short` and `tight`. `policies.judge`: an action with `costs_money` that leaves less is always asked, whatever the rule allows. The words for it in `workforce/finance.py`, `recommendation._warnings`, `FundsCheck.vue`, `CashAfter.vue` |
| S11-08 limit a day | `Policy.limit_day_minor`: what this employee did today by a rule (`Approval.status = "by_rule"`, day of the company) and this one together. Above it, the owner is asked. One more field in `RuleForm.vue` and `TrustLevels.vue` |
| S11-11 usual numbers | `services/usual.py`: `usual(company)` gives days to pay, remind again, days of stock, days a quote is valid. `Company.settings["usual"]`; a company without it keeps 14, 7, 30, 15; `fill_company` writes 7, 7, 30, 7 for new ones. Used in `receivables.agreed_days` and `_reminded_lately`, and in `playbooks.next_parts` in place of `cover_days` and `valid_days`. Page: Control, This company |
| S11-10 WhatsApp | `lib/whatsapp.js`: `https://wa.me/<number>?text=`. Only digits; a leading 0 goes away; ten digits get 91. Not clear: no button, and it says that the number is missing. New `GET /companies/<id>/contacts/<contact_id>`, owner only, asked for when the text is shown, so that the button is a normal link. Under `ReminderTexts.vue`, `QuoteSheet.vue`, `InvoiceSheet.vue`. Saved reports still hold no phone numbers |

### Pages

`components/writing/UnderstoodCard.vue` (one line for each thing; every field can be changed; before and after; "Save", and then "Saved. Undo"), `WriteForms.vue` (S11-07: seven kinds to tap, three boxes at most, "More" for the rest; what the form sends is the same as the card),
`WrittenList.vue` (the last five on Home, all on `/written-down`). `TalkInput` now also stands on Home: "Ask, or write down what happened". What is typed there opens the talk with the card in it.

### Measuring (S11-12)

`evals/sentences.json` with 30 sentences (10 English, 10 Hindi, 10 Hinglish; five with several things, four with something missing, three that are a question and no note) and `flask --app wsgi check-writing`. Cost: about 50 calls, 4 cents.

**Tests:** for every kind saving, twice pressed, two at the same moment, undo, undo twice, undo when it was used; **after each of them `reconcile.check_records` says that everything agrees**; isolation; a company without stock; a real company that said no to AI; "kal"; "7 pieces for ₹100".

## Order of work

1. S11-01, the migration, `total_of`, then S11-03 with S11-06: saving and undo belong together.
2. S11-05, S11-07: the form works without any AI. From here on it is usable.
3. S11-02 and S11-04: sentence and card.
4. S11-09, S11-08, S11-11, S11-10.
5. S11-12, repairs, S11-13. The helper looks at S11-03 and S11-06 (the riskiest part).

## Board

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S11-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 | Done |
| S11-02 | Backend | **Read one sentence:** spent, bought, made, used or wasted, sold (also "pays later", and where: shop, Instagram, market), money came in, counted | Every amount, number and name must stand in the sentence or in the records. What is missing is asked, never guessed. English, Hindi and Hinglish (tests) | 8 | Done |
| S11-03 | Backend | **Save it** with the functions that exist | Stock and cash are right afterwards; pressing twice counts once; history; isolation test | 7 | Done |
| S11-04 | Frontend | **The card:** what was understood, what will change, every part can be corrected by hand | Nothing is saved before the tap. Several things in one sentence become several lines (tests) | 5 | Done |
| S11-05 | Backend | **New things on first mention:** goods, sellers, customers | No doubles: "wax" next to "Soy wax" is asked (tests) | 3 | Done |
| S11-06 | Full stack | **Undo** with a reason | It books the opposite, and the first entry stays visible. If it cannot be undone any more, it says why (tests) | 4 | Done |
| S11-07 | Frontend | **A short form without AI** for each kind, three boxes at most at the start | Works when the AI is off or the owner said no to it (tests) | 4 | Done |
| S11-08 | Full stack | **Always keep an amount in hand,** and a limit for a day, not only for one order | The example of Owner 1: 50,000 in hand, 30,000 kept, so 20,000 is free. Many small orders cannot get around it (tests) | 5 | Part: keep in hand done; limit for a day moved to the backlog |
| S11-09 | Full stack | **The client wants a change,** after the quote was sent | The old quote stays visible, a new version waits for the owner. A letter never says "we looked at your wish" without a yes or a no to it (tests) | 5 | Moved to the backlog |
| S11-10 | Frontend | **Send with WhatsApp** | The app only fills in the text. It sends nothing. Only the owner sees the number | 2 | Part: reminders done; quote and invoice later |
| S11-11 | Full stack | **The page for the guessed numbers** | They are used everywhere instead of fixed ones. New companies start with 7, 7 and 30 | 3 | Moved to the backlog |
| S11-12 | Measure | **30 sentences with a known result,** in three languages | 27 of 30 right at once, none saved wrong without being seen | 3 | Done: 30 of 30 |
| S11-13 | Review | Demo script, CI, report | CI green | 2 | Done |

## Risks watched

- **A wrong record is worse than none.** So the card shows before and after, and undo is one tap away.
- **The card becomes a form again.** Only what matters is visible; the rest stands behind "More". Measured: seconds from the sentence to "Saved".
- **Undo breaks the records.** `check_records` runs after every test of this sprint.

## Not in it

A photo of a bill (sprint 20); an import from a bank; tax; reading messages from WhatsApp; a cash box of its own (question 3); staff who write down.
