"""CI: a business that sells its work, from the enquiry to the payment, as a browser does it.

Everything is clicked twice: there is one enquiry, one quote, one invoice and one payment. It
needs ``browser.py`` before it:
cat scripts/checks/browser.py scripts/checks/check_quote.py |
    docker exec --interactive --env PASSWORD web python - EMAIL http://localhost:8000
"""

import sys
import uuid

TEXT = "We design logos and websites for small shops. They write to us, and we send a price."
WROTE = "We need a logo and a website with 7 pages. What does it cost?"


class Studio:
    def __init__(self, browser, company: str) -> None:
        self.browser, self.base = browser, f"/companies/{company}"

    def get(self, path: str) -> dict:
        return self.browser.send("GET", self.base + path)

    def post_twice(self, path: str, body: dict | None = None) -> list[dict]:
        return twice(lambda: self.browser.send("POST", self.base + path, body or {}))

    def enquiry(self, enquiry_id: str, stage: str) -> dict:
        path = f"/client-work/enquiries/{enquiry_id}"
        return wait_for(lambda: self.get(path), lambda found: found["stage"] == stage)

    def open_requests(self, about: str) -> list[dict]:
        """What waits for the owner's answer."""
        found = self.get("/approvals")["approvals"]
        return [each for each in found if each["status"] == "pending" and each["card"].get(about)]

    def request(self, about: str) -> dict:
        [found] = wait_for(lambda: self.open_requests(about), len)
        return found

    def approve(self, about: str) -> None:
        path = f"/approvals/{self.request(about)['id']}/decide"
        first, second = self.post_twice(path, {"decision": "approve"})
        assert first["status"] == second["status"] == "approved"
        assert not self.open_requests(about)


def described(browser) -> str:
    """Boxes instead of a reading: the stand-in model cannot tell what a text means."""
    body = {"text": TEXT, "by_hand": True}
    company = browser.send("POST", "/company-drafts", body)["company_id"]
    plan = f"/companies/{company}/plan"
    answers = {"answers": {"line:projects": True}}
    proposal = browser.send("POST", f"{plan}/answers", answers)["proposal"]
    chosen = {
        "company_name": "CI Studio",
        "departments": [each["key"] for each in proposal["departments"] if each["included"]],
        "people": proposal["people"],
    }
    browser.send("POST", f"{plan}/create", chosen)
    browser.send("POST", f"/companies/{company}/made-up-records")
    return company


def main(email: str, server: str) -> None:
    browser = log_in(email, server)
    company = described(browser)
    studio = Studio(browser, company)

    # The made-up records have an invoice that is late: the reminder comes by itself
    reminder = studio.request("reminders")
    assert "Invoice" in str(reminder["card"]), reminder
    enquiries = len(studio.get("/client-work/enquiries")["enquiries"])
    before = studio.get("/ledger/summary")

    new = {"new_client": {"name": "Green Leaf Cafe"}, "text": WROTE}
    first, second = studio.post_twice("/client-work/enquiries", new | {"request_id": str(uuid.uuid4())})
    assert first["id"] == second["id"], "a double click made two enquiries"
    assert len(studio.get("/client-work/enquiries")["enquiries"]) == enquiries + 1
    enquiry = first["id"]

    # The stand-in finds no line that the text bears out. So nothing is guessed, and the owner
    # chooses the lines
    studio.browser.send("POST", f"{studio.base}/client-work/enquiries/{enquiry}/quote", {})
    assert studio.enquiry(enquiry, "needs_help")["stuck"]["reason"]
    items = studio.get("/client-work/price-list")["items"][:2]
    lines = [{"item_id": item["id"], "quantity": 2} for item in items]
    studio.post_twice(f"/client-work/enquiries/{enquiry}/quote", {"lines": lines})
    studio.enquiry(enquiry, "to_approve")
    total = sum(2 * item["price_minor"] for item in items)
    assert studio.request("quote")["card"]["quote"]["total_minor"] == total
    studio.approve("quote")
    quote = studio.enquiry(enquiry, "quoted")["quote"]
    assert quote["total_minor"] == total == sum(part["amount_minor"] for part in quote["parts"])

    studio.post_twice(f"/client-work/quotes/{quote['id']}/answer", {"answer": "accepted"})
    studio.approve("invoice")
    start, *later = studio.enquiry(enquiry, "job")["quote"]["parts"]
    assert start["invoice_number"] and start["open_minor"] == start["amount_minor"]
    assert not any(part["invoice_number"] for part in later)

    studio.post_twice(
        f"/ledger/open-bills/{start['bill_id']}/payments",
        {
            "amount_minor": start["amount_minor"],
            # The computer of CI can still live in yesterday
            "on": start["invoiced_on"],
            "request_id": str(uuid.uuid4()),
        },
    )
    after = studio.get("/ledger/summary")
    keys = ("cash_minor", "held_minor", "owed_to_you_minor")
    moved = {key: after[key] - before[key] for key in keys}
    paid = start["amount_minor"]
    assert moved == {"cash_minor": paid, "held_minor": paid, "owed_to_you_minor": 0}, moved
    print(f"One quote, one invoice and one payment of {paid / 100:.2f}, although clicked twice.")
    print(f"company={company}")


main(*sys.argv[1:3])
