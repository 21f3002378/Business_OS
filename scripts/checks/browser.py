"""CI: what the checks through the production server share. A check is sent to the container
after this file: cat scripts/checks/browser.py scripts/checks/check_builder.py | docker exec ... python -
"""

import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar, DefaultCookiePolicy
from urllib.error import HTTPError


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


def twice(do) -> list:
    """The same thing twice at the same moment, as after a double click."""
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(lambda _: do(), range(2)))


def log_in(email: str, server: str) -> Browser:
    browser = Browser(server)
    browser.send("POST", "/auth/login", {"email": email, "password": os.environ["PASSWORD"]})
    return browser
