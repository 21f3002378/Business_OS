"""The guard of the control room (sprint 13).

Everybody who is not an admin who gave the code gets the same answer as for an address that
does not exist: 404. Even the existence of the control room is not told.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import request
from flask_security.decorators import handle_csrf

from app.core.errors import NotFoundError


def admin_only(view: Callable | None = None, *, code_needed: bool = True) -> Callable:
    """Only an admin who gave the code in this session. ``code_needed=False`` is for the page
    that asks for the code and tells whether it is needed."""

    def decorator(function: Callable) -> Callable:
        @wraps(function)
        def wrapper(*args: Any, **kwargs: Any):
            from app.services.accounts import admin_access

            allowed = admin_access.is_open() if code_needed else admin_access.has_role(_user())
            if not allowed:
                raise NotFoundError()
            if request.method not in ("GET", "HEAD"):
                # After the role check, so that outsiders still get 404
                handle_csrf("session")
            return function(*args, **kwargs)

        wrapper.admin_only = True  # type: ignore[attr-defined]
        return wrapper

    return decorator(view) if view is not None else decorator


def _user():
    from flask_security import current_user

    return current_user
