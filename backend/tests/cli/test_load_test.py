"""S14-12: the load-test command makes sample companies only, and makes each one once."""

from sqlalchemy import select

from app.cli.load_test import PREFIX, load_test_companies_command
from app.extensions import db
from app.models.company import Company


def test_it_makes_sample_companies_once_and_says_how_long_they_wait(app, clean_db):
    runner = app.test_cli_runner()
    first = runner.invoke(load_test_companies_command, ["--count", "2", "--threads", "2"])
    second = runner.invoke(load_test_companies_command, ["--count", "2", "--threads", "2"])

    assert first.exit_code == 0, first.output
    assert "2 sample companies" in first.output and "All at once" in first.output
    assert "at most 7 minutes" in first.output
    with app.app_context():
        made = db.session.scalars(select(Company).where(Company.name.like(f"{PREFIX}%"))).all()
        assert len(made) == 2 and all(each.is_sample for each in made)
    assert second.exit_code == 0
