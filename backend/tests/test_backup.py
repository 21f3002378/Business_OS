"""S14-11: the copy of the database refuses what must never be written over."""

import pytest

from app.cli.backup import backup_db_command, restore_db_command


@pytest.mark.parametrize(
    "name", ["Business_OS", "mentoring_db", "postgres", "template1", "x y", "a"]
)
def test_a_restore_refuses_names_that_are_not_ours(app, tmp_path, name):
    file = tmp_path / "x.dump"
    file.write_bytes(b"x")
    result = app.test_cli_runner().invoke(restore_db_command, [str(file), "--into", name])

    assert result.exit_code != 0
    assert "not a name this command will use" in result.output


def test_a_restore_never_writes_over_the_database_in_use(app, tmp_path):
    from sqlalchemy.engine import make_url

    file = tmp_path / "x.dump"
    file.write_bytes(b"x")
    own = make_url(app.config["SQLALCHEMY_DATABASE_URI"]).database
    result = app.test_cli_runner().invoke(restore_db_command, [str(file), "--into", own])

    assert "never writes over the database that is in use" in result.output


def test_a_backup_never_overwrites_a_file(app, tmp_path):
    file = tmp_path / "x.dump"
    file.write_bytes(b"x")
    result = app.test_cli_runner().invoke(backup_db_command, [str(file)])

    assert result.exit_code != 0
    assert file.read_bytes() == b"x"
