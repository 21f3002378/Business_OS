"""One error format for the whole API.

Every error response body is ``{"error": {"code": "...", "message": "..."}}``, with an
optional ``fields`` list for validation errors. Messages are plain language so the
frontend can show them directly (plan/conventions.md).
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from flask import Flask, jsonify, request
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)

CSRF_MESSAGE = "Your session's security check failed. Refresh the page and try again."

HTTP_ERRORS: dict[int, tuple[str, str]] = {
    400: ("bad_request", "The request could not be understood."),
    401: ("unauthenticated", "Please log in to continue."),
    403: ("forbidden", "You do not have permission to do that."),
    404: ("not_found", "We could not find that."),
    405: ("method_not_allowed", "This action is not allowed here."),
    409: ("conflict", "This changed in the meantime. Refresh and try again."),
    413: ("too_large", "The request is too large."),
    415: ("unsupported_media_type", "Send the data as JSON."),
    422: ("validation_error", "Some details are missing or not valid."),
    429: ("rate_limited", "Too many requests. Wait a moment and try again."),
}


class AppError(Exception):
    """An error with a status, a machine code and a plain-language message."""

    status = 400
    code = "bad_request"
    message = "The request could not be completed."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status: int | None = None,
        fields: list[dict[str, str]] | None = None,
    ) -> None:
        self.message = message or type(self).message
        self.code = code or type(self).code
        self.status = status or type(self).status
        self.fields = fields
        super().__init__(self.message)


class PostMissingError(AppError):
    """Work that needs a post nobody holds. The company is fine; it only needs that post (D124)."""

    status = 409
    code = "post_missing"
    message = "Nobody does this yet. Add the post under Control, Team."


class UnauthenticatedError(AppError):
    status = 401
    code = "unauthenticated"
    message = "Please log in to continue."


class ForbiddenError(AppError):
    status = 403
    code = "forbidden"
    message = "You do not have permission to do that."


class NotFoundError(AppError):
    status = 404
    code = "not_found"
    message = "We could not find that."


class ValidationFailedError(AppError):
    status = 422
    code = "validation_error"
    message = "Some details are missing or not valid."


def error_body(code: str, message: str, fields: list[dict[str, str]] | None = None) -> dict:
    error: dict[str, Any] = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return {"error": error}


def error_response(
    code: str, message: str, status: int, fields: list[dict[str, str]] | None = None
):
    response = jsonify(error_body(code, message, fields))
    response.status_code = status
    return response


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        return error_response(error.code, error.message, error.status, error.fields)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error: CSRFError):
        return error_response("csrf_failed", CSRF_MESSAGE, 400)

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        status = error.code or 500
        if status == 405 and request.path.startswith("/api/v1/admin"):
            # Even a wrong method must not tell that the control room is here
            status = 404
        code, message = HTTP_ERRORS.get(status, ("http_error", "The request failed."))
        return error_response(code, message, status)

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        request_id = uuid.uuid4().hex[:12]
        logger.exception("Unhandled error (request %s)", request_id)
        _write_down(request_id)
        return error_response(
            "internal_error", "Something went wrong on our side. Please try again.", 500
        )


def _write_down(request_id: str) -> None:
    """One row without any text, so that the control room can show that something broke."""
    # Imported here: the service uses the database, and this file is loaded first
    from app.services.accounts import error_log

    rule = request.url_rule.rule if request.url_rule else None
    error_log.note_server_error(rule, 500, request_id)
