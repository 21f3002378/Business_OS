"""S14-09: every route of the app, called without a login, answers as the table says.

One case for every route and method. Nothing may answer an anonymous caller with data: a
route is either on the list of the few open doors below, or it answers 401. The routes of the
control room answer 404 to everybody who is not an admin who gave the code.
"""

import re
import uuid

# The doors that are open to everybody, and why
OPEN = {
    "security.login": "the login itself (locked after five wrong passwords)",
    "security.logout": "ends a session, whoever calls it",
    "health.health": "the check of the server for the hoster; shows no data",
    "people.look": "a join link shows only what the link is for",
    "people.accept": "a join link makes the login; the token is the proof",
    "account.registration_open": "the login page asks only yes or no",
    "account.register": "an owner makes their own login, only while the admin has opened it",
    "video_review.public_get": "the client's link of one review; the token is the proof",
    "video_review.public_note": "the same link: a change from the client",
    "video_review.public_good": "the same link: a section is good",
    "video_review.public_send": "the same link: the client sends the changes",
    "video_review.public_approve": "the same link: the client approves all",
    "video_review.public_video": "the same link: the video to look at",
}
STATIC = {"security.static", "static", "web.index", "web.assets", "web.spa"}


def routes(app):
    found = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint in STATIC or not rule.rule.startswith("/api/"):
            continue
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            found.append((rule, method))
    return found


def fill(rule) -> str:
    def value(found: re.Match) -> str:
        word = found.group(1)
        if word.startswith("any("):
            # A converter that lists its words: the first one is a real one
            return word[4:].split(")")[0].split(",")[0]
        return str(uuid.uuid4()) if word.startswith("uuid:") else "1"

    return re.sub(r"<([^>]+)>", value, rule.rule)


def test_the_list_of_open_doors_is_real(app):
    endpoints = {rule.endpoint for rule, _ in routes(app)}
    assert set(OPEN) <= endpoints, set(OPEN) - endpoints


def test_every_route_without_a_login(app, client):
    bad = []
    for rule, method in routes(app):
        if rule.endpoint in OPEN:
            continue
        response = client.open(fill(rule), method=method, json={} if method != "GET" else None)
        allowed = {401, 404} if rule.rule.startswith("/api/v1/admin") else {401}
        if response.status_code not in allowed:
            bad.append(f"{method} {rule.rule} answered {response.status_code}")
    assert bad == []
