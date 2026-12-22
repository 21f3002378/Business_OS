"""CI: a trusted employee acts within the amount, tells the owner, and asks above it.

As a browser does it, next to a real worker. The company needs supplies and nothing is ordered
yet. It needs ``browser.py`` before it:
cat scripts/checks/browser.py scripts/checks/check_trust.py |
    docker exec --interactive --env PASSWORD web python - EMAIL http://localhost:8000 COMPANY_ID
"""

import sys

BUY = "inv_order_supplies"
OPEN = ("ready", "running", "waiting_children")


class Owner:
    def __init__(self, browser, company: str) -> None:
        self.browser, self.base = browser, f"/companies/{company}"
        team = self.get("/org/graph")["members"]
        self.ceo = next(member["id"] for member in team if member["role_key"] == "ceo")

    def get(self, path: str) -> dict:
        return self.browser.send("GET", self.base + path)

    def post(self, path: str, body: dict) -> dict:
        return self.browser.send("POST", self.base + path, body)

    def trust(self, level: str, amount: int | None = None) -> dict:
        wanted = {"tool_key": BUY, "level": level, "limit_amount_minor": amount}
        profile = self.post(f"/members/{self.ceo}/trust", wanted)
        return next(t for t in profile["supervision"]["trust"] if t["tool_key"] == BUY)

    def refused(self, do) -> int:
        try:
            do()
        except AssertionError as error:
            return error.args[0][2]
        raise AssertionError("this had to be refused")

    def restock(self) -> dict:
        task = self.post("/tasks", {"member_id": self.ceo, "type": "inv.restock"})
        path = f"/tasks/{task['id']}"
        return wait_for(lambda: self.get(path), lambda found: found["status"] not in OPEN)

    def told(self) -> list[dict]:
        return self.get("/approvals/told")["approvals"]

    def promised(self) -> int:
        return self.get("/ledger/summary")["promised_minor"]


def main(email: str, server: str, company: str) -> None:
    owner = Owner(log_in(email, server), company)
    before = owner.promised()

    # Two steps at once do not work, neither in the profile nor on the page Rules
    assert owner.refused(lambda: owner.trust("allow", 100)) == 409
    rule = {"tool_key": BUY, "rule": "allow", "applies_to": "member", "target": owner.ceo}
    put = f"{owner.base}/policies"
    assert owner.refused(lambda: owner.browser.send("PUT", put, rule)) == 422

    # Above the amount: the owner is asked, and nothing is ordered
    steps = twice(lambda: owner.trust("report", 100))
    assert [(step["level"], step["next_level"]) for step in steps] == [("report", "allow")] * 2
    task = owner.restock()
    request = task["approval"]
    assert task["status"] == "waiting_approval" and request["card"]["over_limit"], task
    assert owner.promised() == before and not owner.told()
    owner.post(f"/approvals/{request['id']}/decide", {"decision": "reject"})

    # Within the amount: it is done, and the owner is told until they have seen it
    amount = request["amount_minor"]
    owner.trust("report", amount)
    task = owner.restock()
    assert task["status"] == "done", (task["status"], task["status_reason"])
    [done] = owner.told()
    assert (done["task_id"], done["amount_minor"]) == (task["id"], amount), done
    assert owner.promised() == before + amount
    twice(lambda: owner.post("/approvals/told/seen", {"approval_ids": [done["id"]]}))
    assert not owner.told()

    assert owner.trust("ask")["level"] == "ask"
    print(f"Asked above the amount, did it alone up to {amount / 100:.2f}, and told the owner.")


main(*sys.argv[1:4])
