"""S15-03: the nightly copy goes to a bucket, the last ones are kept, older ones go.

The bucket is a fake with the three calls we use. The copy itself is made by the real pg_dump
when it is installed (the same program as S14-11), else the test is skipped.
"""

import shutil
from datetime import UTC, datetime

import pytest
from click.exceptions import ClickException

from app.cli.backup import PREFIX, run_backup


class FakeBucket:
    def __init__(self, names=()):
        self.files = {name: b"old" for name in names}
        self.uploaded = []

    def upload_file(self, path, bucket, name):
        with open(path, "rb") as file:
            self.files[name] = file.read()
        self.uploaded.append((bucket, name))

    def list_objects_v2(self, Bucket, Prefix, **more):  # noqa: N803  (boto3's names)
        return {"Contents": [{"Key": key} for key in self.files if key.startswith(Prefix)]}

    def delete_object(self, Bucket, Key):  # noqa: N803
        del self.files[Key]


needs_pg_dump = pytest.mark.skipif(shutil.which("pg_dump") is None, reason="pg_dump is not here")


def old(day):
    return f"{PREFIX}202612{day:02d}-021500.dump"


@needs_pg_dump
def test_the_copy_is_sent_and_only_the_last_fourteen_stay(app, ctx, monkeypatch):
    bucket = FakeBucket([old(day) for day in range(1, 15)])  # fourteen already
    monkeypatch.setitem(app.config, "BACKUP_KEEP", 14)
    monkeypatch.setitem(app.config, "BACKUP_S3_BUCKET", "copies")
    with app.app_context():
        done = run_backup(bucket, now=datetime(2026, 12, 15, 21, 0, tzinfo=UTC))

    assert done["name"] == f"{PREFIX}20261215-210000.dump"
    assert (done["kept"], done["deleted"]) == (14, 1)
    assert old(1) not in bucket.files and old(2) in bucket.files
    assert len(bucket.files) == 14
    assert bucket.uploaded == [("copies", done["name"])]
    assert bucket.files[done["name"]][:5] == b"PGDMP"
    assert "copies" not in str(done) and "endpoint" not in str(done)


def test_it_does_not_touch_other_files_in_the_bucket(app, ctx, monkeypatch):
    bucket = FakeBucket(["notes.txt", old(1)])
    monkeypatch.setitem(app.config, "BACKUP_KEEP", 1)
    monkeypatch.setattr("app.cli.backup._run", lambda command, url, what: _fake_dump(command))
    monkeypatch.setattr("app.cli.backup._program", lambda name: name)
    with app.app_context():
        done = run_backup(bucket, now=datetime(2026, 12, 15, 21, 0, tzinfo=UTC))
    assert "notes.txt" in bucket.files
    assert old(1) not in bucket.files
    assert done["kept"] == 1


def _fake_dump(command):
    path = command[command.index("--file") + 1]
    with open(path, "wb") as file:
        file.write(b"PGDMP-test")


def test_the_time_of_the_last_copy_shows_in_the_light(app, ctx, monkeypatch):
    from app.core.redis import get_redis
    from app.services import running

    get_redis().delete("bos:last_backup")
    bucket = FakeBucket()
    monkeypatch.setattr("app.cli.backup._run", lambda command, url, what: _fake_dump(command))
    monkeypatch.setattr("app.cli.backup._program", lambda name: name)
    assert running.look()["last_backup"] is None
    with app.app_context():
        run_backup(bucket)
    assert running.look()["last_backup"] is not None


def test_without_settings_it_says_which_are_missing(app, ctx, monkeypatch):
    for name in ("BACKUP_S3_ENDPOINT", "BACKUP_S3_BUCKET", "BACKUP_S3_KEY_ID", "BACKUP_S3_SECRET"):
        monkeypatch.setitem(app.config, name, None)
    with app.app_context(), pytest.raises(ClickException) as raised:
        run_backup()
    assert "BACKUP_S3_BUCKET" in raised.value.message
