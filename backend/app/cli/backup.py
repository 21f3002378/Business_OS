"""``backup-db`` and ``restore-db``: a copy of the database, and putting it back (S14-11).

Both use PostgreSQL's own programs (``pg_dump``, ``pg_restore``, ``createdb``). The password
is handed to them in the environment of the child process, never on a command line, and the
address of the database is never printed. A copy is put back only into a database that does
not exist yet: never over the one in use, and never over a database of somebody else.
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy.engine import URL, make_url

# Databases of other programs on the same server: not ours, never touched
NOT_OURS = frozenset({"business_os", "mentoring_db", "postgres", "template0", "template1"})
_NAME = re.compile(r"[a-z][a-z0-9_]{2,62}")


def _url() -> URL:
    return make_url(current_app.config["SQLALCHEMY_DATABASE_URI"])


def _program(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        raise click.ClickException(
            f"{name} is not installed. Install the PostgreSQL client programs first."
        )
    return found


def _connection(url: URL) -> list[str]:
    return [
        "--host",
        url.host or "localhost",
        "--port",
        str(url.port or 5432),
        "--username",
        url.username or "",
    ]


def _environment(url: URL) -> dict[str, str]:
    return {**os.environ, "PGPASSWORD": url.password or ""}


def _run(command: list[str], url: URL, what: str) -> None:
    done = subprocess.run(  # noqa: S603  (our own list, no shell)
        command, env=_environment(url), capture_output=True, text=True, check=False
    )
    if done.returncode:
        # What the program says may hold the address: only the last line, without it
        last = (done.stderr.strip().splitlines() or ["no message"])[-1]
        raise click.ClickException(f"{what} failed: {last.replace(url.password or chr(0), '***')}")


def _must_be_empty(url: URL, target: str) -> None:
    done = subprocess.run(  # noqa: S603  (our own list, no shell)
        [
            _program("psql"),
            *_connection(url),
            "--dbname",
            target,
            "--no-psqlrc",
            "--tuples-only",
            "--no-align",
            "--command",
            "select count(*) from pg_tables where schemaname not in ('pg_catalog', "
            "'information_schema')",
        ],
        env=_environment(url),
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode or done.stdout.strip() != "0":
        raise click.ClickException("That database is not empty. It is never written over.")


@click.command("backup-db")
@click.argument("file", type=click.Path(dir_okay=False, path_type=Path))
@with_appcontext
def backup_db_command(file: Path) -> None:
    """Write a copy of the whole database into FILE (a compressed pg_dump file)."""
    url = _url()
    if file.exists():
        raise click.ClickException("That file exists already. Choose a new name.")
    _run(
        [
            _program("pg_dump"),
            "--format=custom",
            "--no-owner",
            *_connection(url),
            "--file",
            str(file),
            url.database or "",
        ],
        url,
        "The copy",
    )
    click.echo(f"Copied to {file} ({file.stat().st_size // 1024} KB).")


@click.command("restore-db")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--into", "target", required=True, help="The name of the database to fill.")
@click.option(
    "--existing",
    is_flag=True,
    help="The database exists already and is empty (when the login may not make databases).",
)
@with_appcontext
def restore_db_command(file: Path, target: str, existing: bool) -> None:
    """Put a copy back into a new (or, with --existing, an empty) database."""
    url = _url()
    if not _NAME.fullmatch(target) or target.casefold() in NOT_OURS:
        raise click.ClickException("That is not a name this command will use.")
    if target == url.database:
        raise click.ClickException("It never writes over the database that is in use.")
    if existing:
        _must_be_empty(url, target)
    else:
        _run([_program("createdb"), *_connection(url), target], url, "Making the database")
    _run(
        [
            _program("pg_restore"),
            "--no-owner",
            *_connection(url),
            "--dbname",
            target,
            str(file),
        ],
        url,
        "Putting the copy back",
    )
    click.echo(
        f"Put back into the database {target}. Check it by starting the app with its address, "
        "then: flask reconcile <company id>."
    )


# --- The nightly copy (S15-03) ---------------------------------------------------------------

PREFIX = "businessos-"
LAST_KEY = "bos:last_backup"
_STAMP = re.compile(r"businessos-\d{8}-\d{6}\.dump")


def _s3_client() -> Any:
    """A client for the bucket of the settings. Imported late: only the backup service needs it."""
    import boto3  # noqa: PLC0415

    config = current_app.config
    return boto3.client(
        "s3",
        endpoint_url=config["BACKUP_S3_ENDPOINT"],
        aws_access_key_id=config["BACKUP_S3_KEY_ID"],
        aws_secret_access_key=config["BACKUP_S3_SECRET"],
    )


def _names(client: Any, bucket: str) -> list[str]:
    found: list[str] = []
    token = None
    while True:
        extra = {"ContinuationToken": token} if token else {}
        page = client.list_objects_v2(Bucket=bucket, Prefix=PREFIX, **extra)
        found += [row["Key"] for row in page.get("Contents", []) if _STAMP.fullmatch(row["Key"])]
        token = page.get("NextContinuationToken")
        if not token:
            return sorted(found)


def run_backup(client: Any | None = None, *, now: datetime | None = None) -> dict[str, Any]:
    """Copy the database, send the file to the bucket, keep the last ones, delete older ones.

    The file only ever exists in a temporary folder, and goes away when the job ends. Returns
    what happened, without any address or key.
    """
    config = current_app.config
    missing = [
        name
        for name in (
            "BACKUP_S3_ENDPOINT",
            "BACKUP_S3_BUCKET",
            "BACKUP_S3_KEY_ID",
            "BACKUP_S3_SECRET",
        )
        if not config.get(name)
    ]
    if client is None and missing:
        raise click.ClickException(
            "The settings for the copies are not complete: " + ", ".join(missing) + "."
        )
    keep = max(1, int(config["BACKUP_KEEP"]))
    bucket = config["BACKUP_S3_BUCKET"] or "bucket"
    client = client or _s3_client()
    name = f"{PREFIX}{(now or datetime.now(UTC)):%Y%m%d-%H%M%S}.dump"
    url = _url()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / name
        _run(
            [
                _program("pg_dump"),
                "--format=custom",
                "--no-owner",
                *_connection(url),
                "--file",
                str(file),
                url.database or "",
            ],
            url,
            "The copy",
        )
        size = file.stat().st_size
        client.upload_file(str(file), bucket, name)
    names = _names(client, bucket)
    if name not in names:
        raise click.ClickException("The copy was sent, but is not in the bucket.")
    old = names[:-keep]
    for each in old:
        client.delete_object(Bucket=bucket, Key=each)
    with contextlib.suppress(Exception):
        from app.core.redis import get_redis

        get_redis().set(LAST_KEY, str(time.time()), ex=14 * 86400)
    return {"name": name, "kb": size // 1024, "kept": len(names) - len(old), "deleted": len(old)}


@click.command("backup-run")
@with_appcontext
def backup_run_command() -> None:
    """The nightly job: copy, send to the bucket, keep the last 14 (BACKUP_KEEP)."""
    done = run_backup()
    click.echo(
        f"Copy {done['name']} sent ({done['kb']} KB). Kept {done['kept']}, "
        f"deleted {done['deleted']} older."
    )
