"""Logins. Flask-Security stores and checks them; this module applies our rules."""

from __future__ import annotations

from flask import current_app
from flask_security import hash_password
from sqlalchemy import func, select

from app.core.errors import AppError, ValidationFailedError
from app.core.security import passwords
from app.extensions import db
from app.models.auth import User


def get_user_by_email(email: str) -> User | None:
    return db.session.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))


def create_user(email: str, password: str) -> User:
    """Create an active login after checking the email and password rules."""
    security = current_app.extensions["security"]
    try:
        normalized_email = security._mail_util.validate(email.strip())
    except ValueError as error:
        raise ValidationFailedError(
            "That email address does not look valid.",
            fields=[{"field": "email", "message": str(error)}],
        ) from error

    problems, normalized_password = security._password_util.validate(password, is_register=True)
    if problems:
        message = " ".join(str(problem) for problem in problems)
        raise ValidationFailedError(message, fields=[{"field": "password", "message": message}])

    passwords.check(normalized_password, normalized_email)

    if get_user_by_email(normalized_email) is not None:
        raise AppError("A user with this email already exists.", code="user_exists", status=409)

    try:
        user = security.datastore.create_user(
            email=normalized_email, password=hash_password(normalized_password), active=True
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return user
