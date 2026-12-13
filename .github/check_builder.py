"""CI: from a description to one company, through the production server, as a browser does it.

Creating it twice makes one company, and the open stream hears that its team works.
docker exec --interactive --env PASSWORD web python - EMAIL http://localhost:8000 < this file
"""

import json
import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar, DefaultCookiePolicy
from urllib.error import HTTPError

TEXT = (
    "We make clay pots and sell them from our small shop. On weekends we teach pottery classes. "
    "2 people work here and 1 helper comes in the mornings."
)


class Browser:
    def __init__(self, server: str) -> None:
        self.api = f"{server}/api/v1"
        # Like a browser on localhost: secure cookies also travel without https
        self.cookies = CookieJar(DefaultCookiePolicy(secure_protocols=("https", "http")))
        handler = urllib.request.HTTPCookieProcessor(self.cookies)
        self.opener = urllib.request.build_opener(handler)

    def open(self, method: str, path: str, body: dict | None = None, timeout: int = 30):
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        token = next((c.value for c in self.cookies if c.name == "XSRF-TOKEN"), None)
        if token:
            headers["X-XSRF-Token"] = token
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.api + path, data, headers, method=method)
        try:
            return self.opener.open(request, timeout=timeout)
        except HTTPError as error:
            raise AssertionError((method, path, error.code, error.read()[:500])) from error

    def send(self, method: str, path: str, body: dict | None = None) -> dict:
        with self.open(method, path, body) as answer:
            return json.load(answer)


def wait_for(look, good, seconds: int = 90):
    for _ in range(seconds):
        if good(seen := look()):
            return seen
        time.sleep(1)
    raise AssertionError(seen)


def listen(browser: Browser, company: str, heard: list[str]) -> None:
    with browser.open("GET", f"/companies/{company}/stream", timeout=60) as stream:
        for line in stream:
            if line.startswith(b"data: "):
                heard += json.loads(line.removeprefix(b"data: ")).get("what", [])


def main(email: str, server: str) -> None:
    browser = Browser(server)
    browser.send("POST", "/auth/login", {"email": email, "password": os.environ["PASSWORD"]})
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
    with ThreadPoolExecutor(2) as pool:
        created = list(pool.map(lambda _: browser.send("POST", f"{plan}/create", chosen), range(2)))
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


main(*sys.argv[1:3])
