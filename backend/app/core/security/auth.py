"""Flask-Security in single-page-app mode (design-v3 section 8, decision D5).

The Vue app logs in through JSON endpoints under /api/v1/auth and then holds an
HttpOnly session cookie. Writes must echo the XSRF-TOKEN cookie in the X-XSRF-Token
header. Scripts and tests may use the Authentication-Token header instead.
Every response, including Flask-Security's own errors, uses our one error format.
"""

from __future__ import annotations

from typing import Any

from flask import Flask, jsonify, request
from flask_login import user_logged_out
from flask_security import Security, SQLAlchemyUserDatastore

from app.core.errors import CSRF_MESSAGE, HTTP_ERRORS, error_body, error_response
from app.core.live import end_streams_of
from app.core.security.login_guard import init_login_guard
from app.core.security.register_guard import init_register_guard
from app.extensions import db
from app.models.auth import Role, User


def _unauthenticated(mechanisms: list[str] | None = None, headers: Any = None):
    """API calls without a login get JSON 401, never a redirect to a login page."""
    return error_response("unauthenticated", "Please log in to continue.", 401)


def _unauthorized(func_name: str, params: list[str] | None = None):
    return error_response("forbidden", "You do not have permission to do that.", 403)


def _field_errors(payload: dict[str, Any]) -> list[dict[str, str]]:
    fields = []
    for name, messages in (payload.get("field_errors") or {}).items():
        if messages:
            fields.append({"field": str(name or "form"), "message": str(messages[0])})
    return fields


def _render_json(payload: dict[str, Any], code: int, headers: Any, user: Any):
    """Successes return Flask-Security's payload as is; errors use our format."""
    if code < 400:
        body = payload
    else:
        default_code, default_message = HTTP_ERRORS.get(code, ("http_error", "The request failed."))
        messages = [str(message) for message in payload.get("errors") or []]
        message = messages[0] if messages else default_message
        error_code = default_code
        lowered = message.lower()
        if code == 400 and ("csrf" in lowered or "referrer" in lowered):
            error_code, message = "csrf_failed", CSRF_MESSAGE
        elif code == 400 and request.endpoint == "security.login":
            error_code = "login_failed"
        body = error_body(error_code, message, _field_errors(payload) or None)

    response = jsonify(body)
    response.status_code = code
    if headers:
        response.headers.update(headers)
    return response


def init_security(app: Flask) -> Security:
    security = Security(app, SQLAlchemyUserDatastore(db, User, Role))
    # Every Flask-Security endpoint lives under /api/v1/auth and speaks JSON.
    security.want_json(lambda req: True)
    security.unauthn_handler(_unauthenticated)
    security.unauthz_handler(_unauthorized)
    security.render_json(_render_json)
    user_logged_out.connect(_after_logout, app)
    init_login_guard(app)
    init_register_guard(app)
    return security


def _after_logout(app: Flask, user: User, **more: Any) -> None:
    end_streams_of(user.id)
