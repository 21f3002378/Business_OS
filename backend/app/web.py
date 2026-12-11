"""Serves the built Vue app from the same domain as the API (decision D5).

Only active when the build exists (production image). In development, Vite serves
the frontend and proxies /api to Flask.
"""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, send_from_directory
from werkzeug.exceptions import NotFound
from werkzeug.security import safe_join

ONE_YEAR = 365 * 24 * 3600


def register_frontend(app: Flask) -> bool:
    dist = Path(app.config["FRONTEND_DIST_DIR"])
    if not (dist / "index.html").is_file():
        return False

    def frontend(path: str = ""):
        # Unknown API and docs paths stay JSON 404s, never the app's HTML
        if path in ("api", "apidoc") or path.startswith(("api/", "apidoc/")):
            raise NotFound()
        if path:
            candidate = safe_join(str(dist), path)
            if candidate and os.path.isfile(candidate):
                # Vite puts content hashes in asset names, so they can be cached for long
                max_age = ONE_YEAR if path.startswith("assets/") else 0
                return send_from_directory(dist, path, max_age=max_age)
        # Any other path is a route inside the Vue app
        return send_from_directory(dist, "index.html", max_age=0)

    app.add_url_rule("/", endpoint="frontend", view_func=frontend)
    app.add_url_rule("/<path:path>", endpoint="frontend", view_func=frontend)
    return True
