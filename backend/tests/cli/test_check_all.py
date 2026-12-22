"""``check-all`` reads the lines of the other checks and makes one table (S14-08)."""

import click

from app.cli import check_all
from app.cli.check_all import Kind, Result, read_counts, run_kind, table, verdict


def fake(text: str, fail: bool = False) -> click.Command:
    @click.command("fake")
    @click.option("--model", default=None)
    def command(model):
        click.echo("right  a\nWRONG  b (en): 1.0 s\n       said: x\n")
        click.echo(text)
        if fail:
            raise click.ClickException("Not good enough.")

    return command


def test_the_counts_are_read_from_the_last_paragraph():
    assert read_counts("right a\n\n7 of 8 questions right, 2 of 2 tricky ones refused.\nx") == (
        9,
        10,
    )
    assert read_counts("nothing here") == (0, 0)


def test_the_line_about_speed_is_not_counted():
    text = (
        "x\n\n9 of 10 questions right, 0 of 0 tricky ones refused.\n"
        "Half within 2 s, 9 of 10 within 4 s."
    )
    assert read_counts(text) == (9, 10)


def test_a_kind_gives_right_wrong_and_what_went_wrong(app):
    with app.app_context():
        result = run_kind(Kind("things", fake("3 of 4 things are right.", fail=True)), None)
    assert (result.tried, result.right, result.wrong) == (4, 3, 1)
    assert result.went_wrong == ("WRONG  b (en): 1.0 s",)


def test_a_check_that_did_not_run_is_no_measurement(app):
    @click.command("broken")
    def broken():
        raise click.ClickException("There is no sample company yet.")

    with app.app_context():
        result = run_kind(Kind("broken", broken), None)
    assert result.tried == 0
    assert verdict([result]).startswith("Some checks did not run")
    assert "There is no sample company yet" in table([result])


def test_the_bars():
    def many(right):
        return [Result("x", 100, right, ())]

    assert "good enough to go online" in verdict(many(98))
    assert "Repair first" in verdict(many(96))
    assert "Does not go online" in verdict(many(94))


def test_every_kind_is_a_real_command_with_the_sections_of_the_talk():
    sections = [k.args[1] for k in check_all.KINDS if k.command.name == "check-talk"]
    assert sections == ["talk", "lost", "how_to", "add_people", "no_card", "company"]
