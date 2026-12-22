"""``make-admin`` and ``remove-admin``: the only ways to make or end an admin (sprint 13)."""

from __future__ import annotations

import click
import qrcode
from flask.cli import with_appcontext

from app.extensions import db
from app.services.accounts import admin_access
from app.services.accounts.users import get_user_by_email


def _user(email: str):
    user = get_user_by_email(email)
    if user is None:
        raise click.ClickException(f"No login with the e-mail {email}.")
    return user


@click.command("make-admin")
@click.argument("email")
@with_appcontext
def make_admin_command(email: str) -> None:
    """Make this login an admin and show the code for the phone, once, as text.

    Run it again for a new phone. Scan the picture with an authenticator app."""
    user = _user(email)
    uri, key = admin_access.make_admin(user)
    code = qrcode.QRCode(border=1)
    code.add_data(uri)
    code.print_ascii(invert=True)
    click.echo(f"\nOr type this key into the app: {key}")
    click.echo("It is shown only now. The login also needs its password.")


@click.command("remove-admin")
@click.argument("email")
@with_appcontext
def remove_admin_command(email: str) -> None:
    """Take the admin role and the secret away."""
    admin_access.remove_admin(_user(email))
    db.session.commit()
    click.echo("Done.")
