"""CI: from a description to one company, through the production server, as a browser does it.

Creating it twice makes one company, and the open stream hears that its team works. It needs
``browser.py`` before it:
cat scripts/checks/browser.py scripts/checks/check_builder.py |
    docker exec --interactive --env PASSWORD web python - EMAIL http://localhost:8000
"""

import json
import sys
import threading
import time

TEXT = (
    "We make clay pots and sell them from our small shop. On weekends we teach pottery classes. "
    "2 people work here and 1 helper comes in the mornings."
)


def listen(browser, company: str, heard: list[str]) -> None:
    with browser.open("GET", f"/companies/{company}/stream", timeout=60) as stream:
        for line in stream:
            if line.startswith(b"data: "):
                heard += json.loads(line.removeprefix(b"data: ")).get("what", [])


def main(email: str, server: str) -> None:
    browser = log_in(email, server)
    companies = len(browser.send("GET", "/me")["memberships"])

    draft = browser.send("POST", "/company-drafts", {"text": TEXT})["company_id"]
    again = browser.send("POST", "/company-drafts", {"text": TEXT})["company_id"]
    assert again == draft, "the same text made a second draft"
    plan = f"/companies/{draft}/plan"
    seen = wait_for(
        lambda: browser.send("GET", plan), lambda p: p["state"] in ("questions", "proposal")
    )
    if seen["state"] == "questions":
        answers = {question["key"]: True for question in seen["questions"]}
        seen = browser.send("POST", f"{plan}/answers", {"answers": answers})
    proposal = seen["proposal"]
    assert "children" in {limit["key"] for limit in proposal["limits"]}

    chosen = {
        "company_name": "CI Pottery",
        "departments": [each["key"] for each in proposal["departments"] if each["included"]],
        "people": proposal["people"],
    }
    created = twice(lambda: browser.send("POST", f"{plan}/create", chosen))
    assert {each["id"] for each in created} == {draft}
    me = browser.send("GET", "/me")
    assert (len(me["memberships"]), me["drafts"]) == (companies + 1, []), me

    heard: list[str] = []
    threading.Thread(target=listen, args=(browser, draft, heard), daemon=True).start()
    time.sleep(1)
    browser.send("POST", f"/companies/{draft}/made-up-records")
    wait_for(
        lambda: browser.send("GET", f"/companies/{draft}/org/live")["members"],
        lambda members: "waits_for_you" in {member["state"] for member in members},
    )
    assert "task" in heard, f"the stream stayed silent: {heard}"
    print(f"One company, although created twice. The stream told of {len(heard)} changes.")
    print(f"company={draft}")


try:
    main(*sys.argv[1:3])
except BaseException as error:
    # A line like this shows as an annotation on the run, where the log cannot be read
    print(f"::error::{type(error).__name__}: {str(error)[:600]!r}".replace("\n", " "))
    raise
